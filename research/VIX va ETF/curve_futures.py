"""Trade actual monthly VX contracts with causal signals and integer contract sizes."""
from argparse import ArgumentParser
from dataclasses import asdict, dataclass
from itertools import product
import json
from pathlib import Path

import numpy as np
import pandas as pd

from curve_cfd import ROOT, CAPITAL, DEV, HOLDOUT, manifest, read_contracts, write_json

MULTIPLIER = 1000.
FILL_COST = .10 * MULTIPLIER + 5.
MAX_ADVERSE_DD = .25


@dataclass(frozen=True)
class Rule:
    month: int
    slope: float
    risk: float
    inversion_long: bool


def prep(contracts):
    pricing = {field: contracts.pivot(index='date',columns='maturity',values=field)
               for field in ('close','high','low','settle')}
    rows = contracts.query('volume >= 25 and settle > 0 and dte >= 7 and dte <= 110').copy()
    rows['rank'] = rows.groupby('date').cumcount()
    rows = rows.loc[rows['rank'] < 2]
    slope_rows = rows.pivot(index='date',columns='rank',values=['settle','dte']).dropna()
    spacing = slope_rows.dte[1] - slope_rows.dte[0]
    ratio = (slope_rows.settle[1] / slope_rows.settle[0] - 1.) * 30.4375 / spacing
    ratio = ratio.where(spacing.between(25,35) & slope_rows.dte[0].between(7,43))
    codes = rows.pivot(index='date',columns='rank',values='maturity')
    return pricing, ratio, codes


def plan(data, rule, delay):
    frames, slope, codes = data
    price = frames['close']
    dates = price.index
    terms = pd.Series(codes[rule.month], index=dates)
    direction = pd.Series(np.where(slope.reindex(dates) >= rule.slope, -1, 0), index=dates)
    if rule.inversion_long:
        direction.loc[slope.reindex(dates) < -.035] = 1
    usable = slope.reindex(dates).notna()
    direction.loc[~usable] = 0
    prev_ratio = np.log(price.replace(0.,np.nan)).diff()
    average = prev_ratio.rolling(20,min_periods=15).std() * np.sqrt(252.)
    return terms.shift(delay), direction.shift(delay, fill_value=0), average.shift(delay), price.shift(delay)


def run(data, rule, start, end, cost_factor=1., delay=1, save=None):
    frames = data[0]
    terms, direction, average, known = plan(data,rule,delay)
    dates = frames['close'].index
    columns = frames['close'].columns
    forecast = average.to_numpy()
    known = known.to_numpy()
    op = frames['close'].to_numpy()
    hi = frames['high'].to_numpy()
    lo = frames['low'].to_numpy()
    wanted = columns.get_indexer(terms)
    direction = direction.to_numpy()
    ix = np.flatnonzero((dates >= start) & (dates < end))
    units = 0
    held = -1
    prior_price = 0.
    equity = peak = CAPITAL
    max_adverse = 0.
    records = []
    fees = 0.
    fills = 0
    rolls = 0
    skipped = 0
    estimated_size = [CAPITAL] * delay
    for i in ix:
        absolute_known_equity = estimated_size.pop(0)
        new = wanted[i]
        qty = 0
        if new >= 0 and direction[i] and i != ix[-1]:
            closing = op[i,new]
            if np.isfinite(closing) and closing > 0.:
                vol = float(forecast[i,new])
                mark = known[i,new]
                if np.isfinite(vol) and np.isfinite(mark) and mark > 0:
                    gross = min(.65,rule.risk / max(vol,.45))
                    qty = int(max(0.,absolute_known_equity) * gross / (mark * MULTIPLIER)) * int(direction[i])
            else:
                skipped += 1
        if held >= 0:
            price = op[i,held]
            daily_worst = lo[i,held] if units > 0 else hi[i,held]
            if not np.isfinite(price) or price <= 0. or not np.isfinite(daily_worst) or daily_worst <= 0.:
                raise ValueError(f'Unpriceable live future on {dates[i]} {columns[held]}')
            daily_worst = min(daily_worst,price) if units > 0 else max(daily_worst,price)
            adverse_equity = equity + units * (daily_worst - prior_price) * MULTIPLIER
            max_adverse = max(max_adverse, 1 - adverse_equity / peak)
            equity += units * (price - prior_price) * MULTIPLIER
        if not qty:
            new = -1
        if held == new:
            turnover = abs(qty-units)
        else:
            turnover = abs(qty)+abs(units)
            rolls += int(bool(qty) and bool(units))
        fills += turnover
        execution_cost = turnover * FILL_COST * cost_factor
        fees += execution_cost
        equity -= execution_cost
        if equity <= 0.:
            return dict(cagr=-1.,drawdown=1.,adverse_drawdown=max(1.,max_adverse),
                        fills=int(fills),rolls=rolls,fees=float(fees),days=len(records)+1,
                        days_in_market=int(sum(row[2]!=0 for row in records)),ending=float(equity),
                        skipped_bad_close=skipped,max_contracts=int(max([0]+[abs(row[2]) for row in records])),
                        exhausted_on=str(dates[i].date()))
        peak = max(peak,equity)
        max_adverse = max(max_adverse,1-equity/peak)
        units, held = qty, new
        prior_price = op[i,new] if qty else 0.
        estimated_size.append(equity)
        records.append((dates[i],equity,units,None if held < 0 else str(columns[held].date())))
    rec = pd.DataFrame(records, columns=['date','equity','contracts','maturity']).set_index('date')
    if save:
        rec.to_csv(ROOT / save)
    years = ((rec.index[-1] - rec.index[0]).days + 1.) / 365.2425
    nav = np.r_[CAPITAL,rec.equity.to_numpy()]
    return dict(cagr=float((equity/CAPITAL)**(1/years)-1), drawdown=float(np.max(1-nav/np.maximum.accumulate(nav))),
                adverse_drawdown=float(max_adverse), fills=fills, rolls=rolls, fees=float(fees),
                days=int(len(rec)), days_in_market=int((rec.contracts!=0).sum()), ending=float(equity),
                skipped_bad_close=skipped, max_contracts=int(rec.contracts.abs().max()))


