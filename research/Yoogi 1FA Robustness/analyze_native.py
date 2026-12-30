"""Reconcile MT5 deals and screen pair weights using realized P&L only."""

import argparse
import csv
from itertools import product
from pathlib import Path
import re

import numpy as np
import pandas as pd


PAIRS = ["EURUSD", "AUDUSD", "USDCAD", "EURGBP", "NZDUSD"]
WEIGHTS = np.array([w for w in product((0.0, 0.5, 1.0), repeat=5) if max(w) == 1.0])
SCORES = np.array([0, 90, 95, 100])
ASSIGNMENTS = np.array(list(product(range(len(SCORES)), repeat=len(PAIRS)))[1:])
GRID_DAYS = pd.date_range("2021-01-01", "2025-12-31", freq="D")


def quote_rates(data):
    rates = {}
    for symbol, invert in (("GBPUSD", False), ("USDCAD", True)):
        q = pd.read_parquet(data / "m15" / f"{symbol}m.parquet", columns=["m15", "bc", "ac"])
        # The close of a completed 15-minute bar is available at the next boundary.
        clock = (q.m15.to_numpy() + 1) * 900
        mid = (q.bc.to_numpy() + q.ac.to_numpy()) / 2
        rates[symbol] = clock, 1.0 / mid if invert else mid
    return rates


def load_deals(path, rates):
    with path.open(encoding="ascii", errors="replace", newline="") as handle:
        reader = csv.reader(handle)
        header = next(reader)
        rows = list(reader)
    if not rows or rows[-1][0] != "STATS":
        raise ValueError(f"Incomplete MT5 export {path.name}")
    net, equity_dd, pf, trades, margin = map(float, rows.pop()[1:])
    market = {}
    if rows and rows[-1][0] == "DATA":
        _, symbol, ready, h1, m5 = rows.pop()
        if symbol != "DXYm" or int(h1) < 2 or int(m5) < 2 or ready.startswith("1970"):
            raise ValueError(f"Missing synchronized DXY history for {path.name}")
        market = dict(dxy=symbol, dxy_ready_at=ready, dxy_h1_bars=int(h1), dxy_m5_bars=int(m5))
    deals = pd.DataFrame(rows, columns=header)
    for column in ["position", "entry", "reason", "volume", "profit", "commission", "swap", "fee"]:
        deals[column] = pd.to_numeric(deals[column], errors="raise")
    deals["time"] = pd.to_datetime(deals.time, format="%Y.%m.%d %H:%M:%S")
    deals["pair"] = deals.pair.str.removesuffix("m")
    if not set(deals.pair).issubset(PAIRS) or not set(deals.entry).issubset({0, 1}):
        raise ValueError(f"Unexpected pair or deal entry in {path.name}")
    deals["net"] = deals[["profit", "commission", "swap", "fee"]].sum(axis=1)
    seconds = deals.time.to_numpy(dtype="datetime64[s]").astype(np.int64)
    usd_rate = np.ones(len(deals))
    for pair, conversion in (("EURGBP", "GBPUSD"), ("USDCAD", "USDCAD")):
        mask = deals.pair.eq(pair).to_numpy()
        clock, prices = rates[conversion]
        rows = np.searchsorted(clock, seconds[mask], side="right") - 1
        if (rows < 0).any():
            raise ValueError(f"Missing conversion quote for {pair} in {path.name}")
        usd_rate[mask] = prices[rows]
    # A sensitivity charge of one extra pip per executed side, applied to each deal.
    deals["stress"] = deals.net - 10.0 * usd_rate * deals.volume
    opened = deals.loc[deals.entry.eq(0)].groupby("position").agg(
        start=("time", "min"), pair=("pair", "first"),
        volume=("volume", "sum"), strategy=("comment", "first"))
    closed = deals.loc[deals.entry.eq(1)].groupby("position").agg(
        end=("time", "max"), exit_volume=("volume", "sum"), sl=("reason", lambda v: int(v.eq(4).any())))
    positions = opened.join(closed, how="outer").join(deals.groupby("position")[["net", "stress"]].sum())
    if positions.isna().any().any() or not np.allclose(positions.volume, positions.exit_volume):
        raise ValueError(f"Unreconciled position size in {path.name}")
    if not np.isclose(deals.net.sum(), net, atol=0.05, rtol=0):
        raise ValueError(f"Unreconciled net P&L in {path.name}")
    positions["year"] = positions.end.dt.year
    positions["strategy"] = positions.strategy.str.split(" ").str[0]
    return positions, (net, equity_dd, pf, int(trades), margin), market


def daily_deals(positions):
    daily = positions.assign(day=positions.end.dt.normalize()).groupby(["day", "pair"]).stress.agg(["sum", "size"])
    return tuple(daily[key].unstack().reindex(index=GRID_DAYS, columns=PAIRS).fillna(0).to_numpy()
                 for key in ("sum", "size"))


