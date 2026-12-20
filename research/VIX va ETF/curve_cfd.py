"""Point-in-time VX curve timing study for index and gold CFDs, staged lock and verification."""
from argparse import ArgumentParser
from dataclasses import asdict, dataclass
from hashlib import sha256
from itertools import product
from pathlib import Path
import json

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
ASSETS = ('US500','USTEC','XAUUSD')
CAPITAL = 100000.
APR = np.array([.060, .060, .055])
SHORT_DIVIDENDS = np.array([.018, .010, 0.])
SLIPPAGE = np.array([.00005, .00005, .00005])
MAX_DD = .25
DEV = [('dev_early','2010-01-01','2015-01-01'), ('dev_late','2015-01-01','2019-01-01')]
HOLDOUT = [('holdout','2020-01-01','2026-12-19'), ('holdout_early','2020-01-01','2023-01-01'),
           ('holdout_late','2023-01-01','2026-12-19'), ('crisis_proxy','2007-01-01','2010-01-01')]


@dataclass(frozen=True)
class Rule:
    signal: str
    smoothing: int
    gross: float
    gold: float
    short: float


def write_json(name, data):
    (ROOT / name).write_text(json.dumps(data, indent=2, allow_nan=False) + '\n', encoding='utf-8')


def hash_file(path):
    return sha256(path.read_bytes()).hexdigest()


def manifest(files):
    return {str(path.relative_to(ROOT)): hash_file(path) for path in sorted(files)}


def read_contracts():
    frames = []
    for path in sorted((ROOT / 'contracts').glob('*.json')):
        obj = json.loads(path.read_text())
        csv_file = path.with_suffix('.csv')
        if hash_file(csv_file) != obj['sha256']:
            raise ValueError(f'Contract changed since download: {csv_file.name}')
        frame = pd.read_csv(csv_file, skiprows=obj['skip'])
        frame = frame.rename(columns={'Trade Date':'date','Settle':'settle','Close':'close','High':'high',
                                      'Low':'low','Total Volume':'volume'})
        frame['date'] = pd.to_datetime(frame['date'], format='mixed')
        frame['maturity'] = pd.Timestamp(obj['maturity'])
        frame['dte'] = (frame.maturity - frame.date).dt.days
        frame = frame.loc[frame.date.le('2026-12-18') & frame.date.ge('2006-01-01')]
        frames.append(frame[['date','maturity','dte','settle','close','high','low','volume']])
    return pd.concat(frames, ignore_index=True).sort_values(['date','maturity'])


def make_curve(contracts):
    valid = contracts.query('settle > 0 and volume >= 25 and dte >= 7').copy()
    valid['rank'] = valid.groupby('date').cumcount()
    rows = valid.loc[valid['rank'] < 2]
    curve = rows.pivot(index='date', columns='rank', values=['settle','dte']).dropna()
    difference = curve.dte[1] - curve.dte[0]
    ok = difference.between(25, 35) & curve.dte[0].between(7, 43)
    ratio = (curve.settle[1] / curve.settle[0] - 1) * 30.4375 / difference
    return ratio.loc[ok].astype(float).rename('curve')


def load_prices(real):
    frames, opens, spreads = {}, {}, {}
    for asset in ASSETS:
        if asset == 'XAUUSD':
            proxy = pd.read_csv(ROOT / 'gold_development.csv', parse_dates=['date'], index_col='date')
        else:
            base = pd.read_csv(ROOT / 'proxies' / f'{asset}.csv', parse_dates=['date'], index_col='date')
            update = pd.read_csv(ROOT / 'proxies' / f'{asset}_2019.csv', parse_dates=['date'], index_col='date')
            proxy = pd.concat([base, update.loc[update.index > base.index.max()]], verify_integrity=True)
        if real:
            raw = pd.read_csv(ROOT / 'quotes' / f'{asset}m.csv')
            stamps = pd.to_datetime(raw.Time, utc=True, format='ISO8601')
            keep = (stamps.dt.hour == 15) & (stamps.dt.minute == 0) & (stamps.dt.weekday < 5)
            q = raw.loc[keep,['Bid','Ask']].set_index(stamps.loc[keep].dt.tz_localize(None).dt.normalize())
            if q.index.has_duplicates or (q.Bid <= 0).any() or (q.Ask < q.Bid).any():
                raise ValueError(f'Invalid sampled quotes for {asset}')
            mid = q.mean(axis=1)
            older = proxy.close.loc[proxy.index < mid.index.min()]
            # Normalize the proxy once at the first broker quote. This is used only for signal warm-up.
            last = older.iloc[-1]
            frames[asset] = pd.concat([older * (mid.iloc[0] / last), mid], verify_integrity=True)
            opens[asset] = mid
            spreads[asset] = q.Ask - q.Bid
        else:
            frames[asset] = proxy.close
            opens[asset] = proxy.open
            spreads[asset] = proxy.open * (.0008 if asset == 'XAUUSD' else .0010)
    close = pd.DataFrame(frames).sort_index().ffill(limit=3).dropna()
    execution = pd.DataFrame(opens).sort_index().dropna()
    spread = pd.DataFrame(spreads).reindex(execution.index)
    return close, execution, spread


