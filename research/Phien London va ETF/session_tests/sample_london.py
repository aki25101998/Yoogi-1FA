"""Extract timestamped bid/ask quotes and full holding-window extrema from existing Exness archives."""
from argparse import ArgumentParser
from concurrent.futures import ProcessPoolExecutor
from datetime import date, datetime, time, timedelta, timezone
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile
from zoneinfo import ZoneInfo
import csv
import json
import re
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT/'calendar_deps'))
import exchange_calendars as xcals

NY = ZoneInfo('America/New_York')
LONDON = ZoneInfo('Europe/London')
UTC = timezone.utc
TICK = np.dtype([('ms','<i8'),('bid','<f8'),('ask','<f8')])
SYMBOLS = ('US500m','USTECm')
LONDON_TIMES = dict(in_730=(7,30),in_755=(7,55),in_735=(7,35),in_800=(8,0),
                    out_825=(8,25),out_855=(8,55),out_830=(8,30),out_900=(9,0),
                    emergency=(9,45),emergency_noon=(12,0))
RANGES = {'early':('in_730','out_825'),'late':('in_730','out_855'),
          'short':('in_755','out_825'),'long':('in_755','out_855'),
          'early_delay':('in_735','out_830'),'late_delay':('in_735','out_900'),
          'short_delay':('in_800','out_830'),'long_delay':('in_800','out_900')}


def calendar():
    start,end='2019-01-01','2026-12-18'
    us=xcals.get_calendar('XNYS', start=start,end=end).schedule.loc[start:end]
    london=xcals.get_calendar('XLON', start=start,end=end).schedule.loc[start:end]
    prior = pd.Series(us.index,index=us.index).shift()
    return pd.DataFrame({'cash_open':us.open,'cash_close':us.close,
                         'london_session':us.index.isin(london.index),'prior_us_session':prior})


def ms(dt):
    return int(dt.timestamp()*1000)


def schedule(cal):
    for now,row in cal.iterrows():
        day=now.date()
        london={tag:datetime.combine(day,time(h,m),tzinfo=LONDON).astimezone(UTC)
                for tag,(h,m) in LONDON_TIMES.items()} if row.london_session else {}
        points=dict(london, US_open=row.cash_open.to_pydatetime(),US_close=row.cash_close.to_pydatetime())
        yield day,points


def record_direct(work):
    base,symbol,year,raw_schedule = work
    folder=base/'Native Tick Input'/symbol
    files=[]
    now={}; bounds={}
    for month in range(1,13):
        path=folder/f'{year:04}{month:02}.bin'
        if not path.is_file():
            continue
        if path.stat().st_size%TICK.itemsize:
            raise ValueError(f'Truncated stream {path}')
        data=np.memmap(path,dtype=TICK,mode='r')
        clock=np.array(data['ms'],copy=True)
        # The previous conversion audit validated complete monotonic monthly streams.
        if np.any(clock[1:] < clock[:-1]):
            raise ValueError(f'Nonchronological ticks {path}')
        months=[(day,times) for day,times in raw_schedule if day.month==month]
        for day,times in months:
            for label,ts in times.items():
                wanted=ms(ts)
                i=np.searchsorted(clock,wanted,side='left')
                if i<len(data) and clock[i]-wanted<60_000:
                    now[day,label]=(int(clock[i]),float(data[i]['bid']),float(data[i]['ask']))
            for key,(a,b) in RANGES.items():
                if (day,a) in now and (day,b) in now:
                    start=np.searchsorted(clock,now[day,a][0],side='left')
                    end=np.searchsorted(clock,now[day,b][0],side='right')
                    buf=data[start:end]
                    bounds[day,key]=(float(np.min(buf['bid'])),float(np.max(buf['ask'])),len(buf))
        files.append(dict(path=str(path),size=path.stat().st_size,records=len(data)))
    print(symbol,year,len(now),len(bounds),flush=True)
    return symbol,now,bounds,files


def regex_plan(raw_schedule):
    primary={}
    minute_ranges={}
    for day,stamps in raw_schedule:
        for label,stamp in stamps.items():
            primary[stamp.strftime('%Y-%m-%d %H:%M').encode('ascii')]=(day,label)
        for name,(first,last) in RANGES.items():
            if first not in stamps:
                continue
            now=stamps[first]
            while now <= stamps[last]+timedelta(minutes=1):
                key=now.strftime('%Y-%m-%d %H:%M').encode('ascii')
                minute_ranges.setdefault(key,[]).append((day,name))
                now+=timedelta(minutes=1)
    hhmm=sorted({k[11:13] for k in set(primary)|set(minute_ranges)})
    return primary,minute_ranges,re.compile(rb'"(20\d\d-\d\d-\d\d (?:'+b'|'.join(hhmm)+rb'):\d\d:\d\d(?:\.\d+)?Z)",\s*([0-9.]+),\s*([0-9.]+)')


