"""Stage 6 - bear / base / bull scenarios for the top-ranked companies.

Scenario definitions live in each models/<ticker>.json under "scenarios":
  bear: {"p": 0.30, "delay": 2, "overrun": 0.25, "ebitda_cut": 0.25, "exist_cut": 0.10}
        -> projects two years late, 25% over total budget, project revenue and EBITDA
           below plan, existing business weaker and not growing (the mandated stress).
  base: {"p": 0.50}  -> the model as filed, projects at plan (probability handled by the scenario weights).
  bull: {"p": 0.20, "exist_up": 0.10, "project_up": 0.15, "growth_up": 0.01}
For each scenario: value per share today, value in 3 and 5 years, annual return if the
price converges to value (dividends included in the IRR), share count effect of buybacks
and dilution, 2029 earnings and free cash flow per share.
Usage: python3 s6_scenarios.py <models_dir> <output_dir> TICKER [TICKER ...]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import model as M  # noqa: E402

models_dir, out = Path(sys.argv[1]), Path(sys.argv[2])
tickers = sys.argv[3:]
DEFAULTS = {"bear": {"p": 0.30, "delay": 2, "overrun": 0.25, "ebitda_cut": 0.25, "exist_cut": 0.10},
            "base": {"p": 0.50},
            "bull": {"p": 0.20, "exist_up": 0.10, "project_up": 0.15, "growth_up": 0.01}}


def build(path: Path, name: str, spec: dict) -> M.Company:
    if name == "bear":
        return M.bear_case(path, spec.get("delay", 2), spec.get("overrun", 0.25),
                           spec.get("ebitda_cut", 0.25), spec.get("exist_cut", 0.10))
    c = M.load(path)
    for p in c.projects:
        p.probability = 1.0
    if name == "bull":
        c.exist_ebitda *= 1 + spec.get("exist_up", 0.10)
        c.exist_growth += spec.get("growth_up", 0.01)
        for p in c.projects:
            p.run_rate_ebitda *= 1 + spec.get("project_up", 0.15)
            p.run_rate_revenue *= 1 + spec.get("project_up", 0.15)
    return c


rows = []
for tk in tickers:
    path = models_dir / f"{tk}.json"
    raw = json.loads(path.read_text())
    specs = {k: {**DEFAULTS[k], **raw.get("scenarios", {}).get(k, {})} for k in DEFAULTS}
    total_p = sum(s["p"] for s in specs.values())
    assert abs(total_p - 1) < 1e-6, (tk, total_p)
    exp = {"value_now": 0.0, "ret_3y": 0.0, "ret_5y": 0.0}
    for name, spec in specs.items():
        c = build(path, name, spec)
        proj = M.projection(c)
        v0, v3, v5 = M.value_at(c, 2026, risked=False), M.value_at(c, 2029, risked=False), M.value_at(c, 2031, risked=False)
        r3, r5 = M.expected_return(c, 3), M.expected_return(c, 5)
        divs3 = sum(proj[y]["dps"] for y in (2027, 2028, 2029))
        divs5 = divs3 + sum(proj[y]["dps"] for y in (2030, 2031))
        rows.append({"ticker": tk, "scenario": name, "probability": spec["p"], "price": c.price,
                     "value_now_ps": v0, "upside_now": v0 / c.price - 1,
                     "value_3y_ps": v3, "value_5y_ps": v5, "ret_3y": r3, "ret_5y": r5,
                     "dividends_3y_ps": divs3, "dividends_5y_ps": divs5,
                     "buybacks_5y": sum(proj[y]["buyback"] for y in M.YEARS),
                     "shares_2031": proj[2031]["shares"], "share_change_5y": proj[2031]["shares"] / c.shares - 1,
                     "eps_2029": proj[2029]["eps"], "fcf_ps_2029": proj[2029]["fcf_ps"],
                     "ebitda_2029": proj[2029]["ebitda"], "net_debt_2029": proj[2029]["net_debt"],
                     "net_debt_to_ebitda_2029": proj[2029]["net_debt"] / proj[2029]["ebitda"] if proj[2029]["ebitda"] > 0 else None,
                     "min_fcf_2027_2029": min(proj[y]["fcf"] for y in (2027, 2028, 2029))})
        exp["value_now"] += spec["p"] * v0
        exp["ret_3y"] += spec["p"] * r3
        exp["ret_5y"] += spec["p"] * r5
    c0 = M.load(path)
    rows.append({"ticker": tk, "scenario": "probability-weighted", "probability": 1.0, "price": c0.price,
                 "value_now_ps": exp["value_now"], "upside_now": exp["value_now"] / c0.price - 1,
                 "ret_3y": exp["ret_3y"], "ret_5y": exp["ret_5y"]})
df = pd.DataFrame(rows)
df.to_csv(out / "scenarios.csv", index=False)
pd.set_option("display.width", 300)
pd.set_option("display.max_columns", 40)
print(df.round(3).to_string(index=False))
