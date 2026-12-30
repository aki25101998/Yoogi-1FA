"""Screen intraday 1FA signal variants on Exness bid/ask bars."""

import argparse
from itertools import product
from pathlib import Path

import numpy as np
import pandas as pd
from numba import njit


FAMILIES = ("reversal", "breakout", "pullback")
SCORES = (55, 67, 79)
STOPS = (0.9, 1.3, 1.8)
TARGETS = (1.0, 1.5, 2.0)
HOURS = (2, 4, 7)
ORIGINAL = {"EURUSD", "AUDUSD", "USDCAD", "EURGBP", "NZDUSD"}
BOUNDARIES = (2016, 2021, 2024, 2027)
PRICES = ["bo", "bh", "bl", "bc", "ao", "ah", "al", "ac"]
KEYS = ["pair", "family", "score", "stop_atr", "target_r", "hours"]


def unit(value):
    return value.clip(0, 1)


def feature_scores(bars):
    mid = (bars[["bo", "bh", "bl", "bc"]].to_numpy()
           + bars[["ao", "ah", "al", "ac"]].to_numpy()) * 0.5
    hourly = pd.DataFrame(mid, index=bars.index, columns=list("ohlc")).resample(
        "1h", label="right", closed="left"
    ).agg({"o": "first", "h": "max", "l": "min", "c": "last"})
    counts = bars.bo.resample("1h", label="right", closed="left").count()
    h = hourly.loc[counts.eq(4)]
    close, high, low = h.c, h.h, h.l
    previous = close.shift()
    true_range = pd.concat([high - low, (high - previous).abs(), (low - previous).abs()], axis=1).max(axis=1)
    atr = true_range.ewm(alpha=1 / 14, adjust=False, min_periods=50).mean()
    ema = close.ewm(span=50, adjust=False, min_periods=100).mean()
    fast = close.ewm(span=20, adjust=False, min_periods=40).mean()
    extension = (previous - ema.shift()) / atr.shift()
    trend = (ema - ema.shift(12)) / atr
    channel_hi = high.shift().rolling(20).max()
    channel_lo = low.shift().rolling(20).min()
    sweep_hi = high.shift().rolling(8).max()
    sweep_lo = low.shift().rolling(8).min()
    close_location = (close - low) / (high - low).replace(0, np.nan)
    signed_body = (close - h.o) / atr
    valid = h.index.to_series().diff().eq(pd.Timedelta(hours=1)) & atr.gt(0)
    output = {}
    for side in (1, -1):
        body = signed_body * side
        finish = close_location if side == 1 else 1 - close_location
        stretch = -extension * side
        sweep = (low < sweep_lo) if side == 1 else (high > sweep_hi)
        stoprun = sweep & ((close > sweep_lo) if side == 1 else (close < sweep_hi))
        sep = (fast - ema) * side / atr
        slope = trend * side
        breach = (close - (channel_hi if side == 1 else channel_lo)) * side / atr
        dip = (fast.shift() - previous) * side / atr.shift()
        scores = (
            ("reversal", (stretch >= 1.0) & (body > 0) & (finish >= 0.55),
             40 * unit(stretch / 3.0) + 25 * finish + 20 * unit(body / 0.8) + 15 * stoprun),
            ("breakout", (breach > 0) & (body > 0) & (slope > 0),
             30 * unit(breach / 0.6) + 25 * unit(slope / 1.2) + 25 * finish + 20 * unit(body)),
            ("pullback", (sep > 0) & (slope > 0) & (dip >= 0) & (body > 0),
             25 * unit(sep / 1.5) + 25 * unit(dip / 1.5) + 25 * finish + 25 * unit(body / 0.8)),
        )
        for name, gate, score in scores:
            output[name, side] = score.where(valid & gate, 0).reindex(bars.index, fill_value=0).fillna(0).to_numpy()
    return output, atr.reindex(bars.index).to_numpy()


