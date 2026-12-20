"""Shared cash-account replay for public daily ETF prices."""
from collections import defaultdict
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import json

import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parent
PRICE=ROOT/'prices'
START=100000.
SPLIT_CHECKS={'SSO','QLD'}
SPECIAL_FILE={'SSO','QLD','SHV'}
SPREAD={'SSO':.0008,'QLD':.0008,'FMF':.0013,'WTMF':.0013,'DBMF':.0010,'KMLM':.0010}


@dataclass(frozen=True)
class Replay:
    fee_scale: float=1.
    dividend_haircut: float=.15
    delay: int=1
    volatility_jump: float=0.


def hashes(files):
    return {str(x.relative_to(ROOT)):sha256(x.read_bytes()).hexdigest() for x in sorted(set(files))}


def save_json(name,value):
    (ROOT/name).write_text(json.dumps(value,indent=2,allow_nan=False)+'\n',encoding='utf-8')


def price_file(ticker):
    return PRICE/(ticker+(' prices.json' if ticker in SPECIAL_FILE else '.json'))


def session(timestamp):
    return pd.to_datetime(timestamp,unit='s',utc=True).tz_convert('America/New_York').tz_localize(None).normalize()


def read_price(ticker):
    obj=json.loads(price_file(ticker).read_bytes())['chart']['result'][0]
    days=session(pd.Index(obj['timestamp']))
    bars=pd.DataFrame(obj['indicators']['quote'][0],index=days)[['open','close','low','high']]
    if not bars.index.is_monotonic_increasing or bars.index.has_duplicates or bars.isna().any().any() or (bars<=0.).any().any():
        raise ValueError(f'Missing or unordered data for {ticker}')
    events=obj.get('events',{})
    splits={session(e['date']):float(e['numerator'])/float(e['denominator']) for e in events.get('splits',{}).values()}
    if splits or ticker in SPLIT_CHECKS:
        issuer=pd.read_csv(PRICE/'Issuer splits.csv',parse_dates=['Date of Split'])
        valid=issuer.loc[issuer.Symbol.eq(ticker)].set_index('Date of Split').Ratio.to_dict()
        if splits!=valid or any(r<2. or not r.is_integer() for r in splits.values()):
            raise ValueError(f'Unsupported stock split for {ticker}: {splits}')
    distribution=pd.Series(0.,index=days)
    for e in events.get('dividends',{}).values():
        ex=session(e['date'])
        if ex in days:
            distribution.loc[ex]+=e['amount']
    bars['index']=((bars.close+distribution)/bars.close.shift()).fillna(1.).cumprod()
    scale=pd.Series(1.,index=bars.index)
    factor=pd.Series(1,index=bars.index,dtype=int)
    for date,value in splits.items():
        scale.loc[scale.index<date]*=value
        factor.loc[date]=int(value)
    for field in ('open','close','low','high'):
        bars[field]*=scale
    bars['dividend']=distribution*scale
    bars['split']=factor
    return bars


def market(tickers):
    by_asset={t:read_price(t) for t in tickers}
    first=max(b.index[0] for b in by_asset.values())
    last=min(b.index[-1] for b in by_asset.values())
    today=by_asset[tickers[0]].loc[first:last].index
    for name,b in by_asset.items():
        if not b.loc[first:last].index.equals(today):
            raise ValueError(f'Session mismatch for {name}')
    return {field:pd.DataFrame({ticker:bars.loc[today,field] for ticker,bars in by_asset.items()})
            for field in next(iter(by_asset.values())).columns}


