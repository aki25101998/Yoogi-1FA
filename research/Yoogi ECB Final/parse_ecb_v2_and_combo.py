"""Compare YoogiECBAuto v2.00 (vol20>vol60 + noNFP) vs v1.00 vs YoogiGotobiAuto v1.00 on MT5 Model=4."""
import hashlib
import json
import math
import re
from pathlib import Path
from bs4 import BeautifulSoup
import numpy as np
import pandas as pd

ECB_DIR = Path(r"D:\Project\yoogi 1fa\research\Yoogi ECB Final")
GOT_DIR = Path(r"D:\Project\yoogi 1fa\research\Yoogi Gotobi Final")
START = "2015-08-10"
END = "2026-12-18"
BIZ = pd.bdate_range(START, END)


def num(s):
    return float(re.sub(r"[^\d.\-]", "", s.replace(" ", "").replace("\xa0", ""))) if re.search(r"\d", s) else 0.0


def parse_htm(path: Path) -> dict:
    raw = path.read_bytes()
    text = raw.decode("utf-16") if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else raw.decode("utf-8", errors="ignore")
    soup = BeautifulSoup(text, "lxml")
    kv, deals = {}, []
    in_d = False
    for tr in soup.select("tr"):
        cells = [c.get_text(" ", strip=True).replace("\xa0", " ") for c in tr.find_all(["th", "td"], recursive=False)]
        if not cells: continue
        if cells == ["Deals"]: in_d = True; continue
        if in_d:
            if len(cells) >= 13 and re.fullmatch(r"\d{4}\.\d\d\.\d\d \d\d:\d\d:\d\d", cells[0]):
                deals.append({"time": cells[0], "symbol": cells[2], "type": cells[3], "dir": cells[4],
                              "vol": num(cells[5]), "px": num(cells[6]), "comm": num(cells[8]),
                              "swap": num(cells[9]), "profit": num(cells[10]), "balance": num(cells[11]), "comment": cells[12]})
        else:
            for i in range(len(cells) - 1):
                k = cells[i].rstrip(":")
                if k in ("Initial Deposit", "Total Net Profit", "Profit Factor", "Equity Drawdown Relative"):
                    kv[k] = cells[i + 1]
    tr = pd.DataFrame(deals)
    tr = tr[tr["type"].isin(["buy", "sell"])].copy()
    tr["net"] = tr["profit"] + tr["swap"] + tr["comm"]
    tr["dt"] = pd.to_datetime(tr["time"], format="%Y.%m.%d %H:%M:%S")
    init = num(kv.get("Initial Deposit", "100000"))
    final = float(tr["balance"].iloc[-1])
    rep_net = num(kv.get("Total Net Profit", "0"))
    yrs = (pd.Timestamp(END) - pd.Timestamp(START)).days / 365.2425
    cagr = (final / init) ** (1.0 / yrs) - 1.0
    bd = tr.groupby(tr["dt"].dt.normalize())["balance"].last().reindex(BIZ).ffill().fillna(init)
    dret = bd.pct_change().fillna(0.0); dret.iloc[0] = bd.iloc[0] / init - 1.0

    def sl(s):
        eq = (1.0 + s).cumprod(); yy = (s.index[-1] - s.index[0]).days / 365.2425
        cg = float(eq.iloc[-1] ** (1.0 / yy) - 1.0) * 100.0
        dd = float((1.0 - eq / eq.cummax()).max()) * 100.0
        sh = float(s.mean() / s.std(ddof=1) * math.sqrt(252.0)) if s.std(ddof=1) > 0 else 0.0
        return {"cagr": round(cg, 2), "dd": round(dd, 2), "sh": round(sh, 2)}

    outs = tr[tr["dir"] == "out"].copy()
    uj_px = tr[tr["symbol"].str.contains("USDJPY")].groupby(tr["dt"].dt.normalize())["px"].last().reindex(BIZ).ffill().bfill()
    ej_px = tr[tr["symbol"].str.contains("EURJPY")].groupby(tr["dt"].dt.normalize())["px"].last().reindex(BIZ).ffill().bfill()
    nots = []
    for _, r in outs.iterrows():
        dn = r["dt"].normalize()
        if "EURUSD" in r["symbol"]: nots.append(r["vol"] * 100000.0 * r["px"])
        elif "EURJPY" in r["symbol"]: nots.append(r["vol"] * 100000.0 * (float(ej_px.get(dn, 130.0)) / float(uj_px.get(dn, 120.0))))
        else: nots.append(r["vol"] * 100000.0)
    outs["prev_bal"] = (outs["balance"] - outs["net"]).clip(lower=1.0)
    outs["r_base"] = outs["net"] / outs["prev_bal"]
    outs["lev"] = np.array(nots) / outs["prev_bal"]
    stress = {}
    s_ser = {}
    for sbp in (0.5, 1.0, 1.5):
        rs = np.clip(outs["r_base"].to_numpy() - (sbp * 1e-4) * outs["lev"].to_numpy(), -0.95, 2.0)
        ds = pd.Series(rs, index=outs["dt"].dt.normalize()).groupby(level=0).apply(lambda x: float(np.prod(1.0 + x) - 1.0)).reindex(BIZ).fillna(0.0)
        st = sl(ds); st["oos_cagr"] = sl(ds["2021":])["cagr"]; st["oos_sh"] = sl(ds["2021":])["sh"]
        stress[f"+{sbp:.1f}bp"] = st; s_ser[sbp] = ds

    tr["yr"] = tr["dt"].dt.year
    yp, bp = {}, init
    for y, v in sorted(tr.groupby("yr")["net"].sum().items()):
        yp[int(y)] = round(float(v / bp * 100.0), 2); bp += float(v)
    m_dd = re.search(r"([\d.]+)\s*%", kv.get("Equity Drawdown Relative", "0%"))
    return {
        "final": round(final, 2), "cagr": round(cagr * 100, 2), "eq_dd": float(m_dd.group(1)) if m_dd else 0.0,
        "pf": num(kv.get("Profit Factor", "0")), "sh": sl(dret)["sh"],
        "dev": sl(dret[:"2020-12-31"]), "oos": sl(dret["2021":]),
        "stress": stress, "trades": len(outs), "swap": round(float(tr["swap"].sum()), 2),
        "recon": round(abs(rep_net - float(tr["net"].sum())), 2), "yr": yp,
        "_dret": dret, "_s05": s_ser[0.5], "_s10": s_ser[1.0],
    }


