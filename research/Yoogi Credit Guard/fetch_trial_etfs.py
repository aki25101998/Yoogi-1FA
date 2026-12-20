"""Archive public ETF history used by the credit and managed-futures studies."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen
import json
from time import sleep

ROOT=Path(__file__).resolve().parent
FOLDER=ROOT/'prices'
TICKERS=('HYG','LQD','SHY','FMF','WTMF','DBMF','KMLM')


def load(ticker):
    first=datetime(2003,1,1,tzinfo=timezone.utc)
    stop=datetime(2026,12,19,tzinfo=timezone.utc)
    query=urlencode(dict(period1=int(first.timestamp()),period2=int(stop.timestamp()),interval='1d',events='div,splits'))
    url=f'https://query1.finance.yahoo.com/v8/finance/chart/{ticker}?{query}'
    request=Request(url,headers={'User-Agent':'Mozilla/5.0'})
    for attempt in range(3):
        try:
            with urlopen(request,timeout=14) as download:
                raw=download.read()
            break
        except OSError:
            if attempt==2:
                raise
            sleep(1.)
    payload=json.loads(raw)['chart']['result'][0]
    metadata=payload['meta']
    if metadata['currency']!='USD' or metadata['symbol']!=ticker:
        raise ValueError(f'Unexpected listing for {ticker}')
    days=payload['timestamp']
    if datetime.fromtimestamp(days[-1],timezone.utc).date().isoformat()!='2026-12-18':
        raise ValueError(f'Truncated record for {ticker}')
    (FOLDER/f'{ticker}.json').write_bytes(raw)
    return dict(symbol=ticker,uri=url,bars=len(days),sha256=sha256(raw).hexdigest())


def main():
    FOLDER.mkdir(exist_ok=True)
    with ThreadPoolExecutor(max_workers=5) as group:
        rows=list(group.map(load,TICKERS))
    (FOLDER/'Source new instruments.json').write_text(json.dumps(rows,indent=2),encoding='utf-8')
    print(', '.join(f"{x['symbol']} {x['bars']}" for x in rows))


if __name__=='__main__':
    main()