def evaluate_portfolios(weighted, counts, deposit):
    fit = GRID_DAYS.year <= 2023
    validation = ~fit
    fit_r = weighted[fit].sum(axis=0)
    val_r = weighted[validation].sum(axis=0)
    fit_n = counts[fit].sum(axis=0).astype(int)
    val_n = counts[validation].sum(axis=0).astype(int)
    equity = deposit + np.cumsum(weighted, axis=0)
    running_peak = np.maximum(deposit, np.maximum.accumulate(equity, axis=0))
    drawdown = np.max(100 * (1 - equity / running_peak), axis=0)
    annual = np.stack([weighted[GRID_DAYS.year == year].sum(axis=0) for year in range(2021, 2026)])
    worst = annual.min(axis=0)
    passed = (fit_n >= 45) & (val_n >= 30) & (fit_r > 0) & (val_r > 0) & (worst >= -0.03 * deposit)
    passed &= (annual[:3] > 0).sum(axis=0) >= 2
    passed &= (annual[3:] > 0).sum(axis=0) == 2
    mean_min = np.minimum(fit_r / 3, val_r / 2) / deposit * 100
    rank = mean_min - 0.2 * drawdown
    return pd.DataFrame({"fit_n": fit_n, "validation_n": val_n, "fit_stress_usd": fit_r,
                         "validation_stress_usd": val_r, "worst_year_stress_usd": worst,
                         "balance_dd_stress_pct": drawdown, "passed": passed, "rank": rank})


def evaluate_weights(daily, counts, deposit):
    metrics = evaluate_portfolios(daily @ WEIGHTS.T, counts @ (WEIGHTS > 0).T, deposit)
    return pd.concat([pd.DataFrame(WEIGHTS, columns=PAIRS), metrics], axis=1)


def evaluate_pair_scores(groups, deposit):
    for (tag, stop, risk), scores in groups.items():
        if set(scores) != set(SCORES[1:]):
            continue
        off = np.zeros((len(GRID_DAYS), len(PAIRS)))
        returns = np.stack([off, *(scores[score][0] for score in SCORES[1:])])
        counts = np.stack([off, *(scores[score][1] for score in SCORES[1:])])
        weighted_returns = sum(returns[ASSIGNMENTS[:, i], :, i].T for i in range(len(PAIRS)))
        combined_counts = sum(counts[ASSIGNMENTS[:, i], :, i].T for i in range(len(PAIRS)))
        metrics = evaluate_portfolios(weighted_returns, combined_counts, deposit)
        yield pd.concat([pd.DataFrame(SCORES[ASSIGNMENTS], columns=PAIRS), metrics], axis=1).assign(
            tag=tag, stop=stop, risk=risk)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("deals", nargs="+", type=Path)
    parser.add_argument("--deposit", default=100000, type=float)
    parser.add_argument("--weights", action="store_true", help="Replay weights on the 2021–2025 grid only")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    rates = quote_rates(args.data)
    runs, annual, portfolios, details = [], [], [], []
    score_groups = {}
    for file in sorted(args.deals):
        match = re.fullmatch(r"YG1FA-(.+)-(\d+)-(\d+)-(\d+\.\d+)\.csv", file.name)
        if match is None:
            raise ValueError(f"Unexpected MT5 export name {file.name}")
        tag, score, stop, risk = match.groups()
        position, stats, market = load_deals(file, rates)
        fields = dict(tag=tag, score=int(score), stop=int(stop), risk=float(risk))
        net, drawdown, pf, trades, margin = stats
        runs.append(dict(**fields, positions=len(position), tester_trades=trades, net_usd=net,
                         equity_dd_pct=drawdown, profit_factor=pf, min_margin_pct=margin,
                         win_pct=100 * position.net.gt(0).mean(), broker_stops=int(position.sl.sum()),
                         max_lot=position.volume.max(), worst_trade_usd=position.net.min(),
                         stressed_usd=position.stress.sum(), **market))
        performance = position.assign(won=position.net.gt(0)).groupby(["year", "pair", "strategy"]).agg(
            positions=("net", "size"), wins=("won", "sum"), net_usd=("net", "sum"),
            stress_usd=("stress", "sum"), stops=("sl", "sum"), worst_usd=("net", "min")).reset_index()
        annual.append(performance.assign(**fields))
        details.append(position.assign(**fields))
        if args.weights:
            daily, counts = daily_deals(position)
            portfolios.append(evaluate_weights(daily, counts, args.deposit).assign(**fields))
            score_groups.setdefault((tag, int(stop), float(risk)), {})[int(score)] = (daily, counts)
    pd.DataFrame(runs).to_csv(args.output / "native_runs.csv", index=False, float_format="%.6f")
    pd.concat(annual, ignore_index=True).to_csv(args.output / "native_annual_pair.csv", index=False, float_format="%.6f")
    pd.concat(details, ignore_index=True).to_csv(args.output / "native_positions.csv", index=False, float_format="%.6f")
    if portfolios:
        choices = pd.concat(portfolios, ignore_index=True).sort_values(["passed", "rank"], ascending=False, kind="stable")
        choices.to_csv(args.output / "native_weight_screen.csv", index=False, float_format="%.6f")
        print(f"{len(choices)} native weight replays, {choices.passed.sum()} passed the in-history screen.")
        print(choices.head(10).to_string(index=False))
    mixes = list(evaluate_pair_scores(score_groups, args.deposit))
    if mixes:
        choices = pd.concat(mixes, ignore_index=True).sort_values(["passed", "rank"], ascending=False, kind="stable")
        choices.to_csv(args.output / "native_score_mix_screen.csv", index=False, float_format="%.6f")
        print(f"{len(choices)} native score mix replays, {choices.passed.sum()} passed the in-history screen.")
        print(choices.head(10).to_string(index=False))
    print(pd.DataFrame(runs).sort_values("stressed_usd", ascending=False).head(10).to_string(index=False))


if __name__ == "__main__":
    main()
