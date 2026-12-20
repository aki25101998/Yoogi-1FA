"""Download CFTC annual Futures Only reports and retain verified rows for selected contracts."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from urllib.request import Request,urlopen
from zipfile import ZipFile
import json

import pandas as pd

ROOT=Path(__file__).resolve().parent
CODES={'088691','084691','075651','076651','085692','067651','023651'}
COLUMNS=['Market_and_Exchange_Names','Report_Date_as_YYYY-MM-DD','CFTC_Contract_Market_Code','Open_Interest_All',
         'Prod_Merc_Positions_Long_All','Prod_Merc_Positions_Short_All','M_Money_Positions_Long_All','M_Money_Positions_Short_All']


def collect(year):
    address=f'https://www.cftc.gov/files/dea/history/fut_disagg_txt_{year}.zip'
    with urlopen(Request(address,headers={'User-Agent':'Mozilla/5.0'}),timeout=18) as transfer:
        raw=transfer.read()
    with ZipFile(BytesIO(raw)) as archive:
        good=[x for x in archive.namelist() if x.endswith('.txt')]
        if len(good)!=1:
            raise ValueError((year,good))
        txt=archive.read(good[0])
    header=txt.splitlines()[0]
    date_column=COLUMNS[1] if COLUMNS[1].encode() in header else 'Report_Date_as_MM_DD_YYYY'
    columns=[COLUMNS[0],date_column,*COLUMNS[2:]]
    data=pd.read_csv(BytesIO(txt),encoding='latin-1',usecols=columns,dtype={COLUMNS[2]:str},low_memory=False)
    data=data.rename(columns={date_column:COLUMNS[1]})
    data[COLUMNS[2]]=data[COLUMNS[2]].str.strip()
    rows=data[data[COLUMNS[2]].isin(CODES)].copy()
    rows[COLUMNS[1]]=pd.to_datetime(rows[COLUMNS[1]])
    rows=rows[rows[COLUMNS[1]].dt.year.eq(year)]
    if len(rows)<100 or rows.duplicated([COLUMNS[1],COLUMNS[2]]).any():
        raise ValueError(f'Invalid {year}, got {len(rows)} rows')
    return dict(source=address,sha256=sha256(raw).hexdigest(),earliest=str(rows[COLUMNS[1]].min().date()),
                latest=str(rows[COLUMNS[1]].max().date()),rows=len(rows)),rows


def main():
    with ThreadPoolExecutor(max_workers=6) as pool:
        histories=list(pool.map(collect,range(2010,2027)))
    data=pd.concat([part[1] for part in histories],ignore_index=True)
    data.to_csv(ROOT/'CFTC selected futures.csv',index=False)
    (ROOT/'CFTC download provenance.json').write_text(json.dumps([part[0] for part in histories],indent=2),encoding='utf-8')
    print(data.groupby([COLUMNS[2],COLUMNS[0]]).size().to_string())


if __name__=='__main__':
    main()
