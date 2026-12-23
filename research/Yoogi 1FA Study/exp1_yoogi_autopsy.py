import os, time
import numpy as np
import pandas as pd

DATA_DIR = r"D:\Yoogi Backtest\FX28-20261220\m15"
OUT_DIR = r"D:\Project\yoogi 1fa\research\Yoogi 1FA Study"
os.makedirs(OUT_DIR, exist_ok=True)

YOOGI5 = ["EURUSDm", "AUDUSDm", "USDCADm", "EURGBPm", "NZDUSDm"]
SPLIT_TS = pd.Timestamp("2021-01-01", tz="UTC")


def load_m15(sym):
    df = pd.read_parquet(os.path.join(DATA_DIR, f"{sym}.parquet"))
    ts = pd.to_datetime(df["m15"].values * 900, unit="s", utc=True)
    df.index = ts
    for col in ["bo", "bh", "bl", "bc", "ao", "ah", "al", "ac", "sp_close", "sp_mean"]:
        df[col] = df[col].astype(np.float64)
    # Remove any bad rows
    df = df[(df["bc"] > 0) & (df["ac"] >= df["bc"])]
    return df


def resample_tf(df_m15, rule):
    agg = {
        "bo": "first", "bh": "max", "bl": "min", "bc": "last",
        "ao": "first", "ah": "max", "al": "min", "ac": "last",
        "sp_close": "last", "sp_mean": "mean", "n": "sum",
    }
    res = df_m15.resample(rule, label="left", closed="left").agg(agg).dropna(subset=["bc"])
    return res


def calc_ema(arr, period):
    return pd.Series(arr).ewm(span=period, adjust=False).mean().values


def calc_atr(h, l, c, period=14):
    prev_c = np.roll(c, 1)
    prev_c[0] = c[0]
    tr = np.maximum(h - l, np.maximum(np.abs(h - prev_c), np.abs(l - prev_c)))
    return pd.Series(tr).ewm(alpha=1.0 / period, adjust=False).mean().values


def calc_cci_close(c, period=20):
    s = pd.Series(c)
    ma = s.rolling(period).mean()
    md = s.rolling(period).apply(lambda x: np.mean(np.abs(x - np.mean(x))), raw=True)
    cci = (s - ma) / (0.015 * md.replace(0, np.nan))
    return cci.fillna(0.0).values


def calc_range_filter(c, p1=27, m1=1.5, p2=55, m2=2.6):
    n = len(c)
    s = pd.Series(c)
    ad = s.diff().abs().fillna(0.0)
    def smooth_rng(p, mult):
        e1 = ad.ewm(span=p, adjust=False).mean()
        e2 = e1.ewm(span=2 * p - 1, adjust=False).mean()
        return (e2 * mult).values
    sr = 0.5 * (smooth_rng(p1, m1) + smooth_rng(p2, m2))
    filt = np.empty(n, dtype=np.float64)
    filt[0] = c[0]
    up = np.zeros(n, dtype=np.int32)
    dn = np.zeros(n, dtype=np.int32)
    last_cond = np.zeros(n, dtype=np.int8)
    for i in range(1, n):
        r = sr[i]
        prev = filt[i - 1]
        px = c[i]
        if px > prev:
            nf = prev if (px - r < prev) else (px - r)
        else:
            nf = prev if (px + r > prev) else (px + r)
        filt[i] = nf
        if nf > prev:
            up[i] = up[i - 1] + 1
            dn[i] = 0
        elif nf < prev:
            dn[i] = dn[i - 1] + 1
            up[i] = 0
        else:
            up[i] = up[i - 1]
            dn[i] = dn[i - 1]
        if px > nf and up[i] > 0:
            last_cond[i] = 1
        elif px < nf and dn[i] > 0:
            last_cond[i] = -1
        else:
            last_cond[i] = last_cond[i - 1]
    prev_lc = np.roll(last_cond, 1)
    prev_lc[0] = 0
    bull_flip = (c > filt) & (up > 0) & (prev_lc == -1)
    bear_flip = (c < filt) & (dn > 0) & (prev_lc == 1)
    return filt, last_cond, bull_flip, bear_flip


