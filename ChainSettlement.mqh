#ifndef YOOGI_CHAIN_SETTLEMENT_MQH
#define YOOGI_CHAIN_SETTLEMENT_MQH

struct ChainPositionDeals
{
   long position_id;
   double volume_in;
   double volume_out;
};

bool HasWorkingChainOrder(const string sym, ulong chain_id)
{
   for(int i = OrdersTotal() - 1; i >= 0; i--)
   {
      if(OrderGetTicket(i) != 0 && OrderGetString(ORDER_SYMBOL) == sym
         && (ulong)OrderGetInteger(ORDER_MAGIC) == chain_id)
         return true;
   }
   return false;
}

int ChainCloseReasonCode(const string reason)
{
   if(reason == "MAX_DCA") return 1;
   if(reason == "TP") return 2;
   if(reason == "RUNNER") return 3;
   if(reason == "BREAK_EVEN") return 4;
   if(reason == "RUNNER_TP2") return 5;
   return 0;
}

string ChainCloseReason(int code)
{
   switch(code)
   {
      case 1: return "MAX_DCA";
      case 2: return "TP";
      case 3: return "RUNNER";
      case 4: return "BREAK_EVEN";
      case 5: return "RUNNER_TP2";
   }
   return "BROKER_CLOSE";
}

string PendingCloseKey(const string sym, ulong chain_id)
{
   return "Yoogi_PendingReason_" + sym + "_" + IntegerToString(chain_id);
}

bool ReadClosedChainDeals(const string sym, ulong chain_id, int expected_positions,
                          int &position_count, int &first_seq, int &last_seq, double &net, bool &broker_tp)
{
   if(!HistorySelect(0, TimeCurrent() + 86400)) return false;
   int deals = HistoryDealsTotal();
   ChainPositionDeals positions[];
   for(int i = 0; i < deals; i++)
   {
      ulong deal = HistoryDealGetTicket(i);
      if(deal == 0 || HistoryDealGetString(deal, DEAL_SYMBOL) != sym
         || (ulong)HistoryDealGetInteger(deal, DEAL_MAGIC) != chain_id
         || HistoryDealGetInteger(deal, DEAL_ENTRY) != DEAL_ENTRY_IN) continue;

      long position_id = HistoryDealGetInteger(deal, DEAL_POSITION_ID);
      double volume = HistoryDealGetDouble(deal, DEAL_VOLUME);
      if(position_id <= 0 || volume <= 0.0) continue;
      int pos_idx = 0;
      while(pos_idx < position_count && positions[pos_idx].position_id != position_id) pos_idx++;
      if(pos_idx == position_count)
      {
         if(ArrayResize(positions, position_count + 1) != position_count + 1) return false;
         positions[pos_idx].position_id = position_id;
         positions[pos_idx].volume_in = 0.0;
         positions[pos_idx].volume_out = 0.0;
         position_count++;
      }
      positions[pos_idx].volume_in += volume;
      int seq = ExtractDCASeqFromComment(HistoryDealGetString(deal, DEAL_COMMENT));
      if(seq > 0)
      {
         if(first_seq <= 0 || seq < first_seq) first_seq = seq;
         if(seq > last_seq) last_seq = seq;
      }
   }
   if(position_count == 0 || position_count < expected_positions) return false;

   // Dùng POSITION_IDENTIFIER để nhận deal đóng tay/SL của vị thế thuộc EA, kể cả magic đóng là 0.
   for(int i = 0; i < deals; i++)
   {
      ulong deal = HistoryDealGetTicket(i);
      if(deal == 0) continue;
      long position_id = HistoryDealGetInteger(deal, DEAL_POSITION_ID);
      int pos_idx = 0;
      while(pos_idx < position_count && positions[pos_idx].position_id != position_id) pos_idx++;
      if(pos_idx == position_count) continue;

      long entry = HistoryDealGetInteger(deal, DEAL_ENTRY);
      if(entry == DEAL_ENTRY_OUT || entry == DEAL_ENTRY_OUT_BY)
      {
         positions[pos_idx].volume_out += HistoryDealGetDouble(deal, DEAL_VOLUME);
         if(HistoryDealGetInteger(deal, DEAL_REASON) == DEAL_REASON_TP) broker_tp = true;
      }
      net += NetDealProfit(deal);
   }

   for(int i = 0; i < position_count; i++)
      if(MathAbs(positions[i].volume_in - positions[i].volume_out) > 0.00000001) return false;
   return MathIsValidNumber(net);
}

