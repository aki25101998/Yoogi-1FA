"""Fully funded ETF portfolio selection and separate historical cash-account check."""
from argparse import ArgumentParser
from collections import defaultdict
from dataclasses import asdict, dataclass
from itertools import product
from pathlib import Path
import json

import numpy as np
import pandas as pd

from fetch_etf import ASSETS
from curve_cfd import ROOT, CAPITAL, manifest, write_json

DRAW_DOWN_LIMIT = .25
DEVELOPMENT = [('development_early','2006-01-01','2013-01-01'),('development_late','2013-01-01','2020-01-01')]
VERIFICATION = [('historical_holdout','2020-01-01','2026-12-19'),('holdout_early','2020-01-01','2023-01-01'),
                ('holdout_late','2023-01-01','2026-12-19')]
FILL_RESERVE = .005


@dataclass(frozen=True)
class Rule:
    style: str
    trend: int
    bond_fallback: bool
    max_gold: float
    nasdaq_share: float


def load():
    result = {}
    for ticker in ASSETS:
        obj = json.loads((ROOT/'etf'/f'{ticker}.json').read_text(encoding='utf-8'))['chart']['result'][0]
        events = obj.get('events', {})
        if events.get('splits'):
            raise ValueError(f'Split adjustment required for {ticker}')
        stamps = pd.to_datetime(obj['timestamp'],unit='s',utc=True).tz_convert('America/New_York')
        index = stamps.tz_localize(None).normalize()
        bars = pd.DataFrame(obj['indicators']['quote'][0],index=index)[['open','close','high','low']]
        if bars.isna().any().any() or (bars <= 0.).any().any() or bars.index.has_duplicates:
            raise ValueError(f'Invalid market data for {ticker}')
        bars['distribution'] = 0.
        for event in events.get('dividends',{}).values():
            ex = pd.to_datetime(event['date'],unit='s',utc=True).tz_convert('America/New_York').tz_localize(None).normalize()
            if ex < bars.index.min() or ex > bars.index.max():
                continue
            if ex not in bars.index:
                raise ValueError(f'Distribution without daily bar for {ticker} on {ex}')
            bars.loc[ex,'distribution'] += event['amount']
        bars['return_index'] = ((bars.close + bars.distribution) / bars.close.shift()).fillna(1.).cumprod()
        result[ticker] = bars
    calendar = pd.concat({name:value.close for name,value in result.items()}, axis=1).dropna().index
    if not calendar.equals(result['SPY'].loc[calendar[0]:calendar[-1]].index):
        raise ValueError('ETF calendar is missing sessions after warm-up')
    return {field:pd.DataFrame({ticker: frame.loc[calendar,field] for ticker,frame in result.items()})
            for field in next(iter(result.values())).columns}


def weights(data, rule):
    idx = data['return_index']
    bias = (idx > idx.rolling(rule.trend).mean()).astype(float)
    base = np.array([(1-rule.max_gold)*(1-rule.nasdaq_share), (1-rule.max_gold)*rule.nasdaq_share,
                     rule.max_gold,0.])
    w = bias * base
    if rule.style == 'hold':
        w.loc[:,:] = base
    elif rule.style == 'blend':
        faster = (idx > idx.rolling(63).mean()).astype(float)
        w = (.30 * faster + .70 * bias) * base
    elif rule.style == 'relative':
        strength = ((idx/idx.shift(63)) + (idx/idx.shift(126)) + (idx/idx.shift(252))) / 3 - 1
        equity_win = strength.QQQ > strength.SPY
        equity_mix = np.array([.0,.0,1.,1.])
        w *= equity_mix
        w['SPY'] = (1-rule.max_gold) * np.where(equity_win,1-rule.nasdaq_share,rule.nasdaq_share) * bias.SPY
        w['QQQ'] = (1-rule.max_gold) * np.where(equity_win,rule.nasdaq_share,1-rule.nasdaq_share) * bias.QQQ
    elif rule.style != 'trend':
        raise ValueError(rule.style)
    if rule.bond_fallback:
        w['IEF'] = (1-w.sum(axis=1)) * bias.IEF
    # The signal book can change each Friday, or the last session known by the next Monday's open.
    weeks = idx.index.to_period('W-FRI')
    due = pd.Series(weeks,index=idx.index).ne(pd.Series(weeks,index=idx.index).shift())
    return w, due


