import os, glob, json
import pandas as pd
import numpy as np

DATA_DIR = r"D:\Yoogi Backtest\FX28-20261220\m15"
files = sorted(glob.glob(os.path.join(DATA_DIR, "*.parquet")))
print(f"Found {len(files)} parquet files")

for sym in ["EURUSDm", "AUDUSDm", "USDCADm", "EURGBPm", "NZDUSDm", "GBPUSDm", "USDJPYm"]:
    p = os.path.join(DATA_DIR, f"{sym}.parquet")
    df = pd.read_parquet(p)
    t0 = pd.to_datetime(df["m15"].iloc[0] * 15 * 60, unit="s", utc=True)
    t1 = pd.to_datetime(df["m15"].iloc[-1] * 15 * 60, unit="s", utc=True)
    mid = 0.5 * (df["bc"] + df["ac"])
    sp_bp = (df["sp_close"] / mid * 10000.0).median()
    pip = 0.01 if "JPY" in sym else 0.0001
    sp_pip = (df["sp_close"] / pip).median()
    print(f"{sym:8s} rows={len(df):6d} {str(t0)[:10]}..{str(t1)[:10]} med_sp={sp_pip:.2f}p ({sp_bp:.2f}bp)")
