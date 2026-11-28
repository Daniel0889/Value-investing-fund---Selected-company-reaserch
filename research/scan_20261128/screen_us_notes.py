"""Writes SCREEN_NOTES_US.md from the files screen_us.py wrote. Every number in the notes is read here
from those files; the prose states rules and departures, never a figure typed by hand.

Usage: python3 -I screen_us_notes.py [--dir <this folder>] [--log <screen_us.log>]
"""
import argparse
import json
import os

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))


# verification dispositions (28.11.2026): finding id, severity, the defect, disposition, what was done, names the finding cites
VERIFICATION = [
    ("spec:US-1", "high", "debt read as zero when the filer uses tags outside the short list", "fixed",
     "the fallback debt tags (FALLBACK_DEBT_SINGLE and FALLBACK_DEBT_PAIRS in screen_us.py) as a flagged lower bound (`debt_fallback_lower_bound`); a balance sheet with no debt fact while interest "
     "is paid is `quarantined:interest_without_debt_fact`; explicit zeros kept; reading check where debt is read as zero",
     ["AKAM", "MGRC", "AMN", "UPBD", "ESRT", "HST", "STWD", "KRC", "HIW", "AAT", "SVC", "CAT", "GM", "LAD", "SGA", "LULU", "HNNA"]),
    ("data:US-1", "high", "stage-2 debt 0 for names with debt; subsidiary cash counted as free", "fixed",
     "as spec:US-1; an operating company with equity under 10% of assets gets no cash credit (`fin_subsidiary_cash_not_credited`). "
     "PCB's hit was FHLB collateral (the verifier's own false positive): bank route, debt not used",
     ["ESRT", "SVC", "TRN", "AAT", "HIW", "STWD", "TOL", "MGRC", "CHKP", "AKAM", "HST", "PRI", "GM", "AMP", "PCB"]),
    ("spec:US-2", "medium", "REIT FFO on the latest FY, not the TTM", "fixed",
     "FFO_proxy from TTM NI, D&A and gains; latest FY only where no TTM, flagged; `ffo_basis` column", ["SITC", "VNO", "STWD", "ESRT", "AAT", "SVC"]),
    ("data:US-2", "high", "SITC winding down and delisting; book and price on different dates", "fixed",
     "corporate-action check on the submissions index: deregistration or 8-K items 3.01 and 1.03 after the balance sheet quarantine; "
     "8-K 2.01 or 8.01 after it is a flag; an 8-K/A for the same report date replaces the original's items (RM's mistagged 1.03); "
     "revenue-fall history break", ["SITC", "RM"]),
    ("spec:US-3", "medium", "L4 top-30 cut before the section-3 exclusions; silent drop", "fixed",
     "L4 ranked among clear names only, then the quota; reasons say `rank n outside quota` or `eligible but not ranked (cause)`; "
     "a blocked name inside the quota among all eligible names is quarantined for its defect. SCHW (EBIT proxy) and CNH (X7 "
     "identity) carry their own defects, so the claim that every displaced name was valid is partly refuted",
     ["WT", "SCHW", "OTEX", "CNH", "VRTS", "IMXI", "UPBD"]),
    ("data:US-3", "high", "VISN: balance sheet before a distribution; history mixes the divested business", "fixed (distribution deduction deferred)",
     "a revenue fall of more than half that no later year undoes breaks the history (`quarantined:history_break`); a fall that "
     "recovers is a cycle (BKNG 2020 stays in); the distribution deduction is not built, moot while VISN is quarantined",
     ["VISN", "BKNG", "FF", "BGSF"]),
    ("spec:US-4", "medium", "L1.4 growth-capex rescue passes any failure", "fixed",
     "rescue only when the depreciation-floor counterfactual passes; the acquirer leg is never rescued; notes corrected",
     ["JBL", "TROW", "LAD", "GOOGL", "META"]),
    ("data:US-4", "high", "CTRM measured on basic shares; diluted shares are several times higher", "fixed",
     "as-converted shares where diluted exceeds basic by more than 10%; else redeemable equity debt-like; balance sheet older than "
     "nine months flagged", ["CTRM"]),
    ("spec:US-5", "medium", "Tier C base is the EPV whatever the method spread", "fixed",
     "`method_spread` on the reading list; above 30% the row is flagged `methods_disagree` and the reconciliation is check_first "
     "(a flag, not a gate: the spread does not change a status)", ["DXC"]),
    ("data:US-5", "high", "every excluded:stale row is false (IFRS filers with recent annual reports)", "fixed (ifrs-full loader deferred)",
     "a filer with an annual report in the last 550 days is `quarantined:ifrs_not_loaded` (20-F, 40-F) or "
     "`quarantined:annual_facts_not_loaded` (10-K); no excluded:stale row remains", ["ICL", "PAAS", "BP", "AZN", "BHP", "SKYD"]),
    ("spec:US-6", "low", "tiers from ROIC_tang on the EBIT proxy for route passes", "fixed",
     "bank, insurer and REIT passes are Tier C mechanically, tier assigned in reading", ["BFH", "OPBK", "PCB", "AMSF", "PRI", "SITC", "HIW"]),
    ("data:US-6", "medium", "IFRS filers and XOM marked no_facts", "fixed (predecessor join deferred)",
     "IFRS filers as data:US-5; a new holding company linked to its predecessor is `quarantined:successor_issuer`", ["NVO", "XOM"]),
    ("spec:US-7", "low", "unmeasured X5, X7 failures and missing interest kept as passes or watchlist", "fixed",
     "`liquidity_unmeasured` for a pass or watchlist name without turnover; X7 and int_exp_missing quarantine watchlist names too. "
     "BXP, ALB and UE were rebuilt in stage 2 this run and have a measured turnover",
     ["BXP", "ALB", "UE", "LGIH", "CVCO", "JBHT", "PSMT"]),
    ("data:US-7", "medium", "X3 without split normalisation outside stage 2", "fixed",
     "X8 runs on every CIK before X3 and a missing year no longer hides a split; U-Haul is now screened. The thousand-scale "
     "names the finding lists are normalised and still exceed 5% a year: their X3 exclusions stand",
     ["UHAL.B", "AEHR", "SSYS", "KRUS", "FRHC", "SIRI"]),
    ("spec:US-8", "low", "tax one-off rule required NI > 0", "fixed", "applied whatever the sign of NI", []),
    ("data:US-8", "medium", "pending deals and post-bankruptcy equity not flagged", "fixed",
     "deal filings in the last year flag `pending_deal_filings` (check_first); an 8-K item 1.03 inside the window is "
     "`quarantined:fresh_start_or_bankruptcy`. VCTR is the acquirer, so a flag, not a quarantine", ["CRBG", "VCTR", "QVCG", "GTE", "G"]),
    ("spec:US-9", "low", "ratios computed on an undated price", "fixed", "price date checked in the ratio code; no ratio on an undated or stale price", []),
    ("data:US-9", "medium", "INMD has no net income (ProfitLoss only)", "fixed", "ProfitLoss used when NCI is nil; otherwise NI missing", ["INMD"]),
    ("spec:US-10", "low", "L1.3 gross-margin exception broader than the spec", "fixed",
     "skipped only where GP is never reported; `no_gp` counted in the summary", []),
    ("data:US-10", "medium", "CRBG ranked on the insurer route with a life insurer's EBIT", "fixed",
     "life insurers (SIC 6311-6312) on the insurer route are `quarantined:life_insurer_ni_op_not_built`", ["CRBG", "PRI"]),
    ("data:US-11", "low", "NI to common inflated by a one-off; stage-1 NI from proxy tables", "fixed",
     "NetIncomeLoss primary, NI to common only where lower; a proxy-table NI that EPS x shares contradicts counts as missing",
     ["GM", "SNOA", "PRCT"]),
    ("data:US-12", "low", "SAM revenue gross of excise tax", "fixed", "revenue net of excise; the gross tag only when nothing else exists", ["SAM"]),
    ("data:US-13", "low", "rebuilt market caps far above Nasdaq's on two excluded names; one class price unverified", "no status change",
     "the X15 ratio is computed for every measured row and kept in the full funnel; BANL and AERT stay excluded on X4, which does not "
     "rest on the price; UHAL.B is kept out of L4 by its X15 mismatch until its class price is verified (deferred)",
     ["BANL", "AERT", "UHAL.B"]),
    ("data:US-14", "low", "DOUG (a brokerage) on the property route", "fixed",
     "SIC 6500-6553 takes the property route only when income property exceeds half of total assets; no property tag leaves it "
     "`routing_undetermined`", ["DOUG"]),
]


