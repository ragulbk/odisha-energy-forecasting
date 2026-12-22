"""Feeder-level 15-minute demand forecast: clean -> features -> baseline -> LightGBM low/median/high -> validate -> roll up."""
import glob, json, os, time, re
import numpy as np, pandas as pd, lightgbm as lgb
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
import config as C

KEYS = dict(feeder=["feeder", "fdr"], ts=["timestamp", "datetime", "date_time", "time", "date"], energy=["energy", "kwh", "load"],
            voltage=["volt"], current=["curr"], thd=["thd"], temp=["temp"],
            m_feeder=["feeder", "fdr"], circle=["circle"], division=["division", "divn"], substation=["substation", "sub_station", "ss"], mf=["mf", "multipl"])

def pick(cols, name):
    if C.COLS.get(name): return C.COLS[name]
    low = {c: c.lower() for c in cols}
    for k in KEYS[name]:
        for c, l in low.items():
            if k in l: return c
    return None

def read_parquets(paths):
    return pd.concat([pd.read_parquet(p) for p in paths], ignore_index=True)

def load():
    paths = [p for p in glob.glob(f"{C.DATA_DIR}/**/*.parquet", recursive=True)]
    master_p = [p for p in paths if C.MASTER_KEY in p.lower()]
    load_p = [p for p in paths if p not in master_p and not any(k in p.lower() for k in C.EXCLUDE_KEYS)]
    assert load_p, f"no load parquet files under {C.DATA_DIR}; run inspect_local.py"
    raw = read_parquets(load_p)
    m = {n: pick(raw.columns, n) for n in ["feeder", "ts", "energy", "voltage", "current", "thd", "temp"]}
    assert m["feeder"] and m["ts"] and m["energy"], f"could not detect columns {m}; set config.COLS"
    df = pd.DataFrame({"feeder": raw[m["feeder"]].astype(str), "ts": pd.to_datetime(raw[m["ts"]]),
                       "energy": pd.to_numeric(raw[m["energy"]], errors="coerce").astype("float32")})
    df["temp"] = pd.to_numeric(raw[m["temp"]], errors="coerce").astype("float32") if m["temp"] else np.float32("nan")
    df = df.drop_duplicates(["feeder", "ts"])
    master = None
    if master_p:
        mr = read_parquets(master_p)
        mm = {n: pick(mr.columns, n) for n in ["m_feeder", "circle", "division", "substation", "mf"]}
        master = pd.DataFrame({"feeder": mr[mm["m_feeder"]].astype(str)})
        for n in ["circle", "division", "substation"]:
            master[n] = mr[mm[n]].astype(str) if mm[n] else "ALL"
        master["mf"] = pd.to_numeric(mr[mm["mf"]], errors="coerce").fillna(1.0) if mm["mf"] else 1.0
        master = master.drop_duplicates("feeder")
        if C.APPLY_MF:
            df = df.merge(master[["feeder", "mf"]], on="feeder", how="left")
            df["energy"] = df["energy"] * df["mf"].fillna(1.0).astype("float32"); df = df.drop(columns="mf")
    return df, master

def clean(df):
    """Wide matrix time x feeder. Zero / negative blocks in a normally-loaded feeder are flagged as suspected power cuts and removed from targets."""
    wide = df.pivot(index="ts", columns="feeder", values="energy").sort_index()
    wide = wide.reindex(pd.date_range(wide.index.min(), wide.index.max(), freq="15min"))
    med = wide.median()
    cut = (wide <= 0) & (med > 0)
    wide = wide.mask(cut | (wide < 0))
    temp = df.pivot(index="ts", columns="feeder", values="temp").reindex(wide.index)
    return wide.astype("float32"), temp.astype("float32"), {"cut_share": float(cut.values.mean()), "missing_share": float(wide.isna().values.mean())}

