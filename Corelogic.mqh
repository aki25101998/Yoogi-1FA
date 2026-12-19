//+------------------------------------------------------------------+
//|                                                  CoreLogic.mqh   |
//|                                                  Yoogi Trading   |
//|   Logic giao dịch cốt lõi (v14.0 - MTF Dual Signal)             |
//|   (Mode: HTF Trap → LTF Confirm → DXY Dual Convergence)         |
//+------------------------------------------------------------------+
#property strict
#include "Trimming.mqh" // Chứa logic cắt tỉa thông minh đa cặp

// ==================================================================
// HỖ TRỢ CẤP THẤP (MULTI-SYMBOL)
// ==================================================================

// Lấy thông tin lệnh MỚI NHẤT trong chuỗi của một cặp cụ thể
bool GetLastPositionInfo_Multi(int idx, ulong chain_id, double &price, double &lot)
{
   long latest_time = -1;
   price = 0.0; lot = 0.0;
   bool found = false;

   string sym = G_Pairs[idx].symbol;

   for(int i = PositionsTotal()-1; i >= 0; --i)
   {
      ulong t = PositionGetTicket(i);
      if(t > 0 && PositionSelectByTicket(t))
      {
         if(PositionGetString(POSITION_SYMBOL) == sym)
         {
            if(GetPositionMagic(t) == chain_id)
            {
               long tt = (long)PositionGetInteger(POSITION_TIME);
               if(tt > latest_time)
               {
                  latest_time = tt;
                  price = PositionGetDouble(POSITION_PRICE_OPEN);
                  lot   = PositionGetDouble(POSITION_VOLUME);
                  found = true;
               }
            }
         }
      }
   }
   return found;
}

// Mở lệnh con (Dùng Symbol của cặp đang xét)
bool OpenChildOrder_Multi(int idx, ENUM_POSITION_TYPE ptype, double lot, const string comment, const MqlTick &tick)
{
   string sym = G_Pairs[idx].symbol;

   trade.SetExpertMagicNumber(G_Pairs[idx].active_chain_id);

   bool res=false;
   double sl = 0.0;
   int sl_pips = 0;

   if(ptype == POSITION_TYPE_BUY)
   {
      double price = tick.ask;
      if(sl_pips > 0) sl = price - sl_pips * G_Pairs[idx].pip_value;
      res = trade.Buy(lot, sym, price, sl, 0, comment);
   }
   else if(ptype == POSITION_TYPE_SELL)
   {
      double price = tick.bid;
      if(sl_pips > 0) sl = price + sl_pips * G_Pairs[idx].pip_value;
      res = trade.Sell(lot, sym, price, sl, 0, comment);
   }
   return res && TradeResultHasDeal();
}

// ==================================================================
// QUẢN LÝ PERSISTENCE (LƯU/TẢI TRẠNG THÁI)
// ==================================================================
void SavePersistentState(int idx)
{
   string sym = G_Pairs[idx].symbol;
   // Save SYSTEM-LEVEL state (AUTHORITATIVE)
   YoogiStateSet("Yoogi_SystemDebt_" + sym, G_Pairs[idx].system_debt);
   YoogiStateSet("Yoogi_SystemRecLvl_" + sym, (double)G_Pairs[idx].system_recovery_level);
   YoogiStateSet("Yoogi_SystemDCASeq_" + sym, (double)G_Pairs[idx].system_dca_sequence);
   YoogiStateSet("Yoogi_SystemPartialRec_" + sym, G_Pairs[idx].system_debt_partially_recovered ? 1.0 : 0.0);
   
   // Save legacy per-strategy state (backward compatibility only)
   YoogiStateSet("Yoogi_CT_Debt_" + sym, G_Pairs[idx].ct_realized_bleed_loss);
   YoogiStateSet("Yoogi_CT_RecLvl_" + sym, (double)G_Pairs[idx].ct_recovery_level);
   YoogiStateSet("Yoogi_FT_Debt_" + sym, G_Pairs[idx].ft_realized_bleed_loss);
   YoogiStateSet("Yoogi_FT_RecLvl_" + sym, (double)G_Pairs[idx].ft_recovery_level);
   YoogiStateSet("Yoogi_DUAL_Debt_" + sym, G_Pairs[idx].dual_realized_bleed_loss);
   YoogiStateSet("Yoogi_DUAL_RecLvl_" + sym, (double)G_Pairs[idx].dual_recovery_level);
   
   YoogiStateSet("Yoogi_CT_DCASeq_" + sym, (double)G_Pairs[idx].ct_dca_sequence);
   YoogiStateSet("Yoogi_FT_DCASeq_" + sym, (double)G_Pairs[idx].ft_dca_sequence);
   YoogiStateSet("Yoogi_DUAL_DCASeq_" + sym, (double)G_Pairs[idx].dual_dca_sequence);
}

void SaveChainState_Multi(int idx)
{
   // Always save permanent persistent state first
   SavePersistentState(idx);

   string sym = G_Pairs[idx].symbol;
   ulong  id  = G_Pairs[idx].active_chain_id;

   if(id == 0) return;

   // Chain Specific State
   YoogiStateSet("Yoogi_ActiveChainID_" + sym, (double)id);
   YoogiStateSet(GetVarName_Step(sym, id),     (double)G_Pairs[idx].chain_position_count);
   YoogiStateSet(GetVarName_StartSeq(sym, id), (double)G_Pairs[idx].chain_start_dca_seq);
   YoogiStateSet(GetVarName_EndSeq(sym, id),   (double)G_Pairs[idx].chain_end_dca_seq);
   YoogiStateSet("Yoogi_DCAStep_" + sym + "_" + IntegerToString(id), (double)G_Pairs[idx].chain_step_pips);
   YoogiStateSet(GetVarName_LockedBal(sym, id), G_Pairs[idx].locked_balance);
   
   int strat_val = 1; // 1: CT
   if(G_Pairs[idx].active_chain_strategy == "FT") strat_val = 2;
   else if(G_Pairs[idx].active_chain_strategy == "DUAL") strat_val = 3;
   YoogiStateSet("Yoogi_Strat_" + sym + "_" + IntegerToString(id), (double)strat_val);

   if(InpEnableDynamicTP && G_TradeProfile[idx].is_valid)
   {
      SaveTradeProfile(idx, id);
   }
}

