"""Test CFTC positions as a causal signal on Exness gold and silver quotes."""
from argparse import ArgumentParser
from dataclasses import dataclass,asdict
from itertools import product
from hashlib import sha256
from pathlib import Path
import json

import numpy as np
import pandas as pd

from fetch_cot import COLUMNS

ROOT=Path(__file__).resolve().parent
ASSETS=('gold','silver')
CODES={'gold':'088691','silver':'084691'}
TICKERS={'gold':'XAUUSDm','silver':'XAGUSDm'}
START_BALANCE=100000.
DEV=(('2012-01-01','2016-01-01'),('2016-01-01','2019-01-01'))
OOS=(('full','2020-01-01','2026-12-19'),('early','2020-01-01','2023-01-01'),('late','2023-01-01','2026-12-19'))
EXCEPTIONS=(('2013-10-01','2013-11-12','2013-11-30'),('2018-12-24','2019-03-12','2019-03-18'),
            ('2023-01-31','2023-03-14','2023-03-22'),('2025-09-30','2025-12-23','2025-12-31'))
FINANCE=np.array([.055,.065])
SLIPPAGE=np.array([.00005,.00010])


@dataclass(frozen=True)
class Rule:
    style: str
    contrarian: bool
    short: bool
    gate: bool
    gross: float


def positions(cutoff):
    ct=pd.read_csv(ROOT/'CFTC selected futures.csv',parse_dates=[COLUMNS[1]],dtype={COLUMNS[2]:str})
    quotes={}
    for asset,key in CODES.items():
        frame=ct.loc[ct[COLUMNS[2]].eq(key) & ct[COLUMNS[1]].lt(cutoff)].set_index(COLUMNS[1]).sort_index()
        oi=frame[COLUMNS[3]]
        mm=(frame[COLUMNS[6]]-frame[COLUMNS[7]])/oi
        hp=(frame[COLUMNS[5]]-frame[COLUMNS[4]])/oi
        sig=pd.DataFrame({'money_net':mm,'producer_net_short':hp,'money_flow':mm.diff(4)})
        med=sig.shift().rolling(104,min_periods=78).median()
        scale=sig.shift().rolling(104,min_periods=78).std()
        z=(sig-med)/scale
        z['observed']=z.index
        released=z.index + pd.Timedelta(days=10)
        for start,end,after in EXCEPTIONS:
            affected=(z.index>=start) & (z.index<=end)
            released=released.where(~affected | (released>=pd.Timestamp(after)),pd.Timestamp(after))
        z['available']=released.as_unit('us')
        quotes[asset]=z.reset_index(drop=True).sort_values(['available','observed']).drop_duplicates('available',keep='last')
    return quotes


def market(real,cutoff):
    collected={}
    for a in ASSETS:
        if real:
            raw=pd.read_csv(ROOT/'quotes'/f'{TICKERS[a]}.csv')
            ts=pd.to_datetime(raw.Time,utc=True,format='ISO8601')
            keep=(ts.dt.hour==15) & (ts.dt.minute==0) & (ts.dt.weekday<5)
            rows=raw.loc[keep,['Bid','Ask']].set_index(ts[keep].dt.tz_localize(None).dt.normalize())
            rows=rows.rename(columns={'Bid':'bid','Ask':'ask'})
        else:
            raw=json.loads((ROOT/'proxy'/f'{a}.json').read_bytes())['chart']['result'][0]
            ts=pd.to_datetime(raw['timestamp'],unit='s',utc=True).tz_convert('America/New_York')
            index=ts.tz_localize(None).normalize()
            # Use the published daily close for the proxy and explicitly delay the trade signal.
            price=pd.Series(raw['indicators']['quote'][0]['close'],index=index).dropna()
            h=.00040 if a=='gold' else .00100
            rows=pd.DataFrame({'bid':price*(1-h),'ask':price*(1+h)})
        if rows.index.has_duplicates or (rows.bid <= 0).any() or (rows.ask<rows.bid).any():
            raise ValueError(f'Invalid {a} market data')
        collected[a]=rows.loc[rows.index<cutoff]
    bids=pd.DataFrame({a:collected[a].bid for a in ASSETS}).dropna()
    asks=pd.DataFrame({a:collected[a].ask for a in ASSETS}).reindex(bids.index)
    return (bids+asks)/2, asks-bids


def weights(mid,source,rule,delay):
    values=[]
    for name in mid.columns:
        rows=pd.merge_asof(pd.DataFrame({'session':mid.index.as_unit('us')}),source[name],left_on='session',right_on='available',
                          allow_exact_matches=False,tolerance=pd.Timedelta(days=16))
        if not (rows.available.isna() | (rows.available < rows.session)).all():
            raise ValueError('Release ordering')
        factor=pd.Series(rows[rule.style].to_numpy(),index=mid.index)
        stance=(factor.fillna(0.)/.85).clip(-1.,1.)
        if rule.contrarian:
            stance=-stance
        if not rule.short:
            stance=stance.clip(lower=0.)
        if rule.gate:
            trend=np.sign(mid[name].shift()/mid[name].shift().rolling(126).mean()-1).fillna(0.)
            stance=stance.where(stance*trend>0.,0.)
        mult=.63 if name=='gold' else .37
        values.append(stance*rule.gross*mult)
    return pd.concat(values,axis=1).shift(delay,fill_value=0.).to_numpy()