void CalculateClosedChainRecovery(const RecoverySnapshot &before, const string reason, double net,
                                  double credited, int position_count, int first_seq, int last_seq,
                                  RecoverySnapshot &after)
{
   after = before;
   after.sequence = MathMax(before.sequence, last_seq);
   bool target_exit = (reason == "TP" || reason == "RUNNER" || reason == "BREAK_EVEN" || reason == "RUNNER_TP2");
   if(net < -0.00001)
   {
      after.debt = before.debt - net;
      after.level++;
      after.partial_recovery = false;
   }
   else if(net > 0.00001 && before.debt > 0.001)
   {
      bool full_target = target_exit || before.partial_recovery || credited > 0.0 || position_count > 2;
      double target = full_target ? before.debt : before.debt * 0.5;
      after.debt = before.debt - MathMin(target, net);
      if(after.debt > 0.00001)
      {
         after.sequence = MathMax(0, first_seq - 1);
         after.partial_recovery = true;
      }
      else
      {
         after.debt = 0.0;
         after.level = 0;
         after.sequence = 0;
         after.partial_recovery = false;
      }
   }
   else if(target_exit && before.debt <= 0.001)
   {
      after.debt = 0.0;
      after.level = 0;
      after.sequence = 0;
      after.partial_recovery = false;
   }
}

bool FinishClosedChain(int idx, ulong chain_id, const string resolved_key)
{
   string sym = G_Pairs[idx].symbol;
   string suffix = sym + "_" + IntegerToString(chain_id);
   string settlement_key = "Yoogi_FinalRecovery_" + suffix;
   if(YoogiStateGet(resolved_key) == 2.0) // Kết quả đã lưu, có thể áp dụng lại sau gián đoạn.
   {
      RecoverySnapshot after;
      if(!LoadRecoverySnapshot(settlement_key, after) || !ApplyRecoverySnapshot(idx, after)
         || YoogiStateSet(resolved_key, 1.0) == 0) return false;
      if(!MQLInfoInteger(MQL_TESTER)) GlobalVariablesFlush();
   }

   // Chỉ xóa active chain khi nợ cuối cùng đã được ghi.
   ClearChainState_Multi(idx);
   ResetTradeProfile(idx);
   YoogiStateDel(PendingCloseKey(sym, chain_id));
   DeleteRecoverySnapshot(settlement_key);
   string credit_key = "Yoogi_FT_Credit_" + suffix;
   YoogiStateDel(credit_key);
   DeleteRecoverySnapshot(credit_key);
   return true;
}

bool ResolveClosedChainFromHistory(int idx, ulong chain_id)
{
   if(chain_id == 0 || G_Pairs[idx].active_chain_id != chain_id) return false;
   string sym = G_Pairs[idx].symbol;
   if(CountOrdersInChain(sym, chain_id) > 0 || HasWorkingChainOrder(sym, chain_id)) return false;

   string suffix = sym + "_" + IntegerToString(chain_id);
   string resolved_key = "Yoogi_Resolved_" + suffix;
   if(YoogiStateCheck(resolved_key)) return FinishClosedChain(idx, chain_id, resolved_key);

   static datetime last_check[TOTAL_PAIRS];
   static ulong last_chain[TOTAL_PAIRS];
   datetime now = TimeCurrent();
   if(last_chain[idx] == chain_id && now - last_check[idx] < 2) return false;
   last_chain[idx] = chain_id;
   last_check[idx] = now;

   int expected_positions = MathMax(G_Pairs[idx].chain_position_count, (int)YoogiStateGet(GetVarName_Step(sym, chain_id)));
   int position_count = 0, first_seq = 0, last_seq = 0;
   double net = 0.0;
   bool broker_tp = false;
   if(!ReadClosedChainDeals(sym, chain_id, expected_positions, position_count, first_seq, last_seq, net, broker_tp))
   {
      static datetime last_warning[TOTAL_PAIRS];
      if(now - last_warning[idx] >= 30)
      {
         PrintFormat("[%s] [CHAIN SETTLEMENT WAIT] CHAIN_ID=%I64u: chờ đủ deal mở và đóng. Tạm khóa mở chuỗi mới.",
                     sym, chain_id);
         last_warning[idx] = now;
      }
      return false;
   }

   int pending_code = (int)YoogiStateGet(PendingCloseKey(sym, chain_id));
   string reason = pending_code > 0 ? ChainCloseReason(pending_code) : (broker_tp ? "TP" : "BROKER_CLOSE");
   string strategy = DetectChainStrategy(idx, chain_id);
   if(first_seq <= 0) first_seq = (int)YoogiStateGet(GetVarName_StartSeq(sym, chain_id));
   last_seq = MathMax(last_seq, (int)YoogiStateGet(GetVarName_EndSeq(sym, chain_id)));

   RecoverySnapshot before;
   ReadCurrentRecovery(idx, before);
   string credit_key = "Yoogi_FT_Credit_" + suffix;
   double credited = YoogiStateGet(credit_key);
   if(credited > 0.0)
   {
      if(!LoadRecoverySnapshot(credit_key, before)) return false;
   }
   else if(before.debt > 0.001 && before.partial_recovery
           && YoogiStateGet("Yoogi_FT_PartClosed_" + suffix) > 0.5)
   {
      // Bản cũ không lưu khoản đã trừ. Nếu nợ vẫn dương thì lãi partial đã được trừ hết.
      credited = MathMax(0.0, YoogiStateGet("Yoogi_FT_PartProfit_" + suffix));
      before.debt += credited;
   }

   last_seq = MathMax(last_seq, before.sequence);
   if(first_seq <= 0) first_seq = MathMax(1, last_seq - position_count + 1);
   RecoverySnapshot after;
   CalculateClosedChainRecovery(before, reason, net, credited, position_count, first_seq, last_seq, after);

   // Ghi kết quả tuyệt đối trước khi hạch toán để xử lý lại mà không tính nợ hai lần.
   if(!SaveRecoverySnapshot("Yoogi_FinalRecovery_" + suffix, after)
      || YoogiStateSet(resolved_key, 2.0) == 0) return false;
   if(!MQLInfoInteger(MQL_TESTER)) GlobalVariablesFlush();
   if(!FinishClosedChain(idx, chain_id, resolved_key)) return false;

   string event_name = net < -0.00001 ? "DEBT-ADD" : (before.debt > 0.001 ? "RECOVERY CHAIN CLOSED"
                                                                       : (pending_code >= 2 || broker_tp ? "NORMAL-EXIT" : "CHAIN-CLOSE-PROFIT"));
   PrintFormat("[%s]\nSYMBOL=%s\nSTRATEGY=%s\nCHAIN_ID=%I64u\nREASON=%s\nDCA_FROM=%d\nDCA_TO=%d\nCHAIN_RESULT=%.2f\nPARTIAL_CREDIT=%.2f\nDEBT_BEFORE=%.2f\nDEBT_AFTER=%.2f\nDCA_SEQUENCE=%d",
               event_name, sym, strategy, chain_id, reason, first_seq, last_seq, net, credited, before.debt, after.debt, after.sequence);
   return true;
}