void LoadChainState_Multi(int idx, ulong chain_id)
{
   string sym = G_Pairs[idx].symbol;
   
   // Load Persistent State
   if(YoogiStateCheck("Yoogi_CT_Debt_" + sym)) G_Pairs[idx].ct_realized_bleed_loss = YoogiStateGet("Yoogi_CT_Debt_" + sym);
   else G_Pairs[idx].ct_realized_bleed_loss = 0.0;
   
   if(YoogiStateCheck("Yoogi_CT_RecLvl_" + sym)) G_Pairs[idx].ct_recovery_level = (int)YoogiStateGet("Yoogi_CT_RecLvl_" + sym);
   else G_Pairs[idx].ct_recovery_level = 0;
   
   if(YoogiStateCheck("Yoogi_FT_Debt_" + sym)) G_Pairs[idx].ft_realized_bleed_loss = YoogiStateGet("Yoogi_FT_Debt_" + sym);
   else G_Pairs[idx].ft_realized_bleed_loss = 0.0;
   
   if(YoogiStateCheck("Yoogi_FT_RecLvl_" + sym)) G_Pairs[idx].ft_recovery_level = (int)YoogiStateGet("Yoogi_FT_RecLvl_" + sym);
   else G_Pairs[idx].ft_recovery_level = 0;
   
   if(YoogiStateCheck("Yoogi_DUAL_Debt_" + sym)) G_Pairs[idx].dual_realized_bleed_loss = YoogiStateGet("Yoogi_DUAL_Debt_" + sym);
   else G_Pairs[idx].dual_realized_bleed_loss = 0.0;
   
   if(YoogiStateCheck("Yoogi_DUAL_RecLvl_" + sym)) G_Pairs[idx].dual_recovery_level = (int)YoogiStateGet("Yoogi_DUAL_RecLvl_" + sym);
   else G_Pairs[idx].dual_recovery_level = 0;
   
   if(YoogiStateCheck("Yoogi_CT_DCASeq_" + sym)) G_Pairs[idx].ct_dca_sequence = (int)YoogiStateGet("Yoogi_CT_DCASeq_" + sym);
   else G_Pairs[idx].ct_dca_sequence = 0;

   if(YoogiStateCheck("Yoogi_FT_DCASeq_" + sym)) G_Pairs[idx].ft_dca_sequence = (int)YoogiStateGet("Yoogi_FT_DCASeq_" + sym);
   else G_Pairs[idx].ft_dca_sequence = 0;

   if(YoogiStateCheck("Yoogi_DUAL_DCASeq_" + sym)) G_Pairs[idx].dual_dca_sequence = (int)YoogiStateGet("Yoogi_DUAL_DCASeq_" + sym);
   else G_Pairs[idx].dual_dca_sequence = 0;

   // Load SYSTEM-LEVEL Recovery State (AUTHORITATIVE)
   bool has_debt   = YoogiStateCheck("Yoogi_SystemDebt_" + sym);
   bool has_reclvl = YoogiStateCheck("Yoogi_SystemRecLvl_" + sym);
   bool has_dcaseq = YoogiStateCheck("Yoogi_SystemDCASeq_" + sym);

   if(has_debt && has_reclvl && has_dcaseq)
   {
      G_Pairs[idx].system_debt = YoogiStateGet("Yoogi_SystemDebt_" + sym);
      G_Pairs[idx].system_recovery_level = (int)YoogiStateGet("Yoogi_SystemRecLvl_" + sym);
      G_Pairs[idx].system_dca_sequence = (int)YoogiStateGet("Yoogi_SystemDCASeq_" + sym);
      G_Pairs[idx].system_recovery_active = (G_Pairs[idx].system_debt > 0.001);
      // Load partial recovery flag
      string sys_partial_lc = "Yoogi_SystemPartialRec_" + sym;
      if(YoogiStateCheck(sys_partial_lc))
         G_Pairs[idx].system_debt_partially_recovered = ((int)YoogiStateGet(sys_partial_lc) == 1);
      else
         G_Pairs[idx].system_debt_partially_recovered = false;
   }
   else
   {
      // MIGRATION / RECONCILIATION: Safely merge if System State is incomplete or missing
      double total_legacy_debt = G_Pairs[idx].ct_realized_bleed_loss 
                               + G_Pairs[idx].ft_realized_bleed_loss 
                               + G_Pairs[idx].dual_realized_bleed_loss;
                               
      int max_legacy_seq = MathMax(G_Pairs[idx].ct_dca_sequence,
                           MathMax(G_Pairs[idx].ft_dca_sequence,
                                   G_Pairs[idx].dual_dca_sequence));
                                   
      int max_legacy_lvl = MathMax(G_Pairs[idx].ct_recovery_level,
                           MathMax(G_Pairs[idx].ft_recovery_level,
                                   G_Pairs[idx].dual_recovery_level));
                                   
      if(has_debt) G_Pairs[idx].system_debt = YoogiStateGet("Yoogi_SystemDebt_" + sym);
      else         G_Pairs[idx].system_debt = total_legacy_debt;
      
      if(has_reclvl) G_Pairs[idx].system_recovery_level = (int)YoogiStateGet("Yoogi_SystemRecLvl_" + sym);
      else           G_Pairs[idx].system_recovery_level = max_legacy_lvl;
      
      if(has_dcaseq) G_Pairs[idx].system_dca_sequence = (int)YoogiStateGet("Yoogi_SystemDCASeq_" + sym);
      else           G_Pairs[idx].system_dca_sequence = max_legacy_seq;
      
      G_Pairs[idx].system_recovery_active = (G_Pairs[idx].system_debt > 0.001);
      G_Pairs[idx].system_debt_partially_recovered = false; // Migration: assume first recovery
      
      // Persist immediately so migration/reconciliation only happens once
      YoogiStateSet("Yoogi_SystemDebt_" + sym, G_Pairs[idx].system_debt);
      YoogiStateSet("Yoogi_SystemRecLvl_" + sym, (double)G_Pairs[idx].system_recovery_level);
      YoogiStateSet("Yoogi_SystemDCASeq_" + sym, (double)G_Pairs[idx].system_dca_sequence);
      
      if(!has_debt && !has_reclvl && !has_dcaseq)
      {
         if(total_legacy_debt > 0.001 || max_legacy_seq > 0)
         {
            PrintFormat("[STATE-MIGRATION]\nSYMBOL=%s\nLEGACY_CT_DEBT=%.2f\nLEGACY_FT_DEBT=%.2f\nLEGACY_DUAL_DEBT=%.2f\nSYSTEM_DEBT=%.2f\nLEGACY_CT_DCA=%d\nLEGACY_FT_DCA=%d\nLEGACY_DUAL_DCA=%d\nSYSTEM_DCA=%d\nACTION=MIGRATED",
                        sym, G_Pairs[idx].ct_realized_bleed_loss, G_Pairs[idx].ft_realized_bleed_loss, G_Pairs[idx].dual_realized_bleed_loss, total_legacy_debt, 
                        G_Pairs[idx].ct_dca_sequence, G_Pairs[idx].ft_dca_sequence, G_Pairs[idx].dual_dca_sequence, max_legacy_seq);
         }
      }
      else
      {
         PrintFormat("[STATE-RECONCILE]\nSYMBOL=%s\nSYSTEM_DEBT_EXISTING=%.2f\nLEGACY_DEBT=%.2f\nSYSTEM_DEBT_FINAL=%.2f\nSYSTEM_DCA_FINAL=%d\nACTION=RECONCILED",
                     sym, has_debt ? YoogiStateGet("Yoogi_SystemDebt_" + sym) : 0.0, total_legacy_debt, G_Pairs[idx].system_debt, G_Pairs[idx].system_dca_sequence);
      }
   }

   // Load Chain Specific State
   if(chain_id == 0)
   {
      if(YoogiStateCheck("Yoogi_ActiveChainID_" + sym))
         chain_id = (ulong)YoogiStateGet("Yoogi_ActiveChainID_" + sym);
   }
   G_Pairs[idx].active_chain_id = chain_id;
   if(chain_id == 0) return;

   string n_step     = GetVarName_Step(sym, chain_id);
   string n_start    = GetVarName_StartSeq(sym, chain_id);
   string n_end      = GetVarName_EndSeq(sym, chain_id);
   string n_bal      = GetVarName_LockedBal(sym, chain_id);
   string n_dca_step = "Yoogi_DCAStep_" + sym + "_" + IntegerToString(chain_id);

   if(YoogiStateCheck(n_step))  G_Pairs[idx].chain_position_count = (int)YoogiStateGet(n_step);
   else                             G_Pairs[idx].chain_position_count = 0;

   if(YoogiStateCheck(n_start)) G_Pairs[idx].chain_start_dca_seq = (int)YoogiStateGet(n_start);
   else                             G_Pairs[idx].chain_start_dca_seq = 0;

   if(YoogiStateCheck(n_end))   G_Pairs[idx].chain_end_dca_seq = (int)YoogiStateGet(n_end);
   else                             G_Pairs[idx].chain_end_dca_seq = 0;

   if(YoogiStateCheck(n_dca_step)) G_Pairs[idx].chain_step_pips = (int)YoogiStateGet(n_dca_step);
   else                                G_Pairs[idx].chain_step_pips = InpDCA_MinStepPips;

   G_Pairs[idx].active_chain_strategy = DetectChainStrategy(idx, chain_id);

   if(YoogiStateCheck(n_bal))   G_Pairs[idx].locked_balance = YoogiStateGet(n_bal);
   else                             G_Pairs[idx].locked_balance = 0.0;

   // Failsafe: if chain_position_count is 0 but positions exist for this chain, count them
   if(G_Pairs[idx].chain_position_count <= 0)
   {
      int pos_found = CountOrdersInChain(sym, chain_id);
      if(pos_found > 0) G_Pairs[idx].chain_position_count = pos_found;
   }

   // Failsafe: reconstruct DCA sequence numbers from actual market orders if missing
   if(G_Pairs[idx].chain_end_dca_seq <= 0)
   {
      int min_seq = 999999, max_seq = 0;
      for(int k = PositionsTotal() - 1; k >= 0; --k)
      {
         ulong t = PositionGetTicket(k);
         if(t > 0 && PositionSelectByTicket(t))
         {
            if(PositionGetString(POSITION_SYMBOL) == sym &&
               (ulong)PositionGetInteger(POSITION_MAGIC) == chain_id)
            {
               int s = ExtractDCASeqFromComment(PositionGetString(POSITION_COMMENT));
               if(s > 0)
               {
                  if(s < min_seq) min_seq = s;
                  if(s > max_seq) max_seq = s;
               }
            }
         }
      }
      if(max_seq > 0)
      {
         G_Pairs[idx].chain_start_dca_seq = min_seq;
         G_Pairs[idx].chain_end_dca_seq   = max_seq;
         if(GetSystemDCASeq(idx) < max_seq)
         {
            SetSystemDCASeq(idx, max_seq);
         }
      }
   }

   if(InpEnableDynamicTP)
   {
      LoadTradeProfile(idx, chain_id);
   }
}

