"""Test stock-gold diversification with real managed-futures ETF trading history."""
from argparse import ArgumentParser
from dataclasses import asdict,dataclass
from itertools import product
from pathlib import Path
import json

import numpy as np
import pandas as pd

from cash_book import ROOT,Replay,hashes,market,price_file,save_json,simulate

CORE=('SPY','QQQ','GLD','IEF','SHV','QLD','SSO')
LEGACY=('FMF','WTMF')
MODERN=('DBMF','KMLM')
DEVELOPMENT=(('first','2014-01-01','2017-01-01'),('second','2017-01-01','2020-01-01'))
ORIGINAL=(('legacy_outside','2020-01-01','2026-12-19'),('legacy_early','2020-01-01','2023-01-01'),
          ('legacy_late','2023-01-01','2026-12-19'))
TRANSFER=(('transfer_outside','2021-01-01','2026-12-19'),('transfer_early','2021-01-01','2023-01-01'),
          ('transfer_late','2023-01-01','2026-12-19'))


@dataclass(frozen=True)
class Rule:
    funding: str
    sleeve: float
    trend: int
    lock_bond: bool


def allocations(feed,funds,rule):
    tri=feed['index']
    rising=(tri>tri.rolling(rule.trend if rule.trend else 200).mean()).astype(float)
    # Keep signal history observed in the actual cohort. Same product sleeve weight is used in both cohorts.
    w=pd.DataFrame(0.,columns=tri.columns,index=tri.index)
    w['GLD']=.30 * (rising.GLD if rule.trend else 1.)
    risky=pd.DataFrame(.70*np.tile([.40,.60],(len(tri),1)),columns=('SPY','QQQ'),index=tri.index)
    if rule.trend:
        risky *= rising[['SPY','QQQ']]
    if rule.funding=='proportional':
        w['GLD'] *= 1-rule.sleeve
        w[['SPY','QQQ']]=risky*(1-rule.sleeve)
    elif rule.funding=='preserve_equity':
        replaced=risky*(rule.sleeve/.70)
        w[['SPY','QQQ']]=risky-2*replaced
        w['SSO']=replaced.SPY
        w['QLD']=replaced.QQQ
    else:
        raise ValueError(rule.funding)
    for ticker in funds:
        w[ticker]=rule.sleeve/len(funds)
    spare=(1-w.sum(axis=1)).clip(lower=0.)
    if rule.lock_bond:
        w['IEF']=spare*rising.IEF
        spare-=w.IEF
    w['SHV']=spare
    return w


def liquidity(funds,book):
    liquidity={}
    for name in funds:
        obj=json.loads(price_file(name).read_bytes())['chart']['result'][0]
        w=obj['indicators']['quote'][0]
        values=pd.Series(np.asarray(w['volume'],dtype=float)*np.asarray(w['close'],dtype=float))
        prior=values.rolling(20,min_periods=20).mean().shift().dropna()
        liquidity[name]=dict(median_dollars=float(prior.median()),fifth_percentile=float(prior.quantile(.05)),
                             zero_volume_days=int((values==0.).sum()),observations=len(prior))
    return liquidity


def main():
    p=ArgumentParser()
    p.add_argument('stage',choices=('select','verify'))
    verify=p.parse_args().stage=='verify'
    lock=ROOT/'Managed locked.json'
    if lock.exists()!=verify:
        raise ValueError('Declare the selection before reading performance from the transfer cohort')
    hashes_all=hashes([ROOT/'cash_book.py',Path(__file__),ROOT/'prices'/'Issuer splits.csv',
                      *[price_file(x) for x in (*CORE,*LEGACY,*MODERN)]])
    if not verify:
        book={k:v.loc[:'2019-12-31'] for k,v in market((*CORE,*LEGACY)).items()}
        scores=[]
        for params in product(('proportional','preserve_equity'),(.10,.20,.30),(0,126,200),(False,True)):
            r=Rule(*params)
            a=allocations(book,LEGACY,r)
            ret=[simulate(book,a,first,last) for _,first,last in DEVELOPMENT]
            risk=max(x['adverse_drawdown'] for x in ret)
            score=min(x['cagr'] for x in ret)
            scores.append(dict(rule=asdict(r),results=ret,worst_drawdown=risk,minimum_cagr=score))
        scores.sort(key=lambda x:(x['worst_drawdown']<=.25,x['minimum_cagr'],-x['worst_drawdown']),reverse=True)
        save_json('Managed development.json',dict(candidates=scores,windows=DEVELOPMENT))
        save_json('Managed locked.json',dict(chosen=scores[0],transfer_funds=MODERN,transfer_first=TRANSFER[0][1],hashes=hashes_all))
        print(scores[0])
        return
    fixed=json.loads(lock.read_bytes())
    if fixed['hashes']!=hashes_all:
        raise ValueError('Inputs changed after locking the candidate')
    r=Rule(**fixed['chosen']['rule'])
    control=Rule('proportional',0.,r.trend,r.lock_bond)
    sets=[]
    for funds,windows in ((LEGACY,ORIGINAL),(MODERN,TRANSFER)):
        book=market((*CORE,*funds))
        if funds==MODERN:
            # Warm up price-based signals before the second modern ETF listed. Its allocation can begin only
            # after its listing, so add historical core indicators without adding synthetic fund prices.
            core=market(CORE)
            full=core['index'].loc[:book['index'].index[-1]]
            past=full.loc[full.index<book['index'].index[0]]
            with_history={k:v for k,v in book.items()}
            with_history['index']=pd.concat([past,book['index']])
        else:
            with_history=book
        roster=[]
        for idx,x in enumerate((r,control)):
            w=allocations(with_history,funds,x).reindex(book['index'].index)
            result={tag:simulate(book,w,a,b,record_file=f'Managed {tag} equity.csv' if idx==0 and tag.endswith('outside') else None)
                    for tag,a,b in windows}
            _,a,b=windows[0]
            result['cost_stress']=simulate(book,w,a,b,Replay(2.,.30,1,1.))
            result['delay_stress']=simulate(book,w,a,b,Replay(2.,.30,2,1.))
            roster.append(dict(rule=asdict(x),metrics=result))
            print(funds,asdict(x),{k:(round(v['cagr']*100,2),round(v['drawdown']*100,2),round(v['adverse_drawdown']*100,2))
                                  for k,v in result.items()})
        sets.append(dict(funds=funds,liquidity=liquidity(funds,book),windows=windows,comparisons=roster))
    save_json('Managed verification.json',dict(cohorts=sets))


if __name__=='__main__':
    main()
