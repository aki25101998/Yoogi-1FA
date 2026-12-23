import os, time
import numpy as np
import pandas as pd

H10_DIR = r"D:\Yoogi Backtest\FX28-20261220\h10"
M15_DIR = r"D:\Yoogi Backtest\FX28-20261220\m15"
CROSS14 = ["AUDCAD", "AUDCHF", "CADCHF", "EURAUD", "EURCAD", "EURCHF", "EURGBP",
           "EURNZD", "GBPAUD", "GBPCAD", "GBPCHF", "GBPNZD", "NZDCAD", "NZDCHF"]
YOOGI5 = ["EURUSD", "AUDUSD", "USDCAD", "EURGBP", "NZDUSD"]
ERAS = [("2000-01-01", "2007-12-31"), ("2008-01-01", "2014-12-31"),
        ("2015-01-01", "2020-12-31"), ("2021-01-01", "2026-12-31")]


def load_h10(plist):
    usd_per = {}
    dates = None
    for c in ["EUR", "GBP", "AUD", "NZD", "CAD", "CHF", "JPY"]:
        df = pd.read_csv(os.path.join(H10_DIR, f"FX_{c}.csv"), parse_dates=["date"]).set_index("date")
        usd_per[c] = df["usd_per_currency"]
        dates = df.index if dates is None else dates.intersection(df.index)
    u = pd.DataFrame({c: usd_per[c].loc[dates] for c in usd_per})
    u["USD"] = 1.0
    return pd.DataFrame({p: u[p[:3]] / u[p[3:]] for p in plist}, index=dates).dropna()


def load_m15(sym):
    df = pd.read_parquet(os.path.join(M15_DIR, f"{sym}m.parquet"))
    df.index = pd.to_datetime(df["m15"].values * 900, unit="s", utc=True)
    for col in ["bo", "bh", "bl", "bc", "ao", "ah", "al", "ac"]:
        df[col] = df[col].astype(np.float64)
    return df[(df["bc"] > 0) & (df["ac"] >= df["bc"])]


def build_d1(df, hour=14):
    sh = df.copy()
    sh.index = sh.index - pd.Timedelta(hours=hour)
    d = sh.resample("1D", label="left", closed="left").agg({
        "bo": "first", "bh": "max", "bl": "min", "bc": "last",
        "ao": "first", "ah": "max", "al": "min", "ac": "last", "n": "sum",
    }).dropna(subset=["bc"])
    d.index = (d.index + pd.Timedelta(hours=hour)).normalize()
    return d[d["n"] >= 40]


def stats(r):
    r = r.dropna()
    if len(r) < 60 or r.std() == 0:
        return 0.0, 0.0, 0.0, 0.0
    sh = r.mean() / r.std() * np.sqrt(252.0)
    vol = r.std() * np.sqrt(252.0) * 100.0
    eq = (1.0 + r).cumprod()
    yrs = max((r.index[-1] - r.index[0]).days / 365.25, 0.1)
    cagr = (eq.iloc[-1] ** (1.0 / yrs) - 1.0) * 100.0
    dd = ((eq / eq.cummax()) - 1.0).min() * 100.0
    return sh, cagr, dd, vol


def sim_portfolio(mid_c, sp_frac, alive, raw_sig, label, extra_bp=0.0, is_h10=False, target_vol=0.10, gross_cap=5.0):
    rets = mid_c.pct_change().fillna(0.0)
    vol20 = rets.rolling(20).std().replace(0, np.nan).shift(1) * np.sqrt(252.0)
    pos = raw_sig.shift(1).where(alive.shift(1, fill_value=False), 0.0).fillna(0.0)
    w = pos / (vol20 * np.sqrt(mid_c.shape[1]))
    w = w.replace([np.inf, -np.inf], 0.0).fillna(0.0) * target_vol
    gross = w.abs().sum(axis=1)
    w = w.mul((gross_cap / gross).clip(upper=1.0), axis=0)
    grs = (w * rets).sum(axis=1)
    dw = w.diff().abs().fillna(0.0)
    if is_h10:
        net = (grs - dw.sum(axis=1) * (2.5 / 2.0 / 10000.0)).iloc[120:]
        net5 = (grs - dw.sum(axis=1) * (5.0 / 2.0 / 10000.0)).iloc[120:]
        sh, cagr, dd, vol = stats(net)
        sh5, _, _, _ = stats(net5)
        eras = [stats(net.loc[s0:s1])[0] for s0, s1 in ERAS]
        # Worst single day
        worst_d = net.min() * 100.0
        print(f"  {label:38s} Sh={sh:+5.2f} Sh5={sh5:+5.2f} CAGR={cagr:+5.2f}% DD={dd:6.2f}% Vol={vol:4.1f}% WDay={worst_d:+5.2f}% | {' '.join(f'{e:+5.2f}' for e in eras)} ({sum(e>0 for e in eras)}/4+)")
        return net
    else:
        cost = (dw * (0.5 * sp_frac + extra_bp / 2.0 / 10000.0)).sum(axis=1)
        s0 = pd.Timestamp("2016-01-01", tz="UTC")
        net = (grs - cost).loc[s0:]
        cost1 = (dw * (0.5 * sp_frac + (extra_bp + 1.0) / 2.0 / 10000.0)).sum(axis=1)
        net1 = (grs - cost1).loc[s0:]
        sh, cagr, dd, vol = stats(net)
        shd, _, _, _ = stats(net.loc[:pd.Timestamp("2020-12-31", tz="UTC")])
        sho, _, _, _ = stats(net.loc[pd.Timestamp("2021-01-01", tz="UTC"):])
        sh1, _, _, _ = stats(net1)
        y26 = ((1.0 + net.loc[pd.Timestamp("2026-01-01", tz="UTC"):]).prod() - 1.0) * 100.0
        print(f"  {label:38s} ShA={sh:+5.2f} D={shd:+5.2f} O={sho:+5.2f} +1bp={sh1:+5.2f} CAGR={cagr:+5.2f}% DD={dd:6.2f}% Vol={vol:4.1f}% 2026={y26:+5.1f}%")
        return net