def simulate(book,alloc,start,end,settings=Replay(),order_on='weekly',record_file=None):
    raw=book['close']
    if alloc.columns.to_list()!=raw.columns.to_list() or not alloc.index.equals(raw.index):
        raise ValueError('Research allocation does not align with execution quotes')
    if (alloc<0).any().any() or alloc.sum(axis=1).max()>1.0000001 or alloc.isna().any().any():
        raise ValueError('Invalid cash portfolio allocation')
    if settings.delay<1:
        raise ValueError('Use quotes after the decision session')
    index=raw.index
    targets=alloc.shift(settings.delay,fill_value=0.).to_numpy()
    weekly=pd.Series(index.to_period('W-FRI'),index=index)
    scheduled=weekly.ne(weekly.shift()).shift(settings.delay-1,fill_value=False).to_numpy()
    opens,closes,lows,divs,splits=(book[key].to_numpy() for key in ('open','close','low','dividend','split'))
    slippage=np.array([SPREAD.get(ticker,.0005) for ticker in raw.columns])*settings.fee_scale
    range_days=np.flatnonzero((index>=start)&(index<end))
    if len(range_days)<5:
        raise ValueError(f'Coverage problem {start}..{end}')
    equity=START
    settled=START
    receivable=0.
    rank=np.zeros(raw.shape[1])
    units=np.zeros(raw.shape[1],dtype=int)
    remaining=units.copy()
    prev_peak=START
    debits=defaultdict(float)
    worst=0.
    fee_total=0.
    dividend_cut=0.
    deals=0
    reserve_errors=0
    records=[]
    for i in range_days:
        session_date=index[i]
        units*=splits[i]
        remaining*=splits[i]
        pay=debits.pop(i,0.)
        settled+=pay
        receivable-=pay
        incoming=units@divs[i]
        keep=incoming*(1-settings.dividend_haircut)
        if incoming:
            receivable+=keep
            debits[i+21]+=keep
            dividend_cut+=incoming-keep
        open_quote=opens[i]
        mark_at_open=settled+receivable+units@open_quote
        worst=max(worst,1-mark_at_open/prev_peak)
        reprice=order_on=='daily' or scheduled[i] or i==range_days[0]
        if i==range_days[-1]:
            quote=closes[i]
            remaining=-units.copy()
            rank=np.abs(remaining)*quote
        else:
            quote=open_quote
            if reprice:
                prev_close=closes[i-settings.delay] if i>=settings.delay else open_quote
                tradable_scale=np.prod(splits[max(0,i-settings.delay+1):i+1],axis=0)
                prior_market=prev_close/tradable_scale
                target=np.floor(equity*.995*targets[i]/prior_market).astype(int)
                delta=target-units
                already_complete=(abs(delta)*prior_market<.02*equity) & ((target==0)==(units==0))
                remaining=np.where(already_complete,0,delta)
                rank=np.abs(delta)*prior_market
        # Mark older positions at the worst quoted price before liquidation on the final close.
        if i==range_days[-1]:
            worst=max(worst,1-(settled+receivable+units@lows[i])/prev_peak)
        settlement=1 if session_date>=pd.Timestamp('2024-05-28') else 2 if session_date>=pd.Timestamp('2017-09-05') else 3
        if settings.volatility_jump and i>0:
            jump=1.+settings.volatility_jump*(abs(opens[i]/(closes[i-1]/splits[i])-1.)>.015)
        else:
            jump=np.ones(raw.shape[1])
        fees_for_day=slippage*jump
        for side in (-1,1):
            for j in sorted(np.flatnonzero(remaining*side>0),key=lambda k:rank[k],reverse=True):
                fill=quote[j]*(1+side*fees_for_day[j])
                if side<0:
                    number=min(-remaining[j],units[j])
                else:
                    funded=int(max(0.,settled-settings.fee_scale)/(fill+.02*settings.fee_scale))
                    number=min(remaining[j],funded)
                    reserve_errors+=int(number<remaining[j])
                if number==0:
                    continue
                commission=max(1.,.02*number)*settings.fee_scale
                cash=-side*fill*number-commission
                if side<0:
                    debits[i+settlement]+=cash
                    receivable+=cash
                else:
                    settled+=cash
                units[j]+=side*number
                remaining[j]-=side*number
                deals+=1
                fee_total+=commission+quote[j]*number*fees_for_day[j]
        if settled< -1e-7 or units.min()<0:
            raise ValueError(f'Unfunded portfolio on {session_date}')
        adverse=settled+receivable+units@lows[i]
        worst=max(worst,1-adverse/prev_peak)
        equity=settled+receivable+units@closes[i]
        prev_peak=max(prev_peak,equity)
        records.append((session_date,equity,settled,receivable))
    chart=pd.DataFrame(records,columns=['date','equity','settled','receivable']).set_index('date')
    if record_file:
        chart.to_csv(ROOT/record_file)
    prior=np.r_[START,chart.equity.to_numpy()]
    years=((chart.index[-1]-chart.index[0]).days+1)/365.2425
    ret=chart.equity.groupby(chart.index.year).last()
    return dict(cagr=float((prior[-1]/START)**(1/years)-1.),drawdown=float(np.max(1.-prior/np.maximum.accumulate(prior))),
                adverse_drawdown=float(worst),ending=float(prior[-1]),fees=float(fee_total),dividend_cut=float(dividend_cut),
                deals=deals,partial_funding_events=reserve_errors,sessions=len(chart),first=str(chart.index[0].date()),
                last=str(chart.index[-1].date()),annual=(ret/ret.shift(fill_value=START)-1.).to_dict())
