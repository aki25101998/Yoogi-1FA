import os, glob, time
import numpy as np
import pandas as pd

H10_DIR = r"D:\Yoogi Backtest\FX28-20261220\h10"
M15_DIR = r"D:\Yoogi Backtest\FX28-20261220\m15"
OUT_DIR = r"D:\Project\yoogi 1fa\research\Yoogi 1FA Study"

YOOGI5 = ["EURUSD", "AUDUSD", "USDCAD", "EURGBP", "NZDUSD"]
MAJORS7 = ["EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "USDCAD", "USDCHF", "NZDUSD"]
CCYS = ["EUR", "GBP", "AUD", "NZD", "USD", "CAD", "CHF", "JPY"]
ERAS = [("2000-01-01", "2007-12-31"), ("2008-01-01", "2014-12-31"), ("2015-01-01", "2020-12-31"), ("2021-01-01", "2026-12-31")]


def load_h10_pairs():
    usd_per = {"USD": None}
    dates = None
    for c in ["EUR", "GBP", "AUD", "NZD", "CAD", "CHF", "JPY"]:
        df = pd.read_csv(os.path.join(H10_DIR, f"FX_{c}.csv"), parse_dates=["date"]).set_index("date")
        usd_per[c] = df["usd_per_currency"]
        dates = df.index if dates is None else dates.intersection(df.index)
    u = pd.DataFrame({c: usd_per[c].loc[dates] for c in usd_per if c != "USD"})
    u["USD"] = 1.0
    # Standard FX pair convention (matching Exness 28 pairs)
    pairs = {}
    for base, quote in [
        ("EUR","USD"),("GBP","USD"),("AUD","USD"),("NZD","USD"),("USD","CAD"),("USD","CHF"),("USD","JPY"),
        ("EUR","GBP"),("EUR","AUD"),("EUR","NZD"),("EUR","CAD"),("EUR","CHF"),("EUR","JPY"),
        ("GBP","AUD"),("GBP","NZD"),("GBP","CAD"),("GBP","CHF"),("GBP","JPY"),
        ("AUD","NZD"),("AUD","CAD"),("AUD","CHF"),("AUD","JPY"),
        ("NZD","CAD"),("NZD","CHF"),("NZD","JPY"),
        ("CAD","CHF"),("CAD","JPY"),("CHF","JPY"),
    ]:
        pairs[base + quote] = u[base] / u[quote]
    return pd.DataFrame(pairs, index=dates).dropna()


def sharpe_cagr_dd(ret_s):
    r = ret_s.dropna()
    if len(r) < 100 or r.std() == 0:
        return 0.0, 0.0, 0.0
    sh = r.mean() / r.std() * np.sqrt(252.0)
    eq = (1.0 + r).cumprod()
    yrs = (r.index[-1] - r.index[0]).days / 365.25
    cagr = (eq.iloc[-1] ** (1.0 / yrs) - 1.0) * 100.0 if yrs > 0 else 0.0
    dd = ((eq / eq.cummax()) - 1.0).min() * 100.0
    return sh, cagr, dd


def test_h10_portfolio(prices, pair_list, label, sig_fn, cost_bp_rt=2.5, target_vol=0.10):
    px = prices[pair_list]
    rets = px.pct_change().fillna(0.0)
    vols = rets.rolling(20).std().replace(0, np.nan).shift(1) * np.sqrt(252.0)
    raw_sig = sig_fn(px)  # signal known at close of t-1 -> position held during t
    pos = raw_sig.shift(1).fillna(0.0)
    # Volatility-normalize each active pair equally, cap gross leverage at 4x
    w = pos / (vols * np.sqrt(len(pair_list)))
    w = w.replace([np.inf, -np.inf], 0.0).fillna(0.0)
    # Scale to target portfolio vol using causal rolling estimate or fixed scale per active count
    gross = w.abs().sum(axis=1)
    cap = (4.0 / gross).clip(upper=1.0)
    w = w.mul(cap, axis=0)
    # Wait: normalize by constant so signal magnitude scales cleanly without hindsight
    p_ret_gross = (w * rets).sum(axis=1)
    turn = w.diff().abs().sum(axis=1).fillna(0.0)
    # Each unit of turnover incurs half of RT cost (buy+sell = 2 units -> cost_bp_rt)
    p_ret_net = p_ret_gross - turn * (cost_bp_rt / 2.0 / 10000.0)
    # Skip warmup
    p_ret_net = p_ret_net.iloc[120:]
    # Scale ex-ante display to ~10% vol only using 2000-2014? No, use raw then report realized vol too
    sh_all, cagr_all, dd_all = sharpe_cagr_dd(p_ret_net)
    vol_all = p_ret_net.std() * np.sqrt(252.0) * 100.0
    era_sh = []
    for s0, s1 in ERAS:
        sub = p_ret_net.loc[s0:s1]
        sh_e, _, _ = sharpe_cagr_dd(sub)
        era_sh.append(sh_e)
    pos_eras = sum(1 for e in era_sh if e > 0)
    # Also test 2x cost (5bp)
    p_ret_5 = p_ret_gross.iloc[120:] - turn.iloc[120:] * (5.0 / 2.0 / 10000.0)
    sh_5, _, _ = sharpe_cagr_dd(p_ret_5)
    print(f"  {label:34s} Sh={sh_all:+5.2f} ({cost_bp_rt:.1f}bp) Sh5={sh_5:+5.2f} Vol={vol_all:4.1f}% CAGR={cagr_all:+5.2f}% DD={dd_all:6.2f}% | "
          f"Eras: {' '.join(f'{e:+5.2f}' for e in era_sh)} ({pos_eras}/4+)")
    return {"label": label, "sh": sh_all, "sh5": sh_5, "cagr": cagr_all, "dd": dd_all, "vol": vol_all, "eras": era_sh, "ret": p_ret_net}


def sig_ema50_ext_discrete(px, thresh=1.5, hold_mode="ema50", max_days=20):
    """Exact Yoogi CT Layer A: fade price stretched >= thresh * std(20) from EMA50."""
    out = pd.DataFrame(0.0, index=px.index, columns=px.columns)
    for col in px.columns:
        c = px[col].values
        ema = pd.Series(c).ewm(span=50, adjust=False).mean().values
        sd = pd.Series(c).diff().abs().rolling(14).mean().values * 1.25  # proxy ATR from daily close-to-close!
        # Even cleaner: rolling 20-day std of price diff or log return * price
        sd = pd.Series(c).pct_change().rolling(20).std().values * c
        z = np.where(sd > 0, (c - ema) / sd, 0.0)
        n = len(c)
        pos = np.zeros(n)
        cur = 0; age = 0
        for i in range(60, n):
            if cur == 0:
                if z[i] <= -thresh: cur = 1; age = 0
                elif z[i] >= thresh: cur = -1; age = 0
            else:
                age += 1
                if hold_mode == "ema50":
                    if (cur == 1 and z[i] >= 0.0) or (cur == -1 and z[i] <= 0.0) or age >= max_days:
                        cur = 0; age = 0
                else:
                    if age >= max_days:
                        cur = 0; age = 0
            pos[i] = cur
        out[col] = pos
    return out


def sig_ema50_ext_cont(px, span=50, cap=2.5):
    """Continuous Yoogi CT Layer A: mean-revert vs EMA(span) normalized by 20d vol."""
    ema = px.ewm(span=span, adjust=False).mean()
    vol = px.pct_change().rolling(20).std() * px
    z = (px - ema) / vol.replace(0, np.nan)
    return (-z.clip(-cap, cap) / cap).fillna(0.0)


def sig_ema_trend_cont(px, fast=20, slow=50, sign=1.0):
    """Yoogi TF Trend (EMA20 vs EMA50) — sign=+1 trend-follow, sign=-1 fade!"""
    ef = px.ewm(span=fast, adjust=False).mean()
    es = px.ewm(span=slow, adjust=False).mean()
    vol = px.pct_change().rolling(20).std() * px
    z = (ef - es) / vol.replace(0, np.nan)
    return (sign * z.clip(-2.5, 2.5) / 2.5).fillna(0.0)


def sig_cci_trap(px, p=20, thr=100.0, hold=10):
    out = pd.DataFrame(0.0, index=px.index, columns=px.columns)
    for col in px.columns:
        s = px[col]
        ma = s.rolling(p).mean()
        md = s.rolling(p).apply(lambda x: np.mean(np.abs(x - np.mean(x))), raw=True)
        cci = ((s - ma) / (0.015 * md.replace(0, np.nan))).fillna(0.0).values
        n = len(cci)
        pos = np.zeros(n); cur = 0; age = 0
        for i in range(p + 1, n):
            if cur == 0:
                if cci[i-1] <= -thr and cci[i] > -thr: cur = 1; age = 0
                elif cci[i-1] >= thr and cci[i] < thr: cur = -1; age = 0
            else:
                age += 1
                if age >= hold: cur = 0; age = 0
            pos[i] = cur
        out[col] = pos
    return out


def sig_tf_pb_daily(px, hold=10, sign=1.0):
    """Daily Yoogi TF EMA20 touch in EMA20/50 trend: sign=+1 orig, sign=-1 inverted!"""
    out = pd.DataFrame(0.0, index=px.index, columns=px.columns)
    for col in px.columns:
        c = px[col].values
        e20 = pd.Series(c).ewm(span=20, adjust=False).mean().values
        e50 = pd.Series(c).ewm(span=50, adjust=False).mean().values
        e50_p5 = np.roll(e50, 5); e50_p5[:5] = e50[:5]
        prev_c = np.roll(c, 1); prev_c[0] = c[0]
        n = len(c); pos = np.zeros(n); cur = 0; age = 0
        for i in range(60, n):
            if cur == 0:
                if e20[i] > e50[i] and e50[i] > e50_p5[i] and c[i] > e50[i] and prev_c[i] <= e20[i] and c[i] > e20[i]:
                    cur = sign; age = 0
                elif e20[i] < e50[i] and e50[i] < e50_p5[i] and c[i] < e50[i] and prev_c[i] >= e20[i] and c[i] < e20[i]:
                    cur = -sign; age = 0
            else:
                age += 1
                if age >= hold: cur = 0; age = 0
            pos[i] = cur
        out[col] = pos
    return out


def sig_cross_mom(px, lb=60, sign=-1.0, reb=20):
    """Reference: Cross-sectional / time-series return fade (compare to Yoogi CT_Ext!)."""
    ret_lb = px.pct_change(lb)
    # 20-phase overlapping
    vol = px.pct_change().rolling(20).std()
    z = (ret_lb / (vol * np.sqrt(lb))).clip(-3, 3) / 3.0
    # Smooth over reb days
    return (sign * z.rolling(reb).mean()).fillna(0.0)


def check_liquid_14utc_exness():
    """Build TRUE 14:00 UTC daily bars from Exness M15 and check ORIG vs INV Rejection, Ext, TF_PB."""
    print(f"\n{'='*110}")
    print("PART 2: EXNESS M15 TRUE 14:00 UTC DAILY BARS (LIQUID LONDON/NY — ZERO 00:00 ROLLOVER SPREAD BUG!)")
    print(f"{'='*110}")
    all_syms = sorted([os.path.basename(p).replace(".parquet", "") for p in glob.glob(os.path.join(M15_DIR, "*.parquet"))])
    yoogi5 = ["EURUSDm", "AUDUSDm", "USDCADm", "EURGBPm", "NZDUSDm"]
    split = pd.Timestamp("2021-01-01", tz="UTC")

    def build_d1_14(sym):
        df = pd.read_parquet(os.path.join(M15_DIR, f"{sym}.parquet"))
        df.index = pd.to_datetime(df["m15"].values * 900, unit="s", utc=True)
        for col in ["bo", "bh", "bl", "bc", "ao", "ah", "al", "ac", "sp_close"]:
            df[col] = df[col].astype(np.float64)
        df = df[(df["bc"] > 0) & (df["ac"] >= df["bc"])]
        # Shift index back by 14h, resample 1D, shift forward by 14h!
        shifted = df.copy()
        shifted.index = shifted.index - pd.Timedelta(hours=14)
        d = shifted.resample("1D", label="left", closed="left").agg({
            "bo": "first", "bh": "max", "bl": "min", "bc": "last",
            "ao": "first", "ah": "max", "al": "min", "ac": "last",
            "sp_close": "last", "n": "sum",
        }).dropna(subset=["bc"])
        d.index = d.index + pd.Timedelta(hours=14)
        # Drop tiny Sunday stubs
        d = d[d["n"] >= 50]
        return d

    for uname, syms in [("YOOGI5", yoogi5), ("FX28", all_syms)]:
        print(f"\n--- {uname} | TRUE 14:00 UTC DAILY BARS | NO TIGHT SL (PURE SIGNAL TEST) ---")
        data = {s: build_d1_14(s) for s in syms}
        med_sp = np.median([((d["ao"] - d["bo"]) / d["bo"] * 10000.0).median() for d in data.values()])
        print(f"  (Median entry Bid/Ask spread at 14:00 UTC = {med_sp:.2f} bp)")
        for h in [1, 3, 5, 10, 20]:
            buckets = {k: [] for k in ["ORIG_Rejection", "ORIG_Rejection_Ext1", "ORIG_CCI_150", "ORIG_CT_Ext15", "ORIG_CT_Ext20", "ORIG_CT_Ext25", "ORIG_TF_PB_Touch", "ORIG_Displacement", "ORIG_RF_Flip"]}
            buckets_oos = {k: [] for k in buckets}
            buckets_grs = {k: [] for k in buckets}
            for sym, d in data.items():
                o, h_, l, c = d["bo"].values, d["bh"].values, d["bl"].values, d["bc"].values
                ao, bo, ac, bc = d["ao"].values, d["bo"].values, d["ac"].values, d["bc"].values
                mo, mc = 0.5*(bo+ao), 0.5*(bc+ac)
                e20 = pd.Series(c).ewm(span=20, adjust=False).mean().values
                e50 = pd.Series(c).ewm(span=50, adjust=False).mean().values
                e50p5 = np.roll(e50, 5); e50p5[:5] = e50[:5]
                pc = np.roll(c, 1); pc[0] = c[0]
                tr = np.maximum(h_-l, np.maximum(np.abs(h_-pc), np.abs(l-pc)))
                atr = pd.Series(tr).ewm(alpha=1/14, adjust=False).mean().values
                ma = pd.Series(c).rolling(20).mean()
                md = pd.Series(c).rolling(20).apply(lambda x: np.mean(np.abs(x - np.mean(x))), raw=True)
                cci = ((pd.Series(c) - ma) / (0.015 * md.replace(0, np.nan))).fillna(0.0).values
                pcci = np.roll(cci, 1); pcci[0] = 0
                rng = np.maximum(h_-l, 1e-12)
                body = np.abs(c - o)
                lw = np.minimum(o, c) - l
                uw = h_ - np.maximum(o, c)
                cb, cs = (c - l) / rng, (h_ - c) / rng
                ext = np.abs(c - e50) / np.maximum(atr, 1e-12)
                rej_b = (lw >= 0.5*atr) & (cb >= 0.6) & (lw > body)
                rej_s = (uw >= 0.5*atr) & (cs >= 0.6) & (uw > body)
                # RF flip
                ad = pd.Series(c).diff().abs().fillna(0.0)
                sr = 0.5*((ad.ewm(span=27, adjust=False).mean().ewm(span=53, adjust=False).mean()*1.5).values +
                          (ad.ewm(span=55, adjust=False).mean().ewm(span=109, adjust=False).mean()*2.6).values)
                filt = np.empty(len(c)); filt[0] = c[0]
                up = np.zeros(len(c)); dn = np.zeros(len(c)); lc = np.zeros(len(c))
                for i in range(1, len(c)):
                    px, pv, rr = c[i], filt[i-1], sr[i]
                    nf = (pv if px-rr < pv else px-rr) if px > pv else (pv if px+rr > pv else px+rr)
                    filt[i] = nf
                    if nf > pv: up[i] = up[i-1]+1; dn[i]=0
                    elif nf < pv: dn[i] = dn[i-1]+1; up[i]=0
                    else: up[i]=up[i-1]; dn[i]=dn[i-1]
                    lc[i] = 1 if (px>nf and up[i]>0) else (-1 if (px<nf and dn[i]>0) else lc[i-1])
                plc = np.roll(lc, 1); plc[0] = 0
                sigs = {
                    "ORIG_Rejection": np.where(rej_b, 1, np.where(rej_s, -1, 0)),
                    "ORIG_Rejection_Ext1": np.where(rej_b & (c<e50) & (ext>=1.0), 1, np.where(rej_s & (c>e50) & (ext>=1.0), -1, 0)),
                    "ORIG_CCI_150": np.where((pcci<=-150)&(cci>-150), 1, np.where((pcci>=150)&(cci<150), -1, 0)),
                    "ORIG_CT_Ext15": np.where((c<e50)&(ext>=1.5), 1, np.where((c>e50)&(ext>=1.5), -1, 0)),
                    "ORIG_CT_Ext20": np.where((c<e50)&(ext>=2.0), 1, np.where((c>e50)&(ext>=2.0), -1, 0)),
                    "ORIG_CT_Ext25": np.where((c<e50)&(ext>=2.5), 1, np.where((c>e50)&(ext>=2.5), -1, 0)),
                    "ORIG_TF_PB_Touch": np.where((e20>e50)&(e50>e50p5)&(c>e50)&(l<=e20)&(c>e20), 1,
                                                 np.where((e20<e50)&(e50<e50p5)&(c<e50)&(h_>=e20)&(c<e20), -1, 0)),
                    "ORIG_Displacement": np.where((c>o)&(body>=0.8*atr)&(cb>=0.7), 1,
                                                  np.where((c<o)&(body>=0.8*atr)&(cs>=0.7), -1, 0)),
                    "ORIG_RF_Flip": np.where((c>filt)&(up>0)&(plc==-1), 1, np.where((c<filt)&(dn>0)&(plc==1), -1, 0)),
                }
                # Non-overlapping! Wait h bars before taking another signal on same pair
                n = len(d)
                for k, sg in sigs.items():
                    i = 60
                    while i < n - h - 1:
                        dv = int(sg[i])
                        if dv == 0:
                            i += 1; continue
                        ei = i + 1; xi = ei + h
                        rn = ((bc[xi] - ao[ei]) / ao[ei] if dv == 1 else (bo[ei] - ac[xi]) / bo[ei]) * 10000.0
                        rg = dv * (mc[xi] - mo[ei]) / mo[ei] * 10000.0
                        buckets[k].append(rn)
                        buckets_grs[k].append(rg)
                        buckets_oos[k].append(d.index[ei] >= split)
                        i = xi  # non-overlapping!
            print(f"\n  [Horizon h={h:2d} days | Non-overlapping]")
            for k in buckets:
                na = np.array(buckets[k]); ga = np.array(buckets_grs[k]); oo = np.array(buckets_oos[k])
                if len(na) < 30: continue
                def mst(x):
                    m = x.mean(); sd = x.std(ddof=1)
                    return m, m / (sd / np.sqrt(len(x))) if sd > 0 else 0
                mg, _ = mst(ga); mn, tn = mst(na); md, td = mst(na[~oo]); mo_, to_ = mst(na[oo])
                # Also flag inverted if GROSS very negative!
                tag = " <-- POS!" if (md > 0 and mo_ > 0 and tn > 1.8) else (" <-- INV?" if (mg < -3.0 and (-(ga - (ga-na))).mean() > 0) else "")
                if tag == " <-- INV?":
                    # Check exact flipped net (flipping pays spread too!)
                    pass
                print(f"    {k:22s} n={len(na):5d} GRS={mg:+6.2f}bp NET={mn:+6.2f}bp (t={tn:+5.2f}) | D={md:+6.2f}({td:+4.1f}) O={mo_:6.2f}({to_:+4.1f}){tag}")


if __name__ == "__main__":
    t0 = time.time()
    prices = load_h10_pairs()
    print(f"Loaded H.10: {prices.shape[0]} days, {prices.shape[1]} pairs ({str(prices.index[0])[:10]}..{str(prices.index[-1])[:10]})")
    cross21 = [p for p in prices.columns if "USD" not in p]
    all28 = list(prices.columns)

    for uname, plist in [("YOOGI5", YOOGI5), ("MAJORS7", MAJORS7), ("CROSS21", cross21), ("FX28", all28)]:
        print(f"\n{'='*110}")
        print(f"PART 1: 26.9-YEAR FED H.10 ({uname}, {len(plist)} pairs)  |  2000-2026  |  4 ERAS: 00-07, 08-14, 15-20, 21-26")
        print(f"{'='*110}")
        test_h10_portfolio(prices, plist, "CT_Ext_Cont_EMA20",      lambda p: sig_ema50_ext_cont(p, 20), 2.5)
        test_h10_portfolio(prices, plist, "CT_Ext_Cont_EMA50",      lambda p: sig_ema50_ext_cont(p, 50), 2.5)
        test_h10_portfolio(prices, plist, "CT_Ext_Cont_EMA100",     lambda p: sig_ema50_ext_cont(p, 100), 2.5)
        test_h10_portfolio(prices, plist, "CT_Ext_Disc_1.5_toEMA",  lambda p: sig_ema50_ext_discrete(p, 1.5, "ema50", 30), 2.5)
        test_h10_portfolio(prices, plist, "CT_Ext_Disc_2.0_toEMA",  lambda p: sig_ema50_ext_discrete(p, 2.0, "ema50", 30), 2.5)
        test_h10_portfolio(prices, plist, "CT_Ext_Disc_2.0_20d",    lambda p: sig_ema50_ext_discrete(p, 2.0, "time", 20), 2.5)
        test_h10_portfolio(prices, plist, "CCI_Trap_100_10d",       lambda p: sig_cci_trap(p, 20, 100, 10), 2.5)
        test_h10_portfolio(prices, plist, "CCI_Trap_150_20d",       lambda p: sig_cci_trap(p, 20, 150, 20), 2.5)
        test_h10_portfolio(prices, plist, "TF_EMA20_50_Follow",     lambda p: sig_ema_trend_cont(p, 20, 50, +1.0), 2.5)
        test_h10_portfolio(prices, plist, "TF_EMA20_50_Fade",       lambda p: sig_ema_trend_cont(p, 20, 50, -1.0), 2.5)
        test_h10_portfolio(prices, plist, "TF_PB_Touch_10d_Orig",   lambda p: sig_tf_pb_daily(p, 10, +1.0), 2.5)
        test_h10_portfolio(prices, plist, "TF_PB_Touch_10d_Inv",    lambda p: sig_tf_pb_daily(p, 10, -1.0), 2.5)
        test_h10_portfolio(prices, plist, "Ref_Fade_60d_20ph",      lambda p: sig_cross_mom(p, 60, -1.0, 20), 2.5)
        test_h10_portfolio(prices, plist, "Ref_Mom_252d_20ph",      lambda p: sig_cross_mom(p, 252, +1.0, 20), 2.5)

    check_liquid_14utc_exness()
    print(f"\nDone in {time.time() - t0:.1f}s")