void ClearChainState_Multi(int idx)
{
   string sym = G_Pairs[idx].symbol;
   ulong  id  = G_Pairs[idx].active_chain_id;

   if(id != 0)
   {
      // Only delete chain specific state
      YoogiStateDel(GetVarName_Step(sym, id));
      YoogiStateDel(GetVarName_StartSeq(sym, id));
      YoogiStateDel(GetVarName_EndSeq(sym, id));
      YoogiStateDel("Yoogi_DCAStep_" + sym + "_" + IntegerToString(id));
      YoogiStateDel(GetVarName_LockedBal(sym, id));
      YoogiStateDel("Yoogi_Strat_" + sym + "_" + IntegerToString(id));
      YoogiStateDel("Yoogi_ActiveChainID_" + sym);
      ClearTradeProfilePersistence(idx, id);
   }

   // Reset chain specific memory
   G_Pairs[idx].chain_position_count = 0;
   G_Pairs[idx].chain_start_dca_seq = 0;
   G_Pairs[idx].chain_end_dca_seq = 0;
   G_Pairs[idx].chain_step_pips = 0;
   G_Pairs[idx].locked_balance = 0.0;
   G_Pairs[idx].active_chain_id = 0;
   G_Pairs[idx].active_chain_strategy = "";

   // Reset clean state for both entry engines
   ResetReversalSetup(idx, "Chain Cleared");
   ResetTFSetup(idx, "Chain Cleared");
}

// ==================================================================
// AUTHORITATIVE RESOLUTION OF CLOSED CHAIN FROM ACCOUNT HISTORY
// ==================================================================
#include "ChainSettlement.mqh"

// ==================================================================
// MỞ LỆNH MASTER (TẠO CHUỖI MỚI)
// ==================================================================
int G_MasterRequestAttempts[STRATEGY_DUAL + 1];
int G_MasterFilledOrders[STRATEGY_DUAL + 1];