def simulate(d, rule, start, end, multiplier=1., div_cut=.15, delay=1, save=False):
    target, due = weights(d, rule)
    index = d['open'].index
    opens = d['open'].to_numpy()
    closes = d['close'].to_numpy()
    lows = d['low'].to_numpy()
    dividends = d['distribution'].to_numpy()
    wanted = target.shift(delay).fillna(0.).to_numpy()
    due = due.shift(delay-1, fill_value=False).to_numpy()
    selected = np.flatnonzero((index>=start) & (index<end))
    last_day = selected[-1]
    cash = CAPITAL
    accruals = defaultdict(float)
    unsettled = 0.
    qty = np.zeros(len(ASSETS),dtype=int)
    goal = np.zeros(len(ASSETS))
    remaining = np.zeros(len(ASSETS),dtype=int)
    held_peak = CAPITAL
    worst_intraday = 0.
    withheld = 0.
    fees_paid = 0.
    record = []
    trades = []
    total_orders = 0
    slip = .0005 * multiplier

    def commission(cnt):
        return max(1., .02 * cnt) * multiplier

    for i in selected:
        date = index[i]
        free_cash = accruals.pop(i,0.)
        cash += free_cash
        unsettled -= free_cash
        distribution = float(qty @ dividends[i])
        if distribution:
            withheld += distribution * div_cut
            net = distribution * (1-div_cut)
            accruals[i+21] += net
            unsettled += net
        price = opens[i] if i < last_day else closes[i]
        equity = cash + unsettled + qty @ price
        if i == selected[0] or due[i]:
            goal = wanted[i]
            desired = np.floor((1-FILL_RESERVE) * goal * equity / price).astype(int)
            difference = desired-qty
            # Keep small drifts invested and trade signal exits even for small positions.
            want_order = (np.abs(difference)*price >= .02 * equity) | ((desired==0)!=(qty==0))
            remaining = np.where(want_order,difference,0)
        if i == last_day:
            remaining = -qty.copy()
        settle_days = 1 if date >= pd.Timestamp('2024-05-28') else 2 if date >= pd.Timestamp('2017-09-05') else 3
        for side in (-1,1):
            for ax in sorted(range(len(ASSETS)),key=lambda ax:abs(remaining[ax])*price[ax],reverse=True):
                pending = int(remaining[ax])
                if pending * side <= 0:
                    continue
                fill_price = price[ax] * (1+side*slip)
                if side < 0:
                    number = min(-pending,int(qty[ax]))
                else:
                    number = min(pending, int(max(0.,cash - multiplier) / (fill_price + .02 * multiplier)))
                if not number:
                    continue
                fees = commission(number)
                transfer = -side * number * fill_price - fees
                if side < 0:
                    accruals[i+settle_days] += transfer
                    unsettled += transfer
                else:
                    cash += transfer
                qty[ax] += side * number
                remaining[ax] -= side * number
                fees_paid += fees+number*price[ax]*slip
                total_orders += 1
                if save:
                    trades.append((date,ASSETS[ax],side,number,fill_price,fees))
        if cash < -1e-7 or min(qty) < 0.:
            raise ValueError(f'Cash settlement violation at {date}')
        equity = cash + unsettled + qty @ closes[i]
        mark_at_lows = cash + unsettled + qty @ lows[i]
        worst_intraday = max(worst_intraday,1-mark_at_lows/held_peak)
        held_peak = max(held_peak,equity)
        record.append((date,equity,cash,unsettled,*qty))
    final = pd.DataFrame(record,columns=['date','equity','settled','unsettled',*ASSETS]).set_index('date')
    if save:
        final.to_csv(ROOT/'ETF locked equity.csv')
        pd.DataFrame(trades,columns=['date','symbol','side','qty','modeled_fill','commission']).to_csv(ROOT/'ETF locked trades.csv',index=False)
    annual = final.equity.groupby(final.index.year).last()
    nav = np.r_[CAPITAL,final.equity.to_numpy()]
    span = ((final.index[-1]-final.index[0]).days+1)/365.2425
    return dict(cagr=float((nav[-1]/CAPITAL)**(1/span)-1),ending=float(nav[-1]),
                drawdown=float(np.max(1-nav/np.maximum.accumulate(nav))),risk_mark=float(worst_intraday),
                fees_and_slippage=float(fees_paid),dividend_haircut_cash=float(withheld),
                orders=total_orders, days=len(record),first=str(final.index[0].date()),last=str(final.index[-1].date()),
                annual_returns=(annual/annual.shift(fill_value=CAPITAL)-1).to_dict())