def calc_cci_trap_and_base(c, cci):
    n = len(c)
    _, last_cond, bull_flip, bear_flip = calc_range_filter(c)
    ready_buy = False
    ready_sell = False
    cci_buy_cross = np.zeros(n, dtype=bool)
    cci_sell_cross = np.zeros(n, dtype=bool)
    base_sig = np.zeros(n, dtype=np.int8)
    for i in range(1, n):
        if cci[i - 1] <= -100 and cci[i] > -100:
            ready_buy = True
            ready_sell = False
            cci_buy_cross[i] = True
        if cci[i - 1] >= 100 and cci[i] < 100:
            ready_sell = True
            ready_buy = False
            cci_sell_cross[i] = True
        if ready_buy and bull_flip[i]:
            base_sig[i] = 1
            ready_buy = False
        elif ready_sell and bear_flip[i]:
            base_sig[i] = -1
            ready_sell = False
    return base_sig, cci_buy_cross, cci_sell_cross, bull_flip, bear_flip, last_cond


def swing_highs_lows(h, l, left=2, right=2):
    n = len(h)
    sh = np.zeros(n, dtype=bool)
    sl = np.zeros(n, dtype=bool)
    for i in range(left, n - right):
        hi = h[i]
        lo = l[i]
        ok_h = True
        ok_l = True
        for j in range(1, left + 1):
            if hi <= h[i - j]: ok_h = False
            if lo >= l[i - j]: ok_l = False
        for j in range(1, right + 1):
            if hi < h[i + j]: ok_h = False
            if lo > l[i + j]: ok_l = False
        sh[i] = ok_h
        sl[i] = ok_l
    # Shift by `right` so confirmation is strictly CAUSAL at bar i+right
    sh_c = np.zeros(n, dtype=bool)
    sl_c = np.zeros(n, dtype=bool)
    sh_val = np.full(n, np.nan)
    sl_val = np.full(n, np.nan)
    for i in range(left, n - right):
        k = i + right
        if sh[i]:
            sh_c[k] = True
            sh_val[k] = h[i]
        if sl[i]:
            sl_c[k] = True
            sl_val[k] = l[i]
    last_sh = pd.Series(sh_val).ffill().values
    last_sl = pd.Series(sl_val).ffill().values
    return last_sh, last_sl, sh_c, sl_c