void PrintMasterOrderSummary()
{
   for(int strategy = STRATEGY_CT; strategy <= STRATEGY_DUAL; strategy++)
   {
      string label = (strategy == STRATEGY_CT) ? "CT" : (strategy == STRATEGY_FT ? "FT" : "DUAL");
      PrintFormat("[MASTER ORDER SUMMARY] STRATEGY=%s REQUEST_ATTEMPTS=%d FILLED_ORDERS=%d",
                  label, G_MasterRequestAttempts[strategy], G_MasterFilledOrders[strategy]);
   }
}

void OpenMasterTrade_Multi(int idx, int signal, string entry_mode = "")
{
   if(signal != 1 && signal != -1) return;
   string sym = G_Pairs[idx].symbol;

   // Kiểm tra thời gian per-pair (tránh spam lệnh cho cùng một cặp)
   static ulong lastOpenTime[TOTAL_PAIRS];
   if(idx >= 0 && idx < TOTAL_PAIRS)
   {
      if(TimeCurrent() - lastOpenTime[idx] < 2) return;
   }

   MqlTick tick;
   if(!IsTradable(sym, tick)) return;

   ulong new_chain_id = GenerateUniqueChainID(idx);
   trade.SetExpertMagicNumber(new_chain_id);
   
   // USE SYSTEM-LEVEL state (AUTHORITATIVE) - strategy-independent recovery
   double current_debt = GetSystemDebt(idx);
   bool is_recovery    = (current_debt > 0.001);
   int current_dca_seq = GetSystemDCASeq(idx);

   int next_dca_seq = 1;
   if(is_recovery)
   {
      next_dca_seq = current_dca_seq + 1;
   }
   else
   {
      next_dca_seq = 1;
   }

   // --- COMMENT VỚI DCA SEQUENCE (BỎ HOÀN TOÀN ENTRY) ---
   string comment = entry_mode + " | DCA " + IntegerToString(next_dca_seq);
   
   bool   res     = false;
   double sl=0.0, tp=0.0;

   // --- [LOGIC REAL TIME] TÍNH LOT THEO BALANCE THỰC TẾ HOẶC THỦ CÔNG ---
   double current_bal = AccountInfoDouble(ACCOUNT_BALANCE);
   double lot_calculation_bal = current_bal;

   if(InpSetBalance > 0.0)
   {
      lot_calculation_bal = InpSetBalance;
   }

   // Tính lot theo Global DCA Sequence (DCA 1 = BaseLot, DCA N = Previous DCA Lot * 1.3)
   double initial_lot = CalculateDCALot(idx, next_dca_seq, lot_calculation_bal);

   // --- [QUAN TRỌNG] NẾU LOT = 0 (DO RISK = 0%), DỮNG NGAY ---
   if(initial_lot <= 0.0) return;

   // --- DETERMINE STRATEGY TYPE ---
   int strategy_type = GetStrategyType(entry_mode);

   // --- XAC DINH TP VA SL THEO CHE DO ---
   int sl_pips = 0;
   
   double entry_price = (signal == 1) ? tick.ask : tick.bid;

   // --- CALCULATE TP ---
   double tp_pips_d = 0.0;
   if(InpEnableDynamicTP)
   {
      G_TradeProfile[idx].strategy_type = strategy_type;
      G_TradeProfile[idx].direction = signal;
      G_TradeProfile[idx].entry_price = entry_price;
      G_TradeProfile[idx].is_valid = true;
      tp_pips_d = CalculateNaturalTP(idx, signal, strategy_type);
      if(tp_pips_d <= 0.0) tp_pips_d = (double)InpMasterTPPips; // Failsafe
   }
   else
   {
      tp_pips_d = (double)InpMasterTPPips;  // Fixed 60 pip fallback
   }

   G_MasterRequestAttempts[strategy_type]++;
   PrintFormat("[%s] [MASTER ORDER REQUEST] STRATEGY=%s DIRECTION=%s LOT=%.2f",
               sym, entry_mode, (signal == 1 ? "BUY" : "SELL"), initial_lot);
   if(signal == 1)
   {
      double price = tick.ask;
      tp = 0;
      if(sl_pips > 0) sl = price - sl_pips * G_Pairs[idx].pip_value;
      res = trade.Buy(initial_lot, sym, price, sl, tp, comment);
   }
   else
   {
      double price = tick.bid;
      tp = 0;
      if(sl_pips > 0) sl = price + sl_pips * G_Pairs[idx].pip_value;
      res = trade.Sell(initial_lot, sym, price, sl, tp, comment);
   }

   if(res && TradeResultHasDeal())
   {
      G_MasterFilledOrders[strategy_type]++;
      if(idx >= 0 && idx < TOTAL_PAIRS)
         lastOpenTime[idx] = TimeCurrent();

      // Persist strategy and active chain ID only after order successfully placed
      int strat_val = (entry_mode == "FT") ? 2 : ((entry_mode == "DUAL") ? 3 : 1);
      YoogiStateSet("Yoogi_Strat_" + sym + "_" + IntegerToString(new_chain_id), (double)strat_val);
      YoogiStateSet("Yoogi_ActiveChainID_" + sym, (double)new_chain_id);

      // Tính toán Dynamic Step
      double atr_val = CalculateATR_Generic(sym, PERIOD_M15, 14, 1);
      int dyn_step = InpDCA_MinStepPips;
      if (atr_val > 0) {
          double atr_pips = atr_val / G_Pairs[idx].pip_value;
          dyn_step = (int)MathRound(atr_pips * InpDCA_Step_ATRMultiplier);
          if(dyn_step < InpDCA_MinStepPips) dyn_step = InpDCA_MinStepPips;
          if(dyn_step > InpDCA_MaxStepPips) dyn_step = InpDCA_MaxStepPips;
      }

      // Cập nhật trạng thái Global cho cặp này
      G_Pairs[idx].active_chain_strategy = entry_mode;
      G_Pairs[idx].active_chain_id = new_chain_id;
      G_Pairs[idx].chain_position_count = 1;
      G_Pairs[idx].chain_start_dca_seq = next_dca_seq;
      G_Pairs[idx].chain_end_dca_seq = next_dca_seq;
      G_Pairs[idx].chain_step_pips = dyn_step;
      G_Pairs[idx].locked_balance = lot_calculation_bal;

      // Cập nhật System DCA sequence (AUTHORITATIVE)
      SetSystemDCASeq(idx, next_dca_seq);

      // Reset cả 2 Entry Engines sau khi vào lệnh thành công
      ResetReversalSetup(idx, "Master Order Opened");
      ResetTFSetup(idx, "Master Order Opened");

      // --- INIT DYNAMIC EXIT TRADE PROFILE ---
      if(InpEnableDynamicTP)
      {
         InitTradeProfile(idx, signal, strategy_type, entry_price, tp_pips_d);
      }

      SaveChainState_Multi(idx);

      // --- LOG BẮT BUỘC THEO SPEC ---
      string mode_str = is_recovery ? "RECOVERY" : "NORMAL";
      double filled_lot = trade.ResultVolume();
      PrintFormat("[DCA-OPEN]\nSYMBOL=%s\nSTRATEGY=%s\nDCA_SEQUENCE=%d\nCHAIN_POSITION=%d\nMAX_CHAIN_POSITIONS=%d\nLOT=%.2f\nRISK=%.2f%%\nMODE=%s\nDEBT=%.2f",
                  sym, entry_mode, next_dca_seq, 1, InpMaxDCAPerChain, filled_lot, InpRiskPercent, mode_str, current_debt);

      PrintFormat("[%s] >>> OPEN CHAIN [%s]: %.2f lots (Risk: %.2f%%, Actual Bal: $%.2f, Ref Bal: $%.2f). ID: %I64u",
                  sym, entry_mode, filled_lot, InpRiskPercent, current_bal, lot_calculation_bal, new_chain_id);
   }
   else
   {
      PrintFormat("[%s] >>> OPEN CHAIN FAILED [%s]: RetCode=%u (%s). Magic=%I64u",
                  sym, entry_mode, trade.ResultRetcode(), trade.ResultRetcodeDescription(), new_chain_id);
      G_Pairs[idx].active_chain_id = 0;
      G_Pairs[idx].active_chain_strategy = "";
      if(InpEnableDynamicTP) G_TradeProfile[idx].is_valid = false;
   }
}