def features(wide, temp, train_mask, feeders):
    """All features use only data at least one day older than the target slot (day-ahead safe)."""
    S = C.SLOTS_PER_DAY
    scale = wide[train_mask].mean().replace(0, np.nan).fillna(1.0).astype("float32")
    W = wide / scale
    lag = {k: W.shift(k) for k in (S, 2 * S, 7 * S)}
    stk = [W.shift(S * d) for d in range(1, 8)]
    same7 = sum(x.fillna(0) for x in stk) / sum(x.notna().astype('float32') for x in stk).replace(0, np.nan)
    day_mean = W.shift(S).rolling(S, min_periods=24).mean()
    t_lag = temp.shift(S); t_day = temp.shift(S).rolling(S, min_periods=24).mean()
    idx = wide.index
    cal = pd.DataFrame({"slot": (idx.hour * 4 + idx.minute // 15), "dow": idx.dayofweek, "month": idx.month, "doy": idx.dayofyear,
                        "weekend": (idx.dayofweek >= 5).astype(int), "holiday": idx.normalize().isin(pd.to_datetime(C.HOLIDAYS)).astype(int)}, index=idx)
    nT, nF = W.shape
    cols = {"y": W, "lag1d": lag[S], "lag2d": lag[2 * S], "lag7d": lag[7 * S], "mean7d_slot": same7, "mean_prev_day": day_mean, "temp_lag1d": t_lag, "temp_prev_day": t_day}
    X = pd.DataFrame({k: v.to_numpy(dtype="float32").ravel() for k, v in cols.items()})
    X["ts"] = np.repeat(idx.to_numpy(), nF); X["feeder"] = np.tile(np.array(feeders, dtype=object), nT)
    for c in cal.columns: X[c] = np.repeat(cal[c].to_numpy(), nF)
    X["feeder_scale"] = X["feeder"].map(scale).astype("float32")
    X["feeder_code"] = X["feeder"].map({f: i for i, f in enumerate(feeders)}).astype("int32")
    X["baseline"] = X["lag7d"]
    for c in X.columns:
        if X[c].dtype == "float64": X[c] = X[c].astype("float32")
    return X

FEATS = ["lag1d", "lag2d", "lag7d", "mean7d_slot", "mean_prev_day", "temp_lag1d", "temp_prev_day", "slot", "dow", "month", "doy", "weekend", "holiday", "feeder_code"]

def wape(y, p): return float(np.abs(y - p).sum() / np.abs(y).sum())

def run():
    t0 = time.time(); os.makedirs(f"{C.OUT_DIR}/charts", exist_ok=True)
    df, master = load(); wide, temp, qc = clean(df); feeders = list(wide.columns)
    tr = (wide.index >= C.TRAIN[0]) & (wide.index < pd.Timestamp(C.TRAIN[1]) + pd.Timedelta(days=1))
    X = features(wide, temp, tr, feeders)
    ts = X["ts"]; in_tr = (ts >= C.TRAIN[0]) & (ts < pd.Timestamp(C.TRAIN[1]) + pd.Timedelta(days=1))
    in_va = (ts >= C.VALID[0]) & (ts < pd.Timestamp(C.VALID[1]) + pd.Timedelta(days=1))
    rng = np.random.RandomState(C.SEED); pick_ts = set(rng.choice(wide.index[tr], max(1, int(tr.sum() * C.TRAIN_FRAC)), replace=False))
    T = X[in_tr & X["ts"].isin(pick_ts) & X["y"].notna()]
    V = X[in_va].copy()
    models, preds = {}, {}
    for q in C.QUANTILES:
        m = lgb.LGBMRegressor(objective="quantile", alpha=q, random_state=C.SEED, **C.LGB).fit(T[FEATS], T["y"], categorical_feature=["feeder_code"])
        models[q] = m; preds[q] = m.predict(V[FEATS])
    P = np.sort(np.vstack([preds[q] for q in C.QUANTILES]), axis=0)
    for i, n in enumerate(["low", "median", "high"]): V[n] = P[i] * V["feeder_scale"].values
    V["actual"] = V["y"] * V["feeder_scale"]; V["base"] = V["baseline"] * V["feeder_scale"]
    S = V[V["actual"].notna() & V["base"].notna()].copy()           # scored rows: actual and baseline both exist
    cov = float(V["actual"].notna().mean())
    M = {"synthetic": C.SYNTHETIC, "data_quality": qc, "scored_share_of_validation_blocks": cov, "n_feeders": len(feeders), "n_scored_blocks": int(len(S)),
         "train_period": C.TRAIN, "valid_period": C.VALID}
    M["overall"] = {"wape_model": wape(S.actual, S["median"]), "wape_baseline": wape(S.actual, S.base),
                    "mae_model_kwh": float((S.actual - S["median"]).abs().mean()), "mae_baseline_kwh": float((S.actual - S.base).abs().mean()),
                    "range_coverage_80": float(((S.actual >= S.low) & (S.actual <= S.high)).mean())}
    M["overall"]["wape_improvement_pct"] = 100 * (1 - M["overall"]["wape_model"] / M["overall"]["wape_baseline"])
    thr = S.groupby("feeder")["actual"].transform(lambda s: s.quantile(0.9)); pk = S[S.actual >= thr]
    M["peaks"] = {"wape_model": wape(pk.actual, pk["median"]), "wape_baseline": wape(pk.actual, pk.base)}
    for nm, sel in [("weekday", S.weekend == 0), ("weekend", S.weekend == 1), ("holiday", S.holiday == 1)]:
        s = S[sel]
        if len(s): M[nm] = {"wape_model": wape(s.actual, s["median"]), "wape_baseline": wape(s.actual, s.base)}
    fw = S.groupby("feeder").apply(lambda g: pd.Series({"m": wape(g.actual, g["median"]), "b": wape(g.actual, g.base)}))
    M["feeders"] = {"median_wape_model": float(fw.m.median()), "median_wape_baseline": float(fw.b.median()), "p90_wape_model": float(fw.m.quantile(.9)),
                    "share_feeders_model_beats_baseline": float((fw.m < fw.b).mean()), "weak_feeders_wape_model_worst10pct": float(fw.m[fw.m >= fw.m.quantile(.9)].mean())}
    lv = {}
    if master is not None:
        S = S.merge(master[["feeder", "substation", "division", "circle"]], on="feeder", how="left")
        for lvl in ["substation", "division", "circle"]:
            g = S.groupby([lvl, "ts"])[["actual", "median", "base"]].sum(); lv[lvl] = {"wape_model": wape(g.actual, g["median"]), "wape_baseline": wape(g.actual, g.base)}
    g = S.groupby("ts")[["actual", "median", "base", "low", "high"]].sum(); lv["fleet"] = {"wape_model": wape(g.actual, g["median"]), "wape_baseline": wape(g.actual, g.base)}
    M["rollup"] = lv; M["run_seconds_all_feeders"] = time.time() - t0
    imp = pd.Series(models[0.5].feature_importances_, index=FEATS).sort_values(); M["top_features"] = list(imp.index[::-1][:5])
    if master is not None: V = V.merge(master[["feeder", "substation", "division", "circle"]], on="feeder", how="left")
    V[[c for c in ["ts", "feeder", "substation", "division", "circle", "actual", "base", "low", "median", "high", "temp_prev_day", "weekend", "holiday", "lag1d", "feeder_scale"] if c in V.columns]].to_parquet(f"{C.OUT_DIR}/forecast_val.parquet")
    json.dump(M, open(f"{C.OUT_DIR}/metrics.json", "w"), indent=2)
    charts(g, S, M, imp); print(json.dumps(M["overall"], indent=2)); return M

def charts(g, S, M, imp):
    d = f"{C.OUT_DIR}/charts"; tag = " (SYNTHETIC TEST DATA)" if C.SYNTHETIC else ""
    prof = g.groupby([g.index.hour + g.index.minute / 60]).mean()
    fig, ax = plt.subplots(figsize=(7, 3.4)); ax.fill_between(prof.index, prof.low, prof.high, alpha=.25, color="#1b998b", label="likely range (80%)")
    ax.plot(prof.index, prof.actual, "k", label="actual"); ax.plot(prof.index, prof["median"], color="#1b998b", ls="--", label="forecast"); ax.plot(prof.index, prof.base, color="#d9622b", lw=1, label="same slot last week")
    ax.set(xlabel="hour of day", ylabel="fleet energy per block (kWh)", title="Average day, validation period" + tag); ax.legend(fontsize=7); fig.tight_layout(); fig.savefig(f"{d}/day_profile.png", dpi=160); plt.close(fig)
    dd = g.resample("D").sum()
    fig, ax = plt.subplots(figsize=(7, 3.4)); ax.plot(dd.index, dd.actual / 1e3, "k", label="actual"); ax.plot(dd.index, dd["median"] / 1e3, color="#1b998b", ls="--", label="forecast"); ax.plot(dd.index, dd.base / 1e3, color="#d9622b", lw=1, label="same slot last week")
    ax.set(ylabel="fleet energy per day (MWh)", title="Daily totals, validation period" + tag); ax.legend(fontsize=7); fig.autofmt_xdate(); fig.tight_layout(); fig.savefig(f"{d}/daily_totals.png", dpi=160); plt.close(fig)
    names = ["Feeder"] + [k.title() for k in M["rollup"] if k != "fleet"] + ["Fleet"]; lvls = [("overall", M["overall"])] + [(k, v) for k, v in M["rollup"].items() if k != "fleet"] + [("fleet", M["rollup"]["fleet"])]
    fig, ax = plt.subplots(figsize=(7, 3.4)); x = np.arange(len(lvls)); ax.bar(x - .2, [v["wape_baseline"] * 100 for _, v in lvls], .4, color="#d9622b", label="last week"); ax.bar(x + .2, [v["wape_model"] * 100 for _, v in lvls], .4, color="#1b998b", label="our model")
    ax.set_xticks(x); ax.set_xticklabels(names); ax.set(ylabel="WAPE (%)", title="Error by level, lower is better" + tag); ax.legend(fontsize=7); fig.tight_layout(); fig.savefig(f"{d}/wape_by_level.png", dpi=160); plt.close(fig)
    fig, ax = plt.subplots(figsize=(7, 3.2)); imp.plot.barh(ax=ax, color="#242f66"); ax.set(title="What drives the forecast" + tag, xlabel="importance (median model)"); fig.tight_layout(); fig.savefig(f"{d}/importance.png", dpi=160); plt.close(fig)

if __name__ == "__main__": run()
