"""Test risk-managed leverage split across stocks and gold with funded ETF positions."""
from argparse import ArgumentParser
from collections import defaultdict
from dataclasses import asdict,dataclass
from hashlib import sha256
from itertools import product
from pathlib import Path
import json

import numpy as np
import pandas as pd

from cash_etf import load as base_data

ROOT=Path(__file__).resolve().parent
CAPITAL=100000.
TICKERS=('SPY','QQQ','GLD','IEF','SSO','QLD','UGL','SHV')
RISKY=('SPY','QQQ','GLD')
GEARED=('SSO','QLD','UGL')
SLIP=np.array([.0005,.0005,.0005,.0005,.0008,.0008,.0012,.0005])
DEVELOPMENT=(('first','2010-01-01','2015-01-01'),('second','2015-01-01','2020-01-01'))
OOS=(('full','2020-01-01','2026-12-19'),('early','2020-01-01','2023-01-01'),('late','2023-01-01','2026-12-19'))


@dataclass(frozen=True)
class Rule:
    trend: int
    gold: float
    cap: float
    geared_fraction: float
    defensive: str


def etf_market():
    regular=base_data()
    calendar=regular['close'].loc['2008-12-03':].index
    result={k:v.reindex(calendar).copy() for k,v in regular.items()}
    split_matrix=pd.DataFrame(1,index=calendar,columns=TICKERS)
    issuer=pd.read_csv(ROOT/'etf'/'Issuer splits.csv',parse_dates=['Date of Split'])
    for ticker in (*GEARED,'SHV'):
        raw=json.loads((ROOT/'etf'/f'{ticker} prices.json').read_bytes())['chart']['result'][0]
        days=pd.to_datetime(raw['timestamp'],unit='s',utc=True).tz_convert('America/New_York').tz_localize(None).normalize()
        bars=pd.DataFrame(raw['indicators']['quote'][0],index=days)[['open','high','low','close']]
        if not bars.loc[calendar[0]:].index.equals(calendar) or (bars<=0).any().any() or bars.isna().any().any():
            raise ValueError(f'Invalid bars or calendar for {ticker}')
        source_splits=issuer[issuer.Symbol==ticker].set_index('Date of Split').Ratio.to_dict()
        checks={}
        for e in raw.get('events',{}).get('splits',{}).values():
            day=pd.to_datetime(e['date'],unit='s',utc=True).tz_convert('America/New_York').tz_localize(None).normalize()
            factor=float(e['numerator'])/float(e['denominator'])
            if factor not in (2.,4.):
                raise ValueError(f'{ticker} {day}: add reverse split handling')
            checks[day]=factor
        if checks!=source_splits:
            raise ValueError(f'Split metadata differs from the issuer for {ticker}: {checks}')
        scale=pd.Series(1.,index=days)
        for d,ratio in checks.items():
            scale.loc[scale.index<d]*=ratio
            if d in calendar:
                split_matrix.loc[d,ticker]=int(ratio)
        cash=pd.Series(0.,index=days)
        for e in raw.get('events',{}).get('dividends',{}).values():
            d=pd.to_datetime(e['date'],unit='s',utc=True).tz_convert('America/New_York').tz_localize(None).normalize()
            if d in cash.index:
                cash.loc[d]+=e['amount']
        for field in ('open','close','low','high'):
            result[field][ticker]=(bars[field]*scale).reindex(calendar)
        result['distribution'][ticker]=(cash*scale).reindex(calendar)
        result['return_index'][ticker]=((bars.close+cash)/bars.close.shift()).fillna(1.).cumprod().reindex(calendar)
    result['split']=split_matrix
    return {k:v.loc[:,TICKERS] for k,v in result.items()}


