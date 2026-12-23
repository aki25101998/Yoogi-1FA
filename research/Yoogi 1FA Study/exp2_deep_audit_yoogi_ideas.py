import os, glob, time
import numpy as np
import pandas as pd

M15_DIR = r"D:\Yoogi Backtest\FX28-20261220\m15"
OUT_DIR = r"D:\Project\yoogi 1fa\research\Yoogi 1FA Study"
YOOGI5 = ["EURUSDm", "AUDUSDm", "USDCADm", "EURGBPm", "NZDUSDm"]
MAJORS7 = ["EURUSDm", "GBPUSDm", "USDJPYm", "AUDUSDm", "USDCADm", "USDCHFm", "NZDUSDm"]
SPLIT_TS = pd.Timestamp("2021-01-01", tz="UTC")


def load_m15(sym):
    df = pd.read_parquet(os.path.join(M15_DIR, f"{sym}.parquet"))
    ts = pd.to_datetime(df["m15"].values * 900, unit="s", utc=True)
    df.index = ts
    for col in ["bo", "bh", "bl", "bc", "ao", "ah", "al", "ac", "sp_close", "sp_mean"]:
        df[col] = df[col].astype(np.float64)
    return df[(df["bc"] > 0) & (df["ac"] >= df["bc"])]


def resample_tf(df, rule, offset=None):
    agg = {
        "bo": "first", "bh": "max", "bl": "min", "bc": "last",
        "ao": "first", "ah": "max", "al": "min", "ac": "last",
        "sp_close": "last", "sp_mean": "mean", "n": "sum",
    }
    kw = {"label": "left", "closed": "left"}
    if offset is not None:
        kw["offset"] = offset
    return df.resample(rule, **kw).agg(agg).dropna(subset=["bc"])


def calc_ema(arr, p):
    return pd.Series(arr).ewm(span=p, adjust=False).mean().values


def calc_atr(h, l, c, p=14):
    pc = np.roll(c, 1); pc[0] = c[0]
    tr = np.maximum(h - l, np.maximum(np.abs(h - pc), np.abs(l - pc)))
    return pd.Series(tr).ewm(alpha=1.0 / p, adjust=False).mean().values


def calc_cci_close(c, p=20):
    s = pd.Series(c)
    ma = s.rolling(p).mean()
    md = s.rolling(p).apply(lambda x: np.mean(np.abs(x - np.mean(x))), raw=True)
    return ((s - ma) / (0.015 * md.replace(0, np.nan))).fillna(0.0).values


def calc_vol_regime(c, w1=20, w2=60):
    r = pd.Series(c).pct_change().fillna(0.0)
    v1 = r.rolling(w1).std()
    v2 = r.rolling(w2).std()
    return (v1 > v2).values, (v1 < v2).values


def calc_range_filter_dir(c, p1=27, m1=1.5, p2=55, m2=2.6):
    s = pd.Series(c)
    ad = s.diff().abs().fillna(0.0)
    def sr(p, m):
        return (ad.ewm(span=p, adjust=False).mean().ewm(span=2*p-1, adjust=False).mean() * m).values
    r = 0.5 * (sr(p1, m1) + sr(p2, m2))
    n = len(c)
    filt = np.empty(n); filt[0] = c[0]
    up = np.zeros(n, dtype=np.int32); dn = np.zeros(n, dtype=np.int32)
    lc = np.zeros(n, dtype=np.int8)
    for i in range(1, n):
        px, pv, rr = c[i], filt[i-1], r[i]
        nf = (pv if px - rr < pv else px - rr) if px > pv else (pv if px + rr > pv else px + rr)
        filt[i] = nf
        if nf > pv: up[i] = up[i-1] + 1; dn[i] = 0
        elif nf < pv: dn[i] = dn[i-1] + 1; up[i] = 0
        else: up[i] = up[i-1]; dn[i] = dn[i-1]
        if px > nf and up[i] > 0: lc[i] = 1
        elif px < nf and dn[i] > 0: lc[i] = -1
        else: lc[i] = lc[i-1]
    prev_lc = np.roll(lc, 1); prev_lc[0] = 0
    return lc, (c > filt) & (up > 0) & (prev_lc == -1), (c < filt) & (dn > 0) & (prev_lc == 1)


