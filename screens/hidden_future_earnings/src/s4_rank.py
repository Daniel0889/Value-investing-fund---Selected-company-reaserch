"""Stages 4-5 - run the short-form model for every models/<ticker>.json and score it.

Score out of 100 (weights set by the mandate):
  25  gap between price and economic value
  20  financial strength and funding capacity
  20  growth potential of earnings and free cash flow
  15  certainty that the investments mature
  10  moat, management quality, capital allocation        (analyst judgement, reasons in the file)
  10  proximity of maturity and catalysts
Data quality and confidence are reported separately (1-5 each).
Usage: python3 s4_rank.py <models_dir> <output_dir>
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import model as M  # noqa: E402

models_dir, out = Path(sys.argv[1]), Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)


def clip(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))


def score(raw: dict, c: M.Company, s: dict) -> dict:
    sc = raw.get("scores", {})
    mos = s["margin_of_safety"] if not math.isnan(s["margin_of_safety"]) else -1.0
    cover = s["existing_cover_of_ev"] if not math.isnan(s["existing_cover_of_ev"]) else 0.0
    gap = 25 * (0.7 * clip(mos / 0.5) + 0.3 * clip((cover - 0.5) / 0.5))

    lev = c.net_debt / c.exist_ebitda if c.exist_ebitda > 0 else 9.0
    steps = [(0.0, 20), (1.0, 17), (2.0, 14), (3.0, 10), (4.0, 6)]
    strength = next((pts for cap, pts in steps if lev <= cap), 2)
    remaining = sum(sum(p.remaining_capex.values()) for p in c.projects)
    oe = M.existing_owner_earnings(c, M.BASE_YEAR)
    if remaining > 2.0 * max(oe, 1e-9) and c.net_debt > 0:        # build not covered by two years of cash flow
        strength -= 3
    strength = clip(strength + sc.get("strength_adj", 0), 0, 20)

    ebitda_now = raw.get("current", {}).get("ebitda_ttm") or c.exist_ebitda
    growth = s["ebitda_2029"] / ebitda_now - 1 if ebitda_now > 0 else 0.0
    fcf_yield_2029 = s["fcf_2029"] / c.mcap
    potential = 20 * (0.5 * clip(growth / 0.6) + 0.5 * clip(fcf_yield_2029 / 0.15))

    unr = [(p.probability, M.project_npv(p, c.tax_rate, c.r)) for p in c.projects]
    w = sum(max(v, 0) for _, v in unr)
    prob = sum(pr * max(v, 0) for pr, v in unr) / w if w > 0 else (min(p for p, _ in unr) if unr else 0.5)
    certainty = 15 * clip((prob - 0.4) / 0.5)

    quality = clip(sc.get("moat_mgmt_capital_allocation", 5), 0, 10)

    start = min((p.start_year for p in c.projects), default=2030)
    full = min((p.start_year + len(p.ramp) - 1 for p in c.projects), default=2031)
    timing = {2026: 10, 2027: 10, 2028: 8, 2029: 6, 2030: 3}.get(start, 1 if start > 2030 else 10)
    if full > 2029:
        timing -= 2
    timing = clip(timing + sc.get("catalyst_adj", 0), 0, 10)

    total = gap + strength + potential + certainty + quality + timing
    return {"score_gap_25": gap, "score_strength_20": strength, "score_potential_20": potential,
            "score_certainty_15": certainty, "score_quality_10": quality, "score_timing_10": timing,
            "score_total": total, "weighted_probability": prob, "net_debt_to_exist_ebitda": lev,
            "ebitda_growth_to_2029": growth, "fcf_yield_2029": fcf_yield_2029}


rows = []
for f in sorted(models_dir.glob("*.json")):
    raw = json.loads(f.read_text())
    c = M.load(f)
    s = M.summary(c)
    row = {"ticker": c.ticker, "name": c.name, "country": raw.get("country"), "sector": raw.get("sector"),
           **s, **score(raw, c, s)}
    cur = raw.get("current", {})
    inv = raw.get("investment_summary", {})
    row.update({"ebitda_now": cur.get("ebitda_ttm"), "net_income_now": cur.get("net_income_ttm"),
                "investment": inv.get("what"), "invested_to_date": inv.get("spent"),
                "remaining_investment": inv.get("remaining"), "maturity_year": inv.get("maturity_year"),
                "why_gap": raw.get("why_gap"), "key_risk": raw.get("key_risk"),
                "data_quality_1to5": raw.get("data_quality"), "confidence_1to5": raw.get("confidence"),
                "analysts": raw.get("consensus", {}).get("analysts")})
    cons = raw.get("consensus", {})
    for y in (2027, 2028):
        ce = (cons.get("eps") or {}).get(str(y))
        me = M.projection(c)[y]["eps"]
        row[f"eps_model_{y}"], row[f"eps_consensus_{y}"] = me, ce
        row[f"eps_model_vs_consensus_{y}"] = me / ce - 1 if ce else None
        cb = (cons.get("ebitda") or {}).get(str(y))
        row[f"ebitda_consensus_{y}"] = cb
    rows.append(row)

df = pd.DataFrame(rows).sort_values("score_total", ascending=False).reset_index(drop=True)
df.index += 1
df.to_csv(out / "ranking.csv", index_label="rank")
show = ["ticker", "price", "mcap", "net_debt", "existing_cover_of_ev", "project_npv_risked", "fair_value_ps",
        "margin_of_safety", "share_of_project_npv_priced_in", "implied_10y_growth_existing", "pe_2028", "pe_2029",
        "ev_ebitda_2029", "p_fcf_2029", "ret_3y", "ret_5y", "score_gap_25", "score_strength_20",
        "score_potential_20", "score_certainty_15", "score_quality_10", "score_timing_10", "score_total"]
pd.set_option("display.width", 320)
pd.set_option("display.max_columns", 40)
print(df[show].round(2).to_string())
