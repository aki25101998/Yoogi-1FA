"""Test a capped QLD sleeve using the actual fund and its documented stock splits."""
from argparse import ArgumentParser
from collections import defaultdict
from dataclasses import asdict, dataclass
from itertools import product
from pathlib import Path
import json

import numpy as np
import pandas as pd

from cash_etf import ASSETS, load, simulate as reference_simulate, Rule as CashRule
from curve_cfd import CAPITAL, ROOT, manifest, write_json

TICKERS = ASSETS + ('QLD',)
DEV = [('early','2007-01-01','2013-01-01'),('late','2013-01-01','2020-01-01')]
OOS = [('held_out','2020-01-01','2026-12-19'),('early_oos','2020-01-01','2023-01-01'),('late_oos','2023-01-01','2026-12-19')]
SPLIT_RECORD = ROOT/'etf'/'ProShares QLD splits.csv'


@dataclass(frozen=True)
class Rule:
    days: int
    gold: float
    bond_fallback: bool
    risk_fraction: float
    max_vol: float


def market():
    cash = load()
    start = '2006-06-21'
    raw = json.loads((ROOT/'etf'/'QLD prices.json').read_bytes())['chart']['result'][0]
    d = pd.to_datetime(raw['timestamp'],unit='s',utc=True).tz_convert('America/New_York').tz_localize(None).normalize()
    bars = pd.DataFrame(raw['indicators']['quote'][0],index=d)
    if not bars.index.equals(cash['open'].loc[start:].index) or bars[['open','high','low','close']].isna().any().any():
        raise ValueError('QLD market data has a missing session')
    issuer = pd.read_csv(SPLIT_RECORD,parse_dates=['Date of Split']).set_index('Date of Split')['Ratio'].sort_index()
    if not issuer.isin([2]).all() or len(issuer) != 6:
        raise ValueError('New split ratio or potential missing historical split')
    factors = pd.Series(1.,index=d)
    for key,split in raw['events']['splits'].items():
        date = pd.to_datetime(int(key),unit='s',utc=True).tz_convert('America/New_York').tz_localize(None).normalize()
        ratio = float(split['numerator'])/float(split['denominator'])
        if date not in issuer or issuer.loc[date] != ratio:
            raise ValueError(f'No independent verification for QLD split at {date}')
        factors.loc[date] = ratio
    if (factors > 1.).sum() != len(issuer):
        raise ValueError('Primary source reported an unmatched split')
    # Convert the feed's split-adjusted dollars to the historical dollar price per whole share.
    # At the open on split dates the same ratio multiplies shares already held.
    back_scale = (factors.iloc[::-1].cumprod().iloc[::-1] / factors)
    events = pd.Series(0.,index=d)
    for e in raw['events']['dividends'].values():
        ex = pd.to_datetime(e['date'],unit='s',utc=True).tz_convert('America/New_York').tz_localize(None).normalize()
        if ex not in d:
            raise ValueError(f'Unmatched QLD distribution at {ex}')
        events.loc[ex] += e['amount']
    result = {k:v.loc[start:].copy() for k,v in cash.items()}
    for field in ('open','close','high','low'):
        result[field]['QLD'] = bars[field] * back_scale
    result['distribution']['QLD'] = events * back_scale
    result['split'] = factors.astype(int)
    result['return_index']['QLD'] = ((bars.close + events)/bars.close.shift()).fillna(1.).cumprod()
    return result


def targets(data, profile):
    index = data['return_index']
    trend = index.gt(index.rolling(profile.days).mean())
    base = np.array([.2*(1-profile.gold), .8*(1-profile.gold), profile.gold, 0., 0.])
    w = trend.astype(float) * base
    vol = index.QQQ.pct_change().rolling(63,min_periods=63).std() * np.sqrt(252.)
    gate = (vol <= profile.max_vol) if profile.max_vol else 1.
    amount = w.QQQ * profile.risk_fraction * gate
    w['QLD'] = amount
    w['QQQ'] -= amount
    if profile.bond_fallback:
        w['IEF'] = (1-w.sum(axis=1)) * trend.IEF
    return w


