"""Stage 1c - apply the investment indicators and the quality gate to the panel.

Usage: python3 s1_screen.py <out_dir>
Reads panel.csv, writes stage1_scored.csv (every company in the cap band with its
indicator flags) and stage1_shortlist.csv (companies with >= 2 investment indicators
and an acceptable quality score), plus a funnel count in stage1_funnel.json.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

out = Path(sys.argv[1])
CAP_LO, CAP_HI, CAP_EXCEPTION = 100e6, 5e9, 10e9

p = pd.read_csv(out / "panel.csv", index_col="cik", low_memory=False)
funnel = {"panel_companies": int(len(p))}

sic = pd.to_numeric(p["sic"], errors="coerce")
p["is_financial"] = sic.between(6000, 6499) & (sic != 6798) | (sic == 6770)
p["is_reit"] = sic == 6798
p["is_regulated_or_infra"] = sic.between(4900, 4991) | sic.isin([4610, 4922, 4923, 4924]) | p["is_reit"]

band = p[p["mcap"].between(CAP_LO, CAP_EXCEPTION)].copy()
funnel["in_cap_band_100m_10b"] = int(len(band))
funnel["in_cap_band_100m_5b"] = int((band["mcap"] <= CAP_HI).sum())
band = band[~band["is_financial"]]
funnel["after_excluding_banks_insurers_spacs"] = int(len(band))
band = band[band["rev"].notna() | band["cfo"].notna()]
funnel["with_reported_financials"] = int(len(band))

b = band
# ------------------------------------------------------------ investment indicators
b["I1_capex_da"] = (b["capex_da"] > 1.5) | (b["capex_da_3y"] > 1.5)
b["I2_invest_25pct_mcap"] = b["invest3_mcap"] > 0.25
b["I3_cip_or_ppe_step_up"] = (((b["cip_growth"] >= 0.5) & (b["cip_ev"] >= 0.03)) | (b["cip_ev"] >= 0.10)
                              | (b["ppe_growth_1y"] >= 0.20) | (b["ppe_growth_3y"] >= 0.50))
rd_cut = b.groupby("sector")["rd_rev"].transform(lambda s: s.quantile(0.8))
b["I4_rd_unusual"] = (b["rd_rev"] >= np.maximum(rd_cut, 0.10)) & (b["rd3_mcap"] >= 0.25)
b["I5_acquisitions"] = b["acq3_mcap"] >= 0.20
b["I6_backlog"] = (b["rpo_rev"] >= 1.0) | ((b["rpo_growth"] >= 0.30) & (b["rpo_rev"] >= 0.5))
ind_cols = [c for c in b.columns if c[:2] in ("I1", "I2", "I3", "I4", "I5", "I6")]
b["n_ind"] = b[ind_cols].sum(axis=1)
b["indicators"] = b[ind_cols].apply(lambda r: ",".join(c[:2] for c in ind_cols if r[c]), axis=1)

# ------------------------------------------------------------ quality gate (priority, not a hard rule)
lev_cap = np.where(b["is_regulated_or_infra"], 6.0, 3.0)
b["Q_profitable"] = (b["ebit"] > 0) & (b["years_ebit_pos"] >= 3)
b["Q_cash_generative"] = (b["cfo"] > 0) & (b["years_cfo_pos"] >= 4)
b["Q_balance_sheet"] = ((b["net_debt"] <= 0) | (b["nd_ebitda"] <= lev_cap)) & ~((b["int_cover"] < 2.5) & (b["net_debt"] > 0))
b["Q_self_funding"] = (b["cfo_capex"] >= 0.6) | (-b["net_debt"] >= b["capex"].fillna(0))
b["Q_no_dilution"] = ~(b["share_change_3y"] > 0.15)
q_cols = [c for c in b.columns if c.startswith("Q_")]
b["quality"] = b[q_cols].sum(axis=1)

# ------------------------------------------------------------ thesis lens: spent, not yet earning
b["norm_fcf"] = b["cfo"] - b["da"].fillna(0)           # cash flow if capex fell to depreciation
b["norm_fcf_yield"] = b["norm_fcf"] / b["mcap"]
b["cum_invest3"] = b["capex3"].fillna(0) + b["acq3"].fillna(0)

funnel["two_or_more_investment_indicators"] = int((b["n_ind"] >= 2).sum())
core = b[(b["n_ind"] >= 2) & b["Q_profitable"] & b["Q_cash_generative"] & b["Q_balance_sheet"]].copy()
funnel["plus_profitable_cash_generative_sound_balance_sheet"] = int(len(core))


def pct(s: pd.Series, asc: bool = True) -> pd.Series:
    return s.rank(pct=True, ascending=asc).fillna(0.3)


core["score_invest"] = 0.55 * pct(core["growth_invest3_mcap"].clip(upper=1.5)) + 0.45 * pct(core["cip_ev"].fillna(0).clip(upper=0.6))
core["score_value"] = 0.5 * pct(core["norm_fcf_yield"].clip(-0.2, 0.4)) + 0.5 * pct(core["ev_ebitda"].clip(0, 40), asc=False)
core["score_quality"] = 0.55 * core["quality"] / 5 + 0.45 * pct(core["nopat_5y_avg_on_ic"].clip(-0.2, 0.5))
core["stage1_score"] = 100 * (0.35 * core["score_invest"] + 0.30 * core["score_value"] + 0.35 * core["score_quality"])
core = core.sort_values("stage1_score", ascending=False)

keep = ["ticker", "name", "country", "sector", "industry", "sic", "sic_desc", "fy", "bs_period", "price", "mcap",
        "net_debt", "ev", "cash", "debt", "rev", "ebit", "ebitda", "ni", "cfo", "capex", "fcf", "da", "rd", "acq", "buyback", "div",
        "cip", "cip_1y_ago", "ppe_net", "ppe_net_1y_ago", "ppe_net_3y_ago", "intang", "goodwill", "rpo", "rpo_1y_ago",
        "capex3", "da3", "acq3", "growth_capex3", "cum_invest3", "capex_da", "capex_da_3y", "capex_mcap",
        "capex3_mcap", "invest3_mcap", "growth_invest3_mcap", "acq3_mcap", "cip_ev", "cip_ppe", "cip_growth",
        "ppe_growth_1y", "ppe_growth_3y", "rd_rev", "rd3_mcap", "rpo_rev", "rpo_growth", "rev_cagr_3y",
        "ebit_margin", "ebitda_margin", "roic", "roce", "nopat_5y_avg_on_ic", "int_cover", "nd_ebitda",
        "ev_ebitda", "ev_ebit", "pe", "p_fcf", "p_cfo", "norm_fcf", "norm_fcf_yield", "fcf_yield", "pb",
        "share_change_3y", "net_buyback3_mcap", "years_ebit_pos", "years_cfo_pos", "mcap_check",
        "cap_interest", "impair", "last_10k", "last_10q"] + ind_cols + q_cols + ["n_ind", "indicators", "quality"]
hist = [f"{k}_{y}" for k in ["rev", "ebit", "ebitda", "ni", "cfo", "capex", "fcf", "da", "acq"] for y in range(2021, 2026)] + ["rev_2022"]
hist = list(dict.fromkeys(hist))
b[keep + hist].to_csv(out / "stage1_scored.csv")
core[keep + hist + ["score_invest", "score_value", "score_quality", "stage1_score"]].to_csv(out / "stage1_shortlist.csv")
(out / "stage1_funnel.json").write_text(json.dumps(funnel, indent=1))
print(json.dumps(funnel, indent=1))
print("indicator counts in band:\n", b[ind_cols].sum().to_string())