// ==================================================================
// DCA TREND (MULTI-SYMBOL)
// ==================================================================
void ManageTrendDCA_Multi(int idx, int current_orders, ENUM_POSITION_TYPE master_type, const MqlTick &tick)
{
   if(InpMaxDCAPerChain <= 0) return;

   // SAFETY GUARD: Tuyệt đối không bao giờ mở DCA nếu lệnh đã chốt lời 50% (ft_partial_closed), đang chạy Runner, hoặc đã kích hoạt Break-Even
   if(InpEnableDynamicTP && G_TradeProfile[idx].is_valid)
   {
      if(G_TradeProfile[idx].ft_partial_closed || G_TradeProfile[idx].runner_active || G_TradeProfile[idx].be_active)
      {
         return;
      }
   }

   string sym = G_Pairs[idx].symbol;
   ulong  id  = G_Pairs[idx].active_chain_id;

   double last_price=0.0, last_lot=0.0;
   if(!GetLastPositionInfo_Multi(idx, id, last_price, last_lot)) return;

   // 1. Logic Khoảng cách
   int step_pips = G_Pairs[idx].chain_step_pips;
   if(step_pips <= 0) step_pips = InpDCA_MinStepPips; // Fallback an toàn
   double step = step_pips * G_Pairs[idx].pip_value;
   double current_price = (master_type==POSITION_TYPE_BUY) ? tick.bid : tick.ask;

   bool enough=false;
   if(master_type==POSITION_TYPE_BUY  && (current_price <= last_price - step)) enough=true;
   if(master_type==POSITION_TYPE_SELL && (current_price >= last_price + step)) enough=true;

   if(enough)
   {
      // --- COOLDOWN THROTTLE: Toi thieu 2 giay giua cac lan DCA cho cung 1 cap de chong bao tick/truot gia kep ---
      static datetime last_dca_time[TOTAL_PAIRS];
      datetime now = TimeCurrent();
      if(now - last_dca_time[idx] < 2) return;

      string strat = G_Pairs[idx].active_chain_strategy;
      if(strat == "") strat = "CT";
      
      // USE SYSTEM-LEVEL DCA sequence (AUTHORITATIVE)
      int current_dca_seq = GetSystemDCASeq(idx);
      int next_dca_seq    = current_dca_seq + 1;
      int cur_pos_count   = G_Pairs[idx].chain_position_count;

      // 2. CHECK CHAIN LIMIT: Khong mo DCA vuot qua InpMaxDCAPerChain
      if(cur_pos_count >= InpMaxDCAPerChain)
      {
         PrintFormat("[CHAIN-LIMIT]\nDCA_SEQUENCE=%d\nCHAIN_POSITION=%d\nMAX_CHAIN_POSITIONS=%d\nNEXT_DCA_SEQUENCE=%d\nACTION=CLOSE_CHAIN",
                     current_dca_seq, cur_pos_count, InpMaxDCAPerChain, next_dca_seq);
         CloseAndResolveChain(idx, "MAX_DCA");
         return;
      }

      int next_chain_pos = cur_pos_count + 1;

      // 3. Tinh Lot (Dung CalculateDCALot voi bao ve buoc nhay toi thieu)
      double working_balance = (G_Pairs[idx].locked_balance > 0) ? G_Pairs[idx].locked_balance : AccountInfoDouble(ACCOUNT_BALANCE);
      if(InpSetBalance > 0.0) working_balance = InpSetBalance;

      double new_lot = CalculateDCALot(idx, next_dca_seq, working_balance);
      // Lot bằng 0 là yêu cầu dừng mở thêm lệnh. Việc cắt rổ MAX_DCA đã được xét ở trên.
      if(new_lot <= 0.0) return;

      double step_lot = SymbolInfoDouble(sym, SYMBOL_VOLUME_STEP);
      if(step_lot <= 0.0) step_lot = 0.01;
      if(last_lot > 0.0 && new_lot <= last_lot)
      {
         new_lot = NormalizeLot(sym, last_lot + step_lot);
      }

      // --- MARGIN EXHAUSTION PRE-CHECK ---
      ENUM_ORDER_TYPE order_type = (master_type == POSITION_TYPE_BUY) ? ORDER_TYPE_BUY : ORDER_TYPE_SELL;
      double margin_required = 0.0;
      bool margin_calc_ok = OrderCalcMargin(order_type, sym, new_lot, current_price, margin_required);
      double free_margin = AccountInfoDouble(ACCOUNT_MARGIN_FREE);

      if(margin_calc_ok && margin_required > 0.0 && free_margin < margin_required)
      {
         PrintFormat("\n[MARGIN-EXHAUSTION-FAILSAFE]\nSYMBOL=%s\nACTION=EMERGENCY_CLOSE_CHAIN\nREASON=NOT_ENOUGH_FREE_MARGIN\nFreeMargin=%.2f\nRequiredMargin=%.2f\nAttemptedLot=%.2f\nChainPosition=%d\nAction=Closing chain immediately to protect account from Margin Call/Stop Out.",
                     sym, free_margin, margin_required, new_lot, cur_pos_count);
         CloseAndResolveChain(idx, "MAX_DCA");
         return;
      }

      // 4. Mo lenh
      MqlTick order_tick;
      if(!IsTradable(sym, order_tick)) return;
      string cmt = strat + " | DCA " + IntegerToString(next_dca_seq);
      last_dca_time[idx] = now;
      bool res = OpenChildOrder_Multi(idx, master_type, new_lot, cmt, order_tick);

      if(res)
      {
         G_Pairs[idx].chain_position_count = next_chain_pos;
         G_Pairs[idx].chain_end_dca_seq = next_dca_seq;
         // Update System DCA sequence (AUTHORITATIVE)
         SetSystemDCASeq(idx, next_dca_seq);
         
         SaveChainState_Multi(idx);

         // Reset Break-Even state for the new basket average
         G_TradeProfile[idx].be_active = false;
         G_TradeProfile[idx].be_stop_price = 0.0;
         G_TradeProfile[idx].be_stage = 0;
         SaveTradeProfile(idx, id);

         double current_debt = GetSystemDebt(idx);
         string mode_str = IsSystemInRecovery(idx) ? "RECOVERY" : "NORMAL";

         // LOG BẮT BUỘC THEO SPEC
         PrintFormat("[DCA-OPEN]\nSYMBOL=%s\nSTRATEGY=%s\nDCA_SEQUENCE=%d\nCHAIN_POSITION=%d\nMAX_CHAIN_POSITIONS=%d\nLOT=%.2f\nMODE=%s\nDEBT=%.2f",
                     sym, strat, next_dca_seq, next_chain_pos, InpMaxDCAPerChain, trade.ResultVolume(), mode_str, current_debt);
      }
      else
      {
         uint retcode = trade.ResultRetcode();
         PrintFormat("\n[DCA-OPEN-FAILED]\nSYMBOL=%s\nRetCode=%u (%s)\nAttemptedLot=%.2f\nFreeMargin=%.2f\nChainPosition=%d",
                     sym, retcode, trade.ResultRetcodeDescription(), new_lot, AccountInfoDouble(ACCOUNT_MARGIN_FREE), cur_pos_count);

         // Dùng mã MT5 theo tên. PRICE_CHANGED và PRICE_OFF chỉ là lỗi giá.
         if(retcode == TRADE_RETCODE_NO_MONEY || AccountInfoDouble(ACCOUNT_MARGIN_FREE) <= 0.0)
         {
            PrintFormat("[%s] >>> MARGIN EXHAUSTION DETECTED: Broker rejected order with retcode %u. Emergency Close Chain...",
                        sym, retcode);
            CloseAndResolveChain(idx, "MAX_DCA");
            return;
         }
      }
   }
}

