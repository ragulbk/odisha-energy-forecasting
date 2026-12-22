"""Operator dashboard. Run: streamlit run app.py   (reads outputs/forecast_val.parquet, which stays on your machine)"""
import os, pandas as pd, numpy as np, streamlit as st
import matplotlib.pyplot as plt
OUT = os.environ.get("OUT_DIR", "outputs")
st.set_page_config(page_title="Feeder demand forecast", layout="wide")
@st.cache_data
def load(): return pd.read_parquet(f"{OUT}/forecast_val.parquet")
D = load(); st.title("Feeder-level demand forecast for grid balancing")
st.caption("15-minute forecast with a likely range. A person approves every action; the tool never operates the grid.")
levels = [l for l in ["feeder", "substation", "division", "circle"] if l in D.columns]
c1, c2, c3 = st.columns(3); lvl = c1.selectbox("Level", levels); ent = c2.selectbox(lvl.title(), sorted(D[lvl].dropna().unique()))
days = sorted(D.ts.dt.date.unique()); day = c3.selectbox("Day", days, index=len(days) // 2)
E = D[D[lvl] == ent].groupby("ts")[["actual", "base", "low", "median", "high"]].sum(min_count=1)
d = E[E.index.date == day]
fig, ax = plt.subplots(figsize=(9, 3.6)); ax.fill_between(d.index, d.low, d.high, alpha=.25, color="#1b998b", label="likely range")
ax.plot(d.index, d["median"], "--", color="#1b998b", label="forecast"); ax.plot(d.index, d.actual, "k", label="actual"); ax.plot(d.index, d.base, color="#d9622b", lw=1, label="same slot last week")
ax.set_ylabel("kWh per 15 min"); ax.legend(fontsize=8); fig.autofmt_xdate(); st.pyplot(fig)
pk = d["median"].idxmax() if len(d) else None
thr = E["median"].quantile(.95)
if pk is not None:
    peak, hi = d["median"].max(), d.loc[pk, "high"]
    a, b, c = st.columns(3); a.metric("Forecast peak (kWh/15 min)", f"{peak:,.0f}", f"at {pk:%H:%M}"); b.metric("High end of range", f"{hi:,.0f}")
    c.metric("Alert", "PEAK RISK" if peak >= thr else "Normal", f"top 5% threshold {thr:,.0f}", delta_color="off")
    sub = D[(D[lvl] == ent) & (D.ts.dt.date == day)]; why = []
    if sub.weekend.mean() > .5: why.append("weekend demand pattern")
    if sub.holiday.max() > 0: why.append("holiday or festival day")
    if sub.temp_prev_day.notna().any() and sub.temp_prev_day.mean() > D[D[lvl] == ent].temp_prev_day.mean() + 2: why.append("yesterday was hotter than usual")
    if (E["median"] / E["base"]).loc[d.index].mean() > 1.1: why.append("forecast above last week's same slot")
    if (E["median"] / E["base"]).loc[d.index].mean() < .9: why.append("forecast below last week's same slot (possible cut or lower demand)")
    st.write("**Reasons shown for this day:** " + (", ".join(why) if why else "usual pattern for this feeder and weekday") + ". The operator reviews and approves.")
