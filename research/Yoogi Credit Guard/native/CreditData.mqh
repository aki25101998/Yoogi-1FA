#ifndef YOOGI_CREDIT_DATA_MQH
#define YOOGI_CREDIT_DATA_MQH

#define CREDIT_ASSETS 8
#define CREDIT_TRADABLE 4

const string CreditFolder = "YoogiCredit1220";
const string CreditSymbols[CREDIT_TRADABLE] = {"SPY.YC1220","QQQ.YC1220","GLD.YC1220","SHV.YC1220"};
const int TradableIndices[CREDIT_TRADABLE] = {0,1,2,7};
const int OpenAt = 12 * 3600;
const int CloseAt = 18 * 3600;
const double ReportSlip = 0.0005;

struct CreditSession
{
   datetime day;
   double open[CREDIT_ASSETS];
   double close[CREDIT_ASSETS];
   double low[CREDIT_ASSETS];
   double dividend[CREDIT_ASSETS];
};

bool ReadCreditSessions(CreditSession &values[])
{
   int file = FileOpen(CreditFolder + "\\sessions.bin", FILE_READ | FILE_BIN | FILE_COMMON);
   if(file == INVALID_HANDLE)
   {
      PrintFormat("CREDIT_INPUT_OPEN_ERROR %d", GetLastError());
      return false;
   }
   const int magic = FileReadInteger(file, INT_VALUE);
   const int count = FileReadInteger(file, INT_VALUE);
   const ulong record_size = 8 + CREDIT_ASSETS * 4 * 8;
   if(magic != 20261220 || count < 200 || count > 100000 ||
      FileSize(file) != 8+(ulong)count*record_size || ArrayResize(values,count) != count)
   {
      FileClose(file);
      Print("CREDIT_INPUT_INVALID_LENGTH");
      return false;
   }
   datetime last = 0;
   for(int i=0;i<count;i++)
   {
      values[i].day = (datetime)FileReadLong(file);
      if(values[i].day <= last || (long)values[i].day % 86400 != 0)
      {
         FileClose(file);
         PrintFormat("CREDIT_INPUT_INVALID_DAY %d", i);
         return false;
      }
      last = values[i].day;
      for(int k=0;k<CREDIT_ASSETS;k++)
      {
         const double op = FileReadDouble(file);
         const double cl = FileReadDouble(file);
         const double lo = FileReadDouble(file);
         const double div = FileReadDouble(file);
         if(!MathIsValidNumber(op) || !MathIsValidNumber(cl) || !MathIsValidNumber(lo) ||
            !MathIsValidNumber(div) || op <= 0.0 || cl <= 0.0 || lo <= 0.0 || div < 0.0)
         {
            FileClose(file);
            PrintFormat("CREDIT_INPUT_INVALID_PRICE %d %d",i,k);
            return false;
         }
         values[i].open[k] = op;
         values[i].close[k] = cl;
         values[i].low[k] = lo;
         values[i].dividend[k] = div;
      }
   }
   FileClose(file);
   return true;
}

int IndexForDay(const CreditSession &values[],const datetime time)
{
   const datetime day = (datetime)((long)time / 86400 * 86400);
   int first=0, last=ArraySize(values)-1;
   while(first <= last)
   {
      int middle=(first+last)/2;
      if(values[middle].day == day) return middle;
      if(values[middle].day < day) first=middle+1;
      else last=middle-1;
   }
   return -1;
}

#endif
