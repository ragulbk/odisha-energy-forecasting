"""Builds deck.pdf (14 slides) and technical_note.pdf (4 pages) from outputs/metrics.json + charts. Only aggregated numbers are used."""
import json, os, numpy as np
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor as H
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet
import config as C
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.fonts import addMapping
D="/usr/share/fonts/truetype/dejavu/"
for n,f in [("DJ","DejaVuSans.ttf"),("DJ-B","DejaVuSans-Bold.ttf"),("DJ-I","DejaVuSans-Oblique.ttf"),("DJ-BI","DejaVuSans-BoldOblique.ttf")]: pdfmetrics.registerFont(TTFont(n,D+f))
addMapping("DJ",0,0,"DJ");addMapping("DJ",1,0,"DJ-B");addMapping("DJ",0,1,"DJ-I");addMapping("DJ",1,1,"DJ-BI")
OUT = C.OUT_DIR; M = json.load(open(f"{OUT}/metrics.json")); NAVY, TEAL, ORG, GREY = H("#242F66"), H("#1B998B"), H("#D9622B"), H("#F3F5FB")
W, Hh = 960, 540; o = M["overall"]; SYN = M.get("synthetic")
pc = lambda x: f"{100*x:.1f}%"
def irr(cf):
    lo, hi = -.99, 10
    for _ in range(200):
        m = (lo + hi) / 2; v = sum(c / (1 + m) ** t for t, c in enumerate(cf)); lo, hi = (m, hi) if v > 0 else (lo, m)
    return m
def fin(save, years):
    cf = [-C.FIN["mvp"]] + [save - C.FIN["subscription"]] * years; spend = C.FIN["mvp"] + C.FIN["subscription"] * years
    pay = None if cf[1] <= 0 else C.FIN["mvp"] / cf[1] * 12
    return cf, 100 * sum(cf) / spend, 100 * irr(cf) if cf[1] > 0 else None, pay
# ---------- deck
cv = canvas.Canvas(f"{OUT}/deck.pdf", pagesize=(W, Hh)); n = [0]
def page(title, bullets=(), img=None, table=None, note=None, imgw=470):
    n[0] += 1; cv.setFillColor(H("#FFFFFF")); cv.rect(0, 0, W, Hh, fill=1, stroke=0)
    cv.setFillColor(NAVY); cv.rect(0, Hh - 70, W, 70, fill=1, stroke=0); cv.setFillColor(H("#FFFFFF")); cv.setFont("DJ-B", 26); cv.drawString(36, Hh - 46, title)
    y = Hh - 105; cv.setFillColor(H("#222222")); cv.setFont("DJ", 14)
    for b in bullets:
        words, line = b.split(), ""; lw = 880 if not img else 400
        for w in words:
            if cv.stringWidth(line + " " + w, "DJ", 14) > lw: cv.drawString(48, y, ("• " if not line.startswith("  ") else "") + line.strip()); y -= 20; line = "  " + w
            else: line += " " + w
        cv.drawString(48, y, "• " + line.strip() if not line.startswith("  ") else line.strip()); y -= 28
        if y < 70: break
    if img and os.path.exists(img):
        from reportlab.lib.utils import ImageReader; r = ImageReader(img); iw, ih = r.getSize(); h = imgw * ih / iw; cv.drawImage(r, W - imgw - 30, Hh - 90 - h, imgw, h)
    if table:
        t = Table(table, colWidths=[880 / len(table[0])] * len(table[0])); t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), NAVY), ("TEXTCOLOR", (0, 0), (-1, 0), H("#FFFFFF")), ("FONTSIZE", (0, 0), (-1, -1), 12), ("GRID", (0, 0), (-1, -1), .5, GREY), ("ROWBACKGROUNDS", (0, 1), (-1, -1), [H("#FFFFFF"), GREY])]))
        tw, th = t.wrapOn(cv, 880, 400); t.drawOn(cv, 40, y - th)
    cv.setFont("DJ", 9); cv.setFillColor(H("#777777")); cv.drawString(36, 20, "Team NeXus · Odisha Energy Innovation Hackathon 2027 · Problem 1" + ("   *** BUILT FROM SYNTHETIC TEST DATA ***" if SYN else "")); cv.drawRightString(W - 36, 20, f"{n[0]}")
    if note: cv.setFont("DJ-I", 11); cv.drawString(36, 38, note)
    cv.showPage()