@njit(cache=True)
def outcomes(prices, clock, rows, sides, atr, pip, stop_atr, reward, hours, slip_pips):
    exits = np.full(len(rows), -1, dtype=np.int64)
    returns = np.zeros(len(rows))
    slip = slip_pips * pip
    for index in range(len(rows)):
        k = rows[index]
        d = sides[index]
        risk = min(50 * pip, max(6 * pip, atr[k] * stop_atr))
        if prices[k, 4] - prices[k, 0] > risk * 0.25:
            continue
        entry = prices[k, 4] + slip if d == 1 else prices[k, 0] - slip
        stop = entry - d * risk
        target = entry + d * risk * reward
        deadline = min(clock[k] + hours * 4, clock[k] // 96 * 96 + 75)
        offset = 0 if d == 1 else 4
        for j in range(k, len(prices)):
            opening, hi, lo = prices[j, offset:offset + 3]
            if (opening - stop) * d <= 0:
                fill = opening - d * slip
            elif (opening - target) * d >= 0:
                fill = target - d * slip
            elif clock[j] >= deadline:
                fill = opening - d * slip
            elif (lo <= stop if d == 1 else hi >= stop):
                fill = stop - d * slip
            elif (hi >= target if d == 1 else lo <= target):
                fill = target - d * slip
            else:
                continue
            exits[index] = j
            returns[index] = (fill - entry) * d / risk
            break
    return exits, returns


@njit(cache=True)
def collect(rows, score, minimum, exits, returns, years):
    result = np.zeros((11, 6))
    last_exit = -1
    for index in range(len(rows)):
        enter, leave = rows[index], exits[index]
        if score[index] < minimum or enter <= last_exit or leave < 0:
            continue
        year = years[enter] - 2016
        if year < 0 or years[enter] != years[leave]:
            continue
        last_exit = leave
        r = returns[index]
        result[year, 0] += 1
        result[year, 1] += r
        result[year, 2] += r > 0
        result[year, 3] += max(r, 0)
        result[year, 4] += max(-r, 0)
        result[year, 5] = min(result[year, 5], r)
    return result


def run_pair(file, spec):
    raw = pd.read_parquet(file, columns=["m15", *PRICES])
    if not raw.m15.is_monotonic_increasing or raw.m15.duplicated().any():
        raise ValueError(f"Invalid clock for {file.stem}")
    bar_index = pd.to_datetime(raw.m15.to_numpy() * 900, unit="s", utc=True)
    raw.index = bar_index
    prices = raw[PRICES].to_numpy(dtype=np.float64)
    if (not np.isfinite(prices).all() or np.any(prices <= 0)
            or np.any(prices[:, 4] < prices[:, 0]) or np.any(prices[:, 7] < prices[:, 3])):
        raise ValueError(f"Invalid quotes for {file.stem}")
    clock = raw.m15.to_numpy()
    year = bar_index.year.to_numpy(dtype=np.int64)
    allowed = ((bar_index.dayofweek < 5) & (bar_index.hour >= 7) & (bar_index.hour <= 16)
               & (bar_index.minute == 0) & (year >= BOUNDARIES[0]))
    pip = spec.point * 10
    scores, atr = feature_scores(raw)
    for family in FAMILIES:
        buy, sell = scores[family, 1], scores[family, -1]
        score = np.maximum(buy, sell)
        rows = np.flatnonzero(allowed & np.isfinite(atr) & (score >= min(SCORES)) & (buy != sell))
        sides = np.where(buy[rows] > sell[rows], 1, -1)
        for stop_atr, target_r, hours, cost in product(STOPS, TARGETS, HOURS, (0.125, 1.0)):
            exits, returns = outcomes(prices, clock, rows, sides, atr, pip, stop_atr, target_r, hours, cost)
            for minimum in SCORES:
                annual = collect(rows, score[rows], minimum, exits, returns, year)
                for number, stats in enumerate(annual):
                    n, r, wins, gain, loss, worst = stats
                    yield (file.stem[:-1], family, minimum, stop_atr, target_r, hours,
                           cost, number + 2016, int(n), r, int(wins), gain, loss, worst)


def summarize(annual):
    annual = annual.assign(period=pd.cut(annual.year, BOUNDARIES, right=False, labels=["fit", "validation", "recent"]))
    by_period = annual.groupby([*KEYS, "slippage_per_side_pips", "period"], observed=True).agg(
        trades=("trades", "sum"), total_r=("total_r", "sum"), winners=("winners", "sum"),
        gross_gain_r=("gross_gain_r", "sum"), gross_loss_r=("gross_loss_r", "sum"),
        worst_trade_r=("worst_trade_r", "min"), worst_year_r=("total_r", "min"),
        positive_years=("total_r", lambda values: int(values.gt(0).sum())),
    ).reset_index()
    by_period["expectancy_r"] = by_period.total_r / by_period.trades.replace(0, np.nan)
    by_period["profit_factor"] = by_period.gross_gain_r / by_period.gross_loss_r.replace(0, np.nan)
    stress = by_period.loc[by_period.slippage_per_side_pips.eq(1.0)].pivot(index=KEYS, columns="period")
    stress.columns = [f"{metric}_{period}" for metric, period in stress.columns]
    stress = stress.reset_index()
    eligible = stress.loc[(stress.trades_fit >= 60) & (stress.trades_validation >= 40)
                          & (stress.total_r_fit > 0) & (stress.total_r_validation > 0)
                          & (stress.positive_years_fit >= 3) & (stress.positive_years_validation >= 2)].copy()
    eligible["rank"] = np.minimum(eligible.total_r_fit / np.sqrt(eligible.trades_fit),
                                  eligible.total_r_validation / np.sqrt(eligible.trades_validation))
    candidates = eligible.sort_values("rank", ascending=False, kind="stable").groupby("pair").head(1).copy()
    candidates["recent_pass"] = ((candidates.trades_recent >= 40) & (candidates.total_r_recent > 0)
                                 & (candidates.positive_years_recent >= 2))
    # An adjacent score, stop, target or duration must also pass the checks.
    for index, row in candidates.iterrows():
        options = eligible.loc[(eligible.pair == row.pair) & (eligible.family == row.family)]
        axes = [SCORES, STOPS, TARGETS, HOURS]
        steps = np.zeros(len(options), dtype=int)
        for key, axis in zip(KEYS[2:], axes):
            steps += (options[key].map({v: n for n, v in enumerate(axis)}) - axis.index(row[key])).abs().to_numpy()
        recent = ((options.trades_recent >= 40) & (options.total_r_recent > 0)
                  & (options.positive_years_recent >= 2)).to_numpy()
        candidates.loc[index, "neighbors_dev_pass"] = int((steps == 1).sum())
        candidates.loc[index, "neighbors_recent_pass"] = int(((steps == 1) & recent).sum())
    return by_period, candidates


def summarize_pairs(by_period):
    wide = by_period.pivot(index=[*KEYS, "slippage_per_side_pips"], columns="period")
    check = pd.DataFrame(index=wide.index)
    check["positive_all_three"] = wide.total_r.gt(0).all(axis=1)
    check["fit_validation_pass"] = (wide.trades.fit.ge(60) & wide.trades.validation.ge(40)
                                     & wide.total_r.fit.gt(0) & wide.total_r.validation.gt(0)
                                     & wide.positive_years.fit.ge(3) & wide.positive_years.validation.ge(2))
    check["recent_pass"] = (wide.trades.recent.ge(40) & wide.total_r.recent.gt(0)
                            & wide.positive_years.recent.ge(2))
    check["all_checks_pass"] = check.fit_validation_pass & check.recent_pass
    check["worst_trade_r"] = wide.worst_trade_r.min(axis=1)
    table = check.groupby(level=["pair", "slippage_per_side_pips"]).agg(
        settings=("positive_all_three", "size"), positive_all_three=("positive_all_three", "sum"),
        fit_validation_pass=("fit_validation_pass", "sum"), recent_pass=("recent_pass", "sum"),
        all_checks_pass=("all_checks_pass", "sum"), worst_trade_r=("worst_trade_r", "min"),
    ).reset_index()
    table["original_1fa_pair"] = table.pair.isin(ORIGINAL)
    return table


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--pair", action="append", help="Optional unsuffixed symbol for a smoke test")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    specs = pd.read_csv(args.data / "fx28_specs.csv").set_index("symbol")
    files = sorted((args.data / "m15").glob("*.parquet"))
    if len(files) != 28 or set(specs.index) != {file.stem for file in files}:
        raise ValueError("The data must contain 28 matching symbol files and contract specs")
    rows = []
    for file in files:
        if args.pair and file.stem[:-1] not in args.pair:
            continue
        print(file.stem, flush=True)
        rows.extend(run_pair(file, specs.loc[file.stem]))
    cols = [*KEYS, "slippage_per_side_pips", "year", "trades", "total_r", "winners",
            "gross_gain_r", "gross_loss_r", "worst_trade_r"]
    annual = pd.DataFrame(rows, columns=cols)
    by_period, candidates = summarize(annual)
    annual.to_csv(args.output / "annual.csv.gz", index=False, compression={"method": "gzip", "mtime": 0})
    by_period.to_csv(args.output / "periods.csv.gz", index=False, compression={"method": "gzip", "mtime": 0})
    candidates.to_csv(args.output / "shortlist.csv", index=False, float_format="%.6f")
    summarize_pairs(by_period).to_csv(args.output / "screen_by_pair.csv", index=False, float_format="%.6f")
    print(f"Finished {len(annual[KEYS].drop_duplicates())} combinations. {len(candidates)} selected pairs.")


if __name__ == "__main__":
    main()