def build_signals_on_tf(df):
    o = df["bo"].values
    h = df["bh"].values
    l = df["bl"].values
    c = df["bc"].values
    n = len(df)
    ema20 = calc_ema(c, 20)
    ema50 = calc_ema(c, 50)
    atr = calc_atr(h, l, c, 14)
    cci = calc_cci_close(c, 20)
    base_sig, cci_bx, cci_sx, rf_bull, rf_bear, rf_dir = calc_cci_trap_and_base(c, cci)
    last_sh, last_sl, _, _ = swing_highs_lows(h, l, 2, 2)
    # Previous swing level (before bar i)
    prev_sh = np.roll(last_sh, 1); prev_sh[0] = np.nan
    prev_sl = np.roll(last_sl, 1); prev_sl[0] = np.nan

    rng = np.maximum(h - l, 1e-12)
    body = np.abs(c - o)
    lower_wick = np.minimum(o, c) - l
    upper_wick = h - np.maximum(o, c)
    cpos_bull = (c - l) / rng
    cpos_bear = (h - c) / rng

    # 1. Pure CCI Trap (±100 cross back)
    sig_cci_trap = np.where(cci_bx, 1, np.where(cci_sx, -1, 0)).astype(np.int8)
    # 2. Pure Range Filter Flip
    sig_rf_flip = np.where(rf_bull, 1, np.where(rf_bear, -1, 0)).astype(np.int8)
    # 3. Yoogi Base (CCI Trap + RF Flip)
    sig_base = base_sig

    # 4. Extension from EMA50 (fade = CT)
    ext = np.abs(c - ema50) / np.maximum(atr, 1e-12)
    ext_buy = (c < ema50) & (ext >= 1.5)
    ext_sell = (c > ema50) & (ext >= 1.5)
    # First bar entering extension >= 1.5 ATR
    ext_b_ev = ext_buy & ~np.roll(ext_buy, 1); ext_b_ev[0] = False
    ext_s_ev = ext_sell & ~np.roll(ext_sell, 1); ext_s_ev[0] = False
    sig_ext15_fade = np.where(ext_b_ev, 1, np.where(ext_s_ev, -1, 0)).astype(np.int8)

    ext2_buy = (c < ema50) & (ext >= 2.0)
    ext2_sell = (c > ema50) & (ext >= 2.0)
    ext2_b_ev = ext2_buy & ~np.roll(ext2_buy, 1); ext2_b_ev[0] = False
    ext2_s_ev = ext2_sell & ~np.roll(ext2_sell, 1); ext2_s_ev[0] = False
    sig_ext20_fade = np.where(ext2_b_ev, 1, np.where(ext2_s_ev, -1, 0)).astype(np.int8)

    # 5. Candle Rejection (Yoogi B2)
    rej_b = (lower_wick >= 0.5 * atr) & (cpos_bull >= 0.6) & (lower_wick > body)
    rej_s = (upper_wick >= 0.5 * atr) & (cpos_bear >= 0.6) & (upper_wick > body)
    sig_rej_all = np.where(rej_b, 1, np.where(rej_s, -1, 0)).astype(np.int8)
    sig_rej_ext = np.where(rej_b & (c < ema50) & (ext >= 1.0), 1,
                           np.where(rej_s & (c > ema50) & (ext >= 1.0), -1, 0)).astype(np.int8)

    # 6. Liquidity Sweep (Yoogi C1: break prev swing by 0.1 ATR & close back)
    swp_b = np.isfinite(prev_sl) & (l <= prev_sl - 0.1 * atr) & (c > prev_sl)
    swp_s = np.isfinite(prev_sh) & (h >= prev_sh + 0.1 * atr) & (c < prev_sh)
    sig_sweep_all = np.where(swp_b, 1, np.where(swp_s, -1, 0)).astype(np.int8)
    sig_sweep_ext = np.where(swp_b & (c < ema50) & (ext >= 1.0), 1,
                             np.where(swp_s & (c > ema50) & (ext >= 1.0), -1, 0)).astype(np.int8)

    # 7. Displacement (Yoogi C2: body >= 0.8 ATR & closePos >= 0.7)
    dsp_b = (c > o) & (body >= 0.8 * atr) & (cpos_bull >= 0.7)
    dsp_s = (c < o) & (body >= 0.8 * atr) & (cpos_bear >= 0.7)
    sig_disp_all = np.where(dsp_b, 1, np.where(dsp_s, -1, 0)).astype(np.int8)

    # 8. Yoogi CT Combo (Ext >= 1.0 + [Rej or Sweep or FailedCont] within same bar / last 5 bars + Disp/MSS)
    prev_h = np.roll(h, 1); prev_h[0] = h[0]
    prev_l = np.roll(l, 1); prev_l[0] = l[0]
    prev_c = np.roll(c, 1); prev_c[0] = c[0]
    fc_b = (l < prev_l) & (c > prev_l) & (c > prev_c)
    fc_s = (h > prev_h) & (c < prev_h) & (c < prev_c)
    mss_b = np.isfinite(prev_sh) & (c > prev_sh + 0.2 * atr) & (prev_c <= prev_sh + 0.2 * atr)
    mss_s = np.isfinite(prev_sl) & (c < prev_sl - 0.2 * atr) & (prev_c >= prev_sl - 0.2 * atr)
    # Rolling recent 10 bars confirmation
    swp_b_rec = pd.Series(swp_b).rolling(10).max().fillna(0).values > 0
    swp_s_rec = pd.Series(swp_s).rolling(10).max().fillna(0).values > 0
    dsp_b_rec = pd.Series(dsp_b).rolling(5).max().fillna(0).values > 0
    dsp_s_rec = pd.Series(dsp_s).rolling(5).max().fillna(0).values > 0
    exh_b_rec = pd.Series(rej_b | fc_b).rolling(10).max().fillna(0).values > 0
    exh_s_rec = pd.Series(rej_s | fc_s).rolling(10).max().fillna(0).values > 0
    # CT location: ext >= 1.0 and opposite side of EMA (or not fighting strong trend)
    ct_b_loc = (c < ema50) & (ext >= 1.0) & (ema20 <= ema50)
    ct_s_loc = (c > ema50) & (ext >= 1.0) & (ema20 >= ema50)
    ct_b = ct_b_loc & exh_b_rec & swp_b_rec & dsp_b_rec & mss_b
    ct_s = ct_s_loc & exh_s_rec & swp_s_rec & dsp_s_rec & mss_s
    sig_ct_v2 = np.where(ct_b, 1, np.where(ct_s, -1, 0)).astype(np.int8)

    # 9. Yoogi TF Core (Trend + Pullback + Sweep/Disp/MSS)
    ema50_prev5 = np.roll(ema50, 5); ema50_prev5[:5] = ema50[:5]
    trend_b = (ema20 > ema50) & (ema50 > ema50_prev5) & (c > ema50)
    trend_s = (ema20 < ema50) & (ema50 < ema50_prev5) & (c < ema50)
    # Pullback: recent low dipped near/below EMA20 within last 10 bars, now breaking back above prev swing/disp
    pb_b = pd.Series(l <= ema20).rolling(10).max().fillna(0).values > 0
    pb_s = pd.Series(h >= ema20).rolling(10).max().fillna(0).values > 0
    tf_b = trend_b & pb_b & (rf_bull | mss_b)
    tf_s = trend_s & pb_s & (rf_bear | mss_s)
    sig_tf_pb = np.where(tf_b, 1, np.where(tf_s, -1, 0)).astype(np.int8)

    # 10. Simple EMA20/50 trend-pullback touch (earlier entry, no chase)
    pb_touch_b = (ema20 > ema50) & (ema50 > ema50_prev5) & (l <= ema20) & (c > ema20) & (prev_c > ema20)
    pb_touch_s = (ema20 < ema50) & (ema50 < ema50_prev5) & (h >= ema20) & (c < ema20) & (prev_c < ema20)
    sig_tf_touch = np.where(pb_touch_b, 1, np.where(pb_touch_s, -1, 0)).astype(np.int8)

    # 11. Breakout of 20-bar high/low (MSS trend follow without fade)
    sig_mss_all = np.where(mss_b, 1, np.where(mss_s, -1, 0)).astype(np.int8)

    return {
        "YoogiBase_CCITrap_RF": sig_base,
        "CCI_Trap_20": sig_cci_trap,
        "RF_Flip_27_55": sig_rf_flip,
        "CT_Ext15_Fade": sig_ext15_fade,
        "CT_Ext20_Fade": sig_ext20_fade,
        "CT_Rejection_All": sig_rej_all,
        "CT_Rejection_Ext1": sig_rej_ext,
        "CT_Sweep_All": sig_sweep_all,
        "CT_Sweep_Ext1": sig_sweep_ext,
        "Displacement_08ATR": sig_disp_all,
        "CT_V2_Combo": sig_ct_v2,
        "TF_Trend_PB_MSS_RF": sig_tf_pb,
        "TF_EMA20_Touch": sig_tf_touch,
        "MSS_Break_02ATR": sig_mss_all,
    }