ch = lambda f: f"{OUT}/charts/{f}"
cap = "Aggregated results only. Masked data was used only for the Challenge."
cv.setFillColor(NAVY); cv.rect(0, 0, W, Hh, fill=1, stroke=0); cv.setFillColor(H("#FFFFFF")); cv.setFont("DJ-B", 36); cv.drawString(48, 360, "Feeder-level demand forecasting"); cv.drawString(48, 315, "for grid balancing")
cv.setFont("DJ", 16); cv.drawString(48, 250, "Odisha Energy Innovation Hackathon 2027 · Stage 2 · Problem 1"); cv.drawString(48, 220, "Team NeXus: Kapiladithyaa P (Team Leader), Ragul B K"); cv.drawString(48, 195, "Bannari Amman Institute of Technology")
if SYN: cv.setFillColor(ORG); cv.drawString(48, 140, "BUILT FROM SYNTHETIC TEST DATA: rebuild with real results before submitting")
cv.showPage(); n[0] += 1
page("The problem and who it affects", ["DISCOMs schedule power a day ahead, block by block. A gap between plan and actual draw is charged under deviation settlement rules.", "Power purchase teams and control rooms pay in cost and surprises; consumers face shortages and load shedding.", "Hard in Odisha: heat, monsoon, cyclones, festivals, irrigation and industry move demand. Power cuts hide true demand; meter readings go missing."])
page("Our solution", ["A 15-minute forecast with a likely range for each of about 1,435 supplied 11 kV feeders, rolled up to substation, division and circle.", "Operators see peaks, reasons and alerts on a dashboard, and approve every action.", "Baseline to beat: the same slot last week, scored by WAPE and MAE."])
page("Data and approach", [f"Training {M['train_period'][0]} to {M['train_period'][1]}; validation {M['valid_period'][0]} to {M['valid_period'][1]}; the final hidden test is scored by the organisers.", f"Cleaning: suspected power cuts ({pc(M['data_quality']['cut_share'])} of blocks) and missing readings ({pc(M['data_quality']['missing_share'])}) are not used as training targets.", "Features use only data at least one day old: same slot yesterday, two days and last week, 7-day slot mean, previous-day temperature, calendar and holidays.", "LightGBM predicts low, median and high; feeder forecasts sum to substation, division and circle totals."], img=ch("importance.png"), imgw=420)
page("How it works", ["1 Clean: flag cuts and gaps", "2 Features: past load, time slot, weekday, month, festivals, temperature", "3 LightGBM: low, median and high forecasts", "4 Roll up: feeder to substation, division, circle", "5 Dashboard: peaks, reasons and alerts; the operator approves"], note="Lighter to train than LSTM, and shows which inputs matter.")
page("How we validated", ["Time-ordered split: the model never sees future data.", f"Scored on {M['n_scored_blocks']:,} validation blocks for {M['n_feeders']:,} feeders; {pc(M['scored_share_of_validation_blocks'])} of blocks had readings, and missing blocks are not scored.", "Metrics: WAPE and MAE against the same-slot-last-week baseline, on all blocks, peak blocks, weekends and holidays, and per feeder.", f"Run time for all feeders, training and forecast: {M['run_seconds_all_feeders']/60:.1f} minutes."])
page("Results against the baseline", table=[["Measure", "Baseline", "Our model"], ["WAPE, all blocks", pc(o["wape_baseline"]), pc(o["wape_model"])], ["MAE (kWh per block)", f"{o['mae_baseline_kwh']:.2f}", f"{o['mae_model_kwh']:.2f}"], ["WAPE, peak blocks (top 10% per feeder)", pc(M["peaks"]["wape_baseline"]), pc(M["peaks"]["wape_model"])]] + [[f"WAPE, {k}", pc(M[k]["wape_baseline"]), pc(M[k]["wape_model"])] for k in ("weekday", "weekend", "holiday") if k in M], note=f"WAPE is {o['wape_improvement_pct']:.1f}% lower than the baseline. Target was at least 15% lower. Range coverage: {pc(o['range_coverage_80'])} (nominal 80%).")
page("Forecast against actual", ["Average day over the validation period, all feeders combined.", "Shaded band: likely range (80%)."], img=ch("day_profile.png"), imgw=520)
page("Totals stay consistent", ["Feeder forecasts are summed, so substation, division, circle and fleet totals always agree.", "Error falls as feeders are combined."], img=ch("wape_by_level.png"), imgw=520)
fw = M["feeders"]
page("Weak feeders and trust", [f"Median feeder WAPE: {pc(fw['median_wape_model'])} (baseline {pc(fw['median_wape_baseline'])}).", f"Model beats the baseline on {pc(fw['share_feeders_model_beats_baseline'])} of feeders.", f"Worst 10% of feeders: average WAPE {pc(fw['weak_feeders_wape_model_worst10pct'])}.", "The dashboard shows the range and plain-language reasons; a person approves every action."], img=ch("daily_totals.png"), imgw=420)
shots = sorted(f for f in os.listdir("screenshots") if f.lower().endswith(".png")) if os.path.isdir("screenshots") else []
page("Working prototype", ["Streamlit dashboard: pick level, entity and day; see forecast, range, peak alert and reasons.", "Screenshots must show aggregated or masked identifiers only."] + ([] if shots else ["[Add dashboard screenshots to the screenshots/ folder, then rebuild]"]), img=f"screenshots/{shots[0]}" if shots else None, imgw=470)
s = C.FIN["savings"]; e = "Expected"
page("Impact and assumptions", ["Pilot area: 200 MW average load, about 1,752 million units a year (illustrative).", f"Cautious 0.2%: ₹{s['Cautious']:.0f} lakh; Expected 0.3%: ₹{s['Expected']:.1f} lakh; Strong 0.5%: ₹{s['Strong']:.1f} lakh a year in avoided costs.", "Assumption: the percentage is the share of energy that no longer incurs a deviation or last-minute purchase premium, at ₹1 per unit. Check against DISCOM records.", "Our results show how much the forecast improves; the pilot measures the money."])
cf, roi3, irr3, pay = fin(s[e], 3); _, roi5, irr5, _ = fin(s[e], 5)
page("Business case: who pays and the numbers", [f"The DISCOM pays an annual subscription of ₹{C.FIN['subscription']} lakh. MVP: ₹{C.FIN['mvp']} lakh for one pilot area.", f"Expected case: ROI {roi3:.0f}% and IRR {irr3:.0f}% over three years; payback {pay:.0f} months. Over five years: ROI {roi5:.0f}%, IRR {irr5:.0f}%.", "Cautious case does not cover the subscription: savings must reach about 0.23% of energy."], table=[["₹ lakh (Expected)", "MVP", "Year 1", "Year 2", "Year 3"], ["Cost"] + [f"{C.FIN['mvp']}"] + [f"{C.FIN['subscription']}"] * 3, ["Saving", "0"] + [f"{s[e]}"] * 3, ["Net cash flow"] + [f"{c:.1f}" for c in cf]], note="MVP ₹25 lakh: pipeline 8, model 9, dashboard 5, security and testing 3. Subscription ₹40 lakh: cloud 8, data 6, model upkeep 12, support 10, dashboard 4.")
page("Adoption and data protection", ["Pilot in one DISCOM area, then division by division after savings are measured.", "Daily users: control room and power purchase teams.", "Masked data only; role-based access, encryption and audit logs; data and keys never committed to GitHub.", "Reasons and ranges shown. Unusual input is flagged for review. Operators can override; no automatic grid action."])
cv.save()
# ---------- technical note
st = getSampleStyleSheet()
for k in st.byName:
    if hasattr(st[k], "fontName"): st[k].fontName = "DJ-B" if "Bold" in st[k].fontName else "DJ"