def backtest_nonoverlap_atr(df, sig, sl_atr=1.5, tp_atr=2.0, max_hold=48, extra_bp=0.0):
    """Strict non-overlapping 1-position-per-pair backtest using exact Bid/Ask & conservative SL-first."""
    n = len(df)
    bo, bh, bl, bc = df["bo"].values, df["bh"].values, df["bl"].values, df["bc"].values
    ao, ah, al, ac = df["ao"].values, df["ah"].values, df["al"].values, df["ac"].values
    atr = calc_atr(bh, bl, bc, 14)
    ts = df.index
    trades = []
    i = 20
    while i < n - 2:
        d = int(sig[i])
        if d == 0 or atr[i] <= 0:
            i += 1
            continue
        ei = i + 1
        entry_px = ao[ei] if d == 1 else bo[ei]
        dist_sl = sl_atr * atr[i]
        dist_tp = tp_atr * atr[i] if tp_atr is not None else None
        sl_px = entry_px - dist_sl if d == 1 else entry_px + dist_sl
        tp_px = (entry_px + dist_tp if d == 1 else entry_px - dist_tp) if dist_tp is not None else None
        xi = min(ei + max_hold - 1, n - 1)
        exit_px = bc[xi] if d == 1 else ac[xi]
        for j in range(ei, min(ei + max_hold, n)):
            if d == 1:
                if bl[j] <= sl_px:
                    exit_px = min(bo[j], sl_px) if j > ei else sl_px
                    xi = j; break
                if tp_px is not None and bh[j] >= tp_px:
                    exit_px = max(bo[j], tp_px) if j > ei else tp_px
                    xi = j; break
            else:
                if ah[j] >= sl_px:
                    exit_px = max(ao[j], sl_px) if j > ei else sl_px
                    xi = j; break
                if tp_px is not None and al[j] <= tp_px:
                    exit_px = min(ao[j], tp_px) if j > ei else tp_px
                    xi = j; break
        ret_bp = ((exit_px - entry_px) / entry_px if d == 1 else (entry_px - exit_px) / entry_px) * 10000.0 - extra_bp
        ret_r = ((exit_px - entry_px) if d == 1 else (entry_px - exit_px)) / dist_sl - (extra_bp / 10000.0 * entry_px / dist_sl)
        trades.append((ts[ei], ts[xi], d, ret_bp, ret_r, ts[ei] >= SPLIT_TS))
        i = xi  # non-overlapping: wait until exit bar closes
    return trades


def summarize_trades(all_trades, label):
    if len(all_trades) < 20:
        return None
    bps = np.array([t[3] for t in all_trades])
    rs = np.array([t[4] for t in all_trades])
    oos = np.array([t[5] for t in all_trades])
    def st(x):
        if len(x) < 10: return 0.0, 0.0
        m = x.mean(); sd = x.std(ddof=1)
        return m, (m / (sd / np.sqrt(len(x))) if sd > 0 else 0.0)
    mb, tb = st(bps); mr, tr = st(rs)
    md, td = st(bps[~oos]); mo, to = st(bps[oos])
    wr = (bps > 0).mean() * 100.0
    gp = bps[bps > 0].sum(); gl = -bps[bps < 0].sum()
    pf = gp / gl if gl > 0 else 99.0
    return {
        "label": label, "n": len(bps), "wr": round(wr, 1), "pf": round(pf, 2),
        "bp": round(mb, 2), "t_bp": round(tb, 2), "R": round(mr, 3),
        "dev_bp": round(md, 2), "t_dev": round(td, 2),
        "oos_bp": round(mo, 2), "t_oos": round(to, 2),
    }


