"""Reconcile the native MT5 daily trace with the separately coded research backtest."""
from hashlib import sha256
from pathlib import Path
import json
import os
import re
import sys

import numpy as np
import pandas as pd

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from cash_book import Replay,market,simulate
from credit_guard import TICKERS,Rule,assign


CASES={
    'SmokeV3':('2020-01-01','2020-05-30',Replay()),
    'HoldoutV3':('2020-01-01','2026-12-19',Replay()),
    'StressV3':('2020-01-01','2026-12-19',Replay(2.,.30,1,1.)),
    'HistoryV3':('2008-01-01','2020-01-01',Replay()),
    'CombinedV3':('2008-01-01','2026-12-19',Replay()),
}


def digest(path):
    return sha256(path.read_bytes()).hexdigest().upper()


def result_marker():
    folder=Path(os.environ['APPDATA'])/'MetaQuotes'/'Tester'/'6FE846653CB9AC4D5ACECF98EF447F40'
    entries={}
    for path in sorted(folder.glob('Agent-*/logs/*.log')):
        run=None
        for line in path.read_text(encoding='utf-16',errors='replace').splitlines():
            match=re.search(r'\bInpRunName=([A-Za-z0-9_-]+)',line)
            if match:
                run=match[1]
                continue
            if run in CASES and 'CREDIT_RESULT ' in line:
                marker=line.split('CREDIT_RESULT ',1)[1].strip()
                values=dict((key,float(value)) for key,value in re.findall(r'(\w+)=([-0-9.]+)',marker))
                entries[run]=values
    return entries


def audit():
    # Record selected diagnostics only. Tester logs can also contain unrelated account metadata.
    marker_path=HERE/'Native tester diagnostics.json'
    if '--archived' in sys.argv:
        diagnostics=json.loads(marker_path.read_bytes())
    else:
        diagnostics=result_marker()
        marker_path.write_text(json.dumps(diagnostics,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    ea=digest(HERE/'YoogiCreditGuard.ex5')
    data=digest(HERE/'sessions.bin')
    for name in ('Guard','Import'):
        compiler=(HERE/f'{name} compile.log').read_text(encoding='utf-16')
        if '0 errors, 0 warnings' not in compiler:
            raise ValueError(f'{name} compile was not clean')
    rules=Rule(**json.loads((HERE.parent/'Credit locked.json').read_text(encoding='utf-8'))['chosen']['rule'])
    book=market(TICKERS)
    target,risk=assign(book,rules)
    latest_known=risk.shift(1,fill_value=False)
    complete={}
    for run,(start,end,settings) in CASES.items():
        run_data=json.loads((HERE/f'Native-{run}.json').read_text(encoding='utf-8-sig'))
        if run_data['EA_SHA256']!=ea or run_data['Data_SHA256']!=data:
            raise ValueError(f'Tester did not receive expected revisions: {run}')
        native=pd.read_csv(HERE/f'Credit-{run}.csv')
        native['date']=pd.to_datetime(native.date,format='%Y.%m.%d')
        native=native.set_index('date')
        marker=diagnostics[run]
        if marker['valid']!=1 or int(marker['sessions'])!=len(native) or native.index.has_duplicates:
            raise ValueError(f'MT5 did not complete {run}')
        results=simulate(book,target,start,end,settings,rules.pulse,f'Audit Python {run}.csv')
        python=pd.read_csv(HERE.parent/f'Audit Python {run}.csv',parse_dates=['date']).set_index('date')
        if not native.index.equals(python.index) or len(native)!=results['sessions']:
            raise ValueError(f'Calendar mismatch in {run}')
        if not native.risk_off.astype(bool).equals(latest_known.reindex(native.index).rename('risk_off')):
            raise ValueError(f'Native selected credit regimes differ in {run}')
        if min(native.settled)<-0.0001 or native[['SPY','QQQ','GLD','SHV']].min().min()<0:
            raise ValueError(f'Settled cash or holdings was negative in {run}')
        if native[['SPY','QQQ','GLD','SHV']].iloc[-1].abs().sum()!=0:
            raise ValueError(f'MT5 ended with open positions in {run}')
        if (int(marker['orders'])!=results['deals'] or int(marker['funding_limited'])!=results['partial_funding_events']
            or int(marker['risk_days'])!=native.risk_off.sum() or int(marker['native_deals'])!=native.actual_deals.iloc[-1]):
            raise ValueError(f'Native order or position tracking mismatch {run}')
        selected=['equity','settled','receivable']
        maximum=(native[selected]-python[selected]).abs().max()
        if maximum.max()>.02:
            raise ValueError(f'Portfolio tracking mismatch above 0.02 USD in {run}: {maximum.to_dict()}')
        if abs(marker['dd_adverse']-results['adverse_drawdown'])>1e-6 or abs(marker['dd_close']-results['drawdown'])>1e-6:
            raise ValueError(f'Drawdown calculation mismatch {run}')
        years=((native.index[-1]-native.index[0]).days+1)/365.2425
        value=native.equity.iloc[-1]
        complete[run]=dict(ending=float(value),cagr=float((value/100000.)**(1/years)-1),
                           max_difference=maximum.to_dict(),sessions=len(native),dd_close=marker['dd_close'],
                           dd_adverse=marker['dd_adverse'],total_accounting_orders=int(marker['orders']),
                           trading_deals=int(marker['native_deals']),gross_terminal_equity=float(native.terminal_equity.iloc[-1]),
                           flags=int(marker['risk_days']))
    full=pd.read_csv(HERE/'Credit-CombinedV3.csv')
    full['date']=pd.to_datetime(full.date,format='%Y.%m.%d')
    full=full.set_index('date').equity
    rolling={}
    for horizon in (3,5):
        rows=[]
        for d in full.resample('ME').last().index:
            start=d-pd.DateOffset(years=horizon)
            if start<full.index[0] or d>full.index[-1]:
                continue
            result=full.asof(d)/full.asof(start)
            rows.append(dict(first=str(start.date()),last=str(d.date()),cagr=float(result**(1./horizon)-1.)))
        values=[x['cagr'] for x in rows]
        rolling[str(horizon)]=dict(windows=len(rows),hit_15pct=sum(r>=.15 for r in values),median=float(np.median(values)),
                                   min_window=min(rows,key=lambda x:x['cagr']),max_window=max(rows,key=lambda x:x['cagr']))
    (HERE/'Native verification.json').write_text(json.dumps(dict(binary_sha256=ea,daily_data_sha256=data,
                                                                    runs=complete,rolling=rolling),indent=2,allow_nan=False)+'\n',encoding='utf-8')
    for name,record in complete.items():
        print(name,record['sessions'],round(record['cagr']*100,4),round(record['ending'],2),record['max_difference'])
    print(rolling)


if __name__=='__main__':
    audit()
