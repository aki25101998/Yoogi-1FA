"""Archive CFE monthly contract CSVs and optional development price proxies."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen
import calendar
import json
import re
import sys

import pandas as pd

ROOT = Path(__file__).resolve().parent
CBOE = 'https://cdn.cboe.com/'
MONTHS = 'FGHJKMNQUVXZ'
CUTOFF = date(2026, 12, 18)


def get(url):
    req = Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    with urlopen(req, timeout=20) as reqfile:
        return reqfile.read()


def digest(raw):
    return sha256(raw).hexdigest()


def download_contract(key):
    year, month = key
    folder = ROOT / 'contracts'
    dest = folder / f'{year:04d}-{month:02d}.csv'
    record = folder / f'{year:04d}-{month:02d}.json'
    if dest.exists() and record.exists():
        obj = json.loads(record.read_text())
        if digest(dest.read_bytes()) == obj['sha256']:
            return obj
    code = MONTHS[month - 1]
    label = calendar.month_abbr[month]
    matches = re.compile(rf'^{code} \({label} (?:{year}|{year % 100:02d})\)$')
    urls = []
    if year <= 2013:
        urls.append((None, CBOE + f'resources/futures/archive/volume-and-price/CFE_{code}{year % 100:02d}_VX.csv'))
    next_month = date(year + (month == 12), month % 12 + 1, 1)
    third_friday = next_month + timedelta(days=(4 - next_month.weekday()) % 7 + 14)
    expected = third_friday - timedelta(days=30)
    for delta in (0, -1, -2, +1):
        expires = expected + timedelta(days=delta)
        urls.append((expires, CBOE + f'data/us/futures/market_statistics/historical_data/VX/VX_{expires.isoformat()}.csv'))
    for expires, url in urls:
        try:
            raw = get(url)
        except HTTPError as error:
            if error.code in (403, 404):
                continue
            raise
        lines = raw.splitlines()
        skip = next((i for i, line in enumerate(lines[:3]) if b'Trade Date,Futures' in line), None)
        if skip is None:
            continue
        frame = pd.read_csv(BytesIO(raw), skiprows=skip)
        if frame.empty or not frame['Futures'].astype(str).str.strip().str.fullmatch(matches).all():
            continue
        trade_dates = pd.to_datetime(frame['Trade Date'], format='mixed')
        if expires is None:
            expires = trade_dates.max().date()
            if abs((expires - expected).days) > 3:
                continue
        if expires <= CUTOFF and trade_dates.max().date() != expires:
            continue
        if trade_dates.duplicated().any():
            raise ValueError(f'Duplicate {url}')
        obj = dict(source=url, maturity=expires.isoformat(), rows=len(frame), skip=skip,
                   first=str(trade_dates.min().date()), last=str(trade_dates.max().date()), sha256=digest(raw))
        dest.write_bytes(raw)
        record.write_text(json.dumps(obj, indent=2), encoding='utf-8')
        return obj
    raise FileNotFoundError(f'No validated CBOE monthly VX for {year}-{month:02d}')


def get_development_gold():
    params = urlencode(dict(period1=int(datetime(2000, 1, 1, tzinfo=timezone.utc).timestamp()),
                            period2=int(datetime(2019, 8, 5, tzinfo=timezone.utc).timestamp()), interval='1d'))
    url = f'https://query1.finance.yahoo.com/v8/finance/chart/{quote("GC=F", safe="")}?{params}'
    raw = get(url)
    result = json.loads(raw)['chart']['result'][0]
    timestamps = pd.to_datetime(result['timestamp'], unit='s', utc=True).tz_convert('America/New_York')
    data = pd.DataFrame(result['indicators']['quote'][0], index=timestamps.date)
    data = data.dropna(subset=['open','close'])
    data.index.name = 'date'
    data.to_csv(ROOT / 'gold_development.csv')
    (ROOT / 'gold_development.json').write_text(json.dumps(dict(source=url, sha256=digest(raw),
                       first=str(data.index.min()), last=str(data.index.max()), rows=len(data)), indent=2))
    (ROOT / 'gold_development_raw.json').write_bytes(raw)


def main():
    if len(sys.argv) > 1 and sys.argv[1] == 'gold':
        get_development_gold()
        return
    (ROOT / 'contracts').mkdir(exist_ok=True)
    keys = [(year, month) for year in range(2004, 2028) for month in range(1, 13)
            if (2004, 5) <= (year, month) <= (2027, 4)]
    successes, failures = [], []
    with ThreadPoolExecutor(max_workers=10) as pool:
        tasks = {key: pool.submit(download_contract, key) for key in keys}
        for key, task in tasks.items():
            try:
                successes.append(task.result())
            except (OSError, ValueError) as error:
                failures.append(dict(key=key, error=str(error)))
    (ROOT / 'CFE downloads.json').write_text(json.dumps(dict(contracts=successes, failures=failures), indent=2))
    print(len(successes), 'valid monthly contracts', len(failures), 'failed')
    for failure in failures:
        print(failure)


if __name__ == '__main__':
    main()