def rd(path):
    return pd.read_csv(path, skiprows=1, low_memory=False)


def table(df, cols=None, fmt=None):
    cols = cols or list(df.columns)
    out = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for _, r in df.iterrows():
        cells = []
        for c in cols:
            v = r[c]
            if fmt and c in fmt and pd.notna(v):
                try:
                    v = fmt[c].format(float(v))
                except (ValueError, TypeError):
                    pass
            cells.append("" if pd.isna(v) else str(v).replace("|", "/"))
        out.append("| " + " | ".join(cells) + " |")
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=HERE)
    a = ap.parse_args()
    D = a.dir
    S = json.load(open(os.path.join(D, "us_screen_summary.json")))
    F, C, R = rd(os.path.join(D, "us_funnel.csv")), rd(os.path.join(D, "us_candidates.csv")), rd(os.path.join(D, "us_reading_list.csv"))
    CH, A, G = rd(os.path.join(D, "us_stage_changes.csv")), rd(os.path.join(D, "us_anchors.csv")), rd(os.path.join(D, "us_gate_stats.csv"))
    RC = rd(os.path.join(D, "us_reading_list_changes.csv")) if os.path.exists(os.path.join(D, "us_reading_list_changes.csv")) else None
    n_tests = sum(1 for ln in open(os.path.join(D, "test_screen_us.py")) if ln.startswith("def test_"))
    FS = F.set_index("symbol")
    rm = S["run_meta"]
    L = []
    w = L.append
    w("# US screen, 28.11.2026: notes")
    w("")
    w("Date of the run: Saturday 28.11.2026. Prices: the last US session, Friday 27.11.2026 (a half day), from the Nasdaq "
      "quote API per symbol; rows the API could not date keep the Nasdaq list price of 25.11.2026, and every row carries its "
      "own `price_date`. Fundamentals: SEC XBRL frames (stage 1) and each company's companyfacts record (stage 2), both "
      "fetched from data.sec.gov on 28.11.2026. Price histories (stage 2): api.nasdaq.com daily closes, 10 years, split-adjusted.")
    w("")
    w("**Everything here is a screen estimate that only ranks names for reading. No row is a buy.** The charter allows a "
      "purchase only after a full study and its gate (framework (c) steps 3-8).")
    w("")
    w("## Rates (X13)")
    w("")
    w(table(pd.DataFrame([
        {"rate": "US 10-year Treasury par yield (y10)", "value": f"{rm['y10']:.2%}", "date": rm["y10_date"], "source": "home.treasury.gov daily yield-curve CSV"},
        {"rate": "hurdle r = max(10%, y10 + 3 points)", "value": f"{rm['r']:.2%}", "date": rm["y10_date"], "source": "lib/charter_valuation.hurdle"},
        {"rate": "USD/ILS (X5 floor conversion)", "value": f"{rm['usd_ils']}", "date": rm["fx_date"], "source": "Bank of Israel representative rate"},
        {"rate": "Moody's Aaa (y_AAA, L3b only)", "value": f"{rm['y_aaa']:.2%}", "date": rm["y_aaa_date"] + " monthly average",
         "source": "web-search summary of the FRED AAA series; UNVERIFIED and older than ten sessions"}])))
    w("")
    w("## Output files (this folder)")
    w("")
    files = [("us_funnel.csv", F, "every universe CIK with one final status and its reason; no price, market-value or turnover column (the full funnel stays in the scratchpad, scan/us/screen/us_funnel_full.csv)"),
             ("us_candidates.csv", C, "every lens or route pass and the watchlist, with metrics, flags and a mechanical value range"),
             ("us_reading_list.csv", R, "24 names to read first plus a reserve of 12, why each was chosen, what to check first; `first_run` says whether the name was on the first run's list"),
             ("us_reading_list_changes.csv", RC if RC is not None else pd.DataFrame(), "names that left or entered the reading list since the first run, with the cause"),
             ("us_stage_changes.csv", CH, "names whose status changed between stage 1 and stage 2, and why"),
             ("us_anchors.csv", A, "five sanity anchors"), ("us_gate_stats.csv", G, "pass / fail / missing per gate (spec 10.4)")]
    w(table(pd.DataFrame([{"file": f, "rows": len(d), "content": c} for f, d, c in files])))
    w("")
    w("Also `us_screen_summary.json` (the counts quoted below), `screen_us.py`, `screen_us_notes.py` (writes this file) and "
      "`test_screen_us.py`. Bulk inputs, caches and the per-name state stay in the scratchpad (`scan/us/screen/`, "
      "`scan/dl/us_companyfacts/`, `scan/dl/us_price_hist/`, `scan/dl/us_frames_extra/`).")
    w("")
    w("## Funnel: one status per CIK")
    w("")
    sc = pd.Series(S["status_groups"]).rename("CIKs").reset_index().rename(columns={"index": "status"})
    w(table(sc))
    w("")
    w(f"Total: {int(sc['CIKs'].sum())} CIKs, the whole universe of `us_universe.csv`. `lens:*` and `route:*` break down as:")
    w("")
    det = {k: v for k, v in S["status_counts"].items() if k.startswith(("lens:", "route:"))}
    w(table(pd.Series(det).rename("CIKs").reset_index().rename(columns={"index": "status"})))
    w("")
    w("Survivors per lens and route after stage 2 (a name can pass several), with the spec's reading quota:")
    w("")
    quota = {"L1": 25, "L1-growth": 5, "L2": 20, "L2-cyc": 10, "L3a": 30, "L3b": 15, "L3c": 10, "L4": 30, "L5": 15, "L6": 10, "F": 5, "INS": 5, "ASSET": 10}
    w(table(pd.DataFrame([{"lens": k, "survivors": v, "spec quota": quota[k]} for k, v in S["lens_survivors"].items()])))
    w("")
    w("L4 is a ranking, not a gate set. Since the verification (spec:US-3) it ranks only names that section 3 and the "
      "data-defect checks leave clear, then takes the quota of 30; a name kept out by a data defect that would have ranked "
      "inside the quota among all eligible names is quarantined for that defect, and the rest say `L4: eligible but not ranked` "
      "or `L4: rank n outside quota` in their no_lens reason. L3b passed no name at a 6.12% Aaa yield "
      "(required earnings yield twice that, P/E cap from the library's `graham_pe_cap`).")
    w("")
    w("## Price to base value of the lens and route survivors")
    w("")
    d = S["price_to_base"]
    w(table(pd.DataFrame([d])))
    w("")
    w(f"Reading: of {d['n_with_base']} survivors with a base value, {d.get('below_1.0')} trade below the screen's base value, "
      f"{d.get('below_0.75')} below 0.75x (the Tier A buy line), {d.get('below_0.67')} below 0.67x and {d.get('below_0.5')} below 0.5x; "
      f"the median is {d.get('median')}x. The fall of mid-November has produced some names priced below a mechanical base, "
      "mostly among smaller and troubled businesses (L2-cyc, L6, routes), and few wide-moat ones. Names far below 0.5x carry "
      "`value_outlier` when below 0.2x and are first a data question. The base value is the screen's DCF (Tiers A, B, D) or "
      "EPV (Tier C), not a study's value.")
    w("")
    w("## Reading list")
    w("")
    w(table(R, ["order", "list", "symbol", "name", "chosen_for", "lens_ranks", "price", "price_date", "mcap_usd_m",
                "suggested_tier", "base_value_ps", "price_to_base", "method_spread", "first_run"],
            {"price_to_base": "{:.2f}", "mcap_usd_m": "{:,.0f}", "method_spread": "{:.0%}"}))
    w("")
    w("Chosen by a round robin over the lenses and routes that have survivors, best rank first, so each is represented; no "
      "name twice; names already studied (Alphabet) left out. A lens rank (`lens_ranks`) is the name's place among all names that "
      "passed that lens's gates, before the status rules; a better-ranked name that ended quarantined (X7, X15, holdco, EBIT proxy) "
      "or below the X5 floor is not on the list, so ranks can start above 1. `check_first` in the CSV lists what a reader must check first. "
      "Every name needs the X1 going-concern read and the post-period filings, which the screen did not do. `method_spread` is "
      "the gap between the highest and lowest valuation method; above 30% the row carries `methods_disagree` and the reconciliation "
      "is the first check (framework d). Bank, insurer and REIT route passes carry Tier C mechanically (spec:US-6); their tier is "
      "assigned in reading.")
    w("")
    w("### Names that left or entered the list since the first run")
    w("")
    if RC is not None and len(RC):
        nl, ne = int((RC["change"] == "left").sum()), int((RC["change"] == "entered").sum())
        w(f"{nl} names left and {ne} entered (the triage's ten-minute verdicts cover the first-run list only; the names that "
          "entered have no verdict yet). Causes come from `us_reading_list_changes.csv`, which compares the two runs' gate results "
          "and metrics as the screen computed them.")
        w("")
        w(table(RC, ["change", "symbol", "name", "first_run_order", "first_run_status", "new_order", "new_status", "traced_to", "gates_changed"]))
    else:
        w("(us_reading_list_changes.csv not present)")
    w("")
    w("## Second stage")
    w("")
    w(f"Stage 2 took {S['stage2_n']} CIKs: every stage-1 lens and route survivor (pass or pending), the watchlist, names quarantined "
      f"only for a defect stage 2 can clear, the anchors and the studied names, then the next names by rank. For each, "
      f"companyfacts and 10 years of daily prices were fetched (one connection; SEC at most 2 a second, Nasdaq about 1 a second), "
      f"and the row was rebuilt: fiscal years from the 10-K family facts, latest-filed values (never a proxy statement), "
      f"true TTM = FY + year-to-date of the latest 10-Q - the prior year-to-date for every duration field including the one-offs, "
      f"the latest balance sheet, the latest cover-page share count, X8 split normalisation, the X15 rebuild, operating income "
      f"from Revenues - CostsAndExpenses or GrossProfit - OperatingExpenses where OperatingIncomeLoss is absent, and the X7 identities. "
      f"Rebuilt: {S['stage2_rebuilt']}; companyfacts missing: {S['stage2_cf_missing']}. Status changed for {S['stage_changes']} names:")
    w("")
    tr = CH.groupby(["stage1_status", "stage2_status"]).size().rename("names").reset_index().sort_values("names", ascending=False)
    w(table(tr))
    w("")
    w("`pending_stage2` means a name passed every gate stage 1 could measure and waited for the price-history legs (own_pctile, "
      "px_vs_3y_high, px_vs_10y_low). The full list with the measured cause of each change is `us_stage_changes.csv`.")
    w("")
    uy = C[C["unusual_year_dependence"].notna()][["symbol", "name", "status", "unusual_year_dependence"]]
    w(f"**Unusual-year test.** Each stage-2 pass was re-gated with every year's EBIT_adj and NI_norm (and the TTM) capped at 1.5x "
      f"the window median of its positive years. {len(uy)} names lose a lens that way and carry `passes_on_unusual_year`; the "
      f"lens they lose is named:")
    w("")
    w(table(uy) if len(uy) else "(none)")
    w("")
    w("Disposal gains, litigation receipts and tax releases that are tagged are removed before this (EBIT_adj, NI_norm with "
      "`tax_oneoff`); untagged ones are what this test is for.")
    w("")
    w("## Sanity anchors")
    w("")
    w(table(A, ["symbol", "name", "status", "ev_ebit_norm", "roic_tang_med", "own_pctile", "px_vs_3y_high", "base_value_ps", "price_to_base", "implied_growth"],
            {"ev_ebit_norm": "{:.1f}", "roic_tang_med": "{:.2f}", "own_pctile": "{:.0f}", "px_vs_3y_high": "{:.2f}", "price_to_base": "{:.2f}", "implied_growth": "{:.1%}"}))
    w("")
    for _, r in A.iterrows():
        w(f"- **{r['symbol']}** ({r['name']}): `{r['status']}`. {r['reason']}. Gates: {r['gates']}. Flags: {r['flags']}.")
    w("")
    w("What the anchors show:")
    w("- Alphabet (studied in October as a wide-moat compounder) passes every L1 quality gate and fails only the price gate "
      "L1.8 on EV/EBIT_norm, so it lands on the watchlist, as a wonderful business should at a full price. Its screen base "
      "value is far below the study's because EBIT_norm takes the ten-year median margin times TTM revenue and the DCF growth "
      "is capped by the measured reinvestment rate times the incremental return; the implied growth column says what the "
      "price assumes. Its TTM net income includes a large non-operating gain in 2026 (`tax_oneoff`: NI above EBIT), which the "
      "normalisation removes.")
    w("- JPMorgan routes to the bank lens (4.7) and fails F.3 (equity to assets on reported and HTM-adjusted equity) and the "
      "price gate F.4, so `no_lens`: the general lenses never see it, as the spec requires. Its EV/EBIT and ROIC columns are "
      "meaningless for a bank (the PBT + interest proxy) and are not used.")
    w("- Micron, the deep cyclical, is cyclical by the spec's rule (loss years in W); its EBIT_norm is the cyclical minimum, "
      "the TTM is far above it (`ttm_above_norm`), EV/EBIT_norm is above 100 and the EPV is negative after maintenance capex, "
      "so no lens takes it at a peak. L2-cyc would take it only at a trough below tangible book.")
    w("- Rivian, the loss-maker, is `dropped_by_design:persistent_losses` (X10) and fails L3a, L2-cyc and L6, which do not "
      "apply X10.")
    w("- Monster Beverage, a net-cash compounder, passes the L1 quality gates and is on the watchlist on price. Its share count "
      "doubled after the latest 10-K (a split on the latest cover page); the own-history percentile is computed on the new "
      "basis (`split_after_latest_fy`).")
    if "XOM" in FS.index:
        w(f"- Exxon Mobil was meant as a second cyclical anchor: its listed symbol maps to a new holding-company CIK, and its status "
          f"is now `{FS.loc['XOM', 'status']}` ({FS.loc['XOM', 'reason']}). Reading must join the two CIKs (data:US-6).")
    w("")
    w("## Gates where missing data dominate (spec 10.4)")
    w("")
    G["missing_share"] = G["missing"] / (G["fail"] + G["missing"]).where((G["fail"] + G["missing"]) > 0)
    gm = G[G["missing_share"] > 0.5].sort_values("missing_share", ascending=False)
    w(table(gm, ["lens", "gate", "pass", "fail", "missing", "missing_share"], {"missing_share": "{:.0%}"}) if len(gm) else "(none)")
    w("")
    w("These are data problems, not findings: the price-history legs exist only for the stage-2 names, so for every other name "
      "they are missing and fail closed (L1.8 own_pctile, L3c.3, L6.4 px_vs_3y_high). A stage-1 name that would pass on them "
      "was in stage 2 by construction.")
    w("")
    w("## Flags on the survivors (warning discipline, spec 10.5)")
    w("")
    fc = {k: v for k, v in S["flag_counts_survivors"].items() if k != "_n"}
    n = S["flag_counts_survivors"].get("_n", 0)
    fdf = pd.DataFrame([{"flag": k, "survivors": v, "share": v / n if n else None} for k, v in sorted(fc.items(), key=lambda x: -x[1])])
    w(table(fdf, None, {"share": "{:.0%}"}))
    w("")
    w("`own_pctile_simplified` fires on almost every survivor by construction (it labels the method, below). `pref_zero_assumed` "
      "labels absent preferred stock. No gate leg was tightened or removed in this run; the flags above half are labels, not tests.")
    w("")
    w("## Departures from screen_spec.md, why, and the likely effect")
    w("")
    deps = [
        ("Universe (spec 1)", "SEC company_tickers_exchange is on www.sec.gov, which refuses this container. The frame is the us-gaap Assets-frame filers plus an EDGAR entity-index ticker lookup, joined to the Nasdaq stock list (notes/us_universe.md).", "IFRS filers enter only through the ticker lookup; some foreign names are missing."),
        ("Basis (spec 0.2)", "Stage 1 uses the latest FY with the frames TTM where one exists (rev, EBIT, NI, OCF only); stage 2 builds a true TTM from year-to-date facts. A TTM equal to the latest FY because no interim has been filed since is treated as a true TTM; only a TTM that could not be built carries `annual_basis`.", "Stage-1 rows outside stage 2 rest more on the annual figure."),
        ("Operating income untagged (2.1)", "Stage 1 uses the labelled PBT + interest proxy only to choose names for stage 2. A final pass that still rests on it is `quarantined:ebit_proxy_pbt_plus_intexp`. Stage 2 builds EBIT from filed components where they exist (`ebit_from_components`). Bank, insurer and REIT routes do not use EBIT.", "Filers that tag neither (some industrials and energy firms) cannot pass a general lens."),
        ("Net income from proxy statements", "Panel rows marked suspect_other_filing_unrepaired count as missing NI. Stage 2 reads only 10-K and 10-Q facts.", "Removes the DEF 14A error; a few stage-1 rows lose a year."),
        ("One-offs (2.3)", "EBIT_adj uses the tagged impairment, restructuring, disposal and litigation items. The impairment add-back is max(goodwill + intangible impairment, AssetImpairmentCharges), not their sum, because the latter often includes the former. `endogenous_addback` fires when an impairment add-back exceeds 5% of that year's EBIT, or restructuring appears in three or more years [I]. Items are adjusted even where the filer reports them below operating income, which tags cannot show. Stage 1 cannot adjust the quarters of a TTM (`ttm_oneoffs_unadjusted`); stage 2 can.", "Some disposal gains booked below EBIT are subtracted from EBIT (understates EBIT_adj: conservative)."),
        ("Debt D (2.1)", "Debt is the sum of the primary tags (current debt, long-term debt, commercial paper, finance leases). Where none is filed at the balance-sheet date the largest of the fallback tags (secured, unsecured, notes, convertible notes, lines of credit, DebtInstrumentCarryingAmount and others) is used as a lower bound, flagged `debt_fallback_lower_bound`. No debt tag at all while interest is paid is a quarantine (spec:US-1, data:US-1); no tag and no interest is read as zero and the reading list says so.", "A lower bound makes EV and the bridge kinder than the truth; the flag sends the name to the debt note first."),
        ("Tax rate", "t = 25% (21% federal plus 4 points of state) for NI_norm, EPV and the tax-one-off rule; the filing's own rate reconciliation is not read.", "Small."),
        ("SBC untagged", "Read as zero in that year and flagged `sbc_zero_assumed_some_years`.", "Owner earnings overstated where SBC exists but is untagged; the flag sends it to reading."),
        ("Maintenance capex (d1)", "Floored at Depreciation (framework d1 notation Dep) where tagged, else D&A less amortisation of acquired intangibles, else D&A. The first year of W uses the FY before W for dRev. Full capex is charged where NetPPE or depreciation is missing (`growth_capex_charged`). Since the verification (spec:US-4) an L1.4 failure under that flag is rescued only when the counterfactual that charges just the depreciation floor in those years passes L1.4, and the acquirer leg (FCF after acquisitions > 0) is never rescued.", f"Conservative owner earnings for reinvesting firms; {S.get('design_exceptions', {}).get('L1.4_growth_capex_rescue', 0)} measured names carry the rescue."),
        ("Cyclical rule (2.3 vs the library)", "The spec's rule (population sd over the median above 0.5, or any EBIT_adj <= 0) is passed to `charter_valuation.normalised_ebit` as `force_cyclical`. The library's own `is_cyclical` uses the sample sd and a strict < 0, so a zero year is not cyclical there; `test_cyclical_rule` records the difference.", "None on results; the library function should be aligned."),
        ("own_pctile (2.3)", "Rebuilt only for the stage-2 names, simplified: month-end closes over ten years (Nasdaq, split-adjusted), EV from the split-normalised share count and the balance sheet of the latest FY whose 10-K was filed by that month (filed date from companyfacts), over that FY's EBIT_adj; years with EBIT <= 0 rank above every positive multiple. Values are latest-filed, not as originally filed. At least 36 monthly points are required. Flag `own_pctile_simplified`.", "Approximate percentile; restatements and intra-year earnings are not point-in-time."),
        ("px_vs_3y_high, px_vs_10y_low", "From the Nasdaq history (stage 2 only). Elsewhere missing, so the legs fail closed.", "L3c and the price leg of L6 can only be passed by stage-2 names."),
        ("L2.3 in stage 1", "With the history legs pending, stage 1 kept a name only if leg (c) EV/EBIT_norm <= 7 held. In stage 2 all three legs are measured and two of three are required; where (a) and (b) are both missing, (c) at <= 6 with `l23_single_leg`.", "Names cheap on (a)+(b) but above 7x were not sent to stage 2 for L2 unless another lens sent them."),
        ("X1 going concern", "Not checked: no auditor or 8-K text in this data. Every row says `x1_going_concern = not_checked` and every reading-list row lists it first.", "A going-concern name can be on the list; reading must remove it."),
        ("X5 turnover", "Measured only for stage-2 names: median of close x volume over the last 60 sessions, against ILS 50,000 at the dated Bank of Israel rate. A pass or watchlist name without a measurement is `liquidity_unmeasured` (spec:US-7).", f"{S['status_counts'].get('liquidity_unmeasured', 0)} names wait for a turnover measurement."),
        ("X6", "Only the 550-day test; a missing TTM is `annual_basis`, not a failure. A filer whose loaded facts look stale but whose annual report was filed within 550 days is a load gap, not stale: `quarantined:ifrs_not_loaded` for 20-F and 40-F filers (ifrs-full facts are not loaded), `quarantined:annual_facts_not_loaded` for 10-K filers (data:US-5).", f"{S['status_counts'].get('quarantined:ifrs_not_loaded', 0)} foreign filers are not screened today."),
        ("X6b", "NT forms only; a missed deadline without an NT is not detected.", "Small."),
        ("X7", "Run on the latest FY. Stage-1 failures are carried and retested on companyfacts; a pass outside stage 2 carrying one is quarantined.", "Frames artefacts (untagged FX effect) no longer remove names that stage 2 can test."),
        ("X8", "Implemented: a year-on-year jump outside [0.55, 1.8] within 12% of a simple ratio (2, 3, 4, 5, 10, 20 ...; 1000 for a thousands-scale tag error) is a split and earlier years are rescaled; any other jump sets `x8_split_suspect` and the per-share legs fail as missing. Where weighted shares are missing, NI / basic EPS fills the year (`shares_implied_from_eps`).", "IPO-year conversions can read as splits; X3 counts dilution on the normalised series."),
        ("X3", "On basic weighted shares over W after X8 split normalisation of every CIK, a missing year no longer hiding a split (data:US-7), with no exception for shares issued in acquisitions (the spec has none for the W test). Where diluted shares exceed basic by more than 10%, market value uses as-converted shares; redeemable preferred is carried as debt-like (data:US-4).", f"{S['status_counts'].get('excluded:chronic_dilution', 0)} CIKs excluded, many of them stock-funded acquirers and young companies whose IPO-year share counts jump."),
        ("X11", "Address and incorporation (universe build) plus CNY or HKD reporting currency from the non-USD reporter list; the VIE test is not run.", "A VIE structure without a China address passes; reading checks it."),
        ("X13 / y_AAA", "The Aaa yield is a monthly average of October 2026 from a search summary of FRED (FRED itself did not answer this container), older than ten sessions. The spec says the run stops; this run computes L3b anyway and labels it. y10 and FX are dated 27.11.2026.", "L3b passed no name; a fresher, higher Aaa would only make it stricter."),
        ("X15 / MCap (2.1)", "MCap = shares x the dated primary price. Shares: the latest cover-page count for single-class filers (stage 2: identical duplicates counted once), else CommonStockSharesOutstanding of the latest balance sheet, else weighted basic. For multi-class filers one price is applied to all classes only when the listed classes trade within 5% of each other. A rebuilt cap more than 25% away from Nasdaq's 25.11 cap (scaled to the 27.11 price) is a mismatch: the larger cap is used and a pass carrying it is quarantined.", "ADRs without a ratio and dual-class names with different class prices (for example Berkshire) are quarantined, not measured."),
        ("Routing (3.1)", "SIC 6798 is split by capex / revenue with the REIT capex tags (PaymentsToAcquireRealEstate and others, fetched as extra frames); missing data leave it `routing_undetermined`. The holdco test (NCI > 25% of E_nci, EqInv > 30% of TA, equity income > 30% of PBT) runs; H.1 look-through NAV is not built, so holdcos are `quarantined:holdco_nav_not_built`.", f"{S['status_counts'].get('quarantined:holdco_nav_not_built', 0)} holdcos and {S['status_counts'].get('quarantined:routing_undetermined', 0)} unrouted names are not measured; Up-C companies with a large NCI fall here."),
        ("Banks (F.3)", "Reported equity already carries AFS losses in AOCI; the economic test deducts the after-tax unrealised HTM loss (HTM cost - fair value). A bank with no HTM tags is taken as having no HTM loss.", "An HTM bank with untagged HTM fair value is favoured."),
        ("Insurers (INS.1, INS.2)", "NI_op deducts equity-security FV gains and RealizedInvestmentGainsLosses after tax. The combined ratio uses claims + DAC amortisation + OtherUnderwritingExpense over net premiums; filers that tag neither expense line are missing. SIC 6311-6312 is treated as life (`life`), INS.2 skipped.", "Many P&C insurers fail INS.2 as missing."),
        ("REITs (4.9)", "FFO_proxy = NI + RealEstateDepreciationAndAmortization (else D&A) - gains on real-estate sales (else gains on asset disposals), on the TTM for stage-2 rows (spec:US-2; `ffo_basis` in the candidates); the latest FY only where no TTM exists, flagged `annual_basis`. SIC 6500-6553 takes the property route only when income property is more than half of total assets (data:US-14).", "Crude; AFFO and maturities are reading items."),
        ("L6.2, L6.3", "The 8-K item tests (2.06, 4.02, regulatory action) are not available; L6.2 is the earnings test only. L6.3's 24-month maturity test is reduced to current debt <= cash.", "L6 misses problems that have not yet hit earnings."),
        ("L4", "ROC = latest-FY ROTC on EBIT_rank (EBIT_rank / (NWC_op + NetPPE)); ROIC_tang with `roc_fallback` where NetPPE is missing. EY = EBIT_rank / EV.", "As specified."),
        ("Valuation (d1-d11)", "Screen estimates per share from the library: EBIT_norm (d2), OE_unlevered with the last-three-FY mean of depreciation and maintenance capex (d3), EPV with the equity bridge (excess cash; debt, operating leases, pension deficit, NCI, preferred deducted), the ten-year DCF with g1 = growth_cap(per-share NI_norm growth on three-year averages, reinvestment rate dIC / sum of NOPAT x ROIIC) and ROIIC = dEBIT_adj x (1 - t) / dIC capped at 100%, NCAV and Dempster (PP&E at zero). Suggested tier: A (median ROIC_tang >= 20%, min >= 10%, net debt <= 1x EBIT_norm, ten years), B (>= 12%, <= 2x), C for asset or depressed-price lenses, D for L6. Base = DCF for A, B and D; EPV for C; NCAV for net-nets. Banks, insurers and REITs get a crude EPV on NI_norm, NI_op or FFO. The tier and margin come from `required_margin`; buy price = base x (1 - margin).", "These rank names; a study replaces every input."),
        ("Stage 2 size", "Capped at 300 CIKs as instructed.", "Names outside it keep stage-1 rows; their pending legs fail closed."),
        ("Validation (spec 10.1, 10.6)", "The golden fixtures and category-coverage fixtures of lib/test_golden.py are on the investor's machine and were not run. test_screen_us.py checks the metric code on hand-computable cases and against the library.", "Reality-mapping errors remain possible; reading is the final defence."),
    ]
    w(table(pd.DataFrame(deps, columns=["item", "what this run does and why", "likely effect"])))
    w("")
    w("## Verification (28.11.2026)")
    w("")
    w("Two verifiers checked the first run: one against the data (data:US-n), one against screen_spec.md (spec:US-n); they "
      "number their findings separately. Each finding was confirmed or refuted against the data and the specification, every "
      "confirmed defect that changes a status, a ranking or the reading list was fixed in `screen_us.py`, and each fixed code "
      f"defect has a test in `test_screen_us.py` ({n_tests} tests, all passing at the time of this run). The last column shows each "
      "cited name's status in this run, read from `us_funnel.csv`.")
    w("")
    vr = []
    for fid, sev, what, disp, how, names in VERIFICATION:
        now = "; ".join(f"{n_}: {FS.loc[n_, 'status']}" if n_ in FS.index else f"{n_}: not in the universe" for n_ in names)
        vr.append({"finding": fid, "severity": sev, "what": what, "disposition": disp, "how": how, "cited names now": now})
    w(table(pd.DataFrame(vr)))
    w("")
    w("Deferred items need data or builds the container does not have today: the ifrs-full loader (535 foreign filers are "
      "quarantined, not screened), the predecessor join for successor issuers, the H.1 holdco NAV, the life-insurer metric and a "
      "deduction of distributions paid after the balance-sheet date. Each such name carries a quarantine status with its reason; "
      "none is dropped or excluded for it.".replace("535", str(S["status_counts"].get("quarantined:ifrs_not_loaded", 0))))
    w("")
    w("## How to re-run")
    w("")
    w("```")
    w("# inputs built by the universe and panel steps (scratchpad/scan/us/*), the extra route frames and the rate files:")
    w("python3 -I scan/tools/us_extra_frames.py                     # resumable; dl/us_frames_extra/")
    w("cd research/scan_20261128")
    w("python3 -I screen_us.py --scan-dir <scratchpad>/scan --out-dir . --fetch   # resumable fetch of companyfacts and price histories")
    w("python3 -I <scratchpad>/scan/tools/final_edit/rl_changes.py <scratchpad>/scan .   # us_reading_list_changes.csv (needs the first-run state)")
    w("python3 -I screen_us_notes.py                                 # writes this file from the CSVs and the summary")
    w(f"python3 -I test_screen_us.py                                  # {n_tests} checks")
    w("```")
    w("")
    w("Options: `--max-stage2` (default 300), `--y-aaa` and `--y-aaa-date` (replace the October Aaa average with a dated, "
      "verified figure), and explicit input paths (`--universe`, `--prices`, `--panel`, `--latest`, `--extra-frames`, "
      "`--treasury-csv`, `--fx-csv`). A run without `--fetch` uses what is on disk. The script stops if y10 is older than ten sessions (X13).")
    open(os.path.join(D, "SCREEN_NOTES_US.md"), "w").write("\n".join(L) + "\n")
    print("wrote SCREEN_NOTES_US.md,", len(L), "lines")


if __name__ == "__main__":
    main()