def main():
    v2 = {m: parse_htm(ECB_DIR / "mt5_reports_v2" / f"YECBV2-{m}.htm") for m in ("SAFE", "BALANCED", "GROWTH")}
    v1_b = parse_htm(ECB_DIR / "mt5_reports" / "YECBAUTO-BALANCED.htm")
    gb = parse_htm(GOT_DIR / "mt5_reports" / "YGAUTO-BALANCED_FULL.htm")

    print("=== YoogiECBAuto v2.00 (vol20>vol60 + noNFP) vs v1.00 vs Gotobi (MT5 Model=4, 100% real ticks) ===")
    for lbl, r in [("Gotobi_BAL", gb), ("ECB_v1_BAL(4x)", v1_b), ("ECB_v2_SAFE(5.5x)", v2["SAFE"]), ("ECB_v2_BAL(7x)", v2["BALANCED"]), ("ECB_v2_GRW(8x)", v2["GROWTH"])]:
        print(f"  {lbl:<18}: ${r['final']:>11,.2f} ({r['cagr']:>+5.2f}%) | EqDD={r['eq_dd']:>5.2f}% | PF={r['pf']:.2f} | Sh={r['sh']:>+.2f} (D {r['dev']['sh']:>+.2f}/O {r['oos']['sh']:>+.2f}) | OOS={r['oos']['cagr']:>+5.2f}% | +0.5={r['stress']['+0.5bp']['cagr']:>+5.2f}% +1={r['stress']['+1.0bp']['cagr']:>+5.2f}% +1.5={r['stress']['+1.5bp']['cagr']:>+5.2f}% | n={r['trades']:>4} | Recon={r['recon']:.2f}")
        print("     Yearly%:", " ".join(f"{y}:{v:+.1f}" for y, v in r["yr"].items()))

    corr = float(gb["_dret"].corr(v2["BALANCED"]["_dret"]))
    print(f"\n=== 50/50 & 60/40 COMBO: Gotobi BALANCED + ECB v2 BALANCED (corr={corr:+.4f}) ===")
    for w1, lbl in [(1.0, "Gotobi 100%"), (0.60, "Gotobi 60%+ECBv2 40%"), (0.50, "Gotobi 50%+ECBv2 50%"), (0.40, "Gotobi 40%+ECBv2 60%"), (0.0, "ECBv2 100%")]:
        p = w1 * gb["_dret"] + (1 - w1) * v2["BALANCED"]["_dret"]
        p05 = w1 * gb["_s05"] + (1 - w1) * v2["BALANCED"]["_s05"]
        p10 = w1 * gb["_s10"] + (1 - w1) * v2["BALANCED"]["_s10"]
        eq = (1 + p).cumprod(); yrs = (p.index[-1] - p.index[0]).days / 365.2425
        cg = (eq.iloc[-1] ** (1 / yrs) - 1) * 100; dd = (1 - eq / eq.cummax()).max() * 100
        sh = p.mean() / p.std(ddof=1) * math.sqrt(252)
        cg05 = ((1 + p05).cumprod().iloc[-1] ** (1 / yrs) - 1) * 100
        cg10 = ((1 + p10).cumprod().iloc[-1] ** (1 / yrs) - 1) * 100
        y26 = ((1 + p["2026"]).prod() - 1) * 100
        print(f"  {lbl:<22}: ${100000*eq.iloc[-1]:>11,.2f} ({cg:>+5.2f}%) | BalDD={dd:>5.2f}% | Sh={sh:>+.2f} | +0.5={cg05:>+5.2f}% +1={cg10:>+5.2f}% | 2026={y26:>+5.2f}%")

    out = {"v2": {m: {k: v for k, v in r.items() if not k.startswith("_")} for m, r in v2.items()}, "corr_bal": round(corr, 4)}
    (ECB_DIR / "mt5_reports_v2" / "ecb_v2_summary.json").write_text(json.dumps(out, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