// ==================================================================
// KIEM TRA HOP LUU DXY DUAL TF (CONVERGENCE CHECK)
// ==================================================================
void ResetCTDXYSignals(int dxy_idx)
{
   G_DXY_TrapSignal_HTF[dxy_idx] = 0;
   G_DXY_TrapSignal_LTF[dxy_idx] = 0;
   G_DXY_TrapSignalTime_HTF[dxy_idx] = 0;
   G_DXY_TrapSignalTime_LTF[dxy_idx] = 0;
}

ENUM_CT_DXY_RESULT CheckCTDXYConvergence(int idx, int direction)
{
   int di = G_Pairs[idx].dxy_map_index;
   if(di < 0 || di >= DXY_CONTEXTS || direction == 0) return CT_DXY_WAIT;

   int htf_age = GetDXYClosedBarAge(G_DXY_HTF[di].symbol, G_DXY_HTF[di].ltf, G_DXY_TrapSignalTime_HTF[di]);
   int ltf_age = GetDXYClosedBarAge(G_DXY_LTF[di].symbol, G_DXY_LTF[di].ltf, G_DXY_TrapSignalTime_LTF[di]);
   int htf_signal = G_DXY_TrapSignal_HTF[di];
   int ltf_signal = G_DXY_TrapSignal_LTF[di];
   if(htf_signal == 0 || ltf_signal == 0 || htf_age < 1 || ltf_age < 1
      || htf_age > CT_DXY_HTF_MAX_AGE_BARS || ltf_age > CT_DXY_LTF_MAX_AGE_BARS)
      return CT_DXY_WAIT;

   if(htf_signal != ltf_signal)
   {
      ResetCTDXYSignals(di);
      return CT_DXY_CONFLICT;
   }

   int expected_dxy = G_Pairs[idx].isUSDFirst ? direction : -direction;
   if(htf_signal != expected_dxy) return CT_DXY_CONFLICT;

   ResetCTDXYSignals(di);
   return CT_DXY_ALIGNED;
}


