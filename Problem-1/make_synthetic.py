"""Creates SYNTHETIC parquet files (not real data) under data_synth/ to test the pipeline. Usage: SYNTHETIC=1 DATA_DIR=data_synth OUT_DIR=outputs_synth python forecast.py"""
import numpy as np, pandas as pd, os
rng = np.random.RandomState(1); os.makedirs("data_synth/train", exist_ok=True); os.makedirs("data_synth/master", exist_ok=True)
F = [f"F{i:03d}" for i in range(40)]; idx = pd.date_range("2025-10-01", "2026-09-30 23:45", freq="15min")
h = idx.hour + idx.minute / 60; rows = []
for i, f in enumerate(F):
    base = rng.uniform(50, 300); amp = rng.uniform(.2, .5)
    daily = 1 + amp * np.sin((h - 9) / 24 * 2 * np.pi) + .3 * np.exp(-((h - 20) ** 2) / 4)
    temp = 28 + 6 * np.sin((idx.dayofyear - 90) / 365 * 2 * np.pi) + rng.normal(0, 1, len(idx))
    e = np.asarray(base * daily * (1 + .015 * (temp - 28)) * np.where(idx.dayofweek >= 5, .9, 1) * rng.normal(1, .04, len(idx)))
    e[rng.rand(len(idx)) < .01] = 0; e[rng.rand(len(idx)) < .01] = np.nan
    rows.append(pd.DataFrame({"feeder_id": f, "timestamp": idx, "energy_kwh": e.astype("float32"), "temperature": temp.astype("float32")}))
pd.concat(rows).to_parquet("data_synth/train/part0.parquet")
pd.DataFrame({"feeder_id": F, "circle": [f"C{i%2}" for i in range(40)], "division": [f"D{i%4}" for i in range(40)], "substation": [f"S{i%8}" for i in range(40)], "mf": 1.0}).to_parquet("data_synth/master/master.parquet")
print("synthetic data written")