def make_signals(df, tf_name):
    o, h, l, c = df["bo"].values, df["bh"].values, df["bl"].values, df["bc"].values
    ema20 = calc_ema(c, 20)
    ema50 = calc_ema(c, 50)
    ema50_p5 = np.roll(ema50, 5); ema50_p5[:5] = ema50[:5]
    atr = calc_atr(h, l, c, 14)
    cci = calc_cci_close(c, 20)
    _, rf_b, rf_s = calc_range_filter_dir(c)
    hi_vol, lo_vol = calc_vol_regime(c, 20, 60)

    rng = np.maximum(h - l, 1e-12)
    body = np.abs(c - o)
    lw = np.minimum(o, c) - l
    uw = h - np.maximum(o, c)
    cb = (c - l) / rng
    cs = (h - c) / rng
    ext = np.abs(c - ema50) / np.maximum(atr, 1e-12)
    prev_c = np.roll(c, 1); prev_c[0] = c[0]
    prev_cci = np.roll(cci, 1); prev_cci[0] = 0.0

    # Core Yoogi signals
    rej_b = (lw >= 0.5 * atr) & (cb >= 0.6) & (lw > body)
    rej_s = (uw >= 0.5 * atr) & (cs >= 0.6) & (uw > body)
    rej = np.where(rej_b, 1, np.where(rej_s, -1, 0))

    # Trend + pullback touch
    tr_b = (ema20 > ema50) & (ema50 > ema50_p5) & (c > ema50)
    tr_s = (ema20 < ema50) & (ema50 < ema50_p5) & (c < ema50)
    pb_touch = np.where(tr_b & (l <= ema20) & (c > ema20), 1,
                        np.where(tr_s & (h >= ema20) & (c < ema20), -1, 0))

    # Pure EMA20/50 trend regime mean reversion (fade trend)
    ema_fade = np.where(tr_b, -1, np.where(tr_s, 1, 0))

    # CCI Trap ±100
    cci_trap = np.where((prev_cci <= -100) & (cci > -100), 1,
                        np.where((prev_cci >= 100) & (cci < 100), -1, 0))
    # Deeper CCI ±150
    cci150 = np.where((prev_cci <= -150) & (cci > -150), 1,
                      np.where((prev_cci >= 150) & (cci < 150), -1, 0))

    # Yoogi CT Ext fade
    ext15_fade = np.where((c < ema50) & (ext >= 1.5), 1, np.where((c > ema50) & (ext >= 1.5), -1, 0))
    ext20_fade = np.where((c < ema50) & (ext >= 2.0), 1, np.where((c > ema50) & (ext >= 2.0), -1, 0))
    ext25_fade = np.where((c < ema50) & (ext >= 2.5), 1, np.where((c > ema50) & (ext >= 2.5), -1, 0))

    # Displacement (0.8 ATR strong bar)
    dsp_b = (c > o) & (body >= 0.8 * atr) & (cb >= 0.7)
    dsp_s = (c < o) & (body >= 0.8 * atr) & (cs >= 0.7)
    disp = np.where(dsp_b, 1, np.where(dsp_s, -1, 0))

    # Rejection with body direction? Check if "Rejection" is just fading a BIG close vs wick
    # (Also test big-bar reversal vs continuation!)
    hr = df.index.hour.values
    lon_ny = (hr >= 7) & (hr < 17)
    asia = (hr >= 22) | (hr < 6)

    sigs = {
        "ORIG_RF_Flip": np.where(rf_b, 1, np.where(rf_s, -1, 0)),
        "ORIG_CCI_Trap": cci_trap,
        "ORIG_CCI_150": cci150,
        "ORIG_Rejection": rej,
        "INV_Rejection": -rej,
        "INV_Displacement": -disp,
        "ORIG_TF_PB_Touch": pb_touch,
        "INV_TF_PB_Touch": -pb_touch,
        "ORIG_CT_Ext15": ext15_fade,
        "ORIG_CT_Ext20": ext20_fade,
        "ORIG_CT_Ext25": ext25_fade,
        "INV_CT_Ext20": -ext20_fade,
        "ORIG_Rejection_LoVol": np.where(lo_vol, rej, 0),
        "INV_Rejection_HiVol": np.where(hi_vol, -rej, 0),
        "INV_Rejection_LoVol": np.where(lo_vol, -rej, 0),
        "CT_Ext20_LoVol": np.where(lo_vol, ext20_fade, 0),
        "CT_Ext20_HiVol": np.where(hi_vol, ext20_fade, 0),
        "CCI_Trap_LoVol": np.where(lo_vol, cci_trap, 0),
        "CCI_Trap_HiVol": np.where(hi_vol, cci_trap, 0),
        "INV_TF_PB_HiVol": np.where(hi_vol, -pb_touch, 0),
        "INV_TF_PB_LoVol": np.where(lo_vol, -pb_touch, 0),
        "TF_PB_HiVol": np.where(hi_vol, pb_touch, 0),
    }
    if tf_name in ("H1", "H4"):
        sigs["CT_Ext20_Asia"] = np.where(asia, ext20_fade, 0)
        sigs["CT_Ext20_LonNY"] = np.where(lon_ny, ext20_fade, 0)
        sigs["INV_Rej_LonNY"] = np.where(lon_ny, -rej, 0)
        sigs["INV_Rej_Asia"] = np.where(asia, -rej, 0)
        sigs["TF_PB_LonNY"] = np.where(lon_ny, pb_touch, 0)
        sigs["CCI_Trap_Asia"] = np.where(asia, cci_trap, 0)
        sigs["CCI_Trap_LonNY"] = np.where(lon_ny, cci_trap, 0)
    return sigs


