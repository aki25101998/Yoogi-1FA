#ifndef YOOGI_STATE_PERSISTENCE_MQH
#define YOOGI_STATE_PERSISTENCE_MQH

string g_yoogi_state_prefix;

// FNV-1a 64-bit tạo định danh ngắn cho khóa GlobalVariable (tối đa 63 ký tự).
ulong YoogiStateHash(const string value)
{
   ulong hash = 14695981039346656037ULL;
   for(int i = 0; i < StringLen(value); i++)
   {
      ushort code = StringGetCharacter(value, i);
      hash = (hash ^ (code & 0xff)) * 1099511628211ULL;
      hash = (hash ^ (code >> 8)) * 1099511628211ULL;
   }
   return hash;
}

string YoogiStateKey(const string legacy_key)
{
   string key = g_yoogi_state_prefix + StringSubstr(legacy_key, 6); // Bỏ tiền tố Yoogi_
   if(StringLen(key) <= 63) return key;
   return g_yoogi_state_prefix + "~" + StringFormat("%016I64X", YoogiStateHash(legacy_key));
}

bool YoogiStateCheck(const string key) { return GlobalVariableCheck(YoogiStateKey(key)); }
double YoogiStateGet(const string key) { return GlobalVariableGet(YoogiStateKey(key)); }
datetime YoogiStateSet(const string key, double value) { return GlobalVariableSet(YoogiStateKey(key), value); }
bool YoogiStateDel(const string key) { return GlobalVariableDel(YoogiStateKey(key)); }

bool HasLegacyRecoveryState()
{
   string prefixes[] = {"Yoogi_ActiveChainID_", "Yoogi_SystemDebt_", "Yoogi_CT_Debt_", "Yoogi_FT_Debt_", "Yoogi_DUAL_Debt_"};
   for(int i = GlobalVariablesTotal() - 1; i >= 0; i--)
   {
      string key = GlobalVariableName(i);
      for(int p = 0; p < ArraySize(prefixes); p++)
      {
         if(StringFind(key, prefixes[p]) == 0 && GlobalVariableGet(key) > 0.0)
            return true;
      }
   }
   return false;
}

bool CopyLegacyYoogiState()
{
   // Lấy danh sách trước khi tạo khóa mới để thứ tự duyệt không bị thay đổi.
   int total = GlobalVariablesTotal();
   string legacy_keys[];
   if(ArrayResize(legacy_keys, total) != total) return false;
   int count = 0;
   for(int i = 0; i < total; i++)
   {
      string key = GlobalVariableName(i);
      if(StringFind(key, "Yoogi_") == 0) legacy_keys[count++] = key;
   }

   for(int i = 0; i < count; i++)
   {
      string key = legacy_keys[i];
      if(YoogiStateCheck(key)) continue; // Cho phép chạy tiếp sau lỗi mà không ghi đè dữ liệu đã chuyển.
      double value = 0.0;
      if(!GlobalVariableGet(key, value) || YoogiStateSet(key, value) == 0) return false;
   }
   return true;
}

bool InitYoogiState()
{
   long login = AccountInfoInteger(ACCOUNT_LOGIN);
   string server = AccountInfoString(ACCOUNT_SERVER);
   ulong scope = YoogiStateHash(server + "\n" + IntegerToString(login));
   g_yoogi_state_prefix = "Yoogi2_" + StringFormat("%016I64X", scope) + "_";
   if(MQLInfoInteger(MQL_TESTER)) return true;
   if(login <= 0 || server == "")
   {
      Print("[YOOGI STATE] Cannot identify the account and trade server for Recovery storage.");
      return false;
   }
   string ready_key = "Yoogi_StateReady";
   if(YoogiStateCheck(ready_key)) return true;

   string owner_key = "Yoogi2_LegacyOwner";
   // GlobalVariable lưu double. Giữ định danh chủ trong miền số nguyên biểu diễn chính xác.
   double account_owner = (double)((scope & 4503599627370495ULL) + 1);
   double owner = 0.0;
   GlobalVariableGet(owner_key, owner);
   if(owner != 0.0 && owner != account_owner) return YoogiStateSet(ready_key, 1.0) != 0;
   if(owner == 0.0 && InpLegacyStateAccount != login)
   {
      if(InpLegacyStateAccount == -1 || !HasLegacyRecoveryState()) return YoogiStateSet(ready_key, 1.0) != 0;
      Print("[YOOGI STATE] Legacy Recovery data needs an owner. Set InpLegacyStateAccount to the owning account login, or -1 to use only this account's scoped state.");
      return false;
   }

   string lock_key = "Yoogi2_LegacyImportLock";
   GlobalVariableTemp(lock_key);
   if(!GlobalVariableSetOnCondition(lock_key, 1.0, 0.0))
   {
      Print("[YOOGI STATE] Another instance is importing the legacy Recovery state. Reattach after it finishes.");
      return false;
   }

   owner = 0.0;
   GlobalVariableGet(owner_key, owner);
   bool ready = YoogiStateCheck(ready_key);
   if(!ready && owner != 0.0 && owner != account_owner)
      ready = YoogiStateSet(ready_key, 1.0) != 0;
   if(!ready && (owner == account_owner || (owner == 0.0 && GlobalVariableSet(owner_key, account_owner) != 0)))
   {
      GlobalVariablesFlush(); // Ghi chủ sở hữu trước khi bắt đầu sao chép.
      ready = CopyLegacyYoogiState() && YoogiStateSet(ready_key, 1.0) != 0;
      GlobalVariablesFlush();
      Print(ready ? "[YOOGI STATE] Legacy Recovery data imported for this account."
                  : "[YOOGI STATE] Legacy import incomplete. Reattach to resume the import.");
   }
   GlobalVariableSetOnCondition(lock_key, 0.0, 1.0);
   return ready;
}

#endif
