#property strict
#property version "1.002"
#property description "Yoogi Portfolio research EA"
#property description "Tested allocation is defined by its preset. Tester and explicitly enabled demo accounts only."

#include <Trade/Trade.mqh>

input string InpGoldSymbol = "XAUUSDm";
input string InpSPSymbol = "US500m";
input string InpNasdaqSymbol = "USTECm";
input string InpBitcoinSymbol = "BTCUSDm";

input int    InpTrendDays = 200;
input int    InpBitcoinTrendDays = 120;
input double InpGoldWeight = 0.40;
input double InpSPWeight = 0.39;
input double InpNasdaqWeight = 0.21;
input double InpBitcoinWeight = 0.20;
input double InpRebalanceBand = 0.025;
input double InpGrossLimit = 1.30;
input double InpDrawdownTrigger = 0.25;
input double InpMaxMarginFraction = 0.20;

input int   InpServerUtcOffsetMinutes = 0;
input ulong InpMagic = 8126102001;
input ulong InpDeviationPoints = 30;
input bool  InpEnableDemo = false;

#define ASSET_COUNT 4
#define BITCOIN     3
#define MAX_DAYS    252

const int SecondsPerDay = 86400;
const int ObservationAt = 15 * 3600;
const int ObservationSeconds = 600;
const int OrderLagSeconds = 15;

struct PortfolioAsset
{
   string   symbol;
   double   weight;
   int      lookback;
   double   mid[MAX_DAYS];
   double   average_sum;
   double   last_mid;
   datetime last_quote_day;
   int      observations;
   int      next_slot;
   double   volume_step;
   double   volume_min;
   double   volume_max;
   double   contract;
   double   target_lots;
   bool     target_ready;
};

PortfolioAsset assets[ASSET_COUNT];
CTrade trade;
datetime snapshot_day = 0;
datetime plan_day = 0;
datetime last_event = 0;
datetime last_execution = 0;
double peak_equity = 0;
double plan_equity = 0;
double observed_dd = 0;
bool stopped_for_drawdown = false;
int requests_ok = 0;
int requests_failed = 0;
int sessions_planned = 0;
int margin_limited = 0;
int snapshots_from_ticks = 0;
int snapshots_from_bars = 0;

bool IsWeekday(const datetime t)
{
   MqlDateTime parts;
   TimeToStruct(t, parts);
   return parts.day_of_week > 0 && parts.day_of_week < 6;
}

double NormalizeVolume(const int k, const double volume)
{
   double step = assets[k].volume_step;
   return NormalizeDouble(MathFloor((volume + step * 1e-7) / step) * step, 8);
}

bool InitializeAsset(const int k, const string symbol, const double weight, const int lookback)
{
   assets[k].symbol = symbol;
   assets[k].weight = weight;
   assets[k].lookback = lookback;
   if(weight == 0)
      return true;

   for(int j = 0; j < k; j++)
      if(assets[j].weight > 0 && assets[j].symbol == symbol)
         return false;

   if(!SymbolSelect(symbol, true) || SymbolInfoString(symbol, SYMBOL_CURRENCY_PROFIT) != "USD")
      return false;

   assets[k].volume_min = SymbolInfoDouble(symbol, SYMBOL_VOLUME_MIN);
   assets[k].volume_max = SymbolInfoDouble(symbol, SYMBOL_VOLUME_MAX);
   assets[k].volume_step = SymbolInfoDouble(symbol, SYMBOL_VOLUME_STEP);
   assets[k].contract = SymbolInfoDouble(symbol, SYMBOL_TRADE_CONTRACT_SIZE);
   return assets[k].volume_min > 0 && assets[k].volume_max >= assets[k].volume_min &&
          assets[k].volume_step > 0 && assets[k].contract > 0;
}