def allocation(data,rule):
    total=data['return_index']
    trend=total.gt(total.rolling(rule.trend).mean())
    base=np.array([.40*(1-rule.gold),.60*(1-rule.gold),rule.gold])
    w=trend.loc[:,RISKY].astype(float) * base
    daily=total.loc[:,RISKY].pct_change()
    cov=daily.rolling(63,min_periods=48).cov().to_numpy().reshape(len(daily),len(RISKY),len(RISKY))
    scale=np.ones(len(w))
    if rule.cap:
        desired=w.to_numpy()*(1+rule.geared_fraction)
        sigma=np.sqrt(np.maximum(0.,252.*np.einsum('ij,ijk,ik->i',desired,cov,desired)))
        # Only reduce the additional leverage; original long-only exposure fits the cash budget.
        excess=rule.geared_fraction
        if excess:
            scale=np.clip((np.divide(rule.cap,sigma,out=np.ones_like(sigma),where=np.isfinite(sigma)&(sigma>0.))
                  *(1+excess)-1.)/excess,0.,1.)
    allocations=pd.DataFrame(0.,index=total.index,columns=TICKERS)
    geared=w.to_numpy()*(rule.geared_fraction*scale[:,None])
    allocations.loc[:,GEARED]=geared
    allocations.loc[:,RISKY]=w.to_numpy()-geared
    spare=1-allocations.sum(axis=1)
    if rule.defensive=='treasury':
        alloc=spare*trend.IEF
        allocations['IEF']=alloc
        spare-=alloc
    if rule.defensive!='none':
        allocations['SHV']=spare.clip(lower=0.)
    if allocations.sum(axis=1).max()>1.0000001 or allocations.min().min() < -1e-9:
        raise ValueError('Cash exposure exceeds portfolio equity')
    return allocations


def run(data,rule,start,end,cost=1.,haircut=.15,delay=1,path=None):
    alloc=allocation(data,rule)
    desired=alloc.shift(delay,fill_value=0.).to_numpy()
    dates=alloc.index
    weeks=pd.Series(dates.to_period('W-FRI'),index=dates)
    scheduled=weeks.ne(weeks.shift()).shift(delay-1,fill_value=False).to_numpy()
    days=np.flatnonzero((dates>=start)&(dates<end))
    opens,lows,closes,dist,splits=(data[k].to_numpy() for k in ('open','low','close','distribution','split'))
    holdings=np.zeros(len(TICKERS),dtype=int)
    balance=CAPITAL
    owing=0.
    ledger=defaultdict(float)
    pending=holdings.copy()
    previous_peak=CAPITAL
    min_risk=0.
    fees=0.
    distribution_cut=0.
    trades=0
    logged=[]
    for i in days:
        holdings*=splits[i]
        pending*=splits[i]
        paid=ledger.pop(i,0.)
        balance+=paid
        owing-=paid
        distribution=holdings@dist[i]
        net_distribution=distribution*(1-haircut)
        if net_distribution:
            ledger[i+21]+=net_distribution
            owing+=net_distribution
            distribution_cut+=distribution*haircut
        if i==days[-1]:
            quote=closes[i]
            pending=-holdings.copy()
        else:
            quote=opens[i]
            if i==days[0] or scheduled[i]:
                cash_equity=balance+owing+holdings@quote
                quantity=np.floor(.995*desired[i]*cash_equity/quote).astype(int)
                diff=quantity-holdings
                selected=(np.abs(diff)*quote>=.02*cash_equity)|((quantity==0)!=(holdings==0))
                pending=np.where(selected,diff,0)
        # Older cash accounts may need up to three exchange sessions to reuse proceeds.
        day=dates[i]
        lag=1 if day>=pd.Timestamp('2024-05-28') else 2 if day>=pd.Timestamp('2017-09-05') else 3
        for side in (-1,1):
            for leg in sorted(np.flatnonzero(side*pending>0),key=lambda j:abs(pending[j])*quote[j],reverse=True):
                slip=SLIP[leg]*cost
                per_share=quote[leg]*(1+side*slip)
                if side<0:
                    quantity=min(holdings[leg],-pending[leg])
                else:
                    capacity=int(max(0.,balance-cost)/(per_share+.02*cost))
                    quantity=min(pending[leg],capacity)
                if quantity==0:
                    continue
                commission=max(1.,.02*quantity)*cost
                consideration=-side*quantity*per_share-commission
                if side<0:
                    ledger[i+lag]+=consideration
                    owing+=consideration
                else:
                    balance+=consideration
                holdings[leg]+=side*quantity
                pending[leg]-=side*quantity
                fees+=commission+quantity*quote[leg]*slip
                trades+=1
        if balance < -1e-7 or holdings.min()<0:
            raise ValueError(f'Portfolio exceeded settled cash on {day}')
        equity=balance+owing+holdings@closes[i]
        low=balance+owing+holdings@lows[i]
        min_risk=max(min_risk,1-low/previous_peak)
        previous_peak=max(previous_peak,equity)
        holdings_notional=holdings*closes[i]
        gearing=float(holdings_notional[4:7].sum()/equity)
        logged.append((day,equity,balance,gearing))
    df=pd.DataFrame(logged,columns=['date','equity','settled','geared_value_fraction']).set_index('date')
    if path:
        df.to_csv(ROOT/path)
    span=((df.index[-1]-df.index[0]).days+1)/365.2425
    nav=np.r_[CAPITAL,df.equity]
    yearly=df.equity.groupby(df.index.year).last()
    return dict(cagr=float((nav[-1]/CAPITAL)**(1/span)-1),drawdown=float(np.max(1-nav/np.maximum.accumulate(nav))),
                adverse_drawdown=float(min_risk),net=float(nav[-1]),execution_cost=float(fees),
                distribution_cut=float(distribution_cut),orders=trades,mean_geared_fraction=float(df.geared_value_fraction.mean()),
                peak_geared_fraction=float(df.geared_value_fraction.max()),yearly=(yearly/yearly.shift(fill_value=CAPITAL)-1).to_dict())