def target_weights(signal, curve, rule):
    # A CFE settlement from day t enters the decision for the following execution session.
    available_signal = curve.rolling(rule.smoothing, min_periods=rule.smoothing).mean()
    slope = available_signal.reindex(signal.index)
    positive = slope > .0
    tight = slope.between(-.025, 0., inclusive='left')
    up = signal > signal.rolling(200).mean()
    ready = signal.rolling(200).count().ge(200).all(axis=1)
    equity_long = pd.Series(1.,index=signal.index)
    if rule.signal == 'curve':
        equity_long = positive.astype(float)
    elif rule.signal == 'guard':
        equity_long = (positive | (tight & up.US500)).astype(float)
    elif rule.signal == 'recovery':
        rebound = slope.diff(3) >= .035
        equity_long = (positive | (slope.between(-.10, 0.) & rebound)).astype(float)
    base = np.array([.42,.58]) * (1 - rule.gold) * rule.gross
    eq = np.repeat(equity_long.to_numpy()[:,None], 2, axis=1)
    if rule.signal in ('trend','curve_trend'):
        eq *= up[['US500','USTEC']].to_numpy()
    if rule.signal == 'curve_trend':
        eq *= positive.to_numpy()[:,None]
    if rule.signal != 'buy_hold' and rule.short:
        bears = ((slope < -.035) & ~up.US500).to_numpy()[:,None]
        eq -= rule.short * bears * (eq == 0.)
    if rule.signal in ('buy_hold','trend'):
        good = ready
    else:
        # Leave existing orders unchanged for a single unavailable curve reading, then move flat.
        good = ready & slope.notna()
    gold = rule.gross * rule.gold * (up.XAUUSD if rule.signal != 'buy_hold' else 1.0)
    weight = pd.DataFrame(np.column_stack([eq * base, np.broadcast_to(gold, len(eq))]),
                          index=signal.index, columns=signal.columns)
    weight.loc[~good] = np.nan
    return weight.ffill(limit=1).fillna(0.)


def run(market, target, start, end, cost=1., delay=1, swaps=True, save=None):
    _, prices, spread = market
    available_days = prices.index
    frame = prices.loc[(available_days >= start) & (available_days < end)]
    # Re-index with strict temporal ordering before each execution window. Missing broker bars are
    # not duplicated to create synthetic fills and the whole portfolio can rebalance only together.
    eligible = pd.Series(target.index, index=target.index).shift(delay).reindex(frame.index)
    weights = target.reindex(eligible).fillna(0.).to_numpy()
    if not all(pd.isna(d) or d < x for d,x in zip(eligible, frame.index)):
        raise ValueError('A decision used contemporaneous or future market data')
    market_dates = frame.index
    execution = frame.to_numpy()
    ticks = spread.reindex(frame.index).to_numpy()
    units = np.zeros(3)
    equity = CAPITAL
    daily = [equity]
    peak = CAPITAL
    payments = np.zeros(3)
    fills = 0
    days_active = 0
    largest_gross = 0.
    for i, (date, price, half_spread, weight) in enumerate(zip(market_dates, execution, ticks/2, weights)):
        if i:
            previous = execution[i-1]
            exposure = units * previous
            elapsed = (date - market_dates[i-1]).days / 365.2425
            financing = np.abs(exposure) @ APR if swaps else 0.
            dividends = np.maximum(-exposure,0.) @ SHORT_DIVIDENDS
            cash = np.array([0., financing, dividends]) * elapsed * cost
            payments += cash
            equity += units @ (price - previous) - cash.sum()
        if equity <= 0:
            return dict(cagr=-1., drawdown=1., ending=0., fills=fills, cost=payments.tolist(), days=len(daily))
        held = units * price
        desired = equity * weight
        notional = desired - held
        threshold = (np.sign(held) != np.sign(desired)) | (np.abs(notional) >= equity*.035)
        notional = np.where(threshold, notional, 0.)
        if i == len(market_dates)-1:
            notional = -held
        trade = notional / price
        execution_cost = ((np.abs(trade) @ half_spread) + (np.abs(notional) @ SLIPPAGE)) * cost
        payments[0] += execution_cost
        equity -= execution_cost
        units += trade
        fills += int(np.count_nonzero(trade))
        gross = float(np.abs(units * price).sum() / equity)
        days_active += int(gross > 0)
        largest_gross = max(gross, largest_gross)
        daily.append(equity)
        peak = max(peak, equity)
    yrs = ((market_dates[-1] - market_dates[0]).days + 1) / 365.2425
    path = np.array(daily)
    series = pd.Series(path[1:], index=market_dates)
    annual_ends = series.groupby(series.index.year).last()
    if save is not None:
        series.to_csv(ROOT / save, header=['equity'])
    return dict(cagr=float((equity / CAPITAL) ** (1. / yrs) -1),
                drawdown=float(np.max(1 - path / np.maximum.accumulate(path))), ending=float(equity),
                fills=fills, cost=payments.tolist(), days=len(market_dates), active_days=days_active,
                gross_peak=largest_gross, first=str(market_dates[0].date()), last=str(market_dates[-1].date()),
                annual_returns=(annual_ends / annual_ends.shift(fill_value=CAPITAL)-1).to_dict())