// ==================================================================
// HAM QUET VA DIEU PHOI (MAIN LOOP - MTF DUAL SIGNAL)
// ==================================================================
void ManagePairs()
{
   activeChainsCount = 0;

   // --- RÚT TIỀN TỰ ĐỘNG TRONG TESTER ---
   ManageTesterWithdrawal();

   // --- TINH TOAN VIRTUAL BALANCE ---
   double real_balance = AccountInfoDouble(ACCOUNT_BALANCE);
   double total_debt   = GetTotalSystemDebt();
   double virtual_bal  = real_balance + total_debt;

   bool allow_new_entry = true;
   string limit_msg = "";

   if(InpEnableBalanceLimit)
   {
      if(virtual_bal < LIMIT_MIN_VIRTUAL)
      {
         allow_new_entry = false;
         limit_msg = "STANDBY: Low Capital (< 10k)";
      }
      else if(virtual_bal > LIMIT_MAX_VIRTUAL)
      {
         allow_new_entry = false;
         limit_msg = "LIMIT REACHED: Cap > 500k";
      }
   }

   // --- [PRE-SCAN] DXY SIGNAL DUAL TF ---
   if(g_dxy_available && InpUseDXYReference)
   {
      for(int d = 0; d < DXY_CONTEXTS; d++)
      {
         // DXY HTF Signal
         int dxyHTF = CheckEntrySignal_DXY_HTF(d);
         if(dxyHTF != 0)
         {
            G_DXY_TrapSignal_HTF[d] = dxyHTF;
            G_DXY_TrapSignalTime_HTF[d] = iTime(G_DXY_HTF[d].symbol, G_DXY_HTF[d].ltf, 1);
            PrintFormat("DXY Filter: DXY HTF(%s) dat bay %s",
                        EnumToString(G_DXY_HTF[d].ltf), (dxyHTF == 1 ? "BUY" : "SELL"));
         }

         // DXY LTF Signal
         int dxyLTF = CheckEntrySignal_DXY_LTF(d);
         if(dxyLTF != 0)
         {
            G_DXY_TrapSignal_LTF[d] = dxyLTF;
            G_DXY_TrapSignalTime_LTF[d] = iTime(G_DXY_LTF[d].symbol, G_DXY_LTF[d].ltf, 1);
            PrintFormat("DXY Filter: DXY LTF(%s) dat bay %s",
                        EnumToString(G_DXY_LTF[d].ltf), (dxyLTF == 1 ? "BUY" : "SELL"));
         }
      }
   }

   // --- VONG LAP QUA 6 CAP TIEN ---
   for(int i = 0; i < TOTAL_PAIRS; ++i)
   {
      string sym = G_Pairs[i].symbol;

      // A. Thu thap thong tin
      int    count = 0;
      double pnl   = 0.0;
      ulong  act_id = G_Pairs[i].active_chain_id;
      ENUM_POSITION_TYPE m_type = (ENUM_POSITION_TYPE)-1;
      long   oldest_time   = LONG_MAX;

      for(int k = PositionsTotal()-1; k >= 0; --k)
      {
         ulong t = PositionGetTicket(k);
         if(t > 0 && PositionSelectByTicket(t))
         {
            if(PositionGetString(POSITION_SYMBOL) == sym)
            {
               ulong pos_magic = (ulong)PositionGetInteger(POSITION_MAGIC);
               if(act_id == 0 && IsPairChainMagic(i, pos_magic)) act_id = pos_magic;
               if(act_id != 0 && pos_magic == act_id)
               {
                   count++;
                   pnl += ProfitOf(t);
                   
                    long t_time = (long)PositionGetInteger(POSITION_TIME_MSC);
                   if(t_time < oldest_time)
                   {
                      oldest_time = t_time;
                      m_type = (ENUM_POSITION_TYPE)PositionGetInteger(POSITION_TYPE);
                   }
               }
            }
         }
      }

      if(act_id != 0 && G_Pairs[i].active_chain_id == 0)
      {
         G_Pairs[i].active_chain_id = act_id;
         YoogiStateSet("Yoogi_ActiveChainID_" + sym, (double)act_id);
      }
      if(act_id != 0 && count == 0)
      {
         ResolveClosedChainFromHistory(i, act_id);
         continue; // Tính lot cho chuỗi mới ở tick sau khi tất toán rổ cũ.
      }

      // B. XU LY LOGIC
      if(count > 0)
      {
         activeChainsCount++;

         if(YoogiStateCheck(PendingCloseKey(sym, act_id)))
         {
            ContinueChainClosure(i, act_id);
            continue; // Rổ đang đóng chỉ xử lý lệnh đóng còn lại, không chạy DCA/Runner.
         }

         if(G_Pairs[i].chain_position_count == 0 || G_Pairs[i].active_chain_strategy == "")
         {
            LoadChainState_Multi(i, act_id);
         }
         else if(InpEnableDynamicTP && !G_TradeProfile[i].is_valid)
         {
            LoadTradeProfile(i, act_id);
         }

         // Chỉ so ngưỡng TP/SL/DCA với Bid/Ask hợp lệ của chính cặp đang quản lý.
         MqlTick tick;
         if(!ReadYoogiQuote(sym, tick)) continue;

         // --- DYNAMIC EXIT ENGINE ---
         if(InpEnableDynamicTP && G_TradeProfile[i].is_valid)
         {
            // Update Dynamic Exit state (compression, runner, basket avg)
            double profile_price = (G_TradeProfile[i].direction == 1) ? tick.bid : tick.ask;
            UpdateDynamicExit(i, profile_price);

            int basket_dir = (m_type == POSITION_TYPE_BUY) ? 1 : -1;

               // DCA ON: Use basket average entry and TP calculated in UpdateDynamicExit
               double avg_entry = G_TradeProfile[i].entry_price;
               if(avg_entry <= 0.0) avg_entry = CalcBasketAverageEntry(i);
               double basket_tp = G_TradeProfile[i].tp_price;
               if(basket_tp <= 0.0) basket_tp = GetBasketTPPrice(i, avg_entry, basket_dir);
               double current_price = (basket_dir == 1) ? tick.bid : tick.ask;

               // Check Runner exit
               // Check Runner Extended TP2 Harvest exit (50 - 85 pips at H1 obstacle)
               if(G_TradeProfile[i].runner_active && G_TradeProfile[i].runner_tp2_price > 0.0)
               {
                  bool tp2_hit = false;
                  if(basket_dir == 1 && current_price >= G_TradeProfile[i].runner_tp2_price) tp2_hit = true;
                  if(basket_dir == -1 && current_price <= G_TradeProfile[i].runner_tp2_price) tp2_hit = true;

                  if(tp2_hit)
                  {
                     double pips_earned = (basket_dir == 1) ? PriceToPips(i, current_price - avg_entry)
                                                            : PriceToPips(i, avg_entry - current_price);
                     PrintFormat("[%s] >>> RUNNER TP2 HIT: Reached Extended Target %.5f (%.1f pips). Closing with peak profit...",
                                 sym, G_TradeProfile[i].runner_tp2_price, pips_earned);
                     CloseAndResolveChain(i, "RUNNER_TP2");
                     continue;
                  }
               }

               if(IsRunnerStopped(i, profile_price))
               {
                  PrintFormat("[%s] >>> RUNNER EXIT: Trailing stop hit. Closing...", sym);
                  CloseAndResolveChain(i, "RUNNER");
                  continue;
               }

               // Check Break-Even / Trailing Lock exit
               if(InpEnableBreakEven && G_TradeProfile[i].be_active && IsBreakEvenStopped(i, current_price, basket_dir))
               {
                  PrintFormat("[%s] >>> BREAK-EVEN EXIT: Price hit BE/Trailing Stop (Current=%.5f Stop=%.5f Stage=%d). Closing...",
                              sym, current_price, G_TradeProfile[i].be_stop_price, G_TradeProfile[i].be_stage);
                  CloseAndResolveChain(i, "BREAK_EVEN");
                  continue;
               }

               // Check basket TP hit
               bool tp_hit = MathIsValidNumber(basket_tp) && basket_tp > 0.0
                             && ((basket_dir == 1 && current_price >= basket_tp)
                                 || (basket_dir == -1 && current_price <= basket_tp));

               // Profit in pips currently achieved
               double pips_profit = (basket_dir == 1) ? PriceToPips(i, current_price - avg_entry)
                                                      : PriceToPips(i, avg_entry - current_price);

               // HYBRID SCALP-AND-RUN: FT Order 1 chốt lời 50% tiền tươi khi chạm TP1 HOẶC khi đã chạy >= 18.0 pips
               if(G_TradeProfile[i].strategy_type == STRATEGY_FT && count == 1 && !G_TradeProfile[i].ft_partial_closed && !G_TradeProfile[i].runner_active)
               {
                  if(tp_hit || pips_profit >= 18.0)
                  {
                     if(ExecuteFTPartialClose(i, current_price))
                     {
                        // Successfully partial closed 50%, remaining 50% is now running as a Runner!
                        continue;
                     }
                  }
               }

               if(tp_hit && !G_TradeProfile[i].runner_active)
               {
                  PrintFormat("[%s] >>> DYNAMIC TP HIT: AvgEntry=%.5f TP=%.5f Current=%.5f (%.1f pips). Closing...",
                              sym, avg_entry, basket_tp, current_price, G_TradeProfile[i].current_dynamic_tp);

                  int dca_step_display = (G_Pairs[i].chain_step_pips > 0) ? G_Pairs[i].chain_step_pips : InpKhoangMoPip;
                  PrintFormat("[DCA] Step=%d pips | AvgEntry=%.5f | BasketTP=%.5f",
                              dca_step_display, avg_entry, basket_tp);

                  CloseAndResolveChain(i, "TP");
                  continue;
               }
         }
         else
         {
            // --- ORIGINAL LOGIC (fallback when Dynamic TP disabled) ---
            double working_balance = (G_Pairs[i].locked_balance > 0) ? G_Pairs[i].locked_balance : real_balance;
            double base_tp_usd = CalculateAutoTP(sym, working_balance);

            // USE SYSTEM-LEVEL debt (AUTHORITATIVE)
            double current_debt = GetSystemDebt(i);

            double total_target = base_tp_usd + current_debt;

            if(pnl >= total_target)
            {
               PrintFormat("[%s] >>> TAKE PROFIT: $%.2f (Target $%.2f). Closing...", sym, pnl, total_target);
               CloseAndResolveChain(i, "TP");
               continue;
            }
         }

         ApplySmartTrimming(i);
         ManageTrendDCA_Multi(i, count, m_type, tick);
      }
      else
      {
         // === DUAL ENTRY ENGINE — SIGNAL MANAGER ===
         if(InpAutoSignalTrading && allow_new_entry && G_Pairs[i].enabled)
         {
            int ct_signal = 0; // Counter-Trend signal
            int tf_signal = 0; // Trend-Following signal
            
            // --- Engine 1: Counter-Trend ---
            if(InpEnableCounterTrend && InpUseReversalEngine)
            {
               ct_signal = CheckCounterTrendSignal(i);
            }
            
            // --- Engine 2: Trend-Following ---
            if(InpEnableTrendFollowing)
            {
               tf_signal = CheckTrendFollowingSignal(i);
            }
            
            // --- SIGNAL MANAGER: Conflict Resolution ---
            int final_signal = 0;
            string entry_mode = "";
            
            if(ct_signal != 0 && tf_signal != 0)
            {
               // Both engines have signals
               if(ct_signal == tf_signal)
               {
                  // Same direction = strong confirmation
                  final_signal = ct_signal;
                  entry_mode = "DUAL";
                  PrintFormat("[%s] >>> DUAL CONFIRMATION: CT=%s + FT=%s",
                              sym, (ct_signal == 1 ? "BUY" : "SELL"),
                              (tf_signal == 1 ? "BUY" : "SELL"));
               }
               else
               {
                  // Opposite directions = CONFLICT → DO NOT ENTER
                  final_signal = 0;
                  PrintFormat("[%s] >>> ENTRY CONFLICT: CT=%s vs FT=%s → NO ENTRY",
                              sym, (ct_signal == 1 ? "BUY" : "SELL"),
                              (tf_signal == 1 ? "BUY" : "SELL"));
               }
            }
            else if(ct_signal != 0)
            {
               final_signal = ct_signal;
               entry_mode = "CT";
            }
            else if(tf_signal != 0)
            {
               final_signal = tf_signal;
               entry_mode = "FT";
            }
            
            // --- OPEN MASTER ORDER ---
            if(final_signal != 0)
            {
               if(final_signal == 1  && !InpAllowBuy) { /* skip */ }
               else if(final_signal == -1 && !InpAllowSell) { /* skip */ }
               else
               {
                  OpenMasterTrade_Multi(i, final_signal, entry_mode);
               }
            }
         }

      }
   }

   trade.SetExpertMagicNumber(0);
}