def run_universe(syms, uname, tf_name, rule, offset, configs):
    dfs = {}
    for sym in syms:
        m = load_m15(sym)
        dfs[sym] = m if rule == "15min" else resample_tf(m, rule, offset=offset)
    # Build signals once
    sigs_map = {sym: make_signals(dfs[sym], tf_name) for sym in syms}
    sig_names = list(sigs_map[syms[0]].keys())
    results = []
    for sl_a, tp_a, hold, cfg_name in configs:
        print(f"\n--- {uname} | {tf_name} (offset={offset}) | {cfg_name} ---")
        rows = []
        for sn in sig_names:
            tr = []
            for sym in syms:
                tr.extend(backtest_nonoverlap_atr(dfs[sym], sigs_map[sym][sn], sl_atr=sl_a, tp_atr=tp_a, max_hold=hold, extra_bp=0.0))
            st = summarize_trades(tr, sn)
            if st:
                rows.append(st)
                results.append({**{"universe": uname, "tf": tf_name, "cfg": cfg_name}, **st})
        rows.sort(key=lambda x: x["t_bp"], reverse=True)
        for r in rows[:10]:
            mark = " ***" if (r["dev_bp"] > 0 and r["oos_bp"] > 0 and r["t_bp"] >= 2.0) else ""
            print(f"  {r['label']:24s} n={r['n']:5d} WR={r['wr']:4.1f}% PF={r['pf']:4.2f} BP={r['bp']:+6.2f} (t={r['t_bp']:+5.2f}) R={r['R']:+6.3f} | D={r['dev_bp']:+6.2f}({r['t_dev']:+4.1f}) O={r['oos_bp']:+6.2f}({r['t_oos']:+4.1f}){mark}")
        # Also show bottom 3 if strong negative
        for r in rows[-3:]:
            print(f"  [bot]{r['label']:19s} n={r['n']:5d} WR={r['wr']:4.1f}% PF={r['pf']:4.2f} BP={r['bp']:+6.2f} (t={r['t_bp']:+5.2f}) R={r['R']:+6.3f} | D={r['dev_bp']:+6.2f}({r['t_dev']:+4.1f}) O={r['oos_bp']:+6.2f}({r['t_oos']:+4.1f})")
    return results


if __name__ == "__main__":
    t0 = time.time()
    all_fx28 = sorted([os.path.basename(p).replace(".parquet", "") for p in glob.glob(os.path.join(M15_DIR, "*.parquet"))])
    all_res = []
    # 1. Yoogi 5 pairs on H1, H4, D1 (14:00 UTC liquid bar close to avoid 00:00 rollover spread!)
    all_res += run_universe(YOOGI5, "YOOGI5", "H1", "1h", None, [
        (1.5, 2.0, 48, "SL1.5_TP2.0_H48"),
        (2.0, 3.0, 120, "SL2.0_TP3.0_H120"),
    ])
    all_res += run_universe(YOOGI5, "YOOGI5", "H4", "4h", None, [
        (1.5, 2.0, 30, "SL1.5_TP2.0_H30"),
        (2.0, None, 30, "SL2.0_TIME30"),
    ])
    all_res += run_universe(YOOGI5, "YOOGI5", "D1_14UTC", "1D", "14h", [
        (2.0, 2.0, 10, "SL2.0_TP2.0_H10"),
        (2.0, None, 5, "SL2.0_TIME5"),
        (2.0, None, 20, "SL2.0_TIME20"),
    ])
    # 2. ALL 28 FX pairs on H4 and D1_14UTC!
    all_res += run_universe(all_fx28, "FX28", "H4", "4h", None, [
        (1.5, 2.0, 30, "SL1.5_TP2.0_H30"),
        (2.0, None, 30, "SL2.0_TIME30"),
    ])
    all_res += run_universe(all_fx28, "FX28", "D1_14UTC", "1D", "14h", [
        (2.0, None, 5, "SL2.0_TIME5"),
        (2.0, None, 10, "SL2.0_TIME10"),
        (2.0, None, 20, "SL2.0_TIME20"),
    ])
    pd.DataFrame(all_res).to_csv(os.path.join(OUT_DIR, "exp2_ideas_fx28.csv"), index=False)
    print(f"\nDone in {time.time() - t0:.1f}s -> exp2_ideas_fx28.csv")