def zipped_sources(root,symbol,year):
    yearly=root/'Archives'/f'Exness_{symbol}_{year}.zip'
    if not yearly.is_file():
        raise FileNotFoundError(yearly)
    monthly={}
    for folder in (root/'Monthly',root/'OOS gap recheck'/'Monthly'):
        for item in sorted(folder.glob(f'Exness_{symbol}_{year}_*.zip')):
            monthly[int(item.stem[-2:])]=item
    return [(None,yearly),*sorted(monthly.items())]


def record_zip(work):
    base,symbol,year,raw_schedule=work
    target,extremes,pattern=regex_plan(raw_schedule)
    quotes={}
    bounds={}
    files=[]
    sources=zipped_sources(base,symbol,year)
    repairs={m for m,_ in sources if m}
    for replace_month,source in sources:
        files.append(dict(path=str(source),size=source.stat().st_size))
        with ZipFile(source) as archive:
            for filename in archive.namelist():
                if not filename.lower().endswith('.csv'):
                    continue
                with archive.open(filename) as stream:
                    carry=b''
                    while True:
                        block=stream.read(8*1024*1024)
                        if not block and not carry:
                            break
                        body=carry+block
                        end=body.rfind(b'\n')+1 if block else len(body)
                        content,carry=body[:end],body[end:]
                        for sample in pattern.finditer(content):
                            datepart=sample[1]
                            minute=datepart[:16]
                            field=target.get(minute)
                            windows=extremes.get(minute)
                            if not field and not windows:
                                continue
                            m=int(datepart[5:7])
                            if (replace_month is None and m in repairs) or (replace_month is not None and m!=replace_month):
                                continue
                            bid,ask=float(sample[2]),float(sample[3])
                            if not 0 < bid <= ask:
                                continue
                            if field:
                                old=quotes.get(field)
                                val=datepart[:-1].ljust(23,b'0')
                                if old is None or val<old[0]:
                                    quotes[field]=(val,datepart,bid,ask)
                            if windows:
                                for key in windows:
                                    low,high,n=bounds.get(key,(bid,ask,0))
                                    bounds[key]=(min(low,bid),max(high,ask),n+1)
    now={k:(ms(datetime.fromisoformat(v[1].decode('ascii'))),v[2],v[3]) for k,v in quotes.items()}
    print(symbol,year,len(now),len(bounds),flush=True)
    return symbol,now,bounds,files


def main():
    p=ArgumentParser()
    p.add_argument('input_root',type=Path)
    p.add_argument('stage',choices=('development','verification'))
    args=p.parse_args()
    years=range(2019,2024) if args.stage=='development' else range(2024,2027)
    if args.stage=='verification' and not (ROOT/'London locked.json').is_file():
        raise ValueError('Freeze the development selection before sampling verification quotes')
    folder=ROOT/args.stage
    folder.mkdir(exist_ok=True)
    cal=calendar()
    dates=list(schedule(cal))
    selection=[(args.input_root,s,y,[(d,t) for d,t in dates if d.year==y]) for s in SYMBOLS for y in years]
    grouped={s:(dict(),dict(),[]) for s in SYMBOLS}
    function=record_zip if args.stage=='development' else record_direct
    with ProcessPoolExecutor(max_workers=2) as pool:
        for symbol,quotes,bounds,files in pool.map(function,selection):
            q,b,f=grouped[symbol]
            q.update(quotes); b.update(bounds); f.extend(files)
    manifest={}
    for symbol,(q,b,f) in grouped.items():
        with (folder/f'{symbol}.csv').open('w',newline='',encoding='utf-8') as dest:
            out=csv.writer(dest)
            out.writerow(('date','window','time_msc','bid','ask'))
            out.writerows((d,l,*v) for (d,l),v in sorted(q.items()))
        with (folder/f'{symbol} bounds.csv').open('w',newline='',encoding='utf-8') as dest:
            out=csv.writer(dest)
            out.writerow(('date','range','low_bid','high_ask','ticks'))
            out.writerows((d,l,*v) for (d,l),v in sorted(b.items()))
        manifest[symbol]=dict(quotes=len(q),bounds=len(b),input=f)
        for file in (folder/f'{symbol}.csv',folder/f'{symbol} bounds.csv'):
            manifest[file.name]=sha256(file.read_bytes()).hexdigest()
    (folder/'sources.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    cal.to_csv(ROOT/'Session calendar.csv',date_format='%Y-%m-%dT%H:%M:%S%z')


if __name__=='__main__':
    main()