def main():
    cli = ArgumentParser()
    cli.add_argument('stage', choices=['select','verify'])
    verify = cli.parse_args().stage == 'verify'
    lock = ROOT / 'VX locked.json'
    if lock.exists() != verify:
        raise ValueError('Selection runs once before verification')
    fingerprints = manifest(list((ROOT/'contracts').glob('*.*')) + [Path(__file__), ROOT/'curve_cfd.py'])
    contracts = read_contracts()
    # CFE changed display scale by ten on 26 March 2007 and kept contract notional constant.
    value_fields = ['close','high','low','settle']
    contracts.loc[contracts.date < '2007-03-26',value_fields] /= 10.
    if not verify:
        market = prep(contracts.loc[contracts.date < '2019-01-01'])
        proposals = [Rule(*x) for x in product((0,1),(.00,.025,.05),(.15,.25,.35), (False,True))]
        records = []
        for r in proposals:
            tests = [run(market,r,start,end) for _,start,end in DEV]
            records.append(dict(rule=asdict(r),metrics=tests,score=min(v['cagr'] for v in tests),
                                max_adverse=max(v['adverse_drawdown'] for v in tests)))
        records.sort(key=lambda r:(r['max_adverse'] <= MAX_ADVERSE_DD,r['score'],-r['max_adverse']),reverse=True)
        write_json('VX development.json',dict(windows=DEV,rows=records))
        write_json('VX locked.json',dict(rule=records[0]['rule'],input_hashes=fingerprints,development=records[0]))
        print(records[0])
    else:
        record = json.loads(lock.read_text(encoding='utf-8'))
        if record['input_hashes'] != fingerprints:
            raise ValueError('Locked inputs changed')
        market = prep(contracts)
        rule = Rule(**record['rule'])
        result = {k:run(market,rule,start,end,save='VX locked equity.csv' if k=='holdout' else None)
                  for k,start,end in HOLDOUT}
        start,end = HOLDOUT[0][1:]
        result['stress_cost'] = run(market,rule,start,end,1.5)
        result['stress_delay'] = run(market,rule,start,end,1.5,2)
        write_json('VX verification.json',dict(rule=asdict(rule),windows=HOLDOUT,metrics=result))
        print({k:(round(v['cagr']*100,2),round(v['drawdown']*100,2),round(v['adverse_drawdown']*100,2))
               for k,v in result.items()})


if __name__ == '__main__':
    main()