def dump(file,info):
    (ROOT/file).write_text(json.dumps(info,indent=2,allow_nan=False)+'\n',encoding='utf-8')


def main():
    p=ArgumentParser()
    p.add_argument('stage',choices=['select','verify'])
    verify=p.parse_args().stage=='verify'
    lock=ROOT/'Diversified locked.json'
    if lock.exists()!=verify:
        raise ValueError('Select parameters before verifying')
    assets=etf_market()
    files=[Path(__file__),ROOT/'cash_etf.py',*sorted((ROOT/'etf').glob('*.*'))]
    hashes={str(x.relative_to(ROOT)):sha256(x.read_bytes()).hexdigest() for x in files}
    if not verify:
        assets={k:v.loc[:'2019-12-31'] for k,v in assets.items()}
        candidates=[]
        for row in product((126,200),(.25,.40),(.0,.18),(.25,.50,.75),('cash_etf','treasury')):
            r=Rule(*row)
            stats=[run(assets,r,a,b) for _,a,b in DEVELOPMENT]
            floor=min(x['cagr'] for x in stats)
            risk=max(x['adverse_drawdown'] for x in stats)
            candidates.append(dict(rule=asdict(r),stats=stats,score=floor,risk=risk))
        candidates.sort(key=lambda x:(x['risk']<=.25,x['score'],-x['risk']),reverse=True)
        dump('Diversified development.json',dict(windows=DEVELOPMENT,rows=candidates))
        dump('Diversified locked.json',dict(chosen=candidates[0],hashes=hashes))
        print(candidates[0])
        return
    record=json.loads(lock.read_bytes())
    if record['hashes']!=hashes:
        raise ValueError('Inputs changed after candidate was locked')
    r=Rule(**record['chosen']['rule'])
    comp=Rule(r.trend,r.gold,0.,0.,r.defensive)
    results=[]
    _,start,end=OOS[0]
    for rank,key in enumerate((r,comp)):
        report={label:run(assets,key,a,b,path='Diversified equity.csv' if rank==0 and label=='full' else None)
                for label,a,b in OOS}
        report['cost_stress']=run(assets,key,start,end,2.,.30)
        report['delay_stress']=run(assets,key,start,end,2.,.30,2)
        report['history']=run(assets,key,'2010-01-01',end)
        results.append(dict(rule=asdict(key),stats=report))
        print(asdict(key),{k:(round(v['cagr']*100,2),round(v['adverse_drawdown']*100,2)) for k,v in report.items()})
    dump('Diversified verification.json',dict(windows=OOS,results=results))


if __name__=='__main__':
    main()