def simulate(data, rule, start, end, multiplier=1., div_cut=.15, delay=1, save=False):
    w = targets(data,rule).shift(delay).fillna(0.).to_numpy()
    dates = data['open'].index
    weeks = pd.Series(dates.to_period('W-FRI'),index=dates)
    rebalance = weeks.ne(weeks.shift()).shift(delay-1,fill_value=False).to_numpy()
    opens, closes, lows, distributions = (data[k].to_numpy() for k in ('open','close','low','distribution'))
    stock_splits = data['split'].to_numpy()
    fund_shares = np.zeros(len(TICKERS),dtype=int)
    remaining = fund_shares.copy()
    settled = CAPITAL
    receivable = 0.
    payments = defaultdict(float)
    peak = CAPITAL
    adverse_drawdown = 0.
    orders = 0
    execution_cost = 0.
    withheld = 0.
    days = np.flatnonzero((dates >= start) & (dates < end))
    path = []
    exposure_path = []
    for i in days:
        date = dates[i]
        if stock_splits[i] != 1:
            fund_shares[-1] *= stock_splits[i]
            remaining[-1] *= stock_splits[i]
        settled_today = payments.pop(i,0.)
        settled += settled_today
        receivable -= settled_today
        gross_div = fund_shares @ distributions[i]
        if gross_div:
            payout = gross_div * (1-div_cut)
            payments[i+21] += payout
            receivable += payout
            withheld += gross_div * div_cut
        if i == days[-1]:
            price = closes[i]
            remaining = -fund_shares
        else:
            price = opens[i]
            if i == days[0] or rebalance[i]:
                nav = settled + receivable + fund_shares @ price
                ideal = np.floor(.995 * w[i] * nav / price).astype(int)
                delta = ideal - fund_shares
                trade = (np.abs(delta) * price >= .02 * nav) | ((ideal == 0) != (fund_shares == 0))
                remaining = np.where(trade,delta,0)
        lag = 1 if date >= pd.Timestamp('2024-05-28') else 2 if date >= pd.Timestamp('2017-09-05') else 3
        for side in (-1,1):
            for k in sorted(range(len(TICKERS)),key=lambda j:abs(remaining[j])*price[j],reverse=True):
                slip = (.0005 if k!=len(TICKERS)-1 else .0008) * multiplier
                if remaining[k] * side <= 0:
                    continue
                per_share = price[k] * (1+side*slip)
                if side == -1:
                    count = min(-remaining[k],fund_shares[k])
                else:
                    capacity = int(max(0.,settled-multiplier)/(per_share + .02*multiplier))
                    count = min(remaining[k],capacity)
                if count <= 0:
                    continue
                fees = max(1.,.02*count)*multiplier
                amount = -side*per_share*count-fees
                if side == -1:
                    payments[i+lag] += amount
                    receivable += amount
                else:
                    settled += amount
                fund_shares[k] += side*count
                remaining[k] -= side*count
                execution_cost += fees+count*slip*price[k]
                orders += 1
        if settled < -1e-7 or min(fund_shares) < 0:
            raise ValueError(f'Invalid cash state at {date}')
        ending = settled+receivable+fund_shares@closes[i]
        adverse_drawdown = max(adverse_drawdown,1-(settled+receivable+fund_shares@lows[i])/peak)
        peak = max(peak,ending)
        path.append(ending)
        exposure_path.append(float(fund_shares[-1]*closes[i,-1]/ending))
    nav = np.r_[CAPITAL,path]
    span = ((dates[days[-1]]-dates[days[0]]).days+1)/365.2425
    if save:
        series = pd.DataFrame(dict(equity=path,qld_weight=exposure_path),index=dates[days])
        series.to_csv(ROOT/'QLD locked equity.csv')
    return dict(cagr=float((nav[-1]/CAPITAL)**(1/span)-1),ending=float(nav[-1]),
                drawdown=float(np.max(1-nav/np.maximum.accumulate(nav))),risk_mark=float(adverse_drawdown),
                costs=float(execution_cost),dividend_haircut_cash=float(withheld),orders=orders,days=len(days),
                qld_days=int(np.count_nonzero(exposure_path)),mean_qld_weight=float(np.mean(exposure_path)),
                peak_qld_weight=max(exposure_path))


def main():
    cli = ArgumentParser()
    cli.add_argument('stage',choices=['select','verify'])
    verify = cli.parse_args().stage == 'verify'
    lock = ROOT/'QLD locked.json'
    if lock.exists() != verify:
        raise ValueError('Selection runs once before verification')
    data = market()
    files = list((ROOT/'etf').glob('*.*')) + [Path(__file__),ROOT/'cash_etf.py',ROOT/'curve_cfd.py',ROOT/'fetch_etf.py']
    hashes = manifest(files)
    if not verify:
        window = data['open'].index < '2020-01-01'
        data = {k:v.loc[window] for k,v in data.items()}
        roster = [Rule(*row) for row in product((126,200),(.20,.35),(False,True),(.25,.50),(.0,.18,.24))]
        rows = []
        for r in roster:
            scores = [simulate(data,r,a,b) for _,a,b in DEV]
            minimum = min(s['cagr'] for s in scores)
            max_risk = max(s['risk_mark'] for s in scores)
            rows.append(dict(rule=asdict(r),window_results=scores,min_cagr=minimum,max_risk=max_risk))
        rows.sort(key=lambda row:(row['max_risk']<=.25,row['min_cagr'],-row['max_risk']),reverse=True)
        write_json('QLD development.json',dict(windows=DEV,rows=rows))
        write_json('QLD locked.json',dict(rule=rows[0]['rule'],selected=rows[0],input_hashes=hashes))
        print(rows[0])
    else:
        saved = json.loads(lock.read_text(encoding='utf-8'))
        if saved['input_hashes'] != hashes:
            raise ValueError('Sources changed after lock')
        base = Rule(**saved['rule'])
        ctrl = Rule(base.days,base.gold,base.bond_fallback,0.,0.)
        _,start,end = OOS[0]
        other = reference_simulate(load(),CashRule('trend',ctrl.days,ctrl.bond_fallback,ctrl.gold,.8),start,end)
        equal = simulate(data,ctrl,start,end)
        if abs(other['ending']-equal['ending']) > 1e-7:
            raise ValueError('Shared cash-account behavior differs from the unlevered implementation')
        out = []
        for rule in (base,ctrl):
            metrics = {name:simulate(data,rule,start,end,save=(rule==base and name=='held_out'))
                       for name,start,end in OOS}
            _,start,end = OOS[0]
            metrics['cost_stress'] = simulate(data,rule,start,end,2.,.30)
            metrics['delay_stress'] = simulate(data,rule,start,end,2.,.30,2)
            out.append(dict(rule=asdict(rule),metrics=metrics))
            print(asdict(rule),{k:(round(v['cagr']*100,2),round(v['risk_mark']*100,2)) for k,v in metrics.items()})
        write_json('QLD verification.json',dict(windows=OOS,rows=out,reference_without_qld=other['ending']))


if __name__=='__main__':
    main()