def sig_ct_ext(px, span=50, thr=1.5, exit_z=0.0, max_days=30, sl_s=None, dca2=False, dca_step_s=1.0, vol_filter=None):
    """Yoogi CT Layer A (+ optional bounded 2-step DCA with hard SL, optional vol filter)."""
    out = pd.DataFrame(0.0, index=px.index, columns=px.columns)
    for col in px.columns:
        c = px[col].values
        ema = pd.Series(c).ewm(span=span, adjust=False).mean().values
        r = pd.Series(c).pct_change().fillna(0.0)
        sd_pct = r.rolling(20).std().values
        sd = sd_pct * c
        v20 = r.rolling(20).std().values
        v60 = r.rolling(60).std().values
        z = np.where(sd > 0, (c - ema) / sd, 0.0)
        n = len(c); pos = np.zeros(n)
        cur = 0; legs = 0; age = 0; entry_px = 0.0; entry_sd = 0.0
        for i in range(max(span, 65), n):
            if cur == 0:
                vf_ok = True
                if vol_filter == "lo": vf_ok = v20[i] < v60[i]
                elif vol_filter == "hi": vf_ok = v20[i] > v60[i]
                if vf_ok and z[i] <= -thr:
                    cur = 1; legs = 1; age = 0; entry_px = c[i]; entry_sd = sd[i]
                elif vf_ok and z[i] >= thr:
                    cur = -1; legs = 1; age = 0; entry_px = c[i]; entry_sd = sd[i]
            else:
                age += 1
                pnl_s = cur * (c[i] - entry_px) / entry_sd if entry_sd > 0 else 0.0
                # Optional bounded 2-step DCA (ONLY 1 extra equal-size leg at -dca_step_s sigma!)
                if dca2 and legs == 1 and pnl_s <= -dca_step_s:
                    legs = 2
                    entry_px = 0.5 * (entry_px + c[i])  # avg price of 2 equal legs
                    pnl_s = cur * (c[i] - entry_px) / entry_sd if entry_sd > 0 else 0.0
                hit_sl = (sl_s is not None and pnl_s <= -sl_s)
                hit_tp = (cur == 1 and z[i] >= exit_z) or (cur == -1 and z[i] <= -exit_z)
                if hit_sl or hit_tp or age >= max_days:
                    cur = 0; legs = 0; age = 0
            pos[i] = cur * (legs if dca2 else 1) * (0.5 if dca2 else 1.0)
        out[col] = pos
    return out


def sig_ct_ext_with_turn(px, span=50, thr=1.5, max_days=30, sl_s=None):
    """Idea 12: D1 CT_Ext >= thr, WAIT for close turning back in trade direction (momentum confirm)."""
    out = pd.DataFrame(0.0, index=px.index, columns=px.columns)
    for col in px.columns:
        c = px[col].values
        ema = pd.Series(c).ewm(span=span, adjust=False).mean().values
        sd = pd.Series(c).pct_change().rolling(20).std().values * c
        z = np.where(sd > 0, (c - ema) / sd, 0.0)
        n = len(c); pos = np.zeros(n)
        armed = 0; arm_age = 0; cur = 0; age = 0; epx = 0.0; esd = 0.0
        for i in range(max(span, 25), n):
            if cur == 0:
                if z[i] <= -thr: armed = 1; arm_age = 0
                elif z[i] >= thr: armed = -1; arm_age = 0
                elif armed != 0:
                    arm_age += 1
                    if arm_age > 10 or (armed == 1 and z[i] > -0.5) or (armed == -1 and z[i] < 0.5):
                        armed = 0
                if armed == 1 and c[i] > c[i - 1]:
                    cur = 1; armed = 0; age = 0; epx = c[i]; esd = sd[i]
                elif armed == -1 and c[i] < c[i - 1]:
                    cur = -1; armed = 0; age = 0; epx = c[i]; esd = sd[i]
            else:
                age += 1
                pnl_s = cur * (c[i] - epx) / esd if esd > 0 else 0.0
                if (sl_s is not None and pnl_s <= -sl_s) or (cur == 1 and z[i] >= 0) or (cur == -1 and z[i] <= 0) or age >= max_days:
                    cur = 0; age = 0
            pos[i] = cur
        out[col] = pos
    return out