//+------------------------------------------------------------------+
//| QUẢN LÝ RÚT TIỀN TRONG TESTER                                    |
//+------------------------------------------------------------------+
void ManageTesterWithdrawal()
{
   if(!MQLInfoInteger(MQL_TESTER)) return; // Chỉ chạy trong Tester
   if(!InpTesterWithdrawalEnabled) return;

   // Vòng lặp rút liên tục cho đến khi balance < base + threshold
   while(true)
   {
       double current_balance = AccountInfoDouble(ACCOUNT_BALANCE);
       double excess_balance = current_balance - InpTesterBaseBalance;

       // Nếu phần dư chưa đạt ngưỡng → dừng
       if(excess_balance < InpTesterWithdrawThreshold) break;

       // Xác định số tiền rút mỗi lần
       double amount_to_withdraw = InpTesterWithdrawAmount;
       if(amount_to_withdraw <= 0 || amount_to_withdraw > excess_balance)
           amount_to_withdraw = excess_balance;

       PrintFormat("[TESTER WITHDRAWAL] Balance=%.2f, Excess=%.2f (Nguong %.2f). Rut %.2f...", 
           current_balance, excess_balance, InpTesterWithdrawThreshold, amount_to_withdraw);

       if(TesterWithdrawal(amount_to_withdraw))
       {
           PrintFormat("[TESTER WITHDRAWAL] >>> RUT THANH CONG %.2f. Balance: %.2f -> %.2f <<<", 
               amount_to_withdraw, current_balance, AccountInfoDouble(ACCOUNT_BALANCE));
       }
       else
       {
           PrintFormat("[TESTER WITHDRAWAL] Rut that bai. Kiem tra lai.");
           break;
       }

       // Nếu đã rút toàn bộ phần dư → thoát
       if(amount_to_withdraw >= excess_balance) break;
   }
}
//+------------------------------------------------------------------+
