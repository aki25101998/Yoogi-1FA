"""Evaluate the European-open index drift with frozen signals and Exness fills."""
from argparse import ArgumentParser
from dataclasses import asdict,dataclass
from hashlib import sha256
from itertools import product
from pathlib import Path
import json

import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parent
NAMES=('US500m','USTECm')
CUT='2024-01-01'
DEV=(('early_development','2020-01-01','2022-01-01'),('late_development','2022-01-01',CUT))
OOS=(('holdout',CUT,'2026-12-19'),('holdout_2024',CUT,'2025-01-01'),('recent_holdout','2025-01-01','2026-12-19'))
WINDOWS={
    'early':('in_730','out_825'),'late':('in_730','out_855'),
    'short':('in_755','out_825'),'long':('in_755','out_855'),
    'early_delay':('in_735','out_830'),'late_delay':('in_735','out_900'),
    'short_delay':('in_800','out_830'),'long_delay':('in_800','out_900')}
START=100000.
SIZE_STEP=.01
MIN_VOLUME=np.array([.14,.05])
SLIP=np.array([.000025,.000025])
MAX_DD=.25


@dataclass(frozen=True)
class Rule:
    market: str
    signal: str
    window: str
    exposure: float


def outputs(name,x):
    (ROOT/name).write_text(json.dumps(x,indent=2,allow_nan=False)+'\n',encoding='utf-8')


def fingerprints():
    files=[Path(__file__),ROOT/'sample_london.py',ROOT/'Session calendar.csv',*sorted((ROOT/'development').glob('*.csv'))]
    return {str(f.relative_to(ROOT)):sha256(f.read_bytes()).hexdigest() for f in files}


def read(stage):
    cal=pd.read_csv(ROOT/'Session calendar.csv',parse_dates=['prior_us_session'],index_col=0)
    cal.index=pd.to_datetime(cal.index)
    prior=cal.prior_us_session
    market=cal.loc[cal.london_session].index
    if stage=='development':
        market=market[market<CUT]
    quote_frames=[]
    bounds_frames=[]
    for s in NAMES:
        base=pd.read_csv(ROOT/'development'/f'{s}.csv',parse_dates=['date'])
        risk=pd.read_csv(ROOT/'development'/f'{s} bounds.csv',parse_dates=['date'])
        if stage=='verification':
            check=pd.read_csv(ROOT/'verification'/f'{s}.csv',parse_dates=['date'])
            highlow=pd.read_csv(ROOT/'verification'/f'{s} bounds.csv',parse_dates=['date'])
            base=pd.concat([base,check],ignore_index=True)
            risk=pd.concat([risk,highlow],ignore_index=True)
        q=base.pivot(index='date',columns='window',values=['time_msc','bid','ask']).reindex(cal.index)
        b=risk.pivot(index='date',columns='range',values=['low_bid','high_ask']).reindex(cal.index)
        quote_frames.append(q)
        bounds_frames.append(b)
    return cal,prior,market,quote_frames,bounds_frames


def decisions(feed,rule):
    cal,prior,market,quotes,_=feed
    market_day=[]
    for q in quotes:
        cash_mid=(q.bid+q.ask)/2
        intraday=cash_mid.US_close/cash_mid.US_open-1.
        basis=intraday.reindex(prior)
        basis.index=cal.index
        market_day.append(basis.reindex(market))
    move=pd.concat(market_day,axis=1)
    consensus=move.mean(axis=1,skipna=False)
    threshold={'any':None,'red':0.,'selloff_50bp':-.005,'selloff_100bp':-.010}
    if rule.signal=='vol_selloff':
        limit=-.75 * consensus.shift().rolling(63,min_periods=40).std()
        good=consensus<=limit
    elif threshold[rule.signal] is None:
        good=consensus.notna()
    else:
        good=consensus < threshold[rule.signal]
    if rule.market=='spx':
        blend=np.array([1.,0.])
    elif rule.market=='nasdaq':
        blend=np.array([0.,1.])
    else:
        blend=np.array([.58,.42])
    return good.to_numpy()[:,None] * blend[None,:] * rule.exposure


def legs(feed,window):
    _,_,market,q,b=feed
    entry,exit=WINDOWS[window]

    def field(src,var,t):
        return np.column_stack([x.loc[market,(var,t)].to_numpy() for x in src])

    in_ask=field(q,'ask',entry)
    in_bid=field(q,'bid',entry)
    execution=field(q,'time_msc',entry)
    end=field(q,'time_msc',exit)
    out_bid=field(q,'bid',exit)
    out_ask=field(q,'ask',exit)
    low=field(b,'low_bid',window)
    used_fallback=np.zeros_like(out_bid,dtype=bool)
    pending=~np.isfinite(out_bid)
    for recovery in ('emergency','emergency_noon','US_close'):
        at=field(q,'bid',recovery)
        available=pending & np.isfinite(at)
        out_bid=np.where(available,at,out_bid)
        out_ask=np.where(available,field(q,'ask',recovery),out_ask)
        end=np.where(available,field(q,'time_msc',recovery),end)
        used_fallback|=available
        pending=~np.isfinite(out_bid)
    return in_ask,in_bid,out_bid,out_ask,low,execution,end,used_fallback