P = lambda t, s="BodyText": Paragraph(t, st[s]); doc = SimpleDocTemplate(f"{OUT}/technical_note.pdf", pagesize=(595, 842), leftMargin=48, rightMargin=48, topMargin=40, bottomMargin=40)
el = [P("Feeder-level demand forecasting for grid balancing: technical note", "Title"), P("Team NeXus · Odisha Energy Innovation Hackathon 2027 · Problem 1" + (" · <b>SYNTHETIC TEST BUILD</b>" if SYN else ""))]
for h, t in [("1. Data and cleaning", f"We use the released feeder load survey and feeder master. Energy is multiplied by the feeder multiplying factor. Zero or negative readings on normally loaded feeders are flagged as suspected power cuts ({pc(M['data_quality']['cut_share'])} of blocks) and, with missing readings ({pc(M['data_quality']['missing_share'])}), are excluded as targets and left blank in lags."),
 ("2. Features", "All features are at least one day old, so a forecast could be issued the day before: same slot 1, 2 and 7 days earlier, mean of the same slot over 7 days, mean of the previous day, previous-day temperature, time slot, weekday, month, day of year, weekend, holiday and a feeder code. Load is divided by each feeder's training mean so one model serves all feeders."),
 ("3. Model", f"Three LightGBM quantile models (0.1, 0.5, 0.9) give low, median and high. Training uses a random {pc(C.TRAIN_FRAC)} of training time stamps for all feeders; quantiles are sorted to avoid crossing. Substation, division and circle forecasts are sums of feeder forecasts, so totals are consistent."),
 ("4. Validation", f"Training {M['train_period'][0]} to {M['train_period'][1]}, validation {M['valid_period'][0]} to {M['valid_period'][1]}. Baseline: same slot last week. Blocks without actual readings are not scored; {pc(M['scored_share_of_validation_blocks'])} of validation blocks had readings.")]: el += [P(h, "Heading2"), P(t)]