void ContinueChainClosure(int idx, ulong chain_id)
{
   string sym = G_Pairs[idx].symbol;
   if(CountOrdersInChain(sym, chain_id) == 0)
   {
      ResolveClosedChainFromHistory(idx, chain_id);
      return;
   }

   static ulong last_chain[TOTAL_PAIRS];
   static datetime last_attempt[TOTAL_PAIRS];
   datetime now = TimeCurrent();
   if(last_chain[idx] == chain_id && now - last_attempt[idx] < 2) return;
   if(HasWorkingChainOrder(sym, chain_id)) return;
   MqlTick tick;
   if(!ReadYoogiQuote(sym, tick)) return;

   last_chain[idx] = chain_id;
   last_attempt[idx] = now;
   trade.SetExpertMagicNumber(chain_id);
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong ticket = PositionGetTicket(i);
      if(ticket == 0 || PositionGetString(POSITION_SYMBOL) != sym
         || (ulong)PositionGetInteger(POSITION_MAGIC) != chain_id) continue;

      bool sent = trade.PositionClose(ticket);
      uint retcode = trade.ResultRetcode();
      if(!sent || (retcode != TRADE_RETCODE_DONE && retcode != TRADE_RETCODE_DONE_PARTIAL))
         PrintFormat("[%s] [CHAIN CLOSE PENDING] CHAIN_ID=%I64u TICKET=%I64u RETCODE=%u (%s)",
                     sym, chain_id, ticket, retcode, trade.ResultRetcodeDescription());
   }

   if(CountOrdersInChain(sym, chain_id) == 0)
      ResolveClosedChainFromHistory(idx, chain_id);
}

void CloseAndResolveChain(int idx, string reason)
{
   string sym = G_Pairs[idx].symbol;
   ulong chain_id = G_Pairs[idx].active_chain_id;
   if(chain_id == 0) return;

   string pending_key = PendingCloseKey(sym, chain_id);
   if(!YoogiStateCheck(pending_key))
   {
      if(YoogiStateSet(pending_key, ChainCloseReasonCode(reason)) == 0)
         PrintFormat("[%s] [CHAIN CLOSE] Không lưu được lý do đóng rổ %I64u.", sym, chain_id);
      if(!MQLInfoInteger(MQL_TESTER)) GlobalVariablesFlush();
   }
   ContinueChainClosure(idx, chain_id);
}

#endif