int OnInit()
{
   const bool tester = MQLInfoInteger(MQL_TESTER) != 0;
   if(!tester && (!InpEnableDemo || AccountInfoInteger(ACCOUNT_TRADE_MODE) != ACCOUNT_TRADE_MODE_DEMO))
   {
      Print("PORTFOLIO Research build requires Strategy Tester or an explicitly enabled demo account.");
      return INIT_FAILED;
   }
   if(AccountInfoString(ACCOUNT_CURRENCY) != "USD" ||
      AccountInfoInteger(ACCOUNT_MARGIN_MODE) != ACCOUNT_MARGIN_MODE_RETAIL_HEDGING)
   {
      Print("PORTFOLIO A USD hedging account is required.");
      return INIT_FAILED;
   }

   double total = InpGoldWeight + InpSPWeight + InpNasdaqWeight + InpBitcoinWeight;
   if(InpTrendDays < 20 || InpTrendDays > MAX_DAYS ||
      InpBitcoinTrendDays < 20 || InpBitcoinTrendDays > MAX_DAYS ||
      InpGoldWeight < 0 || InpSPWeight < 0 || InpNasdaqWeight < 0 ||
      InpBitcoinWeight < 0 || InpBitcoinWeight > 0.20 ||
      total <= 0 || total > InpGrossLimit + 1e-8 ||
      InpGrossLimit < 0.10 || InpGrossLimit > 1.75 ||
      InpRebalanceBand < 0 || InpRebalanceBand > 0.10 ||
      InpDrawdownTrigger <= 0 || InpDrawdownTrigger > 0.35 ||
      InpMaxMarginFraction <= 0 || InpMaxMarginFraction > 0.35 ||
      MathAbs(InpServerUtcOffsetMinutes) > 14 * 60 || InpMagic == 0)
      return INIT_PARAMETERS_INCORRECT;

   if(!InitializeAsset(0, InpGoldSymbol, InpGoldWeight, InpTrendDays) ||
      !InitializeAsset(1, InpSPSymbol, InpSPWeight, InpTrendDays) ||
      !InitializeAsset(2, InpNasdaqSymbol, InpNasdaqWeight, InpTrendDays) ||
      !InitializeAsset(3, InpBitcoinSymbol, InpBitcoinWeight, InpBitcoinTrendDays))
   {
      Print("PORTFOLIO Could not load USD contract specifications.");
      return INIT_FAILED;
   }

   trade.SetExpertMagicNumber(InpMagic);
   trade.SetDeviationInPoints(InpDeviationPoints);
   trade.SetAsyncMode(false);
   peak_equity = AccountInfoDouble(ACCOUNT_EQUITY);
   PrintFormat("PORTFOLIO Ready SMA=%d BTC_SMA=%d target_gross=%.4f cap=%.4f trigger=%.4f",
               InpTrendDays, InpBitcoinTrendDays, total, InpGrossLimit, InpDrawdownTrigger);
   if(!tester && !EventSetTimer(5))
      return INIT_FAILED;
   return INIT_SUCCEEDED;
}

void OnDeinit(const int reason)
{
   EventKillTimer();
   PrintFormat("PORTFOLIO Summary plans=%d executed=%d failed=%d margin_limited=%d observed_dd=%.6f stopped=%s tick_snapshots=%d m1_snapshots=%d",
               sessions_planned, requests_ok, requests_failed, margin_limited, observed_dd,
               stopped_for_drawdown ? "yes" : "no", snapshots_from_ticks, snapshots_from_bars);
}

datetime UtcDay(const datetime server)
{
   long utc = (long)server - 60 * InpServerUtcOffsetMinutes;
   return (datetime)(utc - utc % SecondsPerDay);
}

datetime WindowServer(const datetime utc_day)
{
   return utc_day + ObservationAt + 60 * InpServerUtcOffsetMinutes;
}

double ReadMid(const string symbol, const datetime observation)
{
   MqlTick history[];
   ulong first = 1000 * (ulong)observation;
   ulong end = first + 1000 * ObservationSeconds - 1;
   int count = CopyTicksRange(symbol, history, COPY_TICKS_ALL, first, end);
   for(int i = 0; i < count; i++)
   {
      if(history[i].bid > 0 && history[i].ask >= history[i].bid)
      {
         snapshots_from_ticks++;
         return (history[i].bid + history[i].ask) / 2.;
      }
   }

   // Tester agents can have M1 history before the start while their tick stream begins on the test date.
   // Use the first bar inside the same historical window; its spread approximates the first quoted spread.
   MqlRates candles[];
   const datetime stop = observation + ObservationSeconds - 1;
   int bars = CopyRates(symbol, PERIOD_M1, observation, stop, candles);
   if(bars > 0 && candles[0].time >= observation && candles[0].time <= stop && candles[0].open > 0.)
   {
      snapshots_from_bars++;
      return candles[0].open + MathMax(0., candles[0].spread) * SymbolInfoDouble(symbol, SYMBOL_POINT) / 2.;
   }
   return 0.;
}