def run(feed,rule,start,end,stress=1.,delay=False,path=None):
    market=feed[2]
    ix=np.flatnonzero((market>=start)&(market<end))
    weights=decisions(feed,rule)
    window=rule.window+'_delay' if delay else rule.window
    entry,quote_bid,exit,exit_ask,adverse,t_enter,t_exit,fallback=legs(feed,window)
    nav=START
    closing_peak=START
    dd_adverse=0.
    end_path=[START]
    rows=[]
    total=0
    costs=0.
    missed=recovered=no_bounds=0
    max_gross=0.
    for i in ix:
        allocation=weights[i]
        desired=(allocation>0)
        valid_in=np.isfinite(entry[i])
        missed+=int(np.count_nonzero(desired & ~valid_in))
        active=desired & valid_in
        if not active.any():
            rows.append((market[i],nav,0,0,0))
            end_path.append(nav)
            continue
        if not np.isfinite(exit[i,active]).all() or (t_enter[i,active]>=t_exit[i,active]).any():
            raise ValueError(f'Unclosed position in archived data on {market[i]} for {window}')
        selected=np.flatnonzero(active)
        bid,ask=quote_bid[i,selected],entry[i,selected]
        close_bid,close_ask=exit[i,selected],exit_ask[i,selected]
        entry_fill=ask+(ask-bid)/2*(stress-1)+ask*SLIP[selected]*stress
        exit_fill=close_bid-(close_ask-close_bid)/2*(stress-1)-close_bid*SLIP[selected]*stress
        amount=np.floor(nav*allocation[selected]/entry_fill/SIZE_STEP)*SIZE_STEP
        amount=np.where(amount>=MIN_VOLUME[selected],amount,0.)
        traded=amount>0
        recovered+=int(np.count_nonzero(fallback[i,selected] & traded))
        no_bounds+=int(np.count_nonzero((~np.isfinite(adverse[i,selected])|fallback[i,selected]) & traded))
        max_gross=max(max_gross,float(amount@entry_fill/nav))
        worst=np.minimum(quote_bid[i,selected],exit_fill)
        worst=np.fmin(worst,adverse[i,selected])
        gapped=nav+amount@(worst-entry_fill)
        dd_adverse=max(dd_adverse,1-gapped/closing_peak)
        execution_cost=amount @ (entry_fill-(bid+ask)/2+(close_bid+close_ask)/2-exit_fill)
        costs+=execution_cost
        net=amount@(exit_fill-entry_fill)
        nav+=net
        if nav<=0.:
            raise ValueError('Simulated account depleted')
        closing_peak=max(closing_peak,nav)
        fills=int(np.count_nonzero(traded))
        total+=fills
        rows.append((market[i],nav,net,execution_cost,fills))
        end_path.append(nav)
    values=np.asarray(end_path)
    years=((market[ix[-1]]-market[ix[0]]).days+1)/365.2425
    if path:
        pd.DataFrame(rows,columns=['date','equity','pnl','execution_cost','round_trips']).to_csv(ROOT/path,index=False)
    return dict(cagr=float((nav/START)**(1/years)-1),drawdown=float(np.max(1-values/np.maximum.accumulate(values))),
                adverse_drawdown=float(dd_adverse),ending=float(nav),round_trips=total,costs=float(costs),
                attempted_without_entry=missed,recovered_exit=recovered,missing_full_adverse_mark=no_bounds,
                max_exposure=max_gross,sessions=len(ix))


def main():
    p=ArgumentParser()
    p.add_argument('stage',choices=('select','verify'))
    verify=p.parse_args().stage=='verify'
    lock=ROOT/'London locked.json'
    if verify!=lock.exists():
        raise ValueError('Selection runs once before verification')
    hashes=fingerprints()
    f=read('verification' if verify else 'development')
    if not verify:
        captures=[]
        for config in product(('spx','nasdaq','blend'),('any','red','selloff_50bp','selloff_100bp','vol_selloff'),
                              ('early','late','short','long'),(1.,2.,3.)):
            rule=Rule(*config)
            reports=[run(f,rule,a,b) for _,a,b in DEV]
            floor=min(r['cagr'] for r in reports)
            risk=max(r['adverse_drawdown'] for r in reports)
            eligible=risk<=MAX_DD and min(r['round_trips'] for r in reports)>=45
            captures.append(dict(rule=asdict(rule),reports=reports,cagr_floor=floor,worst_risk=risk,eligible=eligible))
        captures.sort(key=lambda r:(r['eligible'],r['cagr_floor'],-r['worst_risk']),reverse=True)
        outputs('London development.json',dict(windows=DEV,rows=captures))
        outputs('London locked.json',dict(chosen=captures[0],input_hashes=hashes))
        print(captures[0])
        return
    pick=json.loads(lock.read_bytes())
    if hashes!=pick['input_hashes']:
        raise ValueError('Development inputs changed since selection')
    r=Rule(**pick['chosen']['rule'])
    models=(r,Rule(r.market,'any',r.window,r.exposure))
    all_stats=[]
    for i,rule in enumerate(models):
        metrics={k:run(f,rule,a,b,path='London locked equity.csv' if i==0 and k=='holdout' else None) for k,a,b in OOS}
        _,a,b=OOS[0]
        metrics['cost_stress']=run(f,rule,a,b,stress=1.5)
        metrics['time_stress']=run(f,rule,a,b,stress=1.5,delay=True)
        all_stats.append(dict(rule=asdict(rule),metrics=metrics))
        print(asdict(rule),{k:(round(v['cagr']*100,2),round(v['adverse_drawdown']*100,2)) for k,v in metrics.items()})
    outputs('London verification.json',dict(results=all_stats,windows=OOS,verification_sha256={x.name:sha256(x.read_bytes()).hexdigest()
                           for x in sorted((ROOT/'verification').glob('*.csv'))}))


if __name__=='__main__':
    main()
