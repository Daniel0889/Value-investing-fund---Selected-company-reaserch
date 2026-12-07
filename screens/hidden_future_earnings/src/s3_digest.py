"""Stage 3 - collect the verification files into one verdict table and a compact digest.

Usage: python3 s3_digest.py <stage3_out_dir> <output_dir> [TICKER ...]
Writes stage3_verdicts.csv (one row per verified company) and prints a short digest
per company (only the fields that the Stage 4 model needs).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

src, out = Path(sys.argv[1]), Path(sys.argv[2])
only = set(sys.argv[3:])
out.mkdir(parents=True, exist_ok=True)


def v(d, *path, default=None):
    for k in path:
        if not isinstance(d, dict):
            return default
        d = d.get(k)
    if isinstance(d, dict) and "value" in d:
        return d.get("value")
    return default if d is None else d


rows, bad = [], []
for f in sorted(src.glob("*.json")):
    try:
        r = json.loads(f.read_text())
    except json.JSONDecodeError as e:
        bad.append((f.name, str(e)))
        continue
    inv, ex, bs, ca, cons = (r.get(k) or {} for k in ("investment", "existing_business", "balance_sheet",
                                                      "capital_allocation", "consensus"))
    inc = inv.get("incremental_at_full_ramp") or {}
    rows.append({
        "ticker": r.get("ticker") or f.stem, "company": r.get("company"), "verdict": r.get("verdict"),
        "verdict_reason": r.get("verdict_reason"),
        "price": v(r, "price_check", "price"), "mcap": v(r, "price_check", "market_cap_usd_m"),
        "shares": v(r, "price_check", "shares_m"),
        "inv_type": inv.get("type"), "budget": v(inv, "total_budget_usd_m"), "spent": v(inv, "spent_to_date_usd_m"),
        "remaining": v(inv, "remaining_usd_m"), "remaining_basis": v(inv, "remaining_usd_m", "basis"),
        "completion_pct": inv.get("physical_completion_pct"), "start": inv.get("commercial_start"),
        "full_ramp": inv.get("full_ramp"),
        "inc_rev": inc.get("revenue_usd_m"), "inc_ebitda": inc.get("ebitda_usd_m"), "inc_fcf": inc.get("fcf_usd_m"),
        "inc_basis": inc.get("basis"), "inc_roic": inv.get("incremental_roic_pct"), "payback": inv.get("payback_years"),
        "prob": inv.get("probability_of_success_pct"),
        "norm_ebitda": v(ex, "normalized_ebitda_usd_m"), "ttm_ebitda": ex.get("ttm_adjusted_ebitda_usd_m"),
        "da": ex.get("da_usd_m"), "maint_capex": v(ex, "maintenance_capex_usd_m"),
        "growth_capex_ttm": ex.get("growth_capex_ttm_usd_m"),
        "startup_costs": ex.get("startup_or_project_costs_in_current_ebitda_usd_m"),
        "cycle": ex.get("cyclical_position"), "organic_growth": ex.get("organic_growth_pct"), "tax": ex.get("tax_rate_pct"),
        "net_debt": bs.get("net_debt_usd_m"), "nd_ebitda": bs.get("net_debt_to_ebitda"), "liquidity": bs.get("liquidity_usd_m"),
        "minorities": bs.get("minorities_usd_m"), "excess_assets": bs.get("excess_assets_usd_m"),
        "needs_equity": bs.get("needs_external_equity"),
        "dps": ca.get("dividend_per_share_annual"), "buybacks_ttm": ca.get("buybacks_ttm_usd_m"),
        "sbc_dilution": ca.get("sbc_dilution_pct_per_year"), "insiders": ca.get("insider_ownership_pct"),
        "analysts": cons.get("analysts_n"),
        **{f"eps_{y}": (cons.get("eps") or {}).get(y) for y in ("2026", "2027", "2028")},
        **{f"cons_ebitda_{y}": (cons.get("ebitda_usd_m") or {}).get(y) for y in ("2026", "2027", "2028")},
        "data_quality": r.get("data_quality_1to5"), "confidence": r.get("confidence_1to5"),
        "n_sources": len(r.get("sources") or []), "n_primary": sum(1 for s in (r.get("sources") or []) if s.get("type") == "primary"),
        "n_gaps": len(r.get("gaps") or []), "n_red_flags": len(r.get("red_flags") or []),
    })
    if only and rows[-1]["ticker"] not in only:
        continue
    if only:
        print(f"\n===== {rows[-1]['ticker']} | {r.get('company')} | {r.get('verdict')} =====")
        print("REASON:", r.get("verdict_reason"))
        print("INVESTMENT:", json.dumps({k: inv.get(k) for k in (
            "description", "type", "organic_or_acquired", "total_budget_usd_m", "spent_to_date_usd_m", "remaining_usd_m",
            "remaining_capex_schedule_usd_m", "physical_completion_pct", "status", "commercial_start", "full_ramp",
            "capacity_and_demand", "incremental_at_full_ramp", "incremental_roic_pct", "payback_years",
            "probability_of_success_pct", "probability_evidence", "risks")}, ensure_ascii=False))
        for k in ("existing_business", "balance_sheet", "capital_allocation", "guidance", "consensus",
                  "why_market_may_misprice", "why_market_may_be_right", "red_flags", "gaps", "price_check"):
            print(f"{k.upper()}:", json.dumps(r.get(k), ensure_ascii=False))

df = pd.DataFrame(rows)
df.to_csv(out / "stage3_verdicts.csv", index=False)
if not only:
    pd.set_option("display.width", 320)
    pd.set_option("display.max_columns", 60)
    pd.set_option("display.max_colwidth", 20)
    cols = ["ticker", "verdict", "price", "mcap", "budget", "spent", "remaining", "start", "inc_ebitda", "prob",
            "norm_ebitda", "ttm_ebitda", "maint_capex", "net_debt", "nd_ebitda", "needs_equity", "cycle",
            "data_quality", "confidence", "n_primary", "n_gaps"]
    print(df[cols].to_string(index=False))
    print("\nverdicts:", df["verdict"].value_counts().to_dict(), "| unreadable:", bad)
