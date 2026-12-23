"""Parse all 6 YoogiGotobiAuto MT5 Strategy Tester reports (FULL & OOS across 3 modes)."""
import json
import math
import re
from pathlib import Path
from bs4 import BeautifulSoup
import numpy as np
import pandas as pd

DIR = Path(r"D:\Project\yoogi 1fa\research\Yoogi Gotobi Final\mt5_reports")

def num(s):
    return float(re.sub(r"[^\d.\-]", "", s.replace(" ", "").replace("\xa0", ""))) if re.search(r"\d", s) else 0.0

def parse_one(nm, d0, d1):
    p = DIR / f"YGAUTO-{nm}.htm"
    soup = BeautifulSoup(p.read_bytes().decode("utf-16"), "lxml")
    kv = {}; deals = []; in_d = False
    for tr in soup.select("tr"):
        cells = [c.get_text(" ", strip=True).replace("\xa0", " ") for c in tr.find_all(["th", "td"], recursive=False)]
        if cells == ["Deals"]: in_d = True; continue
        if in_d and len(cells) >= 13 and re.fullmatch(r"\d{4}\.\d\d\.\d\d \d\d:\d\d:\d\d", cells[0]):
            deals.append({
                "time": cells[0], "symbol": cells[2], "type": cells[3], "dir": cells[4],
                "vol": num(cells[5]), "px": num(cells[6]),
                "comm": num(cells[8]), "swap": num(cells[9]), "profit": num(cells[10]),
                "balance": num(cells[11]), "comment": cells[12],
            })
        else:
            for i in range(len(cells) - 1):
                k = cells[i].rstrip(":")
                if k in ("History Quality", "Initial Deposit", "Total Net Profit", "Profit Factor",
                         "Recovery Factor", "Equity Drawdown Relative", "Margin Level",
                         "Total Trades", "Profit Trades (% of total)"):
                    kv[k] = cells[i + 1]
    ddf = pd.DataFrame(deals)
    tr = ddf[ddf["type"].isin(["buy", "sell"])].copy()
    tr["net"] = tr["profit"] + tr["swap"] + tr["comm"]
    tr["dt"] = pd.to_datetime(tr["time"], format="%Y.%m.%d %H:%M:%S")
    init = num(kv.get("Initial Deposit", "100000"))
    final = float(tr["balance"].iloc[-1])
    years = (pd.Timestamp(d1) - pd.Timestamp(d0)).days / 365.2425
    cagr = (final / init) ** (1.0 / years) - 1.0
    bidx = pd.bdate_range(d0, d1)
    bd = tr.groupby(tr["dt"].dt.normalize())["balance"].last().reindex(bidx).ffill().fillna(init)
    dret = bd.pct_change().fillna(0.0); dret.iloc[0] = bd.iloc[0] / init - 1.0
    sh = float(dret.mean() / dret.std(ddof=1) * math.sqrt(252.0))
    outs = tr[tr["dir"] == "out"].copy()
    uj_px = tr[tr["symbol"].str.contains("USDJPY")].groupby(tr["dt"].dt.normalize())["px"].last().reindex(bidx).ffill().bfill()
    ej_px = tr[tr["symbol"].str.contains("EURJPY")].groupby(tr["dt"].dt.normalize())["px"].last().reindex(bidx).ffill().bfill()
    notional = [r["vol"] * 100000.0 * (float(ej_px.get(r["dt"].normalize(), r["px"])) / float(uj_px.get(r["dt"].normalize(), 130.0))) if "EURJPY" in r["symbol"] else r["vol"] * 100000.0 for _, r in outs.iterrows()]
    prev_bal = (outs["balance"] - outs["net"]).clip(lower=1.0).to_numpy()
    rb = outs["net"].to_numpy() / prev_bal
    lr = np.array(notional) / prev_bal
    stress = {}
    for sbp in (0.5, 1.0, 1.5):
        eq = np.cumprod(1.0 + np.clip(rb - sbp * 1e-4 * lr, -0.95, 2.0))
        pk = np.maximum.accumulate(np.insert(eq, 0, 1.0))[1:]
        stress[f"+{sbp:.1f}bp"] = f"{(eq[-1]**(1/years)-1)*100:+.2f}% / {(1-eq/pk).max()*100:.2f}%"
    yr_pnl = tr.groupby(tr["dt"].dt.year)["net"].sum().to_dict()
    yr_pct = {}; bp = init
    for y in sorted(yr_pnl):
        be = bp + float(yr_pnl[y]); yr_pct[int(y)] = round((be / bp - 1.0) * 100.0, 2); bp = be
    sl_hits = int(outs["comment"].str.contains("sl ", case=False, na=False).sum())
    return dict(
        name=nm, quality=kv.get("History Quality"), end_bal=round(final, 2),
        recon_diff=round(num(kv["Total Net Profit"]) - float(tr["net"].sum()), 4),
        swap=round(float(tr["swap"].sum()), 2), comm=round(float(tr["comm"].sum()), 2),
        cagr_pct=round(cagr * 100, 2), eq_dd=kv.get("Equity Drawdown Relative"),
        pf=kv.get("Profit Factor"), rf=kv.get("Recovery Factor"), sharpe_daily=round(sh, 2),
        margin_min=kv.get("Margin Level"), trades=kv.get("Total Trades"),
        win_rate=kv.get("Profit Trades (% of total)"), sl_hits=sl_hits,
        stress=stress, yearly_pct=yr_pct
    )

res = {}
for nm, d0, d1 in [
    ("BALANCED_FULL", "2015-08-10", "2026-12-18"), ("BALANCED_OOS", "2021-01-01", "2026-12-18"),
    ("SAFE_FULL",     "2015-08-10", "2026-12-18"), ("SAFE_OOS",     "2021-01-01", "2026-12-18"),
    ("GROWTH_FULL",   "2015-08-10", "2026-12-18"), ("GROWTH_OOS",   "2021-01-01", "2026-12-18"),
]:
    r = parse_one(nm, d0, d1); res[nm] = r
    print(f"{nm:<15} | ${r['end_bal']:>11,.2f} | CAGR={r['cagr_pct']:>+6.2f}% | EqDD={r['eq_dd'].split()[0]:>6} | PF={r['pf']:>4} | Sh={r['sharpe_daily']:>+.2f} | Trd={r['trades']:>4} SL={r['sl_hits']} | +1bp:{r['stress']['+1.0bp']:>16} | +1.5bp:{r['stress']['+1.5bp']:>16} | Rec={r['recon_diff']:.2f} Swp={r['swap']:.2f}")
    if "FULL" in nm:
        print(f"  Yearly%: {r['yearly_pct']}")
(DIR / "final_summary.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
print("Saved final_summary.json")
