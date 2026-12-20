"""Trade predetermined month-boundary sessions with cash settlement and ETF price bars."""
from argparse import ArgumentParser
from dataclasses import asdict,dataclass
from hashlib import sha256
from collections import defaultdict
from itertools import product
from pathlib import Path
import json
import sys

import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'calendar_deps'))
import exchange_calendars as xcals

DEV=(('2004-01-01','2012-01-01'),('2012-01-01','2020-01-01'))
OOS=(('verification','2020-01-01','2026-12-19'),('early','2020-01-01','2023-01-01'),('late','2023-01-01','2026-12-19'))
START=100_000.


@dataclass(frozen=True)
class Rule:
    ticker: str
    month_days: str
    exposure: str


def quotes():
    schedule=xcals.get_calendar('XNYS',start='2003-01-01',end='2027-01-31').schedule
    month=schedule.index.to_period('M')
    window=pd.DataFrame(dict(first=schedule.groupby(month).cumcount()+1,
                             last=schedule.groupby(month).cumcount(ascending=False)+1),index=schedule.index)
    result={}
    for symbol in ('SPY','QQQ'):
        obj=json.loads((ROOT/'etf'/f'{symbol}.json').read_bytes())['chart']['result'][0]
        if obj.get('events',{}).get('splits'):
            raise ValueError(f'Split handling required for {symbol}')
        time=pd.to_datetime(obj['timestamp'],unit='s',utc=True).tz_convert('America/New_York')
        day=time.tz_localize(None).normalize()
        bars=pd.DataFrame(obj['indicators']['quote'][0],index=day)[['open','close','low']]
        if bars.isna().any().any() or bars.index.has_duplicates or (bars<=0).any().any():
            raise ValueError(f'Invalid ETF bars for {symbol}')
        if not bars.index.equals(schedule.loc[bars.index[0]:bars.index[-1]].index):
            raise ValueError(f'ETF history differs from exchange calendar: {symbol}')
        distributions=pd.Series(0.,index=day)
        for e in obj.get('events',{}).get('dividends',{}).values():
            ex=pd.to_datetime(e['date'],unit='s',utc=True).tz_convert('America/New_York').tz_localize(None).normalize()
            if ex in distributions.index:
                distributions.loc[ex]+=e['amount']
        bars['distribution']=distributions
        result[symbol]=bars.join(window,validate='one_to_one')
    return result


def active_month(frame,name):
    match name:
        case 'last1_first3': return (frame['last']<=1) | (frame['first']<=3)
        case 'last2_first2': return (frame['last']<=2) | (frame['first']<=2)
        case 'first3': return frame['first']<=3
        case 'midmonth': return frame['first'].between(9,12)
        case 'all': return pd.Series(True,index=frame.index)
        case _: raise ValueError(name)