def sig_xs_rev(px, lb=60, reb=20):
    r = px.pct_change(lb)
    vol = px.pct_change().rolling(20).std()
    z = r / (vol * np.sqrt(lb)).replace(0, np.nan)
    z = z.sub(z.mean(axis=1), axis=0)
    return (-z.clip(-3, 3) / 3.0).rolling(reb).mean().fillna(0.0)


def main():
    t0 = time.time()
    # 1. H.10 26.9Y test on CROSS14
    h10 = load_h10(CROSS14)
    alive_h = pd.DataFrame(True, index=h10.index, columns=h10.columns)
    sp_h = pd.DataFrame(0.0, index=h10.index, columns=h10.columns)
    print(f"{'='*115}")
    print("PART 1: 26.9-YEAR FED H.10 — CROSS14 (EX-USD, EX-JPY, 14 SWAP-FREE CROSSES) — IDEA SWEEP")
    print(f"{'='*115}")
    cfgs = [
        ("CT_EMA30_z1.5_toEMA_30d",       lambda p: sig_ct_ext(p, 30, 1.5, 0.0, 30)),
        ("CT_EMA50_z1.5_toEMA_30d",       lambda p: sig_ct_ext(p, 50, 1.5, 0.0, 30)),
        ("CT_EMA50_z1.5_toEMA_60d",       lambda p: sig_ct_ext(p, 50, 1.5, 0.0, 60)),
        ("CT_EMA50_z1.5_SL4_toEMA",       lambda p: sig_ct_ext(p, 50, 1.5, 0.0, 30, sl_s=4.0)),
        ("CT_EMA50_z1.5_DCA2_noSL",       lambda p: sig_ct_ext(p, 50, 1.5, 0.0, 40, dca2=True, dca_step_s=1.0)),
        ("CT_EMA50_z1.5_DCA2_SL4",        lambda p: sig_ct_ext(p, 50, 1.5, 0.0, 40, sl_s=4.0, dca2=True, dca_step_s=1.0)),
        ("CT_EMA50_z1.5_TURN_30d",        lambda p: sig_ct_ext_with_turn(p, 50, 1.5, 30)),
        ("CT_EMA50_z1.5_TURN_SL4",        lambda p: sig_ct_ext_with_turn(p, 50, 1.5, 30, sl_s=4.0)),
        ("CT_EMA50_z1.5_LoVolOnly",       lambda p: sig_ct_ext(p, 50, 1.5, 0.0, 30, vol_filter="lo")),
        ("CT_EMA50_z1.5_HiVolOnly",       lambda p: sig_ct_ext(p, 50, 1.5, 0.0, 30, vol_filter="hi")),
        ("CT_EMA100_z1.5_toEMA_45d",      lambda p: sig_ct_ext(p, 100, 1.5, 0.0, 45)),
        ("CT_EMA50_z1.5_toEMA_SM5",       lambda p: sig_ct_ext(p, 50, 1.5, 0.0, 30).rolling(5).mean()),
        ("CT_EMA50_z1.5_toEMA_SM10",      lambda p: sig_ct_ext(p, 50, 1.5, 0.0, 30).rolling(10).mean()),
        ("Ref_CROSS14_XS_60_20",          lambda p: sig_xs_rev(p, 60, 20)),
        ("Combo_50CT_50XS",               lambda p: 0.5 * sig_ct_ext(p, 50, 1.5, 0.0, 30).rolling(5).mean() + 0.5 * sig_xs_rev(p, 60, 20)),
    ]
    h10_nets = {}
    for lbl, fn in cfgs:
        h10_nets[lbl] = sim_portfolio(h10, sp_h, alive_h, fn(h10), lbl, is_h10=True)

    # 2. Exness Real Bid/Ask D1 (14:00 UTC) test on CROSS14
    print(f"\n{'='*115}")
    print("PART 2: EXNESS REAL BID/ASK D1 (14:00 UTC, 2016-2026, SWAP=0) — CROSS14")
    print(f"{'='*115}")
    d1s = {p: build_d1(load_m15(p), 14) for p in CROSS14}
    idx = pd.DatetimeIndex(sorted(set().union(*[d.index for d in d1s.values()])))
    mid_c = pd.DataFrame({p: (0.5 * (d["bc"] + d["ac"])).reindex(idx) for p, d in d1s.items()}).ffill()
    bo = pd.DataFrame({p: d["bo"].reindex(idx) for p, d in d1s.items()}).ffill()
    ao = pd.DataFrame({p: d["ao"].reindex(idx) for p, d in d1s.items()}).ffill()
    sp = ((ao - bo) / (0.5 * (ao + bo))).fillna(0.00025)
    alive = pd.DataFrame({p: d["bc"].reindex(idx).notna() for p, d in d1s.items()})
    ex_nets = {}
    for lbl, fn in cfgs:
        ex_nets[lbl] = sim_portfolio(mid_c, sp, alive, fn(mid_c), lbl, is_h10=False)

    # 3. Print yearly returns for the best Yoogi CT candidate + XS benchmark
    print(f"\n{'='*115}")
    print("PART 3: YEARLY RETURNS (EXNESS REAL BID/ASK, SWAP=0, ~10% TARGET VOL SCALE)")
    print(f"{'='*115}")
    for key in ["CT_EMA50_z1.5_toEMA_30d", "CT_EMA50_z1.5_TURN_30d", "CT_EMA50_z1.5_DCA2_noSL", "Ref_CROSS14_XS_60_20"]:
        r = ex_nets[key]
        yr = r.groupby(r.index.year).apply(lambda x: ((1.0 + x).prod() - 1.0) * 100.0)
        s = " | ".join(f"{y}:{v:+5.1f}%" for y, v in yr.items())
        print(f"  {key:28s}: {s}")

    # 4. Also check SNB Jan 15, 2015 impact on H.10 CT_EMA50_z1.5_toEMA_30d
    snb = h10_nets["CT_EMA50_z1.5_toEMA_30d"].loc["2015-01-01":"2015-02-01"]
    print(f"\nSNB Jan 2015 shock (H.10 worst day in Jan 2015): {snb.idxmin().date()} = {snb.min()*100:+.2f}%")

    # 5. Quick check: Yoogi CT on 26.9Y H.10 with different hour? Already checked 14 UTC on Exness; check 08 UTC & 20 UTC on Exness for CT_EMA50_z1.5_toEMA_30d
    print(f"\n{'='*115}")
    print("PART 4: ENTRY HOUR ROBUSTNESS (EXNESS REAL BID/ASK, CROSS14, CT_EMA50_z1.5_toEMA_30d)")
    print(f"{'='*115}")
    m15_cache = {p: load_m15(p) for p in CROSS14}
    for hr in [8, 12, 14, 16, 20]:
        dh = {p: build_d1(m15_cache[p], hr) for p in CROSS14}
        ih = pd.DatetimeIndex(sorted(set().union(*[d.index for d in dh.values()])))
        mc = pd.DataFrame({p: (0.5*(d["bc"]+d["ac"])).reindex(ih) for p, d in dh.items()}).ffill()
        b_ = pd.DataFrame({p: d["bo"].reindex(ih) for p, d in dh.items()}).ffill()
        a_ = pd.DataFrame({p: d["ao"].reindex(ih) for p, d in dh.items()}).ffill()
        sp_ = ((a_-b_)/(0.5*(a_+b_))).fillna(0.00025)
        al_ = pd.DataFrame({p: d["bc"].reindex(ih).notna() for p, d in dh.items()})
        sim_portfolio(mc, sp_, al_, sig_ct_ext(mc, 50, 1.5, 0.0, 30), f"CT_EMA50_z1.5_Hour={hr:02d}UTC", is_h10=False)

    # 6. Check per-pair standalone H.10 (26.9Y) Sharpe for CT_EMA50_z1.5_toEMA_30d on CROSS14
    print(f"\n{'='*115}")
    print("PART 5: PER-PAIR 26.9Y H.10 SHARPE (CT_EMA50_z1.5_toEMA_30d, 2.5bp RT)")
    print(f"{'='*115}")
    pos_all = sig_ct_ext(h10, 50, 1.5, 0.0, 30).shift(1).fillna(0.0)
    rets_h = h10.pct_change().fillna(0.0)
    pair_sh = []
    for p in CROSS14:
        turn = pos_all[p].diff().abs().fillna(0.0)
        rn = (pos_all[p] * rets_h[p] - turn * 1.25 / 10000.0).iloc[120:]
        sh_p, _, _, _ = stats(rn)
        pair_sh.append((p, sh_p))
    print("  " + " | ".join(f"{p}:{s:+.2f}" for p, s in sorted(pair_sh, key=lambda x: -x[1])))
    print(f"  Positive pairs: {sum(s > 0 for _, s in pair_sh)}/14")

    print(f"\nDone in {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