def run(data, target, start, end, cost=1., save=False):
    prices,spread=data
    mid=prices.to_numpy()
    spread=spread.to_numpy()
    dates=prices.index
    days=np.flatnonzero((dates>=start)&(dates<end))
    worth=START_BALANCE
    units=np.zeros(2)
    path=[worth]
    fees,swap=0.,0.
    max_gross=0.
    fills=0
    for i in days:
        if i>days[0]:
            days_carry=(dates[i]-dates[i-1]).days
            held=units*mid[i-1]
            charge=np.maximum(0.,held)@FINANCE * days_carry/365.2425 * cost
            worth+=units@(mid[i]-mid[i-1])-charge
            swap+=charge
        existing=units*mid[i]
        target_cash=worth*target[i]
        diff=target_cash-existing
        change=np.where((np.abs(diff)>.025*worth)|(np.sign(existing)!=np.sign(target_cash)),diff,0.)
        if i==days[-1]:
            change=-existing
        volume=change/mid[i]
        charge=(np.abs(volume)@(spread[i]/2)+np.abs(change)@SLIPPAGE)*cost
        worth-=charge
        units+=volume
        fees+=charge
        fills+=int(np.count_nonzero(change))
        max_gross=max(max_gross,np.abs(units*mid[i]).sum()/worth)
        path.append(worth)
    duration=((dates[days[-1]]-dates[days[0]]).days+1)/365.2425
    nav=np.array(path)
    if save:
        pd.DataFrame(dict(equity=path[1:]),index=dates[days]).to_csv(ROOT/'COT equity.csv')
    return dict(cagr=float((nav[-1]/START_BALANCE)**(1/duration)-1),drawdown=float(np.max(1-nav/np.maximum.accumulate(nav))),
                fees=float(fees),swap=float(swap),ending=float(nav[-1]),peak_gross=float(max_gross),fills=fills,days=len(days))


def write(file,obj):
    (ROOT/file).write_text(json.dumps(obj,indent=2,allow_nan=False)+'\n',encoding='utf-8')


def main():
    cmd=ArgumentParser()
    cmd.add_argument('stage',choices=['select','verify'])
    checking=cmd.parse_args().stage=='verify'
    lock=ROOT/'COT locked.json'
    if lock.exists()!=checking:
        raise ValueError('Select before verification and never overwrite the lock')
    files=[Path(__file__),ROOT/'CFTC selected futures.csv',*[ROOT/'proxy'/f'{a}.json' for a in ASSETS],
           *[ROOT/'quotes'/f'{TICKERS[a]}.csv' for a in ASSETS]]
    hashes={str(x.relative_to(ROOT)):sha256(x.read_bytes()).hexdigest() for x in files}
    cutoff='2026-12-19' if checking else '2019-01-01'
    source=positions(cutoff)
    data=market(checking,cutoff)
    if not checking:
        profiles=[Rule(*p) for p in product(('money_net','producer_net_short','money_flow'),(False,True),
                                           (False,True),(False,True),(.6,1.,1.3))]
        rows=[]
        for r in profiles:
            w=weights(data[0],source,r,0)
            results=[run(data,w,a,b) for a,b in DEV]
            rows.append(dict(rule=asdict(r),metrics=results,min_cagr=min(x['cagr'] for x in results),
                             drawdown=max(x['drawdown'] for x in results)))
        rows.sort(key=lambda x:(x['drawdown']<=.25,x['min_cagr'],-x['drawdown']),reverse=True)
        write('COT development.json',dict(windows=DEV,rows=rows))
        write('COT locked.json',dict(rule=rows[0]['rule'],chosen=rows[0],source_hashes=hashes))
        print(rows[0])
    else:
        chosen=json.loads(lock.read_bytes())
        if chosen['source_hashes']!=hashes:
            raise ValueError('Input audit failed')
        rule=Rule(**chosen['rule'])
        w=weights(data[0],source,rule,0)
        result={name:run(data,w,a,b,save=name=='full') for name,a,b in OOS}
        _,a,b=OOS[0]
        result['stress_cost']=run(data,w,a,b,1.5)
        result['stress_delay']=run(data,weights(data[0],source,rule,5),a,b,1.5)
        trend=data[0].shift().gt(data[0].shift().rolling(126).mean()).to_numpy()*np.array([.63,.37])
        result['trend_control']=run(data,trend,a,b)
        write('COT verification.json',dict(windows=OOS,rule=chosen['rule'],metrics=result))
        print({k:(round(v['cagr']*100,2),round(v['drawdown']*100,2)) for k,v in result.items()})


if __name__=='__main__':
    main()