void UpdateTrend(PortfolioAsset &asset, const double midpoint, const datetime day)
{
   if(midpoint > 0)
   {
      asset.last_mid = midpoint;
      asset.last_quote_day = day;
   }
   if(asset.last_mid <= 0)
      return;

   const int slot = asset.next_slot;
   if(asset.observations == asset.lookback)
      asset.average_sum -= asset.mid[slot];
   else
      asset.observations++;
   asset.mid[slot] = asset.last_mid;
   asset.average_sum += asset.last_mid;
   asset.next_slot = (slot + 1) % asset.lookback;
}

void RefreshHistory(const datetime today)
{
   datetime from = snapshot_day == 0 ? today - 395 * SecondsPerDay : snapshot_day + SecondsPerDay;
   for(datetime day = from; day < today && !IsStopped(); day += SecondsPerDay)
   {
      bool weekday = IsWeekday(day);
      const datetime observation = WindowServer(day);
      for(int k = 0; k < ASSET_COUNT; k++)
      {
         if(assets[k].weight == 0 || (!weekday && k != BITCOIN))
            continue;
         UpdateTrend(assets[k], ReadMid(assets[k].symbol, observation), day);
      }
      snapshot_day = day;
   }
}

double OwnedVolume(const string symbol)
{
   double lots = 0.;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      if(PositionGetTicket(i) &&
         (ulong)PositionGetInteger(POSITION_MAGIC) == InpMagic &&
         PositionGetString(POSITION_SYMBOL) == symbol)
         lots += PositionGetDouble(POSITION_VOLUME);
   }
   return lots;
}

double OwnedGross()
{
   double total = 0.;
   for(int k = 0; k < ASSET_COUNT; k++)
   {
      MqlTick tick;
      if(assets[k].weight > 0 && SymbolInfoTick(assets[k].symbol, tick))
         total += OwnedVolume(assets[k].symbol) * assets[k].contract * (tick.bid + tick.ask) / 2.;
   }
   return total;
}

bool ReportOrder(const bool submitted, const string symbol, const string action, const double lots)
{
   const uint status = trade.ResultRetcode();
   if(submitted && (status == TRADE_RETCODE_DONE || status == TRADE_RETCODE_DONE_PARTIAL))
   {
      requests_ok++;
      return true;
   }
   requests_failed++;
   PrintFormat("PORTFOLIO Request failed %s %s lots=%.8f submitted=%d ret=%u %s",
               action, symbol, lots, int(submitted), status, trade.ResultRetcodeDescription());
   return false;
}

void Reduce(const int k, const double goal)
{
   string symbol = assets[k].symbol;
   double remaining = NormalizeVolume(k, OwnedVolume(symbol) - goal);
   if(remaining < assets[k].volume_min || !trade.SetTypeFillingBySymbol(symbol))
      return;

   for(int i = PositionsTotal() - 1; i >= 0 && remaining >= assets[k].volume_min; i--)
   {
      ulong ticket = PositionGetTicket(i);
      if(!ticket || (ulong)PositionGetInteger(POSITION_MAGIC) != InpMagic ||
         PositionGetString(POSITION_SYMBOL) != symbol)
         continue;
      double lots = PositionGetDouble(POSITION_VOLUME);
      double close = NormalizeVolume(k, MathMin(lots, remaining));
      if(close < assets[k].volume_min)
         continue;
      bool full = NormalizeVolume(k, lots - close) < assets[k].volume_min;
      bool sent = full ? trade.PositionClose(ticket, InpDeviationPoints)
                       : trade.PositionClosePartial(ticket, close, InpDeviationPoints);
      if(!ReportOrder(sent, symbol, "reduce", full ? lots : close))
         return;
      remaining = NormalizeVolume(k, OwnedVolume(symbol) - goal);
   }
}

bool GetFreshQuote(const int k, const datetime after, MqlTick &tick)
{
   return SymbolInfoTick(assets[k].symbol, tick) && tick.time >= after &&
          tick.bid > 0 && tick.ask >= tick.bid;
}

