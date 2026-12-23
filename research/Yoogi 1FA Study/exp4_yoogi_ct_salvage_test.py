import os, glob, time, json
import numpy as np
import pandas as pd

H10_DIR = r"D:\Yoogi Backtest\FX28-20261220\h10"
M15_DIR = r"D:\Yoogi Backtest\FX28-20261220\m15"
OUT_DIR = r"D:\Project\yoogi 1fa\research\Yoogi 1FA Study"

YOOGI5 = ["EURUSD", "AUDUSD", "USDCAD", "EURGBP", "NZDUSD"]
MAJORS7 = ["EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "USDCAD", "USDCHF", "NZDUSD"]
CROSS14 = ["AUDCAD", "AUDCHF", "CADCHF", "EURAUD", "EURCAD", "EURCHF", "EURGBP",
           "EURNZD", "GBPAUD", "GBPCAD", "GBPCHF", "GBPNZD", "NZDCAD", "NZDCHF"]
CROSS13_NO_AN = [p for p in CROSS14 if p != "AUDNZD"]  # already excludes AUDNZD
CROSS14_NO_AN = CROSS14
CROSS15_ALL = CROSS14 + ["AUDNZD"]
CROSS21 = [p for p in [
    "EURGBP","EURAUD","EURNZD","EURCAD","EURCHF","EURJPY",
    "GBPAUD","GBPNZD","GBPCAD","GBPCHF","GBPJPY",
    "AUDNZD","AUDCAD","AUDCHF","AUDJPY",
    "NZDCAD","NZDCHF","NZDJPY",
    "CADCHF","CADJPY","CHFJPY"]]
CHF5 = ["AUDCHF", "CADCHF", "EURCHF", "GBPCHF", "NZDCHF"]
ERAS = [("2000-01-01", "2007-12-31"), ("2008-01-01", "2014-12-31"),
        ("2015-01-01", "2020-12-31"), ("2021-01-01", "2026-12-31")]


def load_h10_pairs():
    usd_per = {}
    dates = None
    for c in ["EUR", "GBP", "AUD", "NZD", "CAD", "CHF", "JPY"]:
        df = pd.read_csv(os.path.join(H10_DIR, f"FX_{c}.csv"), parse_dates=["date"]).set_index("date")
        usd_per[c] = df["usd_per_currency"]
        dates = df.index if dates is None else dates.intersection(df.index)
    u = pd.DataFrame({c: usd_per[c].loc[dates] for c in usd_per})
    u["USD"] = 1.0
    all_pairs = MAJORS7 + CROSS21
    pairs = {p: u[p[:3]] / u[p[3:]] for p in all_pairs}
    return pd.DataFrame(pairs, index=dates).dropna()


def load_exness_d1_14utc(pair_list):
    dfs = {}
    for p in pair_list:
        df = pd.read_parquet(os.path.join(M15_DIR, f"{p}m.parquet"))
        df.index = pd.to_datetime(df["m15"].values * 900, unit="s", utc=True)
        for col in ["bo", "bh", "bl", "bc", "ao", "ah", "al", "ac"]:
            df[col] = df[col].astype(np.float64)
        df = df[(df["bc"] > 0) & (df["ac"] >= df["bc"])]
        sh = df.copy()
        sh.index = sh.index - pd.Timedelta(hours=14)
        d = sh.resample("1D", label="left", closed="left").agg({
            "bo": "first", "bh": "max", "bl": "min", "bc": "last",
            "ao": "first", "ah": "max", "al": "min", "ac": "last",
            "n": "sum",
        }).dropna(subset=["bc"])
        d.index = (d.index + pd.Timedelta(hours=14)).normalize()
        d = d[d["n"] >= 50]
        dfs[p] = d
    return dfs


def stats(ret_s):
    r = ret_s.dropna()
    if len(r) < 60 or r.std() == 0:
        return 0.0, 0.0, 0.0, 0.0
    sh = r.mean() / r.std() * np.sqrt(252.0)
    vol = r.std() * np.sqrt(252.0) * 100.0
    eq = (1.0 + r).cumprod()
    yrs = max((r.index[-1] - r.index[0]).days / 365.25, 0.1)
    cagr = (eq.iloc[-1] ** (1.0 / yrs) - 1.0) * 100.0
    dd = ((eq / eq.cummax()) - 1.0).min() * 100.0
    return sh, cagr, dd, vol


def eval_portfolio_h10(prices, plist, label, sig_fn, cost_bp_rt=2.5, gross_cap=5.0, target_ann_vol=0.10):
    px = prices[plist]
    rets = px.pct_change().fillna(0.0)
    vol20 = rets.rolling(20).std().replace(0, np.nan).shift(1) * np.sqrt(252.0)
    raw = sig_fn(px).shift(1).fillna(0.0)
    w = raw / (vol20 * np.sqrt(len(plist)))
    w = w.replace([np.inf, -np.inf], 0.0).fillna(0.0)
    # Scale to approx target_ann_vol using ONLY constant factor 0.10 (no hindsight!)
    w = w * target_ann_vol
    gross = w.abs().sum(axis=1)
    w = w.mul((gross_cap / gross).clip(upper=1.0), axis=0)
    grs = (w * rets).sum(axis=1)
    turn = w.diff().abs().sum(axis=1).fillna(0.0)
    net = (grs - turn * (cost_bp_rt / 2.0 / 10000.0)).iloc[120:]
    sh, cagr, dd, vol = stats(net)
    net5 = (grs - turn * (5.0 / 2.0 / 10000.0)).iloc[120:]
    sh5, _, _, _ = stats(net5)
    eras = [stats(net.loc[s0:s1])[0] for s0, s1 in ERAS]
    avg_gross = gross.iloc[120:].mean()
    print(f"  {label:32s} Sh={sh:+5.2f} Sh5={sh5:+5.2f} G={avg_gross:4.2f}x Vol={vol:4.1f}% CAGR={cagr:+5.2f}% DD={dd:6.2f}% | "
          f"Eras: {' '.join(f'{e:+5.2f}' for e in eras)} ({sum(e>0 for e in eras)}/4+)")
    return {"label": label, "sh": sh, "sh5": sh5, "cagr": cagr, "dd": dd, "vol": vol, "eras": eras, "ret": net}


def sig_ct_ext_disc(px, span=50, thr=1.5, exit_mode="ema", max_days=30, sl_sigma=None):
    out = pd.DataFrame(0.0, index=px.index, columns=px.columns)
    for col in px.columns:
        c = px[col].values
        ema = pd.Series(c).ewm(span=span, adjust=False).mean().values
        sd = (pd.Series(c).pct_change().rolling(20).std().values) * c
        z = np.where(sd > 0, (c - ema) / sd, 0.0)
        n = len(c); pos = np.zeros(n); cur = 0; age = 0; entry_px = 0.0; entry_sd = 0.0
        for i in range(max(span, 25), n):
            if cur == 0:
                if z[i] <= -thr:
                    cur = 1; age = 0; entry_px = c[i]; entry_sd = sd[i]
                elif z[i] >= thr:
                    cur = -1; age = 0; entry_px = c[i]; entry_sd = sd[i]
            else:
                age += 1
                pnl_sd = cur * (c[i] - entry_px) / entry_sd if entry_sd > 0 else 0.0
                hit_sl = (sl_sigma is not None and pnl_sd <= -sl_sigma)
                hit_ema = (exit_mode == "ema" and ((cur == 1 and z[i] >= 0) or (cur == -1 and z[i] <= 0)))
                if hit_sl or hit_ema or age >= max_days:
                    cur = 0; age = 0
            pos[i] = cur
        out[col] = pos
    return out


def sig_big_bar_fade(px, k=1, z_thr=1.5, hold=10):
    """Inverted Yoogi Displacement: fade k-day shock >= z_thr sigma."""
    r = px.pct_change(k)
    sd = px.pct_change().rolling(20).std() * np.sqrt(k)
    z = r / sd.replace(0, np.nan)
    out = pd.DataFrame(0.0, index=px.index, columns=px.columns)
    for col in px.columns:
        zv = z[col].values
        n = len(zv); pos = np.zeros(n); cur = 0; age = 0
        for i in range(30, n):
            if cur == 0:
                if zv[i] <= -z_thr: cur = 1; age = 0
                elif zv[i] >= z_thr: cur = -1; age = 0
            else:
                age += 1
                if age >= hold: cur = 0; age = 0
            pos[i] = cur
        out[col] = pos
    return out


def sig_xs_rev_14(px, lb=60, reb=20):
    """CROSS14 style: cross-sectional rank/z-score fade of lb-day return, smoothed over reb days."""
    r = px.pct_change(lb)
    vol = px.pct_change().rolling(20).std()
    # Cross-sectional demean so USD/CHF beta neutralized!
    z = r / (vol * np.sqrt(lb)).replace(0, np.nan)
    z = z.sub(z.mean(axis=1), axis=0)
    z = -z.clip(-3, 3) / 3.0
    return z.rolling(reb).mean().fillna(0.0)


def sig_ts_rev_ema_xs(px, span=50, cap=2.5):
    """Yoogi CT Layer A demeaned cross-sectionally (neutralize common currency trend!)."""
    ema = px.ewm(span=span, adjust=False).mean()
    vol = px.pct_change().rolling(20).std() * px
    z = (px - ema) / vol.replace(0, np.nan)
    z = z.sub(z.mean(axis=1), axis=0)
    return (-z.clip(-cap, cap) / cap).fillna(0.0)


def eval_exness_real_d1(pair_list, label, sig_mode, cost_extra_bp=0.0):
    """Exact Bid/Ask Exness D1 (14:00 UTC liquid bar close -> fill next 14:00 UTC open!), swap=0."""
    dfs = load_exness_d1_14utc(pair_list)
    idx = sorted(set().union(*[d.index for d in dfs.values()]))
    idx = pd.DatetimeIndex(idx)
    mid_c = pd.DataFrame({p: (0.5 * (d["bc"] + d["ac"])).reindex(idx) for p, d in dfs.items()}).ffill()
    bo = pd.DataFrame({p: d["bo"].reindex(idx) for p, d in dfs.items()}).ffill()
    ao = pd.DataFrame({p: d["ao"].reindex(idx) for p, d in dfs.items()}).ffill()
    # Daily return of mid-to-mid for MTM, plus exact half-spread paid on turnover!
    sp_frac = ((ao - bo) / (0.5 * (ao + bo))).fillna(0.00025)
    rets = mid_c.pct_change().fillna(0.0)
    # Only allow trading on dates where pair actually exists (NZDCHF starts 2021-02-15!)
    alive = pd.DataFrame({p: d["bc"].reindex(idx).notna() for p, d in dfs.items()})
    vol20 = rets.rolling(20).std().replace(0, np.nan).shift(1) * np.sqrt(252.0)

    if sig_mode == "CT_Ext_1.5_ema30":
        raw = sig_ct_ext_disc(mid_c, 50, 1.5, "ema", 30)
    elif sig_mode == "CT_Ext_2.0_ema30":
        raw = sig_ct_ext_disc(mid_c, 50, 2.0, "ema", 30)
    elif sig_mode == "CT_Ext_1.5_SL3_ema30":
        raw = sig_ct_ext_disc(mid_c, 50, 1.5, "ema", 30, sl_sigma=3.0)
    elif sig_mode == "CT_Ext_2.0_t20":
        raw = sig_ct_ext_disc(mid_c, 50, 2.0, "time", 20)
    elif sig_mode == "CT_Ext_Cont_50":
        ema = mid_c.ewm(span=50, adjust=False).mean()
        v = mid_c.pct_change().rolling(20).std() * mid_c
        raw = -((mid_c - ema) / v.replace(0, np.nan)).clip(-2.5, 2.5) / 2.5
    elif sig_mode == "CT_Ext_XS_50":
        raw = sig_ts_rev_ema_xs(mid_c, 50)
    elif sig_mode == "INV_Disp_1d_1.5_h10":
        raw = sig_big_bar_fade(mid_c, 1, 1.5, 10)
    elif sig_mode == "INV_Disp_5d_1.5_h15":
        raw = sig_big_bar_fade(mid_c, 5, 1.5, 15)
    elif sig_mode == "CROSS_XS_60_20":
        raw = sig_xs_rev_14(mid_c, 60, 20)
    elif sig_mode == "CT_Ext_1.5_ema30_smooth5":
        raw = sig_ct_ext_disc(mid_c, 50, 1.5, "ema", 30).rolling(5).mean()
    else:
        raise ValueError(sig_mode)

    pos = raw.shift(1).where(alive.shift(1, fill_value=False), 0.0).fillna(0.0)
    w = pos / (vol20 * np.sqrt(len(pair_list)))
    w = w.replace([np.inf, -np.inf], 0.0).fillna(0.0) * 0.10
    gross = w.abs().sum(axis=1)
    w = w.mul((5.0 / gross).clip(upper=1.0), axis=0)
    grs = (w * rets).sum(axis=1)
    dw = w.diff().abs().fillna(0.0)
    cost = (dw * (0.5 * sp_frac + cost_extra_bp / 2.0 / 10000.0)).sum(axis=1)
    # Start after warmup
    start_dt = pd.Timestamp("2016-01-01", tz="UTC")
    net = (grs - cost).loc[start_dt:]
    # Full-universe check (from 2021-07-01 for CROSS14)
    sh_a, cagr_a, dd_a, vol_a = stats(net)
    sh_d, _, _, _ = stats(net.loc[:pd.Timestamp("2020-12-31", tz="UTC")])
    sh_o, cagr_o, dd_o, _ = stats(net.loc[pd.Timestamp("2021-01-01", tz="UTC"):])
    yr26 = ((1.0 + net.loc[pd.Timestamp("2026-01-01", tz="UTC"):]).prod() - 1.0) * 100.0
    # Stress +1bp
    cost1 = (dw * (0.5 * sp_frac + (cost_extra_bp + 1.0) / 2.0 / 10000.0)).sum(axis=1)
    sh_1, _, _, _ = stats((grs - cost1).loc[start_dt:])
    print(f"  {label:30s} ShA={sh_a:+5.2f} ShD={sh_d:+5.2f} ShO={sh_o:+5.2f} +1bp={sh_1:+5.2f} | "
          f"Vol={vol_a:4.1f}% CAGR={cagr_a:+5.2f}% DD={dd_a:6.2f}% 2026={yr26:+5.1f}%")
    return net


def check_yoogi5_m15_intraday_sessions():
    """Path A final check: Yoogi 1FA core M15/H1 signals with session/vol/pair filters, NO Martingale!"""
    print(f"\n{'='*110}")
    print("PART 3: PATH A — DIRECT YOOGI 1FA M15/H1 (NO MARTINGALE, FIXED SL/TP, SESSION & PAIR BREAKDOWN)")
    print(f"{'='*110}")
    yoogi5 = ["EURUSDm", "AUDUSDm", "USDCADm", "EURGBPm", "NZDUSDm"]
    split = pd.Timestamp("2021-01-01", tz="UTC")
    # Load H1 bars for each pair, test per-pair and per-session
    for sym in yoogi5:
        df = pd.read_parquet(os.path.join(M15_DIR, f"{sym}.parquet"))
        df.index = pd.to_datetime(df["m15"].values * 900, unit="s", utc=True)
        for col in ["bo", "bh", "bl", "bc", "ao", "ah", "al", "ac"]:
            df[col] = df[col].astype(np.float64)
        df = df[(df["bc"] > 0) & (df["ac"] >= df["bc"])]
        h1 = df.resample("1h", label="left", closed="left").agg({
            "bo": "first", "bh": "max", "bl": "min", "bc": "last",
            "ao": "first", "ah": "max", "al": "min", "ac": "last",
        }).dropna(subset=["bc"])
        c = h1["bc"].values; h = h1["bh"].values; l = h1["bl"].values
        pc = np.roll(c, 1); pc[0] = c[0]
        atr = pd.Series(np.maximum(h-l, np.maximum(np.abs(h-pc), np.abs(l-pc)))).ewm(alpha=1/14, adjust=False).mean().values
        e20 = pd.Series(c).ewm(span=20, adjust=False).mean().values
        e50 = pd.Series(c).ewm(span=50, adjust=False).mean().values
        ext = np.abs(c - e50) / np.maximum(atr, 1e-12)
        hr = h1.index.hour.values
        # Simple fast check on H1 CT_Ext20 (Yoogi's least-bad signal) across 3 sessions!
        out_parts = []
        for sname, mask in [("ALL", np.ones(len(c), bool)), ("ASIA_22_06", (hr>=22)|(hr<6)), ("LON_07_12", (hr>=7)&(hr<12)), ("NY_12_17", (hr>=12)&(hr<17))]:
            sig = np.where(mask & (c < e50) & (ext >= 2.0), 1, np.where(mask & (c > e50) & (ext >= 2.0), -1, 0))
            bo, ao, bh, bl, ah, al, bc, ac = h1["bo"].values, h1["ao"].values, h1["bh"].values, h1["bl"].values, h1["ah"].values, h1["al"].values, h1["bc"].values, h1["ac"].values
            trades = []
            i = 60
            while i < len(c) - 25:
                d = int(sig[i])
                if d == 0 or atr[i] <= 0: i += 1; continue
                ei = i + 1; ep = ao[ei] if d == 1 else bo[ei]
                sl = ep - 2*atr[i] if d == 1 else ep + 2*atr[i]
                tp = ep + 3*atr[i] if d == 1 else ep - 3*atr[i]
                xi = ei + 48; xp = bc[min(xi, len(c)-1)] if d == 1 else ac[min(xi, len(c)-1)]
                for j in range(ei, min(ei+48, len(c))):
                    if d == 1:
                        if bl[j] <= sl: xp = sl; xi = j; break
                        if bh[j] >= tp: xp = tp; xi = j; break
                    else:
                        if ah[j] >= sl: xp = sl; xi = j; break
                        if al[j] <= tp: xp = tp; xi = j; break
                ret = ((xp - ep) / ep if d == 1 else (ep - xp) / ep) * 10000.0
                trades.append((ret, h1.index[ei] >= split))
                i = xi
            arr = np.array([t[0] for t in trades])
            oo = np.array([t[1] for t in trades])
            out_parts.append(f"{sname}: {arr.mean():+5.2f}bp(D={arr[~oo].mean():+5.2f}/O={arr[oo].mean():+5.2f},n={len(arr)})")
        print(f"  {sym:8s} H1 CT_Ext20 SL2/TP3 | " + " | ".join(out_parts))

    # Also check EURGBP specifically for Yoogi Base / CCI / RF / CT / TF on M15 & H1!
    df = pd.read_parquet(os.path.join(M15_DIR, "EURGBPm.parquet"))
    df.index = pd.to_datetime(df["m15"].values * 900, unit="s", utc=True)
    for col in ["bo", "bh", "bl", "bc", "ao", "ah", "al", "ac"]:
        df[col] = df[col].astype(np.float64)
    df = df[(df["bc"] > 0) & (df["ac"] >= df["bc"])]
    h1 = df.resample("1h", label="left", closed="left").agg({
        "bo": "first", "bh": "max", "bl": "min", "bc": "last",
        "ao": "first", "ah": "max", "al": "min", "ac": "last",
    }).dropna(subset=["bc"])
    c = h1["bc"].values; h = h1["bh"].values; l = h1["bl"].values; hr = h1.index.hour.values
    pc = np.roll(c, 1); pc[0] = c[0]
    atr = pd.Series(np.maximum(h-l, np.maximum(np.abs(h-pc), np.abs(l-pc)))).ewm(alpha=1/14, adjust=False).mean().values
    e20 = pd.Series(c).ewm(span=20, adjust=False).mean().values
    e50 = pd.Series(c).ewm(span=50, adjust=False).mean().values
    ext = np.abs(c - e50) / np.maximum(atr, 1e-12)
    print("\n  [EURGBPm special check — Asian Range Mean Reversion on H1 (21-06 UTC)]")
    for thr in [1.0, 1.5, 2.0, 2.5]:
        sig = np.where(((hr>=21)|(hr<6)) & (c<e50) & (ext>=thr), 1,
                       np.where(((hr>=21)|(hr<6)) & (c>e50) & (ext>=thr), -1, 0))
        bo, ao, bc, ac = h1["bo"].values, h1["ao"].values, h1["bc"].values, h1["ac"].values
        trades = []; i = 60
        while i < len(c) - 10:
            d = int(sig[i])
            if d == 0: i += 1; continue
            ei = i + 1; xi = ei + 8
            rn = ((bc[xi]-ao[ei])/ao[ei] if d==1 else (bo[ei]-ac[xi])/bo[ei]) * 10000.0
            trades.append((rn, h1.index[ei] >= split))
            i = xi
        arr = np.array([t[0] for t in trades]); oo = np.array([t[1] for t in trades])
        print(f"    EURGBPm Asia Ext>={thr:.1f} h=8h: n={len(arr):4d} NET={arr.mean():+5.2f}bp | D={arr[~oo].mean():+5.2f} O={arr[oo].mean():+5.2f}")


if __name__ == "__main__":
    t0 = time.time()
    prices = load_h10_pairs()
    print(f"{'='*110}")
    print("PART 1: 26.9-YEAR FED H.10 — CAN YOOGI CT LAYER A (EMA50 FADE) SURVIVE 4 ERAS?")
    print(f"{'='*110}")
    for uname, plist in [("YOOGI5", YOOGI5), ("MAJORS7", MAJORS7), ("CROSS14", CROSS14), ("CROSS21", CROSS21), ("CHF5", CHF5)]:
        print(f"\n--- {uname} ({len(plist)} pairs) ---")
        eval_portfolio_h10(prices, plist, "CT_Ext_1.5_toEMA_30d",     lambda p: sig_ct_ext_disc(p, 50, 1.5, "ema", 30))
        eval_portfolio_h10(prices, plist, "CT_Ext_2.0_toEMA_30d",     lambda p: sig_ct_ext_disc(p, 50, 2.0, "ema", 30))
        eval_portfolio_h10(prices, plist, "CT_Ext_1.5_SL3_toEMA",     lambda p: sig_ct_ext_disc(p, 50, 1.5, "ema", 30, sl_sigma=3.0))
        eval_portfolio_h10(prices, plist, "CT_Ext_Cont_EMA50",        lambda p: (-(p - p.ewm(span=50, adjust=False).mean()) / (p.pct_change().rolling(20).std()*p).replace(0,np.nan)).clip(-2.5,2.5)/2.5)
        eval_portfolio_h10(prices, plist, "CT_Ext_XS_EMA50",          lambda p: sig_ts_rev_ema_xs(p, 50))
        eval_portfolio_h10(prices, plist, "INV_Disp_1d_1.5_h10",      lambda p: sig_big_bar_fade(p, 1, 1.5, 10))
        eval_portfolio_h10(prices, plist, "INV_Disp_5d_1.5_h15",      lambda p: sig_big_bar_fade(p, 5, 1.5, 15))
        eval_portfolio_h10(prices, plist, "CROSS_XS_60_20",           lambda p: sig_xs_rev_14(p, 60, 20))

    print(f"\n{'='*110}")
    print("PART 2: EXNESS REAL BID/ASK D1 (14:00 UTC, 2016-2026, SWAP=0 — USER'S SWAP-FREE ACCOUNT!)")
    print(f"{'='*110}")
    for uname, plist in [("YOOGI5", YOOGI5), ("CROSS14", CROSS14), ("CROSS21", CROSS21), ("CHF5", CHF5)]:
        print(f"\n--- {uname} ({len(plist)} pairs) ---")
        for sm in ["CT_Ext_1.5_ema30", "CT_Ext_2.0_ema30", "CT_Ext_1.5_SL3_ema30", "CT_Ext_2.0_t20",
                   "CT_Ext_Cont_50", "CT_Ext_XS_50", "INV_Disp_1d_1.5_h10", "INV_Disp_5d_1.5_h15",
                   "CROSS_XS_60_20", "CT_Ext_1.5_ema30_smooth5"]:
            eval_exness_real_d1(plist, sm, sm)

    check_yoogi5_m15_intraday_sessions()
    print(f"\nDone in {time.time() - t0:.1f}s")