def simulate(frame,rule,start,end,cost=1., haircut=.15,save=None):
    if not frame.index.is_monotonic_increasing:
        raise ValueError('Nonchronological price bars')
    mask=active_month(frame,rule.month_days)
    inv=mask.to_numpy()
    span=np.flatnonzero((frame.index>=start)&(frame.index<end))
    opens,closes,lows,dividends=frame[['open','close','low','distribution']].to_numpy().T
    dates=frame.index
    settled=START
    pending=defaultdict(float)
    receivable=0.
    shares=0
    previous_peak=START
    drawdown_adverse=0.
    total_fees=0.
    tax_model=0.
    equity=[START]
    fills=0
    underfunded=0
    slip=.0005*cost

    def move(at, current, sell, buy, want_fraction):
        nonlocal shares,settled,receivable,total_fees,fills,underfunded
        if sell and shares>0:
            fee=max(1.,.02*shares)*cost
            proceeds=shares*at*(1-slip)-fee
            total_fees+=fee+shares*at*slip
            settle=1 if dates[current]>=pd.Timestamp('2024-05-28') else 2 if dates[current]>=pd.Timestamp('2017-09-05') else 3
            pending[current+settle]+=proceeds
            receivable+=proceeds
            shares=0
            fills+=1
        if buy and shares==0:
            required=(settled+receivable)*want_fraction
            funds=min(settled,required)
            fee=max(0.,cost)
            count=int(max(0.,funds-fee)/(at*(1+slip)+.02*cost))
            if funds<required*.9:
                underfunded+=1
            if count:
                fee=max(1.,.02*count)*cost
                settled-=count*at*(1+slip)+fee
                total_fees+=fee+count*at*slip
                shares=count
                fills+=1
        if settled < -1e-7 or shares<0:
            raise ValueError(f'Investment required unsettled funds on {dates[current]}')

    for i in span:
        due=pending.pop(i,0.)
        settled+=due
        receivable-=due
        if shares and dividends[i]:
            gross=shares*dividends[i]
            dividend=gross*(1-haircut)
            # Estimated payable date used only for reinvestable cash.
            pending[i+21]+=dividend
            receivable+=dividend
            tax_model+=gross*haircut
        if rule.exposure=='overnight':
            gap_mark=settled+receivable+shares*opens[i]
            drawdown_adverse=max(drawdown_adverse,1-gap_mark/previous_peak)
            move(opens[i],i,True,False,0.)
        elif rule.exposure=='day' and inv[i]:
            fraction=.50 if dates[i]>=pd.Timestamp('2024-05-28') else .3333 if dates[i]>=pd.Timestamp('2017-09-05') else .25
            move(opens[i],i,False,True,fraction)
        if shares:
            mark=settled+receivable+shares*lows[i]
            drawdown_adverse=max(drawdown_adverse,1-mark/previous_peak)
        tomorrow = i!=span[-1] and inv[i+1]
        if rule.exposure=='overnight' and tomorrow:
            # Alternate available cash across consecutive calendar events without assuming same-day settlement.
            fraction=.50 if dates[i]>=pd.Timestamp('2024-05-28') else .3333 if dates[i]>=pd.Timestamp('2017-09-05') else .25
            move(closes[i],i,False,True,fraction)
        elif rule.exposure=='day':
            move(closes[i],i,True,False,0.)
        elif rule.exposure=='continuous':
            move(closes[i],i,not tomorrow,tomorrow,.995)
        value=settled+receivable+shares*closes[i]
        previous_peak=max(previous_peak,value)
        equity.append(value)
    years=((dates[span[-1]]-dates[span[0]]).days+1)/365.2425
    nav=np.array(equity)
    score=float((nav[-1]/START)**(1/years)-1.)
    if save:
        pd.Series(nav[1:],index=dates[span],name='equity').to_csv(ROOT/save)
    return dict(cagr=score,ending=float(nav[-1]),drawdown=float(np.max(1-nav/np.maximum.accumulate(nav))),
                adverse_drawdown=float(drawdown_adverse),fees=float(total_fees),distributions_haircut=float(tax_model),
                fills=fills,underfunded_entries=underfunded,days=len(span))


def write(name,obj):
    (ROOT/name).write_text(json.dumps(obj,indent=2,allow_nan=False)+'\n',encoding='utf-8')


def main():
    p=ArgumentParser()
    p.add_argument('stage',choices=('select','verify'))
    verify=p.parse_args().stage=='verify'
    lock=ROOT/'Month-end locked.json'
    if lock.exists()!=verify:
        raise ValueError('Selection runs before verification')
    data=quotes()
    files=[Path(__file__),ROOT/'etf'/'QQQ.json',ROOT/'etf'/'SPY.json']
    hashes={str(x.relative_to(ROOT)):sha256(x.read_bytes()).hexdigest() for x in files}
    if not verify:
        rows=[]
        for params in product(('SPY','QQQ'),('last1_first3','last2_first2','first3'),('continuous','overnight','day')):
            r=Rule(*params)
            results=[simulate(data[r.ticker],r,a,b) for a,b in DEV]
            rows.append(dict(rule=asdict(r),results=results,cagr_floor=min(x['cagr'] for x in results),
                            dd=max(x['adverse_drawdown'] for x in results)))
        rows.sort(key=lambda r:(r['dd']<=.25,r['cagr_floor'],-r['dd']),reverse=True)
        write('Month-end development.json',dict(windows=DEV,rows=rows))
        write('Month-end locked.json',dict(chosen=rows[0],source_hashes=hashes))
        print(rows[0])
        return
    locked=json.loads(lock.read_bytes())
    if locked['source_hashes']!=hashes:
        raise ValueError('Audit inputs changed after lock')
    r=Rule(**locked['chosen']['rule'])
    controls=(Rule(r.ticker,'midmonth',r.exposure),Rule(r.ticker,'all','continuous'))
    results=[]
    for x in (r,*controls):
        out={n:simulate(data[x.ticker],x,a,b,save='Month-end equity.csv' if x==r and n=='verification' else None) for n,a,b in OOS}
        _,a,b=OOS[0]
        out['cost_stress']=simulate(data[x.ticker],x,a,b,2.,.30)
        results.append(dict(rule=asdict(x),scores=out))
        print(asdict(x),{k:(round(v['cagr']*100,2),round(v['adverse_drawdown']*100,2)) for k,v in out.items()})
    write('Month-end verification.json',dict(windows=OOS,results=results))


if __name__=='__main__':
    main()
