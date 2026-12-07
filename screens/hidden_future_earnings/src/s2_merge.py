"""Stage 2 - merge the quantitative track with the event track and rank candidates.

Inputs : stage1_scored.csv (all companies in the cap band, with indicator flags),
         stage1_ttm.csv (trailing-twelve-month refresh from companyfacts),
         events/*.json (event-driven keyword search results, one file per searcher).
Output : stage2_candidates.csv - de-duplicated union with a thesis score.
Usage  : python3 s2_merge.py <out_dir> <events_dir>
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

out, events_dir = Path(sys.argv[1]), Path(sys.argv[2])
b = pd.read_csv(out / "stage1_scored.csv", index_col="cik", low_memory=False)
t = pd.read_csv(out / "stage1_ttm.csv", index_col="cik", low_memory=False)
b = b.join(t, how="left")

M = 1e6
nz = lambda s: s.where(s != 0)

# ---- trailing-twelve-month figures where available, else the last fiscal year
for k in ["rev", "ebit", "ni", "cfo", "capex", "da", "acq"]:
    b[f"{k}_ttm"] = b[f"ttm_{k}"].where(b[f"ttm_{k}"].notna(), b[k])
b["ebitda_ttm"] = b["ebit_ttm"] + b["da_ttm"].fillna(0)
cash = pd.concat([b["bs_cash"].fillna(0) + b["bs_sti"].fillna(0), b["bs_cash_sti"]], axis=1).max(axis=1)
debt = pd.concat([b["bs_ltd_total"], b["bs_ltd_nc"].fillna(0) + b["bs_ltd_cur"].fillna(0)], axis=1).max(axis=1)
has_bs = b["bs_assets"].notna()
b["net_debt_latest"] = np.where(has_bs & (debt.notna() | b["bs_cash"].notna()),
                                debt.fillna(0) - cash.fillna(0), b["net_debt"])
# keep the larger debt figure of the two sources (frames vs companyfacts) to stay conservative
b["net_debt_latest"] = np.maximum(b["net_debt_latest"], b["net_debt"].where(b["debt"] > 0, -np.inf))
b["ev_latest"] = b["mcap"] + b["net_debt_latest"]
b["ev_ebitda_ttm"] = b["ev_latest"] / nz(b["ebitda_ttm"].where(b["ebitda_ttm"] > 0))
b["nd_ebitda_ttm"] = b["net_debt_latest"] / nz(b["ebitda_ttm"].where(b["ebitda_ttm"] > 0))
b["capex_da_ttm"] = b["capex_ttm"] / nz(b["da_ttm"])
b["norm_fcf_ttm"] = b["cfo_ttm"] - b["da_ttm"].fillna(0)
b["norm_fcf_yield_ttm"] = b["norm_fcf_ttm"] / b["mcap"]
b["fcf_yield_ttm"] = (b["cfo_ttm"] - b["capex_ttm"].fillna(0)) / b["mcap"]
b["capex_vs_peak"] = b["capex_t4q_now"] / nz(b["capex_t4q_peak"])
b["rev_growth_3y_total"] = b["rev"] / nz(b["rev_2022"].where(b["rev_2022"] > 0)) - 1
b["deploy_gap"] = b["ppe_growth_3y"] - b["rev_growth_3y_total"]      # assets grew faster than sales
b["growth_capex_ttm"] = (b["capex_ttm"] - b["da_ttm"].fillna(0)).clip(lower=0)
b["growth_capex_4y_mcap"] = (b["growth_capex3"].fillna(0) + b["growth_capex_ttm"].fillna(0) * 0.75) / b["mcap"]

# ---- sector notes: where a high capex ratio is not a discrete growth investment
sic = pd.to_numeric(b["sic"], errors="coerce")
b["sector_adj"] = 1.0
b.loc[sic.isin([1311, 1381, 1382, 1389]), "sector_adj"] = 0.5            # E&P: capex replaces decline
b.loc[sic.between(4911, 4941), "sector_adj"] = 0.6                       # regulated rate base
b.loc[sic.between(5200, 5999), "sector_adj"] = 0.7                       # rolling store programmes
b["flag_china_adr"] = b["country"].isin(["China", "Hong Kong", "Macau"])
b["flag_data_anomaly"] = (b["ev_ebitda_ttm"] < 2.0) | (b["mcap_check"].sub(1).abs() > 0.3)

# ---- event track
ev_rows = []
for f in sorted(events_dir.glob("agent_*.json")):
    if f.name.endswith("_log.json"):
        continue
    try:
        for r in json.loads(f.read_text()):
            r["event_source_file"] = f.name
            ev_rows.append(r)
    except Exception as e:                         # a malformed file must not stop the merge
        print("could not read", f.name, repr(e)[:120])
ev = pd.DataFrame(ev_rows)
if len(ev):
    ev["ticker"] = ev["ticker"].astype(str).str.upper().str.strip().str.replace(".", "-", regex=False)
    agg = ev.groupby("ticker").agg(
        event_n=("project", "count"),
        event_type=("event_type", lambda s: "|".join(sorted(set(map(str, s))))),
        event_project=("project", lambda s: " || ".join(map(str, s))[:400]),
        event_start=("expected_commercial_start", "first"),
        event_total_invest=("total_investment_usd_m", "max"),
        event_spent=("spent_to_date_usd_m", "max"),
        event_pct_complete=("pct_complete", "max"),
        event_incr_ebitda=("expected_incremental_annual_ebitda_usd_m", "max"),
        event_conf=("confidence_1to5", "max"),
        event_urls=("source_urls", lambda s: " ".join(u for lst in s if isinstance(lst, list) for u in lst)[:600]),
    )
    b = b.join(agg, on="ticker", how="left")
    unmatched = sorted(set(ev["ticker"]) - set(b["ticker"]))
else:
    for c in ["event_n", "event_type", "event_project", "event_start", "event_total_invest", "event_spent",
              "event_pct_complete", "event_incr_ebitda", "event_conf", "event_urls"]:
        b[c] = np.nan
    unmatched = []
b["in_event_track"] = b["event_n"].fillna(0) > 0


def pct(s: pd.Series, asc: bool = True) -> pd.Series:
    return s.rank(pct=True, ascending=asc).fillna(0.25)


quant_ok = (b["n_ind"] >= 2) & (b["cfo_ttm"] > 0) & (b["quality"] >= 3)
pool = b[quant_ok | b["in_event_track"]].copy()

pool["s_invest"] = (0.40 * pct(pool["growth_capex_4y_mcap"].clip(upper=1.5))
                    + 0.25 * pct(pool["cip_ev"].fillna(0).clip(upper=0.6))
                    + 0.20 * pct(pool["deploy_gap"].clip(-1, 2))
                    + 0.15 * pct(pool["acq3_mcap"].clip(upper=1.0))) * pool["sector_adj"]
pool["s_value"] = 0.5 * pct(pool["norm_fcf_yield_ttm"].clip(-0.2, 0.4)) + 0.5 * pct(pool["ev_ebitda_ttm"].clip(0, 40), asc=False)
pool["s_quality"] = 0.5 * pool["quality"] / 5 + 0.3 * pct(pool["nopat_5y_avg_on_ic"].clip(-0.2, 0.5)) \
    + 0.2 * pct(pool["nd_ebitda_ttm"].clip(-3, 8), asc=False)
pool["s_event"] = np.where(pool["in_event_track"], 0.6 + 0.08 * pool["event_conf"].fillna(3), 0.0)
pool["thesis_score"] = 100 * (0.35 * pool["s_invest"] + 0.20 * pool["s_value"] + 0.25 * pool["s_quality"]
                              + 0.20 * pool["s_event"])
pool["track"] = np.where(quant_ok.reindex(pool.index) & pool["in_event_track"], "both",
                         np.where(pool["in_event_track"], "event", "quant"))
pool = pool.sort_values("thesis_score", ascending=False)
pool.to_csv(out / "stage2_candidates.csv")

stats = {
    "quant_track_companies": int(quant_ok.sum()),
    "event_track_rows": int(len(ev)),
    "event_track_distinct_tickers": int(ev["ticker"].nunique()) if len(ev) else 0,
    "event_tickers_matched_to_panel": int(b["in_event_track"].sum()),
    "event_tickers_not_in_panel": unmatched,
    "union_after_dedup": int(len(pool)),
    "in_both_tracks": int((pool["track"] == "both").sum()),
}
(out / "stage2_stats.json").write_text(json.dumps(stats, indent=1))
print(json.dumps(stats, indent=1))