def evaluate():
    args = ArgumentParser()
    args.add_argument('stage', choices=['select','verify'])
    stage = args.parse_args().stage
    lock_path = ROOT / 'CFD locked.json'
    if lock_path.exists() != (stage == 'verify'):
        raise ValueError('Selection runs once before verification')
    curves = make_curve(read_contracts())
    cfiles = list((ROOT / 'contracts').glob('*.*'))
    locked_inputs = manifest(cfiles + list((ROOT/'proxies').glob('*.csv')) +
                             [ROOT/'gold_development.csv', Path(__file__)])
    selection_curves = curves.loc[:'2018-12-31']
    market = load_prices(stage == 'verify')
    benchmarks = [Rule('buy_hold',1,1.,0.,0.), Rule('trend',1,1.,.30,0.)]
    if stage == 'select':
        # Smaller gross is preferred when risk-adjusted scores tie. Development includes no 2019+ test windows.
        rules = [Rule(*params) for params in product(('curve','guard','curve_trend','recovery'),
                       (1,3,5),(1.,1.30,1.60),(.0,.30),(0.,.25))]
        rows = []
        for rule in rules + benchmarks:
            target = target_weights(market[0].loc[:'2018-12-31'], selection_curves, rule)
            scores = [run(market,target,start,end) for _,start,end in DEV]
            worst_dd = max(x['drawdown'] for x in scores)
            score = min(x['cagr'] for x in scores)
            rows.append(dict(rule=asdict(rule), scores=scores, score=score, worst_dd=worst_dd))
        rows.sort(key=lambda x:(x['worst_dd'] <= MAX_DD, x['score'], -x['worst_dd'], -x['rule']['gross']), reverse=True)
        selected = next(x for x in rows if x['rule']['signal'] not in ('buy_hold','trend'))
        write_json('CFD development.json', dict(windows=DEV, rows=rows))
        write_json('CFD locked.json', dict(selected=selected, rule=selected['rule'], input_hashes=locked_inputs,
                        selection='Maximize minimum CAGR in the two development periods subject to daily DD <= 25%',
                        gates=dict(base_min_cagr=.15, stressed_min_cagr=.10, max_daily_dd=MAX_DD)))
        print(json.dumps(selected, indent=2))
        return
    locked = json.loads(lock_path.read_text(encoding='utf-8'))
    if locked['input_hashes'] != locked_inputs:
        raise ValueError('Inputs or methodology changed after selection')
    proxy_market = load_prices(False)
    rows = []
    for i,rule in enumerate([Rule(**locked['rule'])] + benchmarks):
        results = {}
        for name,start,end in HOLDOUT:
            active_market = proxy_market if name == 'crisis_proxy' else market
            target = target_weights(active_market[0],curves,rule)
            results[name] = run(active_market,target,start,end, save='CFD locked equity.csv' if i ==0 and name == 'holdout' else None)
        start,end = HOLDOUT[0][1:]
        target = target_weights(market[0],curves,rule)
        results['stress_cost'] = run(market,target,start,end,1.5)
        results['delay_plus_one'] = run(market,target,start,end,1.,2)
        results['zero_swap_favorable'] = run(market,target,start,end,1.,1,False)
        rows.append(dict(rule=asdict(rule),results=results))
    real_dates = market[1].loc['2020-01-01':'2026-12-18'].index
    curve_missing = sorted(str(x.date()) for x in real_dates.difference(curves.index))
    write_json('CFD verification.json',dict(windows=HOLDOUT,rows=rows,first_signal=str(curves.index[0].date()),
                   last_signal=str(curves.index[-1].date()), curve_days_on_real_quotes=int(len(real_dates)-len(curve_missing)),
                   missing_curve_on_real_quotes=curve_missing, quote_hashes=manifest((ROOT/'quotes').glob('*.csv'))))
    for row in rows:
        print(row['rule'],{k:(round(v['cagr']*100,2),round(v['drawdown']*100,2)) for k,v in row['results'].items()})


if __name__ == '__main__':
    evaluate()
