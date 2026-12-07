"""Stage 6 - turn ranking.csv and scenarios.csv into the report tables.

Usage: python3 s7_tables.py <output_dir>
Writes final_table.csv / final_table.xlsx (one row per company, every column the
mandate asks for) and tables.md (Markdown fragments used in the Hebrew report).
All figures USD millions unless stated; price data as of the run date.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

out = Path(sys.argv[1])
r = pd.read_csv(out / "ranking.csv")


def m(x, d=0):
    if pd.isna(x):
        return "—"
    return f"{x:,.{d}f}"


def pct(x, d=0):
    return "—" if pd.isna(x) else f"{100 * x:.{d}f}%"


def mult(x):
    return "—" if pd.isna(x) or x <= 0 else f"{x:.1f}"


final = pd.DataFrame({
    "rank": r["rank"], "company": r["name"], "ticker": r["ticker"], "country": r["country"], "sector": r["sector"],
    "price_usd": r["price"], "market_cap_usd_m": r["mcap"], "net_debt_usd_m": r["net_debt"],
    "material_investment": r["investment"], "invested_to_date_usd_m": r["invested_to_date"],
    "remaining_investment_usd_m": r["remaining_investment"], "maturity_year": r["maturity_year"],
    "ebitda_current_usd_m": r["ebitda_now"], "net_income_current_usd_m": r["net_income_now"],
    **{f"ebitda_{y}e": r[f"ebitda_{y}"] for y in (2028, 2029, 2030, 2031)},
    **{f"net_income_{y}e": r[f"ni_{y}"] for y in (2028, 2029, 2030, 2031)},
    **{f"fcf_{y}e": r[f"fcf_{y}"] for y in (2028, 2029, 2030, 2031)},
    **{f"pe_{y}e_at_current_price": r[f"pe_{y}"] for y in (2028, 2029, 2030, 2031)},
    **{f"ev_ebitda_{y}e": r[f"ev_ebitda_{y}"] for y in (2028, 2029, 2030, 2031)},
    **{f"p_fcf_{y}e": r[f"p_fcf_{y}"] for y in (2028, 2029, 2030, 2031)},
    "existing_business_ev_usd_m": r["existing_ev"], "existing_value_as_share_of_ev": r["existing_cover_of_ev"],
    "project_npv_unrisked_usd_m": r["project_npv_unrisked"], "project_npv_risked_usd_m": r["project_npv_risked"],
    "share_of_project_npv_priced_in": r["share_of_project_npv_priced_in"],
    "fair_value_per_share": r["fair_value_ps"], "margin_of_safety": r["margin_of_safety"],
    "implied_10y_growth_existing_reverse_dcf": r["implied_10y_growth_existing"],
    "model_fcf_cagr_2026_2031": r["model_fcf_cagr_2026_2031"],
    "eps_model_2027": r["eps_model_2027"], "eps_consensus_2027": r["eps_consensus_2027"],
    "eps_model_2028": r["eps_model_2028"], "eps_consensus_2028": r["eps_consensus_2028"],
    "analysts": r["analysts"],
    "expected_return_3y": r["ret_3y"], "expected_return_5y": r["ret_5y"],
    "reason_for_gap": r["why_gap"], "key_risk": r["key_risk"],
    "score_gap_25": r["score_gap_25"], "score_strength_20": r["score_strength_20"],
    "score_potential_20": r["score_potential_20"], "score_certainty_15": r["score_certainty_15"],
    "score_quality_10": r["score_quality_10"], "score_timing_10": r["score_timing_10"],
    "score_total_100": r["score_total"], "data_quality_1to5": r["data_quality_1to5"],
    "confidence_1to5": r["confidence_1to5"],
})
final.to_csv(out / "final_table.csv", index=False)
try:
    final.round(3).to_excel(out / "final_table.xlsx", index=False, sheet_name="hidden_future_earnings")
except Exception as e:                                   # openpyxl not installed
    print("xlsx not written:", e)

md = []
md.append("### טבלה א' – זהות, מאזן וההשקעה המהותית (מיליוני דולר)\n")
md.append("| # | חברה | טיקר | מדינה | סקטור | שווי שוק | חוב נטו | ההשקעה המהותית | הושקע | נותר | שנת הבשלה |")
md.append("|---|---|---|---|---|---|---|---|---|---|---|")
for _, x in r.iterrows():
    md.append(f"| {x['rank']} | {x['name']} | {x['ticker']} | {x['country']} | {x['sector']} | {m(x['mcap'])} | "
              f"{m(x['net_debt'])} | {x['investment']} | {x['invested_to_date']} | {x['remaining_investment']} | {x['maturity_year']} |")

md.append("\n### טבלה ב' – רווחיות נוכחית ותחזית המודל 2028–2031 (מיליוני דולר)\n")
md.append("| # | טיקר | EBITDA נוכחי | רווח נקי נוכחי | EBITDA 2028 | 2029 | 2030 | 2031 | רווח נקי 2028 | 2029 | 2030 | 2031 | FCF 2029 |")
md.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for _, x in r.iterrows():
    md.append(f"| {x['rank']} | {x['ticker']} | {m(x['ebitda_now'])} | {m(x['net_income_now'])} | "
              + " | ".join(m(x[f'ebitda_{y}']) for y in (2028, 2029, 2030, 2031)) + " | "
              + " | ".join(m(x[f'ni_{y}']) for y in (2028, 2029, 2030, 2031)) + f" | {m(x['fcf_2029'])} |")

md.append("\n### טבלה ג' – תמחור במחיר הנוכחי, שווי הוגן וציון\n")
md.append("| # | טיקר | מחיר | P/E 2028 | P/E 2029 | P/E 2030 | P/E 2031 | EV/EBITDA 2029 | P/FCF 2029 | שווי הוגן למניה | מרווח ביטחון | תשואה שנתית 3 ש' | 5 ש' | ציון |")
md.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for _, x in r.iterrows():
    md.append(f"| {x['rank']} | {x['ticker']} | {m(x['price'], 2)} | " + " | ".join(mult(x[f'pe_{y}']) for y in (2028, 2029, 2030, 2031))
              + f" | {mult(x['ev_ebitda_2029'])} | {mult(x['p_fcf_2029'])} | {m(x['fair_value_ps'], 2)} | {pct(x['margin_of_safety'])} | "
              f"{pct(x['ret_3y'])} | {pct(x['ret_5y'])} | {m(x['score_total'])} |")

md.append("\n### טבלה ד' – הוכחת הפער: מה מגולם במחיר (מיליוני דולר)\n")
md.append("| # | טיקר | EV בשוק | שווי העסק הקיים | כיסוי ה-EV ע\"י הקיים | NPV פרויקטים (לא משוקלל) | NPV משוקלל הסתברות | חלק ה-NPV שמגולם במחיר | צמיחה ל-10 שנים שהמחיר מגלם | צמיחת FCF במודל 2026–31 |")
md.append("|---|---|---|---|---|---|---|---|---|---|")
for _, x in r.iterrows():
    md.append(f"| {x['rank']} | {x['ticker']} | {m(x['ev'])} | {m(x['existing_ev'])} | {pct(x['existing_cover_of_ev'])} | "
              f"{m(x['project_npv_unrisked'])} | {m(x['project_npv_risked'])} | {pct(x['share_of_project_npv_priced_in'])} | "
              f"{pct(x['implied_10y_growth_existing'], 1)} | {pct(x['model_fcf_cagr_2026_2031'], 1)} |")

md.append("\n### טבלה ה' – השוואה לקונצנזוס (רווח למניה, דולר)\n")
md.append("| # | טיקר | מודל 2027 | קונצנזוס 2027 | פער | מודל 2028 | קונצנזוס 2028 | פער | מס' אנליסטים |")
md.append("|---|---|---|---|---|---|---|---|---|")
for _, x in r.iterrows():
    md.append(f"| {x['rank']} | {x['ticker']} | {m(x['eps_model_2027'], 2)} | {m(x['eps_consensus_2027'], 2)} | "
              f"{pct(x['eps_model_vs_consensus_2027'])} | {m(x['eps_model_2028'], 2)} | {m(x['eps_consensus_2028'], 2)} | "
              f"{pct(x['eps_model_vs_consensus_2028'])} | {m(x['analysts'])} |")

md.append("\n### טבלה ו' – פירוק הציון (מתוך 100) ואיכות הנתונים\n")
md.append("| # | טיקר | פער מחיר-שווי (25) | חוסן פיננסי (20) | פוטנציאל צמיחה (20) | ודאות הבשלה (15) | חפיר/הנהלה/הקצאת הון (10) | קרבה וקטליזטורים (10) | סה\"כ | איכות נתונים (1–5) | רמת ביטחון (1–5) |")
md.append("|---|---|---|---|---|---|---|---|---|---|---|")
for _, x in r.iterrows():
    md.append(f"| {x['rank']} | {x['ticker']} | {m(x['score_gap_25'], 1)} | {m(x['score_strength_20'], 1)} | {m(x['score_potential_20'], 1)} | "
              f"{m(x['score_certainty_15'], 1)} | {m(x['score_quality_10'], 1)} | {m(x['score_timing_10'], 1)} | **{m(x['score_total'])}** | "
              f"{m(x['data_quality_1to5'])} | {m(x['confidence_1to5'])} |")

md.append("\n### טבלה ז' – סיבת הפער והסיכון המרכזי\n")
md.append("| # | טיקר | מדוע קיים הפער | הסיכון המרכזי |")
md.append("|---|---|---|---|")
for _, x in r.iterrows():
    md.append(f"| {x['rank']} | {x['ticker']} | {x['why_gap']} | {x['key_risk']} |")

sc_path = out / "scenarios.csv"
if sc_path.exists():
    s = pd.read_csv(sc_path)
    names = {"bear": "דובי", "base": "בסיס", "bull": "שורי", "probability-weighted": "משוקלל הסתברות"}
    md.append("\n### טבלה ח' – תרחישים לחמש המובילות\n")
    md.append("| טיקר | תרחיש | הסתברות | שווי כלכלי למניה היום | מול המחיר | שווי בעוד 3 ש' | שווי בעוד 5 ש' | תשואה שנתית 3 ש' | 5 ש' | דיבידנד מצטבר 5 ש' למניה | רכישות עצמיות 5 ש' | שינוי במספר המניות | EPS 2029 | חוב נטו/EBITDA 2029 |")
    md.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for _, x in s.iterrows():
        md.append(f"| {x['ticker']} | {names.get(x['scenario'], x['scenario'])} | {pct(x['probability'])} | {m(x['value_now_ps'], 2)} | "
                  f"{pct(x['upside_now'])} | {m(x.get('value_3y_ps'), 2)} | {m(x.get('value_5y_ps'), 2)} | {pct(x['ret_3y'])} | {pct(x['ret_5y'])} | "
                  f"{m(x.get('dividends_5y_ps'), 2)} | {m(x.get('buybacks_5y'))} | {pct(x.get('share_change_5y'), 1)} | "
                  f"{m(x.get('eps_2029'), 2)} | {m(x.get('net_debt_to_ebitda_2029'), 1)} |")

(out / "tables.md").write_text("\n".join(md) + "\n")
print("rows:", len(final), "| written: final_table.csv, final_table.xlsx, tables.md")
