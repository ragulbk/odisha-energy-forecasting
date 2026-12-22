"""Edit this file after running inspect_local.py. No data values live here."""
import os
DATA_DIR = os.environ.get("DATA_DIR", "data")          # folder where you downloaded the challenge files (git-ignored)
OUT_DIR = os.environ.get("OUT_DIR", "outputs")           # aggregated results + local forecasts (git-ignored)
SYNTHETIC = os.environ.get("SYNTHETIC", "0") == "1"      # set only by make_synthetic.py test runs

# Which parquet files are what: a file is "master" if its path contains MASTER_KEY, else a load file
# unless its path contains any EXCLUDE_KEYS (e.g. a hidden-test folder).
MASTER_KEY = "master"
EXCLUDE_KEYS = ["test", "hidden"]

# Column overrides. Leave None to auto-detect by name keywords; set exact names if detection is wrong.
COLS = dict(feeder=None, ts=None, energy=None, voltage=None, current=None, thd=None, temp=None,
            m_feeder=None, circle=None, division=None, substation=None, mf=None)
APPLY_MF = True                  # multiply energy by the feeder's multiplying factor if the master has one

# Periods from the problem statement
TRAIN = ("2025-10-01", "2026-07-31")
VALID = ("2026-08-01", "2026-09-30")
HOLIDAYS = []                    # add festival / holiday dates as "YYYY-MM-DD" strings from the Data Guide
SLOTS_PER_DAY = 96

# Model
TRAIN_FRAC = 0.08                # share of training time stamps used (all feeders); raise if memory/time allow
QUANTILES = (0.1, 0.5, 0.9)      # low / median / high -> nominal 80% range
LGB = dict(n_estimators=300, learning_rate=0.08, num_leaves=63, min_child_samples=200,
           subsample=0.8, subsample_freq=1, colsample_bytree=0.8, verbose=-1, n_jobs=-1)
SEED = 7

# Business case inputs (₹ lakh) from the Stage 1 deck: planning estimates, change if you change the pilot
FIN = dict(mvp=25, subscription=40, savings={"Cautious": 35, "Expected": 52.6, "Strong": 87.6})