def main():
    cli = ArgumentParser()
    cli.add_argument('stage',choices=['select','verify'])
    confirm = cli.parse_args().stage == 'verify'
    lock = ROOT/'ETF locked.json'
    if lock.exists() != confirm:
        raise ValueError('Selection runs once before verification')
    archive = manifest(list((ROOT/'etf').glob('*.json')) + [Path(__file__),ROOT/'curve_cfd.py',ROOT/'fetch_etf.py'])
    data = load()
    controls = [Rule('hold',200,False,.0,.6),Rule('hold',200,False,.30,.6),Rule('trend',200,False,.30,.6)]
    if not confirm:
        trial = data['close'].index < '2020-01-01'
        data = {k:v.loc[trial] for k,v in data.items()}
        profiles = [Rule(*x) for x in product(('trend','blend','relative'),(126,200),(False,True),(.20,.35,.45),(.55,.80))]
        rows = []
        for rule in profiles:
            stats = [simulate(data,rule,start,end) for _,start,end in DEVELOPMENT]
            rows.append(dict(rule=asdict(rule),metrics=stats,score=min(x['cagr'] for x in stats),
                            stress_mark=max(x['risk_mark'] for x in stats)))
        rows.sort(key=lambda r:(r['stress_mark'] <= DRAW_DOWN_LIMIT,r['score'],-r['stress_mark']),reverse=True)
        write_json('ETF development.json',dict(windows=DEVELOPMENT,rows=rows))
        winner = rows[0]
        write_json('ETF locked.json',dict(winner=winner,rule=winner['rule'],input_hashes=archive,
                          selection='Maximize minimum CAGR subject to daily adverse DD <= 25%; choose first exact tie'))
        print(winner)
    else:
        saved = json.loads(lock.read_text(encoding='utf-8'))
        if saved['input_hashes'] != archive:
            raise ValueError('Locked ETF inputs changed')
        cases = []
        for rank,rule in enumerate([Rule(**saved['rule'])] + controls):
            result = {k:simulate(data,rule,start,end,save=(rank==0 and k=='historical_holdout'))
                      for k,start,end in VERIFICATION}
            start,end = VERIFICATION[0][1:]
            result['execution_stress'] = simulate(data,rule,start,end,2.,.30)
            result['delay_stress'] = simulate(data,rule,start,end,2.,.30,2)
            cases.append(dict(rule=asdict(rule),metrics=result))
            print(asdict(rule),{k:(round(v['cagr']*100,2),round(v['drawdown']*100,2),round(v['risk_mark']*100,2))
                               for k,v in result.items()})
        write_json('ETF verification.json',dict(windows=VERIFICATION,cases=cases))


if __name__=='__main__':
    main()
