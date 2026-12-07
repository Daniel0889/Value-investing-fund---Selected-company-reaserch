"""Stage 3 helper - write a compact reported-data sheet per selected company.

The sheet is what the investment-verification step starts from, so that only the
relevant figures (not filings) are handed on. USD millions unless stated.
Usage: python3 s3_datasheets.py <out_dir> <sheets_dir> TICKER [TICKER ...]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

out, sheets = Path(sys.argv[1]), Path(sys.argv[2])
tickers = [t.upper() for t in sys.argv[3:]]
sheets.mkdir(parents=True, exist_ok=True)
c = pd.read_csv(out / "stage2_candidates.csv", index_col="cik", low_memory=False)
c = c[~c.index.duplicated()]
M = 1e6


def m(x, nd=1):
    return None if x is None or (isinstance(x, float) and np.isnan(x)) else round(float(x) / M, nd)


def r(x, nd=2):
    return None if x is None or (isinstance(x, float) and np.isnan(x)) else round(float(x), nd)


for tk in tickers:
    rows = c[c["ticker"] == tk]
    if rows.empty:
        print("not in candidates:", tk)
        continue
    cik, x = int(rows.index[0]), rows.iloc[0]
    hist = {str(y): {k: m(x.get(f"{k}_{y}")) for k in ["rev", "ebit", "ebitda", "ni", "cfo", "capex", "fcf", "da", "acq"]}
            for y in range(2021, 2026)}
    sheet = {
        "ticker": tk, "cik": cik, "name": x["name"], "country": x["country"], "sector": x["sector"],
        "industry": x["industry"], "sic": x.get("sic_desc"),
        "market": {"price": r(x["price"]), "market_cap": m(x["mcap"]), "as_of": "2026-12-04",
                   "source": "Nasdaq screener"},
        "fiscal_year_history_reported": hist,
        "trailing_12m_reported": {"period_end": x.get("ttm_rev_end") if isinstance(x.get("ttm_rev_end"), str) else None,
                                  **{k: m(x.get(f"{k}_ttm")) for k in ["rev", "ebit", "ebitda", "ni", "cfo", "capex", "da", "acq"]},
                                  "buybacks": m(x.get("ttm_buyback")), "dividends": m(x.get("ttm_div"))},
        "balance_sheet_latest_reported": {
            "date": x.get("bs_assets_date") if isinstance(x.get("bs_assets_date"), str) else x.get("bs_period"),
            "net_debt": m(x.get("net_debt_latest")), "cash": m(x.get("bs_cash")) or m(x.get("cash")),
            "debt_xbrl_estimate": m(x.get("debt")), "ppe_net": m(x.get("bs_ppe_net")) or m(x.get("ppe_net")),
            "construction_in_progress": m(x.get("bs_cip")) or m(x.get("cip")),
            "construction_in_progress_1y_ago": m(x.get("cip_1y_ago")),
            "remaining_performance_obligations": m(x.get("bs_rpo")) or m(x.get("rpo")),
            "equity": m(x.get("bs_equity")), "shares_outstanding_m": m(x.get("shares_latest"), 2)},
        "capex_quarterly_path_usd_m": x.get("capex_q_path") if isinstance(x.get("capex_q_path"), str) else None,
        "ratios": {k: r(x.get(k)) for k in ["capex_da", "capex_da_3y", "capex_da_ttm", "invest3_mcap",
                                             "growth_invest3_mcap", "acq3_mcap", "cip_ev", "cip_growth",
                                             "ppe_growth_1y", "ppe_growth_3y", "rpo_rev", "rpo_growth",
                                             "capex_vs_peak", "ev_ebitda_ttm", "nd_ebitda_ttm", "pe", "p_cfo",
                                             "norm_fcf_yield_ttm", "fcf_yield_ttm", "roic", "nopat_5y_avg_on_ic",
                                             "int_cover", "share_change_3y", "net_buyback3_mcap"]},
        "screen": {"indicators": x.get("indicators"), "quality_0to5": r(x.get("quality"), 0), "track": x.get("track"),
                   "event_note": x.get("event_project") if isinstance(x.get("event_project"), str) else None,
                   "event_urls": x.get("event_urls") if isinstance(x.get("event_urls"), str) else None},
        "caveat": "XBRL-derived; tags differ by filer, so debt, capex and CIP can be incomplete. Verify against the filings.",
    }
    (sheets / f"{tk}.json").write_text(json.dumps(sheet, indent=1, default=str))
    print("sheet", tk)