el += [P("5. Results", "Heading2"), Table([["Measure", "Baseline", "Model"], ["WAPE", pc(o["wape_baseline"]), pc(o["wape_model"])], ["MAE (kWh/block)", f"{o['mae_baseline_kwh']:.2f}", f"{o['mae_model_kwh']:.2f}"], ["Peak-block WAPE", pc(M["peaks"]["wape_baseline"]), pc(M["peaks"]["wape_model"])], ["80% range coverage", "-", pc(o["range_coverage_80"])]] + [[f"WAPE {k}", pc(v["wape_baseline"]), pc(v["wape_model"])] for k, v in M["rollup"].items()], style=[("GRID", (0, 0), (-1, -1), .5, GREY), ("BACKGROUND", (0, 0), (-1, 0), GREY)]), Spacer(1, 8), Image(ch("wape_by_level.png"), 400, 190), Image(ch("day_profile.png"), 400, 190),
 P("6. Limits", "Heading2"), P("Day-ahead temperature uses the previous day's observations, not a weather forecast; no weather forecast data is provided. Festival effects depend on the holiday list supplied. Feeders with long gaps have wider ranges. Results are on the validation window; the organisers score the hidden test."),
 P("7. Reproducibility and data protection", "Heading2"), P("Run <font face='Courier'>bash run_all.sh</font> after placing the downloaded files in data/. The repository holds code only; data, forecasts and outputs are git-ignored. Charts and tables here are aggregated.")]
doc.build(el); print("built deck.pdf and technical_note.pdf")
