"""Select a credit-market guard and verify against the same cash portfolio without it."""
from argparse import ArgumentParser
from dataclasses import asdict, dataclass
from itertools import product
from pathlib import Path
import json

import numpy as np
import pandas as pd

from cash_book import ROOT,Replay,hashes,market,price_file,save_json,simulate

TICKERS=('SPY','QQQ','GLD','HYG','LQD','IEF','SHY','SHV')
DEV=(('early','2008-01-01','2014-01-01'),('late','2014-01-01','2020-01-01'))
OOS=(('full','2020-01-01','2026-12-19'),('early','2020-01-01','2023-01-01'),('late','2023-01-01','2026-12-19'))


@dataclass(frozen=True)
class Rule:
    filter: str
    hold_gold: bool
    pulse: str
    floor: float
    shares_mode: str


def assign(book,rule):
    level=book['index']
    log=np.log(level)
    hy=log.HYG-.75*log.SHY-.25*log.IEF
    ig=log.LQD-log.IEF
    slow_eq=level[['SPY','QQQ']].gt(level[['SPY','QQQ']].rolling(200).mean())
    quick_eq=level.SPY.lt(level.SPY.rolling(63).mean())
    match rule.filter:
        case 'off':
            flags=pd.Series(False,index=level.index)
        case 'high_yield':
            flags=(hy.diff(21)<-.010)&(hy.diff(63)<0.)
        case 'agreement':
            flags=((hy.diff(21)<-.010)&(ig.diff(21)<-.004)) | (hy.diff(21)<-.025)
        case 'fast_spread':
            flags=(hy.diff(10)<-.012)&(hy.diff(63)<.005)
        case 'credit_trend':
            flags=(hy<hy.rolling(126).mean())&(ig<ig.rolling(63).mean())
        case _:
            raise ValueError(rule.filter)
    if rule.shares_mode=='equity_confirmed':
        flags &= quick_eq
    w=pd.DataFrame(0.,index=level.index,columns=level.columns)
    inherited=.70 if rule.hold_gold else .75
    action=1.-(1-rule.floor)*flags.astype(float)
    w['SPY']=action*inherited*.40
    w['QQQ']=action*inherited*.60
    if rule.shares_mode=='trend':
        w[['SPY','QQQ']]=w[['SPY','QQQ']]*slow_eq
    w['GLD']=1.-inherited
    if not rule.hold_gold:
        w['GLD']*=level.GLD.gt(level.GLD.rolling(200).mean())
    spare=(1.-w.sum(axis=1)).clip(lower=0.)
    w['SHV']=spare
    return w,flags


def main():
    p=ArgumentParser()
    p.add_argument('stage',choices=('select','verify'))
    check=p.parse_args().stage=='verify'
    lock=ROOT/'Credit locked.json'
    if lock.exists()!=check:
        raise ValueError('Freeze the selected rule before evaluation')
    digests=hashes([Path(__file__),ROOT/'cash_book.py',*[price_file(k) for k in TICKERS]])
    book=market(TICKERS)
    if not check:
        book={k:v.loc[:'2019-12-31'] for k,v in book.items()}
        rows=[]
        candidates=product(('high_yield','agreement','fast_spread','credit_trend'),(False,True),('weekly','daily'),
                           (0.,.35),('passive','equity_confirmed','trend'))
        for setting in candidates:
            r=Rule(*setting)
            weight,flags=assign(book,r)
            scores=[simulate(book,weight,a,b,order_on=r.pulse) for _,a,b in DEV]
            worst=max(v['adverse_drawdown'] for v in scores)
            rows.append(dict(rule=asdict(r),scores=scores,worst_drawdown=worst,
                             min_cagr=min(v['cagr'] for v in scores),signal_days=int(flags.sum())))
        rows.sort(key=lambda x:(x['worst_drawdown']<=.25,x['min_cagr'],-x['worst_drawdown']),reverse=True)
        save_json('Credit development.json',dict(windows=DEV,rows=rows))
        save_json('Credit locked.json',dict(chosen=rows[0],hashes=digests))
        print(rows[0])
        return
    record=json.loads(lock.read_bytes())
    if record['hashes']!=digests:
        raise ValueError('Inputs changed after lock')
    r=Rule(**record['chosen']['rule'])
    comp=Rule('off',r.hold_gold,r.pulse,1.,r.shares_mode)
    _,a,b=OOS[0]
    reports=[]
    for i,x in enumerate((r,comp)):
        target,flags=assign(book,x)
        results={name:simulate(book,target,start,end,order_on=x.pulse,
                    record_file='Credit equity.csv' if i==0 and name=='full' else None) for name,start,end in OOS}
        results['stress_cost']=simulate(book,target,a,b,Replay(2.,.30,1,1.),x.pulse)
        results['stress_delay']=simulate(book,target,a,b,Replay(2.,.30,2,1.),x.pulse)
        results['earlier_history']=simulate(book,target,'2008-01-01','2020-01-01',order_on=x.pulse)
        results['combined_history']=simulate(book,target,'2008-01-01',b,order_on=x.pulse)
        reports.append(dict(rule=asdict(x),metrics=results,holdout_alerts=int(flags.loc[a:b].sum())))
        print(asdict(x),{k:(round(v['cagr']*100,2),round(v['drawdown']*100,2),round(v['adverse_drawdown']*100,2))
                        for k,v in results.items()})
    save_json('Credit verification.json',dict(windows=OOS,reports=reports))


if __name__=='__main__':
    main()