def eval_forward_returns(df, sig, horizons_bars):
    # Signal observed at close of bar i -> enter at open of bar i+1
    # BUY: enter at ao[i+1], exit at bc[i+1+h]
    # SELL: enter at bo[i+1], exit at ac[i+1+h]
    n = len(df)
    idx = np.where(sig != 0)[0]
    idx = idx[idx + 1 < n]
    if len(idx) == 0:
        return {}
    entry_i = idx + 1
    d = sig[idx].astype(np.float64)
    bo = df["bo"].values
    ao = df["ao"].values
    bc = df["bc"].values
    ac = df["ac"].values
    mid_o = 0.5 * (bo + ao)
    mid_c = 0.5 * (bc + ac)
    ts = df.index
    res = {}
    for h in horizons_bars:
        exit_i = entry_i + h
        valid = exit_i < n
        ei = entry_i[valid]
        xi = exit_i[valid]
        dv = d[valid]
        if len(dv) == 0:
            res[h] = None
            continue
        # Net return (exact Bid/Ask) in bps
        ret_net = np.where(dv > 0, (bc[xi] - ao[ei]) / ao[ei], (bo[ei] - ac[xi]) / bo[ei]) * 10000.0
        # Gross return (mid-to-mid) in bps
        ret_grs = dv * (mid_c[xi] - mid_o[ei]) / mid_o[ei] * 10000.0
        is_oos = ts[ei] >= SPLIT_TS
        res[h] = (ret_net, ret_grs, is_oos, ts[ei])
    return res


