"""Archive raw cash ETF daily bars and cash distributions with exact source digests."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
import json

from fetch_data import get, digest

ROOT = Path(__file__).resolve().parent
FOLDER = ROOT/'etf'
ASSETS = ('SPY','QQQ','GLD','IEF')


def fetch(ticker):
    first = datetime(2003,1,1,tzinfo=timezone.utc)
    last = datetime(2026,12,19,tzinfo=timezone.utc)
    query = urlencode(dict(period1=int(first.timestamp()),period2=int(last.timestamp()),interval='1d',events='div,splits'))
    source = f'https://query1.finance.yahoo.com/v8/finance/chart/{ticker}?{query}'
    raw = get(source)
    obj = json.loads(raw)['chart']['result'][0]
    if not obj['timestamp'] or obj.get('events',{}).get('splits'):
        raise ValueError(f'Missing bars or split requires handling for {ticker}')
    if datetime.fromtimestamp(obj['timestamp'][-1],timezone.utc).date().isoformat() != '2026-12-18':
        raise ValueError(f'Truncated ETF archive: {ticker}')
    (FOLDER/f'{ticker}.json').write_bytes(raw)
    return dict(ticker=ticker,uri=source,sha256=digest(raw),bars=len(obj['timestamp']),
                cash_distributions=len(obj.get('events',{}).get('dividends',{})))


def main():
    FOLDER.mkdir(exist_ok=True)
    with ThreadPoolExecutor() as pool:
        rows = list(pool.map(fetch,ASSETS))
    (FOLDER/'sources.json').write_text(json.dumps(rows,indent=2),encoding='utf-8')
    for row in rows:
        print(row['ticker'], row['bars'], row['cash_distributions'])


if __name__=='__main__':
    main()
