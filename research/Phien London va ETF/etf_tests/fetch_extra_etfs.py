from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
from hashlib import sha256
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.parse import urlencode
import csv,io,json

TICKERS=('UGL','SSO','SHV')
start=datetime(2006,1,1,tzinfo=timezone.utc)
end=datetime(2026,12,19,tzinfo=timezone.utc)
opts=urlencode(dict(period1=int(start.timestamp()),period2=int(end.timestamp()),interval='1d',events='div,splits'))
root=Path(__file__).resolve().parent/'etf'

def fetch(t):
 url=f'https://query1.finance.yahoo.com/v8/finance/chart/{t}?{opts}'
 with urlopen(Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=16) as r:
  raw=r.read()
 obj=json.loads(raw)['chart']['result'][0]
 if datetime.fromtimestamp(obj['timestamp'][-1],timezone.utc).date()!=datetime(2026,12,18).date():
  raise ValueError(f'Incomplete archive for {t}')
 name=f'{t} prices.json'
 (root/name).write_bytes(raw)
 return dict(source=url,file=name,sha256=sha256(raw).hexdigest())

if __name__=='__main__':
 with ThreadPoolExecutor() as workers:
  record=list(workers.map(fetch,TICKERS))
 url='https://accounts.profunds.com/etfdata/etf_splits.csv'
 with urlopen(Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=16) as r:
  raw=r.read()
 reader=csv.reader(io.StringIO(raw.decode('utf-8-sig')))
 header=next(reader)
 splits=[row for row in reader if row and row[0] in ('SSO','UGL','QLD')]
 csv_name='Issuer splits.csv'
 with (root/csv_name).open('w',encoding='utf-8',newline='') as file:
  writer=csv.writer(file);writer.writerow(header);writer.writerows(splits)
 record.append(dict(source=url,file=csv_name,source_sha256=sha256(raw).hexdigest(),sha256=sha256((root/csv_name).read_bytes()).hexdigest()))
 (root/'Additional ETF sources.json').write_text(json.dumps(record,indent=2),encoding='utf-8')
 print(splits)