def stats_str(x):
    if len(x) < 10:
        return f"n={len(x):4d}      na"
    m = np.mean(x)
    sd = np.std(x, ddof=1)
    t = m / (sd / np.sqrt(len(x))) if sd > 0 else 0.0
    return f"n={len(x):5d} {m:+6.2f}bp (t={t:+5.2f})"


def run_tf(tf_name, rule, horizons):
    print(f"\n{'='*110}")
    print(f"TIMEFRAME = {tf_name}  |  5 YOOGI PAIRS (EURUSD, AUDUSD, USDCAD, EURGBP, NZDUSD)  |  EXACT BID/ASK 2015-2026")
    print(f"Horizons (bars): {horizons}")
    print(f"{'='*110}")
    dfs = {}
    for sym in YOOGI5:
        m15 = load_m15(sym)
        dfs[sym] = m15 if rule == "15min" else resample_tf(m15, rule)
    all_sigs = {sym: build_signals_on_tf(dfs[sym]) for sym in YOOGI5}
    sig_names = list(all_sigs[YOOGI5[0]].keys())

    rows = []
    for sname in sig_names:
        agg = {h: {"net_all": [], "grs_all": [], "net_dev": [], "net_oos": []} for h in horizons}
        for sym in YOOGI5:
            out = eval_forward_returns(dfs[sym], all_sigs[sym][sname], horizons)
            for h in horizons:
                if h in out and out[h] is not None:
                    rn, rg, oos, _ = out[h]
                    agg[h]["net_all"].append(rn)
                    agg[h]["grs_all"].append(rg)
                    agg[h]["net_dev"].append(rn[~oos])
                    agg[h]["net_oos"].append(rn[oos])
        # Print best & representative horizons
        print(f"\n[{sname}]")
        for h in horizons:
            if not agg[h]["net_all"]:
                continue
            na = np.concatenate(agg[h]["net_all"])
            ga = np.concatenate(agg[h]["grs_all"])
            nd = np.concatenate(agg[h]["net_dev"])
            no = np.concatenate(agg[h]["net_oos"])
            m_g, m_n = np.mean(ga), np.mean(na)
            m_d, m_o = np.mean(nd), np.mean(no)
            t_a = m_n / (np.std(na, ddof=1) / np.sqrt(len(na))) if len(na) > 10 and np.std(na, ddof=1) > 0 else 0.0
            t_o = m_o / (np.std(no, ddof=1) / np.sqrt(len(no))) if len(no) > 10 and np.std(no, ddof=1) > 0 else 0.0
            flag = ""
            if m_d > 0.3 and m_o > 0.3 and t_a > 2.0:
                flag = "  <-- POS BOTH!"
            elif m_d < -2.0 and m_o < -2.0 and abs(m_g) > 0.5:
                pass
            print(f"  h={h:3d}  n={len(na):6d}  GROSS={m_g:+6.2f}bp  NET={m_n:+6.2f}bp (t={t_a:+5.2f}) | DEV={m_d:+6.2f}bp  OOS={m_o:+6.2f}bp (t={t_o:+5.2f}){flag}")
            rows.append({
                "tf": tf_name, "signal": sname, "horizon": h, "n": int(len(na)),
                "gross_bp": round(float(m_g), 3), "net_bp": round(float(m_n), 3),
                "t_all": round(float(t_a), 2), "dev_net_bp": round(float(m_d), 3),
                "oos_net_bp": round(float(m_o), 3), "t_oos": round(float(t_o), 2),
            })
    return rows


if __name__ == "__main__":
    t0 = time.time()
    all_rows = []
    all_rows += run_tf("M15", "15min", [4, 16, 32, 96])        # 1h, 4h, 8h, 24h
    all_rows += run_tf("H1",  "1h",    [4, 12, 24, 48, 120])   # 4h, 12h, 1d, 2d, 5d
    all_rows += run_tf("H4",  "4h",    [3, 6, 12, 30, 60])     # 12h, 1d, 2d, 5d, 10d
    all_rows += run_tf("D1",  "1D",    [1, 3, 5, 10, 20])      # 1d, 3d, 5d, 10d, 20d
    pd.DataFrame(all_rows).to_csv(os.path.join(OUT_DIR, "exp1_autopsy_results.csv"), index=False)
    print(f"\nDone in {time.time() - t0:.1f}s -> exp1_autopsy_results.csv")