void Increase(const int k, const double goal, const datetime observation)
{
   string symbol = assets[k].symbol;
   MqlTick tick;
   if(!GetFreshQuote(k, observation, tick) || !trade.SetTypeFillingBySymbol(symbol))
      return;
   double volume = goal - OwnedVolume(symbol);
   double equity = AccountInfoDouble(ACCOUNT_EQUITY);
   double unit_notional = (tick.bid + tick.ask) / 2. * assets[k].contract;
   volume = MathMin(volume, assets[k].volume_max);
   volume = MathMin(volume, (equity * InpGrossLimit - OwnedGross()) / unit_notional);
   volume = NormalizeVolume(k, volume);
   if(volume < assets[k].volume_min)
      return;

   double margin = 0.;
   if(!OrderCalcMargin(ORDER_TYPE_BUY, symbol, volume, tick.ask, margin))
   {
      PrintFormat("PORTFOLIO Margin calculation failed %s error=%d", symbol, GetLastError());
      return;
   }
   const double available = MathMin(AccountInfoDouble(ACCOUNT_MARGIN_FREE),
                                    equity * InpMaxMarginFraction - AccountInfoDouble(ACCOUNT_MARGIN));
   if(margin > available && margin > 0)
   {
      volume = NormalizeVolume(k, volume * MathMax(0., available) / margin);
      margin_limited++;
   }
   if(volume >= assets[k].volume_min)
      ReportOrder(trade.Buy(volume, symbol, tick.ask, 0., 0., "Yoogi Portfolio"), symbol, "buy", volume);
}

void PreparePlan(const datetime today, const datetime observation)
{
   if(plan_day != today)
   {
      RefreshHistory(today);
      plan_equity = AccountInfoDouble(ACCOUNT_EQUITY);
      for(int k = 0; k < ASSET_COUNT; k++)
         assets[k].target_ready = false;
      sessions_planned++;
      plan_day = today;
   }

   const bool weekday = IsWeekday(today);
   for(int k = 0; k < ASSET_COUNT; k++)
   {
      if(assets[k].target_ready || assets[k].weight == 0 || (!weekday && k != BITCOIN))
         continue;

      MqlTick tick;
      if(!GetFreshQuote(k, observation, tick))
         continue;

      bool warm = assets[k].observations >= assets[k].lookback;
      bool recent = assets[k].last_quote_day >= today - 7 * SecondsPerDay;
      bool holding = warm && recent &&
                     assets[k].last_mid > assets[k].average_sum / assets[k].lookback;
      double unit_notional = (tick.bid + tick.ask) / 2. * assets[k].contract;
      double current = OwnedVolume(assets[k].symbol);
      double raw = holding ? NormalizeVolume(k, plan_equity * assets[k].weight / unit_notional) : 0.;
      bool enter_or_exit = (raw == 0.) != (current == 0.);
      assets[k].target_lots = (enter_or_exit || MathAbs(raw - current) * unit_notional > plan_equity * InpRebalanceBand)
                             ? raw : current;
      assets[k].target_ready = true;
   }
}

void Process()
{
   const datetime now = TimeCurrent();
   if(now == 0 || last_event == now)
      return;
   last_event = now;

   double equity = AccountInfoDouble(ACCOUNT_EQUITY);
   peak_equity = MathMax(equity, peak_equity);
   if(peak_equity > 0.)
      observed_dd = MathMax(observed_dd, 1. - equity / peak_equity);
   if(!stopped_for_drawdown && observed_dd >= InpDrawdownTrigger)
   {
      stopped_for_drawdown = true;
      PrintFormat("PORTFOLIO Drawdown trigger hit equity=%.2f peak=%.2f", equity, peak_equity);
   }

   if(stopped_for_drawdown)
   {
      if(now - last_execution < 60)
         return;
      last_execution = now;
      for(int k = 0; k < ASSET_COUNT; k++)
      {
         MqlTick tick;
         if(assets[k].weight > 0 && GetFreshQuote(k, now - 300, tick))
            Reduce(k, 0.);
      }
      return;
   }

   datetime today = UtcDay(now);
   if(!IsWeekday(today) && assets[BITCOIN].weight == 0.)
      return;
   datetime observation = WindowServer(today);
   if(now < observation + OrderLagSeconds || now >= observation + ObservationSeconds ||
      now - last_execution < 30)
      return;

   PreparePlan(today, observation);
   last_execution = now;

   // Release margin from positions being reduced before adding any new exposure.
   for(int k = 0; k < ASSET_COUNT; k++)
      if(assets[k].target_ready)
         Reduce(k, assets[k].target_lots);
   for(int k = 0; k < ASSET_COUNT; k++)
      if(assets[k].target_ready)
         Increase(k, assets[k].target_lots, observation);
}

void OnTick()
{
   Process();
}

void OnTimer()
{
   Process();
}
