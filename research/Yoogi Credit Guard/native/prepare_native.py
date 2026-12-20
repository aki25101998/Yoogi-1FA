"""Write the exact daily ETF inputs for the independent MT5 implementation."""
from datetime import timezone
from pathlib import Path
from struct import Struct
import sys

NATIVE=Path(__file__).resolve().parent
sys.path.insert(0,str(NATIVE.parent))
from cash_book import market


TICKERS=('SPY','QQQ','GLD','HYG','LQD','IEF','SHY','SHV')
FORMAT=Struct('<q'+'d'*(len(TICKERS)*4))
HEADER=Struct('<ii')


def main():
    book=market(TICKERS)
    dates=book['close'].index
    with (NATIVE/'sessions.bin').open('wb') as file:
        file.write(HEADER.pack(20261220,len(dates)))
        for i,day in enumerate(dates):
            fields=[]
            for name in TICKERS:
                for value in ('open','close','low','dividend'):
                    fields.append(book[value][name].iat[i])
            file.write(FORMAT.pack(int(day.to_pydatetime().replace(tzinfo=timezone.utc).timestamp()),*fields))
    print('Native ETF sessions:',len(dates),dates[0].date(),dates[-1].date())


if __name__=='__main__':
    main()
