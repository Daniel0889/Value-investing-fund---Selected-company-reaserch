"""Israeli value screen at the prices of 27.11.2026 (scan of 28.11.2026).

A reading screen, not a valuation and not a buy list. Every pass is a reason to read; the charter allows
a purchase only after a full study and its gate. Rules approximate the lenses of screen_spec.md on the
data available in the cloud (five vendor quarters, no Maya XBRL, no multi-year window), so nothing here
is rankable in the charter's sense (screen_spec section 0 rule 4); each lens is named after the spec lens
it approximates.

Usage
  python3 -I screen_il.py \
      --universe   <scan>/il/il_universe.csv \
      --reports    <scan>/il/il_reports_5q.csv \
      --pages      <scan>/il/il_reports_5q_pages.csv \
      --missing    <scan>/il/il_bizportal_missing_20261127.csv \
      --enum-stats <scan>/il/il_enumerated_stats.json \
      --rates      <scan>/il/il_rates.json \
      --prev       <scan>/il/il_screen_20261103.csv \
      --panel-out  <scan>/il/il_screen_panel_20261127.csv \
      --out-dir    research/scan_20261128

Units: ILS thousands for every amount (Bizportal shows translated figures for foreign-currency
reporters in ILS thousands); prices in ILS; market value of 27.11.2026 in ILS thousands.
All arithmetic runs here or in lib/charter_valuation.py (charter rule 1).
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import os
import re
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "lib"))
import charter_valuation as cv  # noqa: E402

RUN_DATE = "2026-11-28"
LAST_SESSION = "2026-11-27"
TAX_IL = 0.23            # framework d notation: Israel statutory 23%
FLOOR, RELIABILITY_LINE = 50_000.0, 100_000.0   # X5, ILS per day
READING_CAP, RESERVE_CAP = 12, 12

# Thresholds: (value, source). [I] = the fund's own choice, made for this scan.
THR = {
    "ev_ebit_max": (10.0, "framework d5: about 10x pre-tax is fair while r = 10% (EV/EBIT on trailing, unnormalised)"),
    "pe_max": (15.0, "screen_spec L1.8-IL: pe_norm_IL <= 15 (applied to trailing reported profit: stated departure)"),
    "ocf_conv_min": (0.80, "screen_spec L2.4-IL: ocf_conversion >= 0.80 (one trailing year, not the window)"),
    "cr_min": (1.2, "screen_spec L1.7-IL: wc_pass at 1.2"),
    "cr_negwc_min": (0.8, "screen_spec 2.3 wc_pass Israel alternative (negative_wc_model)"),
    "liab_to_equity_max": (1.5, "screen_spec L1.7-IL: liab_to_equity <= 1.5"),
    "single_q_share_max": (0.5, "[I] no single quarter supplies more than half the trailing profit"),
    "pb_max": (0.8, "screen_spec L3c.1 Israel: pb <= 0.8"),
    "pb_liab_to_equity_max": (1.0, "screen_spec L3c.2 Israel: liab_to_equity <= 1.0"),
    "ncav_to_mcap_min": (1.5, "screen_spec L3a.1 / framework d6: MCap <= 2/3 NCAV"),
    "ncav_burn_max": (0.10, "screen_spec L3a.3: annual burn at most 10% of NCAV (on one trailing year)"),
    "temp_mcap_fall": (-20.0, "task rule for this scan: market value down more than 20% since 3.11.2026"),
    "temp_52w": (0.65, "task rule for this scan: more than 35% below the 52-week high"),
    "fin_pb_max": (1.2, "screen_spec 8.1: Israeli banks and insurers enter on pb_magma <= 1.2"),
    "fin_roe_min": (0.10, "screen_spec 8.1 and F.2: roe >= 10%"),
    "bank_eq_assets_min": (0.08, "screen_spec F.3: eq_to_assets >= 8% (reported equity only; AOCI gap not available)"),
    "bank_roa_min": (0.01, "screen_spec F.2: ROA >= 1.0%"),
    "bank_pe_max": (10.0, "screen_spec F.4: pe_norm <= 10 (trailing reported here)"),
    "ins_pb_max": (1.5, "screen_spec INS.4: ptbv <= 1.5 or MCap / NI_op <= 12"),
    "ins_pe_max": (12.0, "screen_spec INS.4"),
    "prop_eq_assets_min": (0.35, "screen_spec 4.9 Israel income-producing: eq_to_assets >= 0.35"),
    "prop_pb_max": (0.75, "screen_spec 4.9: pb <= 0.75 (on plain book here, which is stricter than EPRA NTA)"),
    "prop_cover_min": (2.0, "[I] operating profit at least twice finance expenses"),
    "holdco_pb_max": (0.8, "[I] pb <= 0.8 as a stand-in for H.2 (MCap / NAV_listed <= 0.7), NAV not buildable here"),
    "nci_holdco_share": (0.25, "screen_spec 3.1 holdco test: NCI > 25% of E_nci"),
}

# Bizportal sector -> route (screen_spec 3.1 by sector; the task's routing rules for this scan)
SECTOR_ROUTE = {
    "בנקים": "bank", "ביטוח": "insurer", "אשראי חוץ בנקאי": "nonbank_credit",
    'נדל"ן מניב בישראל': "income_property", 'נדל"ן מניב בחו"ל': "income_property",
    "בנייה": "developer", "השקעה ואחזקות": "holdco", "השקעות בהייטק": "holdco", "השקעות במדעי החיים": "holdco",
    "חיפושי נפט וגז": "exploration", "ביוטכנולוגיה": "biotech", "חברות ללא פעילות ומעטפת": "shell",
}
LIST_ROUTES = {"bank", "nonbank_credit", "insurer", "income_property", "holdco"}
NO_LIST_ROUTES = {"developer", "exploration", "biotech"}

LENS_NAMES = {
    "EP": "EP~L2-IL/L1-IL: earnings power at a low trailing multiple with a conservative balance sheet",
    "PB": "PB~L3c-IL: Schloss-type, below book with trailing profit and cash flow",
    "NCAV": "NCAV~L3a-IL: Graham net-net, MCap <= 2/3 of NCAV",
    "TEMP": "TEMP~L6: fallen price with operating profit intact (a list to read, not a lens pass)",
    "F": "route F (banks, section 8 hypothesis: pb and trailing ROE)",
    "NBFC": "route F-nonbank (non-bank credit, bank gates as a hypothesis)",
    "INS": "route INS (insurers, section 8 hypothesis)",
    "ASSET": "route ASSET (income property: pb, equity to assets, cover)",
    "H": "route H (holding companies: pb only; NAV must be built by hand)",
}


# ----------------------------------------------------------------------------- period helpers

def qindex(period) -> int | None:
    """'Q3/2026' -> 2026*4+3. None for anything else."""
    m = re.fullmatch(r"Q([1-4])/(\d{4})", str(period))
    return int(m.group(2)) * 4 + int(m.group(1)) if m else None


def consecutive_quarters(periods) -> bool:
    """True when the periods (latest first) are consecutive quarters."""
    idx = [qindex(p) for p in periods]
    if any(i is None for i in idx) or len(idx) < 2:
        return False
    return all(a - b == 1 for a, b in zip(idx, idx[1:]))


def ttm_sum(values_latest_first, periods_latest_first):
    """Trailing twelve months = sum of the four latest quarters. Fails closed: returns None unless the four
    latest columns are consecutive quarters and all four values are present."""
    if len(periods_latest_first) < 4 or not consecutive_quarters(periods_latest_first[:4]):
        return None
    vals = values_latest_first[:4]
    if any(v is None or (isinstance(v, float) and math.isnan(v)) for v in vals):
        return None
    return float(sum(vals))


def max_quarter_share(values_latest_first) -> float | None:
    """Largest single quarter as a share of the four-quarter sum (sum > 0 only)."""
    v = values_latest_first[:4]
    if len(v) < 4 or any(x is None or (isinstance(x, float) and math.isnan(x)) for x in v):
        return None
    s = sum(v)
    if s <= 0:
        return None
    return max(v) / s


def isnum(x) -> bool:
    return x is not None and not (isinstance(x, float) and math.isnan(x))


def nz(x, default=0.0):
    return x if isnum(x) else default


# ----------------------------------------------------------------------------- fundamentals per symbol

FIELDS_TTM = ["rev", "gp", "oi", "fin_exp", "pbt", "ni_owners", "ni_minority", "ni_total", "cfo", "cfi", "cff"]
FIELDS_BS = ["r_pe", "r_pb", "cash", "receivables", "ca", "bank_credit", "payables", "cl", "ltl", "equity", "minority_eq", "total_assets",
             "bank_loans", "bank_deposits", "ins_yield_dependent_liab"]


def build_fundamentals(W: pd.DataFrame, P: pd.DataFrame) -> pd.DataFrame:
    out = []
    pages = P.set_index("symbol")
    for sym, g in W.groupby("symbol"):
        g = g.sort_values("col")
        periods = g.period.tolist()
        r = {"symbol": sym, "layout": pages.loc[sym, "layout"] if sym in pages.index else None,
             "periods": "|".join(periods), "n_periods": len(periods), "latest_period": periods[0] if periods else None}
        pl_present = g.oi.notna() | g.ni_owners.notna()
        r["n_periods_with_pl"] = int(pl_present.sum())
        latest_q = qindex(periods[0]) if periods else None
        # basis
        if latest_q is None or latest_q < qindex("Q2/2026"):
            basis = "stale"
        elif len(periods) >= 4 and consecutive_quarters(periods[:4]) and pl_present.iloc[:4].all():
            basis = "quarterly"
        elif periods[0].startswith("Q2/") and not pl_present[g.period.str.startswith("Q4/")].any():
            basis = "semi_annual"
        else:
            basis = "irregular"
        r["ttm_basis"] = basis
        vals = {f: [None if pd.isna(v) else float(v) for v in g[f].tolist()] if f in g else [None] * len(periods)
                for f in FIELDS_TTM + FIELDS_BS}
        if basis == "quarterly":
            for f in FIELDS_TTM:
                r[f"{f}_ttm"] = ttm_sum(vals[f], periods)
            r["ttm_quarters"] = "+".join(periods[:4])
            r["oi_q_share_max"] = max_quarter_share(vals["oi"])
            r["ni_q_share_max"] = max_quarter_share(vals["ni_owners"])
            five = vals["oi"][:5]
            r["oi_n_quarters"] = sum(isnum(v) for v in five)
            r["oi_positive_all_periods"] = bool(all(v > 0 for v in five)) if len(five) == 5 and all(isnum(v) for v in five) else None
            r["ni_quarters_negative"] = sum(1 for v in vals["ni_owners"][:4] if isnum(v) and v < 0)
            # year on year of the latest quarter (the column four quarters back)
            j = next((k for k, p in enumerate(periods) if qindex(p) == latest_q - 4), None)
            for f in ("rev", "oi", "ni_owners"):
                a, b = vals[f][0], (vals[f][j] if j is not None else None)
                r[f"{f}_latest_q"] = a
                r[f"{f}_yoy_q"] = (a / b - 1) if isnum(a) and isnum(b) and b > 0 else None
            r["yoy_compare_period"] = periods[j] if j is not None else None
            r["new_q_minus_yearago_ni"] = (vals["ni_owners"][0] - vals["ni_owners"][j]) if j is not None and isnum(vals["ni_owners"][0]) and isnum(vals["ni_owners"][j]) else None
            r["oi_quarters"] = "|".join("" if not isnum(v) else f"{v:.0f}" for v in five)
        else:
            for f in FIELDS_TTM:
                r[f"{f}_ttm"] = None
            r["ttm_quarters"] = None
            r["oi_q_share_max"] = r["ni_q_share_max"] = None
            pl_oi = [v for v, p in zip(vals["oi"], pl_present) if p]
            r["oi_n_quarters"] = 0
            r["oi_positive_all_periods"] = (bool(all(isnum(v) and v > 0 for v in pl_oi)) if len(pl_oi) >= 3 else None)
            r["ni_quarters_negative"] = None
            r["oi_quarters"] = "|".join("" if not isnum(v) else f"{v:.0f}" for v in vals["oi"][:5])
        # latest balance sheet: first column, one date (CA and TL from the same date)
        r["bs_period"] = periods[0] if periods else None
        for f in FIELDS_BS:
            r[f] = vals[f][0] if vals[f] else None
        r["n_decimal_fields_5q"] = int(g.n_decimal_fields.fillna(0).sum())
        out.append(r)
    return pd.DataFrame(out)


# ----------------------------------------------------------------------------- derived metrics

def derive(r: dict) -> dict:
    """Ratios on the market value of 27.11.2026 and the latest balance sheet (all ILS thousands)."""
    d = {}
    mcap = r.get("mcap_today_k")
    eq, nci = r.get("equity"), r.get("minority_eq")
    d["nci_missing_treated_zero"] = isnum(eq) and not isnum(nci)
    nci = nz(nci)
    d["nci"] = nci
    e_nci = eq + nci if isnum(eq) else None
    d["e_nci"] = e_nci
    ta, ca, cl, ltl = r.get("total_assets"), r.get("ca"), r.get("cl"), r.get("ltl")
    if isnum(cl) and isnum(ltl):
        tl = cl + ltl
    elif isnum(ta) and isnum(e_nci):
        tl = ta - e_nci
    else:
        tl = None
    d["tl"] = tl
    d["bs_identity_gap"] = (abs((nz(cl) + nz(ltl) + e_nci) / ta - 1) if isnum(ta) and ta > 0 and isnum(e_nci) and isnum(cl) and isnum(ltl) else None)
    cash = r.get("cash")
    d["cash_missing_treated_zero"] = not isnum(cash)
    bc = r.get("bank_credit")
    d["bank_credit_missing_treated_zero"] = not isnum(bc)
    debt_tab = nz(bc) + nz(ltl)
    d["debt_tab"] = debt_tab
    d["ev"] = cv.enterprise_value(mcap, debt=debt_tab, cash_and_sti=nz(cash), nci=nci) if isnum(mcap) else None
    oi, ni, cfo = r.get("oi_ttm_used"), r.get("ni_ttm_used"), r.get("cfo_ttm_used")
    ev = d["ev"]
    d["oi_to_ev"] = oi / ev if isnum(oi) and isnum(ev) and ev > 0 else None
    d["ev_to_oi"] = ev / oi if isnum(oi) and isnum(ev) and oi > 0 and ev > 0 else None
    d["ev_nonpositive"] = isnum(ev) and ev <= 0
    d["ni_to_mcap"] = ni / mcap if isnum(ni) and isnum(mcap) and mcap > 0 else None
    d["pe_ttm"] = mcap / ni if isnum(ni) and ni > 0 and isnum(mcap) else None
    d["cfo_to_mcap"] = cfo / mcap if isnum(cfo) and isnum(mcap) and mcap > 0 else None
    d["cfo_to_ni"] = cfo / ni if isnum(cfo) and isnum(ni) and ni > 0 else None
    d["pb"] = mcap / eq if isnum(eq) and eq > 0 and isnum(mcap) else None
    d["eq_to_assets"] = e_nci / ta if isnum(e_nci) and isnum(ta) and ta > 0 else None
    d["liab_to_equity"] = tl / e_nci if isnum(tl) and isnum(e_nci) and e_nci > 0 else None
    d["current_ratio"] = ca / cl if isnum(ca) and isnum(cl) and cl > 0 else None
    d["ncav"] = (cv.ncav(ca, tl) - nci) if isnum(ca) and isnum(tl) else None
    d["ncav_to_mcap"] = d["ncav"] / mcap if isnum(d["ncav"]) and isnum(mcap) and mcap > 0 else None
    d["roe_ttm"] = ni / eq if isnum(ni) and isnum(eq) and eq > 0 else None
    d["roa_ttm"] = ni / ta if isnum(ni) and isnum(ta) and ta > 0 else None
    fe = r.get("fin_exp_ttm")
    d["oi_to_fin_exp"] = oi / fe if isnum(oi) and isnum(fe) and fe > 0 else None
    d["nci_share"] = nci / e_nci if isnum(e_nci) and e_nci > 0 else None
    d["flag_reval_suspect"] = isnum(ni) and ni > 0 and (not isnum(cfo) or cfo < 0.5 * ni)
    return d


# ----------------------------------------------------------------------------- gates

def gate(cond):
    """None (missing) stays None; otherwise bool. A None fails the gate (fail closed) and is counted as missing."""
    return None if cond is None else bool(cond)


def wc_pass(r, cr_min):
    cr = r.get("current_ratio")
    if not isnum(cr):
        return None
    if cr >= cr_min:
        return True
    # Israeli negative-working-capital alternative (screen_spec 2.3)
    conv = r.get("cfo_to_ni")
    return bool(cr >= THR["cr_negwc_min"][0] and isnum(conv) and conv >= 1.0 and r.get("oi_positive_all_periods") == True)  # noqa: E712


def ep_gates(r: dict) -> dict:
    oi, ni, cfo = r.get("oi_ttm_used"), r.get("ni_ttm_used"), r.get("cfo_ttm_used")
    g = {}
    g["EP1_oi_positive_every_period"] = gate(r.get("oi_positive_all_periods"))
    g["EP2_oi_ttm_positive"] = gate(oi > 0 if isnum(oi) else None)
    g["EP3_ni_ttm_positive"] = gate(ni > 0 if isnum(ni) else None)
    ev = r.get("ev")
    # a known non-positive denominator is a failure, not a missing value
    if isnum(oi) and oi > 0 and isnum(ev):
        g["EP4_ev_to_oi_le_10"] = True if ev <= 0 else ev / oi <= THR["ev_ebit_max"][0]
    else:
        g["EP4_ev_to_oi_le_10"] = False if isnum(oi) and oi <= 0 else None
    pe = r.get("pe_ttm")
    g["EP5_pe_le_15"] = gate(pe <= THR["pe_max"][0] if isnum(pe) else (False if isnum(ni) and ni <= 0 else None))
    conv = r.get("cfo_to_ni")
    if isnum(cfo) and isnum(conv):
        g["EP6_cash_confirms_profit"] = bool(cfo > 0 and conv >= THR["ocf_conv_min"][0])
    else:
        g["EP6_cash_confirms_profit"] = False if (isnum(ni) and ni <= 0) or (isnum(cfo) and cfo <= 0) else None
    w = wc_pass(r, THR["cr_min"][0])
    le = r.get("liab_to_equity")
    g["EP7_balance_sheet"] = gate((w and le <= THR["liab_to_equity_max"][0]) if w is not None and isnum(le) else None)
    if r.get("ttm_basis") == "semi_annual":
        g["EP8_no_single_quarter_dominates"] = "design_exception"   # halves only; counted in the funnel
    else:
        a, b = r.get("oi_q_share_max"), r.get("ni_q_share_max")
        if isnum(a) and isnum(b):
            g["EP8_no_single_quarter_dominates"] = bool(a <= THR["single_q_share_max"][0] and b <= THR["single_q_share_max"][0])
        else:   # a share is undefined when the trailing sum is <= 0: that is a failure, not a missing value
            g["EP8_no_single_quarter_dominates"] = False if (isnum(oi) and oi <= 0) or (isnum(ni) and ni <= 0) else None
    return g


EP_PRICE_GATES = {"EP4_ev_to_oi_le_10", "EP5_pe_le_15"}


def pb_gates(r: dict) -> dict:
    g = {}
    pb = r.get("pb")
    g["PB1_pb_le_0.8"] = gate(pb <= THR["pb_max"][0] if isnum(pb) else None)
    le = r.get("liab_to_equity")
    g["PB2_liab_to_equity_le_1"] = gate(le <= THR["pb_liab_to_equity_max"][0] if isnum(le) else None)
    ni, cfo = r.get("ni_ttm_used"), r.get("cfo_ttm_used")
    g["PB3_ni_ttm_positive"] = gate(ni > 0 if isnum(ni) else None)
    g["PB4_cfo_ttm_positive"] = gate(cfo > 0 if isnum(cfo) else None)
    return g


def ncav_gates(r: dict) -> dict:
    g = {}
    n, ratio, cfo = r.get("ncav"), r.get("ncav_to_mcap"), r.get("cfo_ttm_used")
    g["N1_ncav_positive"] = gate(n > 0 if isnum(n) else None)
    g["N2_mcap_le_two_thirds_ncav"] = gate(ratio >= THR["ncav_to_mcap_min"][0] if isnum(ratio) else None)
    if isnum(cfo) and isnum(n) and n > 0:
        g["N3_not_burning_the_floor"] = bool(cfo >= 0 or (-cfo) <= THR["ncav_burn_max"][0] * n)
    else:
        g["N3_not_burning_the_floor"] = False if isnum(n) and n <= 0 else None   # no floor to burn
    return g


def temp_test(r: dict) -> bool:
    ch, px = r.get("mcap_change_pct_since_20261103"), r.get("px_vs_52w_high")
    fell = (isnum(ch) and ch < THR["temp_mcap_fall"][0]) or (isnum(px) and px < THR["temp_52w"][0])
    oi = r.get("oi_ttm_used")
    w = wc_pass(r, THR["cr_min"][0])
    le = r.get("liab_to_equity")
    bs = bool(w) and isnum(le) and le <= THR["liab_to_equity_max"][0]
    return bool(fell and isnum(oi) and oi > 0 and bs)


def fin_gates(r: dict, route: str) -> dict:
    g = {}
    pb, roe, ea, pe, roa = r.get("pb"), r.get("roe_ttm"), r.get("eq_to_assets"), r.get("pe_ttm"), r.get("roa_ttm")
    g["FIN1_roe_ttm_ge_10pct"] = gate(roe >= THR["fin_roe_min"][0] if isnum(roe) else None)
    if route == "insurer":
        g["INS4_pb_le_1.5_or_pe_le_12"] = gate((pb <= THR["ins_pb_max"][0]) or (isnum(pe) and pe <= THR["ins_pe_max"][0]) if isnum(pb) else None)
    else:
        g["FIN2_pb_le_1.2"] = gate(pb <= THR["fin_pb_max"][0] if isnum(pb) else None)
        g["F3_eq_to_assets_ge_8pct"] = gate(ea >= THR["bank_eq_assets_min"][0] if isnum(ea) else None)
        g["F4_pe_le_10"] = gate(pe <= THR["bank_pe_max"][0] if isnum(pe) else None)
        if route == "bank":
            g["F2_roa_ge_1pct"] = gate(roa >= THR["bank_roa_min"][0] if isnum(roa) else None)
    return g


def prop_gates(r: dict) -> dict:
    g = {}
    ea, pb, cfo, cov = r.get("eq_to_assets"), r.get("pb"), r.get("cfo_ttm_used"), r.get("oi_to_fin_exp")
    g["P1_eq_to_assets_ge_0.35"] = gate(ea >= THR["prop_eq_assets_min"][0] if isnum(ea) else None)
    g["P2_pb_le_0.75"] = gate(pb <= THR["prop_pb_max"][0] if isnum(pb) else None)
    g["P3_cfo_ttm_positive"] = gate(cfo > 0 if isnum(cfo) else None)
    g["P4_oi_cover_ge_2"] = gate(cov >= THR["prop_cover_min"][0] if isnum(cov) else None)
    return g


def holdco_gates(r: dict) -> dict:
    pb = r.get("pb")
    return {"H_pb_le_0.8": gate(pb <= THR["holdco_pb_max"][0] if isnum(pb) else None)}


def passes(g: dict) -> bool:
    return all(v is True or v == "design_exception" for v in g.values())


def failed(g: dict) -> list:
    return [k for k, v in g.items() if v is False]


def missing(g: dict) -> list:
    return [k for k, v in g.items() if v is None]


# ----------------------------------------------------------------------------- liquidity and routing

def liquidity_status(turnover_avg90) -> str:
    if not isnum(turnover_avg90):
        return "liquidity_unmeasured"
    if turnover_avg90 < FLOOR:
        return "below_floor"
    if turnover_avg90 < RELIABILITY_LINE:
        return "clears_floor_price_reliability_note_required"
    return "clears_floor"


def route_of(sector, layout, nci_share) -> tuple[str | None, str]:
    """Route by layout first (a bank or insurer table is decisive), then Bizportal sector, then the spec's
    NCI holdco test. None = undetermined (quarantine, screen_spec rule 8)."""
    if layout == "bank":
        return "bank", "bank layout in the reports tab"
    if layout == "insurer":
        return "insurer", "insurer layout in the reports tab"
    if not isinstance(sector, str) or not sector:
        return None, "no Bizportal sector"
    rt = SECTOR_ROUTE.get(sector)
    if rt:
        return rt, f"Bizportal sector {sector}"
    if isnum(nci_share) and nci_share > THR["nci_holdco_share"][0]:
        return "holdco", "NCI above 25% of equity incl. NCI (screen_spec 3.1)"
    if sector == "שרותים פיננסיים":
        return "general", "fee_fin: Bizportal sector שרותים פיננסיים goes to the general lenses (screen_spec 3.1)"
    return "general", f"Bizportal sector {sector}"


# ----------------------------------------------------------------------------- the 3.11.2026 rules (for the comparison)

def old_rules(mcap_k, oi, cfo, ni, pe, pb, eq_to_assets, cr) -> str:
    """The 3.11.2026 screen (scan/il/il_screen_20261103.py), re-expressed on given inputs. Returns '', '1', '2' or '1+2'."""
    if not isnum(mcap_k) or mcap_k / 1000.0 < 50:
        return ""
    oiy = oi / (mcap_k) if isnum(oi) else None
    cfy = cfo / (mcap_k) if isnum(cfo) else None
    c2n = cfo / ni if isnum(cfo) and isnum(ni) and ni != 0 else None
    l1 = (isnum(pe) and 0 < pe <= 10 and isnum(oiy) and oiy >= 0.10 and isnum(cfy) and cfy >= 0.07 and isnum(c2n) and c2n >= 0.6
          and isnum(eq_to_assets) and eq_to_assets >= 0.35 and ((not isnum(cr)) or cr >= 1.2))
    l2 = (isnum(pb) and 0 < pb <= 0.8 and isnum(ni) and ni > 0 and isnum(cfo) and cfo > 0 and isnum(eq_to_assets) and eq_to_assets >= 0.30)
    return "1+2" if l1 and l2 else ("1" if l1 else ("2" if l2 else ""))


# ----------------------------------------------------------------------------- valuation (rough, one year)

def rough_values(r: dict, rate: float) -> dict:
    """One-year, unnormalised screen estimate (labelled as such everywhere). EPV on trailing operating profit
    after tax with D&A assumed equal to maintenance capex (not measurable here), equity bridge as far as the
    tab allows (excess cash, all long-term liabilities and bank credit as debt, NCI), and NCAV."""
    v = {}
    oi = r.get("oi_ttm_used")
    if isnum(oi) and oi > 0:
        oe = cv.unlevered_owner_earnings(oi, 0.0, TAX_IL, 0.0, 0.0)
        ops = cv.epv_operations(oe, rate)
        rev = r.get("rev_ttm")
        opcost = rev - oi if isnum(rev) else None
        exc = cv.excess_cash(nz(r.get("cash")), opcost) if isnum(opcost) and isnum(r.get("cash")) else 0.0
        v["excess_cash"] = exc
        v["epv_ops_k"] = ops
        v["epv_equity_k"] = cv.equity_bridge(ops, excess_c=exc, debt=r.get("debt_tab", 0.0), nci=r.get("nci", 0.0))
    else:
        v["excess_cash"] = v["epv_ops_k"] = v["epv_equity_k"] = None
    v["ncav_k"] = r.get("ncav")
    v["book_k"] = r.get("equity")
    return v


# ----------------------------------------------------------------------------- main

def ri(x):
    return int(x) if isnum(x) else ""


def has_code(series: pd.Series, code: str) -> pd.Series:
    """Exact membership of a code in a '+'-joined list (so 'F' does not match 'NBFC')."""
    return series.fillna("").str.split("+").apply(lambda xs: code in xs)


def fmt(x, nd=2):
    if not isnum(x):
        return ""
    return f"{x:,.{nd}f}"


def main(argv=None):
    ap = argparse.ArgumentParser()
    for a in ("universe", "reports", "pages", "missing", "enum-stats", "rates", "prev", "panel-out", "out-dir"):
        ap.add_argument("--" + a, required=True)
    a = ap.parse_args(argv)

    rates = json.load(open(a.rates, encoding="utf-8"))
    y10, y10_date = rates["il_10y"]["value_pct"] / 100.0, rates["il_10y"]["date"]
    fx, fx_date = rates["usd_ils"]["value"], rates["usd_ils"]["date"]
    # X13: rates dated and within ten sessions of the last session
    for nm, d in (("il_10y", y10_date), ("usd_ils", fx_date)):
        age = np.busday_count(d, LAST_SESSION, weekmask="Mon Tue Wed Thu Fri")
        if age > 10:
            sys.exit(f"X13 rate_undated: {nm} dated {d} is {age} sessions old; run stops")
    rate = cv.hurdle(y10)
    assert abs(rate * 100 - rates["hurdle_ils"]["r_pct"]) < 1e-9, "hurdle disagrees with il_rates.json"
    margin_b = cv.required_margin("B", ["cycle_window_short"])

    U = pd.read_csv(a.universe, dtype={"symbol": str})
    W = pd.read_csv(a.reports, dtype={"symbol": str})
    P = pd.read_csv(a.pages, dtype={"symbol": str})
    M = pd.read_csv(a.missing, dtype={"symbol": str})
    enum = json.load(open(a.enum_stats, encoding="utf-8"))
    prev = pd.read_csv(a.prev, dtype={"symbol": str})

    # the share found by the enumeration and missing from the Ace-based universe
    M = M.copy()
    M["status"] = "priced"
    M["status_reason"] = "found in the general share index (Bizportal id 2), missing from the Ace export; page fetched"
    M["ace_name"] = M.bp_title.str.replace("^מניית ", "", regex=True)
    M["price_ils"] = M.bp_price_raw / 100.0
    M["mcap_today_k"] = M.bp_mcap_k
    M["traded_last_session"] = M.bp_turnover_day_ils.fillna(0) > 0
    M["price_date"] = np.where(M.traded_last_session, M.bp_price_date, None)
    M["price_unit_check"] = M.price_ils * M.bp_listed_shares / 1000.0 / M.bp_mcap_k
    M["flag_price_unit_mismatch"] = (M.price_unit_check - 1).abs() > 0.02
    M["px_vs_52w_high"] = M.bp_price_raw / M.bp_52w_high_raw
    M["source_row"] = "enumeration"
    U = U.copy()
    U["source_row"] = "ace_export"
    U = pd.concat([U, M[[c for c in M.columns if c in U.columns or c == "source_row"]]], ignore_index=True)

    F = build_fundamentals(W, P)
    D = U.merge(F, on="symbol", how="left", validate="m:1")

    rows = []
    for _, u in D.iterrows():
        r = {k: (None if (isinstance(v, float) and math.isnan(v)) else v) for k, v in u.to_dict().items()}
        r["name"] = r.get("ace_name") or r.get("bp_title")
        r["security_no"] = r["symbol"] if isinstance(r["symbol"], str) and r["symbol"].isdigit() else None
        r["identifier"] = r["security_no"] or f"ace_row:{int(r['ace_row'])}"
        flags = []
        excl = []
        # ---------- trailing figures used ----------
        basis = r.get("ttm_basis")
        if basis == "quarterly":
            for f in ("oi", "ni", "cfo"):
                src = {"oi": "oi_ttm", "ni": "ni_owners_ttm", "cfo": "cfo_ttm"}[f]
                r[f"{f}_ttm_used"] = r.get(src)
            r["ttm_source"] = "vendor four quarters: " + str(r.get("ttm_quarters"))
        elif basis == "semi_annual":
            r["oi_ttm_used"] = r.get("ace_operating_income")
            r["ni_ttm_used"] = r.get("ace_net_income")
            r["cfo_ttm_used"] = r.get("ace_cash_flow_operations")
            r["ttm_source"] = "Ace trailing of 3.11.2026 (semi-annual filer: H1/2026 is its latest report; vendor tab has no H2 split)"
            flags.append("semi_annual_ace_ttm")
        else:
            r["oi_ttm_used"] = r["ni_ttm_used"] = r["cfo_ttm_used"] = None
            r["ttm_source"] = None
        if r.get("latest_period") == "Q2/2026" and basis == "quarterly":
            flags.append("q3_2026_not_yet_reported")
        r.update(derive(r))
        r["liquidity"] = liquidity_status(r.get("bp_turnover_avg90_ils")) if r["status"] == "priced" else None
        if r["liquidity"] == "clears_floor_price_reliability_note_required":
            flags.append("price_reliability_required")
        if r.get("foreign_currency_reporter_signal") is True or nz(r.get("n_decimal_fields_5q")) >= 5:
            flags.append("foreign_currency_translated_by_vendor")
        if r.get("flag_ace_units_suspect") is True:
            flags.append("ace_units_suspect")
        nm = str(r.get("name") or "")
        msuf = re.search(r"-\s?([שמס])$", nm)
        if msuf:
            flags.append(f"name_suffix_{msuf.group(1)}_meaning_unverified")
        if r.get("cash_missing_treated_zero") and isnum(r.get("equity")):
            flags.append("cash_missing_latest_q_treated_zero")
        if isnum(r.get("bs_identity_gap")) and r["bs_identity_gap"] > 0.02:
            flags.append("balance_sheet_does_not_foot")
        if r.get("flag_reval_suspect"):
            flags.append("ni_far_above_cfo_reval_suspect")
        if isnum(r.get("n_periods")) and r["n_periods"] < 5:
            flags.append("fewer_than_five_quarters")
        if isnum(r.get("oi_q_share_max")) and r["oi_q_share_max"] > THR["single_q_share_max"][0]:
            flags.append("single_quarter_dominates_oi")
        if isnum(r.get("ni_q_share_max")) and r["ni_q_share_max"] > THR["single_q_share_max"][0]:
            flags.append("single_quarter_dominates_ni")
        # X14 analogue: our P/E and P/B against the vendor's own ratios of the latest column (a units check)
        for mine, theirs, nm_ in (("pe_ttm", "r_pe", "pe"), ("pb", "r_pb", "pb")):
            if isnum(r.get(mine)) and isnum(r.get(theirs)) and r[theirs] > 0:
                q_ = r[mine] / r[theirs]
                if not (0.7 <= q_ <= 1.4):
                    flags.append(f"{nm_}_vs_vendor_ratio_outside_0.7_1.4")
        if isnum(r.get("oi_yoy_q")) and r["oi_yoy_q"] < -0.5:
            flags.append("latest_q_oi_down_more_than_half_yoy")
        if isnum(r.get("ni_quarters_negative")) and r["ni_quarters_negative"] >= 2:
            flags.append("two_or_more_loss_quarters_in_ttm")
        if isnum(r.get("ev")) and r["ev"] <= 0 and SECTOR_ROUTE.get(r.get("bp_sector")) is None and r.get("layout") == "general":
            flags.append("ev_nonpositive")
        # Ace (3.11) against vendor TTM: more than a new quarter explains?
        ace_ni, vni = r.get("ace_net_income"), r.get("ni_owners_ttm")
        r["ace_vs_vendor_ni_residual"] = None
        if basis == "quarterly" and isnum(ace_ni) and isnum(vni):
            expl = nz(r.get("new_q_minus_yearago_ni")) if r.get("latest_period") == "Q3/2026" else 0.0
            resid = vni - ace_ni - expl
            r["ace_vs_vendor_ni_residual"] = resid
            if abs(resid) > max(0.15 * abs(vni), 1000.0):
                flags.append("ace_vs_vendor_ttm_disagree_beyond_new_quarter")

        # ---------- exclusions and quarantines, first one sets the status ----------
        route, route_reason = route_of(r.get("bp_sector"), r.get("layout"), r.get("nci_share"))
        r["route"], r["route_reason"] = route, route_reason
        if r["status"] != "priced":
            excl.append((r["status"], r["status_reason"]))
        else:
            if route == "shell":
                excl.append(("excluded:shell", "Bizportal sector חברות ללא פעילות ומעטפת (no operations; X9-type)"))
            if not r.get("price_date"):
                excl.append(("excluded:price_undated", "X12: no trade on 27.11.2026 and the page gives no date of the last trade"))
            if r.get("flag_price_unit_mismatch") is True:
                excl.append(("quarantined:price_unit_check", "price x listed shares differs from market value by more than 2%"))
            if r["liquidity"] == "below_floor":
                excl.append(("below_floor", f"X5 stand-in: 90-day average turnover ILS {fmt(r.get('bp_turnover_avg90_ils'), 0)} < 50,000"))
            if r["liquidity"] == "liquidity_unmeasured":
                excl.append(("liquidity_unmeasured", "X5: no 90-day average turnover on the page; not analysed until measured"))
            if basis is None:
                excl.append(("quarantined:no_reports", "reports tab carries no quarterly tables"))
            elif basis == "stale":
                excl.append(("quarantined:stale_or_late_reports", f"X6/X6b: latest report {r.get('latest_period')} is older than Q2/2026"))
            elif basis == "irregular":
                excl.append(("quarantined:ttm_incomplete", f"four latest columns are not four consecutive quarters that all carry income-statement figures ({r.get('periods')}); typical of a filer moving from semi-annual to quarterly reporting"))
            if basis in ("quarterly", "semi_annual"):
                if not isnum(r.get("equity")):
                    excl.append(("quarantined:no_balance_sheet", "latest balance sheet has no equity"))
                elif r["e_nci"] <= 0:
                    excl.append(("excluded:nonpositive_equity", "X2-IL: equity including NCI <= 0 at the latest balance sheet"))
            if basis == "semi_annual" and not isnum(r.get("ace_operating_income")):
                excl.append(("quarantined:ttm_incomplete", "semi-annual filer without an Ace trailing figure"))
            if route is None:
                excl.append(("quarantined:routing_undetermined", route_reason))

        # ---------- lenses and routes ----------
        g_ep = ep_gates(r); g_pb = pb_gates(r); g_nc = ncav_gates(r)
        lenses, routes_passed = [], []
        r["ep_gates"] = json.dumps(g_ep); r["pb_gates"] = json.dumps(g_pb); r["ncav_gates"] = json.dumps(g_nc)
        r["route_gates"] = ""
        r["temp_list"] = False
        r["watch_price"] = False
        if not excl:
            if route == "general":
                if passes(g_ep):
                    lenses.append("EP")
                if passes(g_pb):
                    lenses.append("PB")
                if passes(g_nc):
                    lenses.append("NCAV")
                r["temp_list"] = temp_test(r)
                q = {k: v for k, v in g_ep.items() if k not in EP_PRICE_GATES}
                r["watch_price"] = ("EP" not in lenses) and passes(q)
            elif route in LIST_ROUTES:
                if route in ("bank", "nonbank_credit", "insurer"):
                    gr = fin_gates(r, route)
                    code = {"bank": "F", "nonbank_credit": "NBFC", "insurer": "INS"}[route]
                elif route == "income_property":
                    gr = prop_gates(r); code = "ASSET"
                else:
                    gr = holdco_gates(r); code = "H"
                r["route_gates"] = json.dumps(gr)
                if passes(gr):
                    routes_passed.append(code)
        r["lenses"] = "+".join(lenses)
        r["routes_passed"] = "+".join(routes_passed)

        # ---------- one final status ----------
        if excl:
            r["final_status"], r["final_reason"] = excl[0]
        elif lenses:
            r["final_status"] = "lens:" + "+".join(lenses)
            r["final_reason"] = "; ".join(LENS_NAMES[x] for x in lenses)
        elif routes_passed:
            r["final_status"] = "route:" + "+".join(routes_passed)
            r["final_reason"] = LENS_NAMES[routes_passed[0]] + "; a hypothesis for reading, not a lens pass"
        elif r["temp_list"]:
            r["final_status"] = "watchlist:temporary_problem"
            r["final_reason"] = LENS_NAMES["TEMP"]
        elif r["watch_price"]:
            r["final_status"] = "watchlist:price"
            r["final_reason"] = "passes every EP quality gate, fails only the price gates (EP4/EP5): screen_spec L1.8 watchlist analogue"
        elif route == "general" and isnum(r.get("oi_ttm_used")) and r["oi_ttm_used"] <= 0:
            r["final_status"] = "dropped_by_design:operating_loss_ttm"
            r["final_reason"] = "trailing operating profit <= 0 and no asset-lens pass (X10 analogue on one trailing year)"
        elif route in LIST_ROUTES:
            r["final_status"] = f"route_no_pass:{route}"
            r["final_reason"] = "failed: " + ", ".join(failed(json.loads(r["route_gates"]))) + ("; missing: " + ", ".join(missing(json.loads(r["route_gates"]))) if missing(json.loads(r["route_gates"])) else "")
        elif route in NO_LIST_ROUTES:
            r["final_status"] = f"routed_no_mechanical_list:{route}"
            r["final_reason"] = f"{route} route by {route_reason}; no mechanical list in this scan (needs reading on its own terms)"
        else:
            r["final_status"] = "no_lens"
            fe = failed(g_ep); me = missing(g_ep)
            r["final_reason"] = "EP failed: " + ",".join(fe) + ("; EP missing: " + ",".join(me) if me else "")
        r["all_exclusions"] = " | ".join(e[0] for e in excl)
        r["flags"] = ";".join(flags)
        # ---------- rough value for lens passes and lists ----------
        rv = rough_values(r, rate)
        r.update(rv)
        base, basis_v = None, None
        if "NCAV" in lenses:
            base, basis_v = rv["ncav_k"], "NCAV (d6), latest balance sheet"
        elif isnum(rv["epv_equity_k"]) and rv["epv_equity_k"] > 0:
            base, basis_v = rv["epv_equity_k"], f"EPV equity (d3) on trailing operating profit after {TAX_IL:.0%} tax, r = {rate:.0%}"
        r["rough_base_k"], r["rough_base_basis"] = base, basis_v
        r["price_to_rough_base"] = r["mcap_today_k"] / base if isnum(base) and base > 0 and isnum(r.get("mcap_today_k")) else None
        if "NCAV" in lenses:
            r["buy_line_fraction"] = 2.0 / 3.0
            r["suggested_tier"] = "C (net-net)"
        elif lenses or r["temp_list"]:
            r["buy_line_fraction"] = margin_b.buy_fraction
            r["suggested_tier"] = "B? (assigned in reading)" if "EP" in lenses or r["temp_list"] else "C (asset case)"
        else:
            r["buy_line_fraction"] = None
            r["suggested_tier"] = None
        r["price_to_buy_line"] = (r["price_to_rough_base"] / r["buy_line_fraction"]) if isnum(r["price_to_rough_base"]) and isnum(r.get("buy_line_fraction")) else None
        rows.append(r)

    R = pd.DataFrame(rows)
    os.makedirs(a.out_dir, exist_ok=True)
    os.makedirs(os.path.dirname(a.panel_out), exist_ok=True)

    # ---------- comparison with the 3.11.2026 list ----------
    prev_lane = prev.set_index("symbol")["lane"].astype(str).to_dict()
    R["prev_lane_20261103"] = R.symbol.map(prev_lane).fillna("")
    cmp_rows = []
    for i, r in R.iterrows():
        if not r.security_no:
            continue
        ratio = r.mcap_today_k / r.mcap_ace_20261103_k if isnum(r.get("mcap_ace_20261103_k")) and r.mcap_ace_20261103_k > 0 else None
        B = old_rules(r.mcap_today_k, r.get("ace_operating_income"), r.get("ace_cash_flow_operations"), r.get("ace_net_income"),
                      r.get("ace_pe_ratio_ifrs") * ratio if isnum(r.get("ace_pe_ratio_ifrs")) and ratio else None,
                      r.get("ace_pb_ratio_ifrs") * ratio if isnum(r.get("ace_pb_ratio_ifrs")) and ratio else None,
                      r.get("ace_capital_per_balance"), r.get("ace_current_ratio"))
        C = old_rules(r.mcap_today_k, r.get("oi_ttm_used"), r.get("cfo_ttm_used"), r.get("ni_ttm_used"),
                      r.get("pe_ttm"), r.get("pb"), r.get("eq_to_assets"), r.get("current_ratio"))
        new_pass = bool(r.lenses) or bool(r.routes_passed)
        was = bool(r.prev_lane_20261103)
        reason = ""
        if was and not new_pass:
            if not B:
                reason = "price: the 3.11 rules fail at today's price on the 3.11 figures"
            elif not C:
                reason = "new quarter: the 3.11 rules fail on today's vendor trailing figures"
            else:
                reason = "stricter rules: " + r.final_status + " (" + str(r.final_reason)[:160] + ")"
            cmp_rows.append((i, "left", reason))
        elif new_pass and not was:
            # would today's rules pass at the 3.11 market value?
            rr = r.to_dict()
            if isnum(ratio):
                m_old = r.mcap_ace_20261103_k
                rr["mcap_today_k"] = m_old
                rr["ev"] = r.ev - r.mcap_today_k + m_old if isnum(r.ev) else None
                rr.update({k: v for k, v in derive(rr).items() if k not in ("ev",)})
                rr["ev"] = r.ev - r.mcap_today_k + m_old if isnum(r.ev) else None
                ls = r.lenses.split("+") if r.lenses else []
                at_old = (passes(ep_gates(rr)) if "EP" in ls else False) or (passes(pb_gates(rr)) if "PB" in ls else False) \
                    or (passes(ncav_gates(rr)) if "NCAV" in ls else False)
                if r.routes_passed:
                    code = r.routes_passed.split("+")[0]
                    gfn = {"F": lambda x: fin_gates(x, "bank"), "NBFC": lambda x: fin_gates(x, "nonbank_credit"), "INS": lambda x: fin_gates(x, "insurer"),
                           "ASSET": prop_gates, "H": holdco_gates}[code]
                    at_old = at_old or passes(gfn(rr))
            else:
                at_old = None
            if at_old is False:
                reason = "price: today's rules would fail at the 3.11 market value"
            elif C and not B:
                reason = "new quarter: the 3.11 rules pass on today's vendor figures but not on the 3.11 figures"
            else:
                reason = "different rules: today's lens or route has no equivalent in the 3.11 screen, or the 3.11 screen missed it on its own gates"
            cmp_rows.append((i, "entered", reason))
        elif was and new_pass:
            cmp_rows.append((i, "stayed", ""))
        R.loc[i, "old_rules_today_price_old_data"] = B
        R.loc[i, "old_rules_today_price_new_data"] = C
    R["vs_20261103"] = ""
    R["vs_20261103_reason"] = ""
    for i, kind, reason in cmp_rows:
        R.loc[i, "vs_20261103"] = kind
        R.loc[i, "vs_20261103_reason"] = reason

    # ---------- ranks within each lens or list ----------
    def rank(mask, col, asc):
        s = R.loc[mask, col]
        return s.rank(ascending=asc, method="first")
    ep_m = has_code(R.lenses, "EP")
    R["oi_to_ev_rank_key"] = np.where(R.oi_to_ev.isna() & ep_m, np.inf, R.oi_to_ev)   # EV <= 0 ranks first
    R["rank_EP"] = rank(ep_m, "oi_to_ev_rank_key", False)
    R["rank_PB"] = rank(has_code(R.lenses, "PB"), "pb", True)
    R["rank_NCAV"] = rank(has_code(R.lenses, "NCAV"), "ncav_to_mcap", False)
    R["fall_metric"] = pd.concat([R.mcap_change_pct_since_20261103 / 100.0, R.px_vs_52w_high - 1.0], axis=1).min(axis=1)
    R["rank_TEMP"] = rank(R.temp_list == True, "fall_metric", True)  # noqa: E712
    R["roe_to_pb"] = R.roe_ttm / R.pb
    for code in ("F", "NBFC", "INS"):
        R[f"rank_{code}"] = rank(has_code(R.routes_passed, code), "roe_to_pb", False)
    R["rank_ASSET"] = rank(has_code(R.routes_passed, "ASSET"), "pb", True)
    R["rank_H"] = rank(has_code(R.routes_passed, "H"), "pb", True)

    R.to_pickle(a.panel_out.replace(".csv", ".pkl"))
    R.to_csv(a.panel_out, index=False, encoding="utf-8-sig")

    # ---------- outputs ----------
    funnel_cols = ["identifier", "security_no", "name", "bp_sector", "route", "price_ils", "price_date", "mcap_today_k",
                   "bp_turnover_avg90_ils", "liquidity", "ttm_basis", "latest_period", "final_status", "final_reason",
                   "all_exclusions", "lenses", "routes_passed", "temp_list", "flags", "source_row"]
    FUN = R[funnel_cols].copy()
    FUN.insert(0, "as_of_price", LAST_SESSION)
    FUN.to_csv(os.path.join(a.out_dir, "il_funnel.csv"), index=False, encoding="utf-8-sig")
    counts = R.final_status.value_counts()
    print("FUNNEL (one final status per row), rows =", len(R))
    print(counts.to_string())

    cand_mask = (R.lenses != "") | (R.routes_passed != "") | (R.temp_list == True)  # noqa: E712
    C = R[cand_mask].copy()
    C["in_lists"] = C.apply(lambda x: "+".join([*(x.lenses.split("+") if x.lenses else []), *(x.routes_passed.split("+") if x.routes_passed else []),
                                                *(["TEMP"] if x.temp_list else [])]), axis=1)
    cand_cols = ["security_no", "name", "bp_sector", "route", "in_lists", "final_status", "price_ils", "price_date", "mcap_today_k",
                 "liquidity", "bp_turnover_avg90_ils", "ttm_basis", "ttm_source", "ttm_quarters", "bs_period",
                 "rev_ttm", "oi_ttm_used", "ni_ttm_used", "cfo_ttm_used", "oi_quarters", "rev_yoy_q", "oi_yoy_q", "ni_owners_yoy_q",
                 "ev", "debt_tab", "cash", "nci", "oi_to_ev", "ev_to_oi", "pe_ttm", "ni_to_mcap", "cfo_to_mcap", "cfo_to_ni",
                 "pb", "eq_to_assets", "liab_to_equity", "current_ratio", "ncav", "ncav_to_mcap", "roe_ttm", "roa_ttm",
                 "oi_to_fin_exp", "oi_q_share_max", "ni_q_share_max", "mcap_change_pct_since_20261103", "px_vs_52w_high",
                 "epv_equity_k", "rough_base_k", "rough_base_basis", "price_to_rough_base", "buy_line_fraction", "price_to_buy_line",
                 "suggested_tier", "flags", "rank_EP", "rank_PB", "rank_NCAV", "rank_TEMP", "rank_F", "rank_NBFC", "rank_INS",
                 "rank_ASSET", "rank_H", "prev_lane_20261103", "vs_20261103", "vs_20261103_reason"]
    C = C[cand_cols].sort_values(["in_lists", "security_no"])
    C.insert(0, "estimate_label", "one-year unnormalised screen estimate; vendor data unverified against filings; not a buy signal")
    C.to_csv(os.path.join(a.out_dir, "il_candidates.csv"), index=False, encoding="utf-8-sig")

    # ---------- reading list: round robin over lenses and lists ----------
    order = [("EP", "rank_EP"), ("NCAV", "rank_NCAV"), ("PB", "rank_PB"), ("F", "rank_F"), ("INS", "rank_INS"),
             ("NBFC", "rank_NBFC"), ("ASSET", "rank_ASSET"), ("H", "rank_H"), ("TEMP", "rank_TEMP")]
    queues = {k: R[R[col].notna()].sort_values(col).index.tolist() for k, col in order}
    chosen, seen = [], set()
    cap = READING_CAP + RESERVE_CAP

    def take(k):
        while queues[k] and queues[k][0] in seen:
            queues[k].pop(0)
        if queues[k] and len(chosen) < cap:
            i = queues[k].pop(0)
            seen.add(i)
            chosen.append((i, k))
            return True
        return False
    # round 1: the best name of every lens or list with survivors; then the general lenses (the spec's
    # primary lenses) round-robin; then every list round-robin until the cap
    for k, _ in order:
        take(k)
    primary = ["EP", "NCAV", "PB", "TEMP"]
    while len(chosen) < cap and any(take(k) for k in primary):
        pass
    while len(chosen) < cap and any(take(k) for k, _ in order):
        pass
    RL = []
    for n, (i, k) in enumerate(chosen):
        r = R.loc[i]
        checks = ["read every report since the period end (post-period events)", "control chain, pledges, related parties (X1 going concern not applied)"]
        fl = str(r["flags"])
        if "q3_2026_not_yet_reported" in fl:
            checks.insert(0, "Q3/2026 report due by 30.11.2026: read it first, the trailing figures will move")
        if "semi_annual" in fl:
            checks.insert(0, "semi-annual filer: trailing figures are Ace's of 3.11.2026; rebuild TTM from the H1/2026 report")
        if "foreign_currency" in fl:
            checks.append("reporting currency: vendor-translated figures; rerun ratios in the reporting currency at the 27.11 rate")
        if "ace_vs_vendor" in fl:
            checks.insert(0, "vendor trailing profit disagrees with Ace beyond the new quarter: check the filing")
        if "reval" in fl:
            checks.append("profit far above cash flow: look for revaluation or one-off gains")
        if "latest_q_oi_down" in fl:
            checks.insert(0, "latest quarter's operating profit fell by more than half year on year: is the trailing year still representative?")
        if "single_quarter" in fl:
            checks.append("one quarter supplies most of the trailing profit: find the one-off")
        if "price_reliability" in fl:
            checks.append("turnover ILS 50-100k: price-reliability block and control section")
        if "cash_missing" in fl:
            checks.append("cash missing in the latest quarter (treated as zero in EV)")
        if k == "NCAV":
            checks.insert(0, "net-net: are current assets liquid (inventory, related-party receivables, land)? Dempster value")
        if k in ("F", "INS", "NBFC"):
            checks.insert(0, "section 8 manual read: capital, credit losses or reserves, stress years FY2020/FY2022")
        if k == "ASSET":
            checks.insert(0, "income property: revaluations inside operating profit, EPRA NTA, debt linkage and maturities")
        if k == "H":
            checks.insert(0, "holding company: build look-through NAV (H.1) and parent-only debt (H.3)")
        if k == "TEMP":
            checks.insert(0, "what caused the fall since 3.11 or from the 52-week high: immediate reports")
        why = {
            "EP": f"EP rank {ri(r.rank_EP)}: OI/EV {fmt(r.oi_to_ev, 3)}, P/E {fmt(r.pe_ttm, 1)}, CFO/NI {fmt(r.cfo_to_ni, 2)}",
            "NCAV": f"NCAV rank {ri(r.rank_NCAV)}: NCAV/MCap {fmt(r.ncav_to_mcap, 2)}",
            "PB": f"PB rank {ri(r.rank_PB)}: P/B {fmt(r.pb, 2)}, ROE {fmt(r.roe_ttm, 3)}",
            "F": f"bank list: ROE {fmt(r.roe_ttm, 3)}, P/B {fmt(r.pb, 2)}", "INS": f"insurer list: ROE {fmt(r.roe_ttm, 3)}, P/B {fmt(r.pb, 2)}",
            "NBFC": f"non-bank credit list: ROE {fmt(r.roe_ttm, 3)}, P/B {fmt(r.pb, 2)}",
            "ASSET": f"income-property list: P/B {fmt(r.pb, 2)}, E/A {fmt(r.eq_to_assets, 2)}, OI/fin. exp. {fmt(r.oi_to_fin_exp, 1)}",
            "H": f"holdco list: P/B {fmt(r.pb, 2)} (NAV not built)",
            "TEMP": f"temporary-problem list: market value {fmt(r.mcap_change_pct_since_20261103, 1)}% since 3.11, price/52w high {fmt(r.px_vs_52w_high, 2)}",
        }[k]
        RL.append({"list": "read_first" if n < READING_CAP else "reserve", "order": n + 1, "chosen_for": k,
                   "lens_name": LENS_NAMES[k], "security_no": r.security_no, "name": r["name"], "bp_sector": r.bp_sector,
                   "all_lists": "+".join([*(r.lenses.split("+") if r.lenses else []), *(r.routes_passed.split("+") if r.routes_passed else []), *(["TEMP"] if r.temp_list else [])]),
                   "price_ils": r.price_ils, "price_date": r.price_date, "mcap_today_k": r.mcap_today_k,
                   "price_to_rough_base": r.price_to_rough_base, "rough_base_basis": r.rough_base_basis,
                   "suggested_tier": r.suggested_tier, "ttm_quarters": r.ttm_quarters if isnum(r.ttm_quarters) or isinstance(r.ttm_quarters, str) else r.ttm_source,
                   "why_chosen": why, "check_first": "; ".join(checks), "flags": r["flags"],
                   "note": "a reason to read, not a buy: purchase only after a full study and its gate"})
    RLd = pd.DataFrame(RL)
    RLd.to_csv(os.path.join(a.out_dir, "il_reading_list.csv"), index=False, encoding="utf-8-sig")

    # ---------- distribution of price to rough base (lens survivors) ----------
    lens_surv = R[R.lenses != ""]
    ptb = lens_surv.price_to_rough_base
    bins = [0, 0.5, 2 / 3, 1.0, 1.5, np.inf]
    labels = ["<0.50", "0.50-0.67", "0.67-1.00", "1.00-1.50", ">1.50"]
    dist = pd.cut(ptb.dropna(), bins=bins, labels=labels, right=False).value_counts().reindex(labels).fillna(0).astype(int)
    q = ptb.dropna().quantile([0.1, 0.25, 0.5, 0.75, 0.9]) if ptb.notna().any() else pd.Series(dtype=float)
    dist_text = (f"lens survivors {len(lens_surv)}, with a rough base {int(ptb.notna().sum())}; buckets "
                 + ", ".join(f"{k}: {v}" for k, v in dist.items())
                 + ("; quantiles p10 %.2f, p25 %.2f, median %.2f, p75 %.2f, p90 %.2f" % tuple(q.values) if len(q) == 5 else ""))
    print("PRICE TO ROUGH BASE:", dist_text)

    # ---------- gate statistics (screen_spec 10.4) ----------
    gen = R[(R.final_status.str.startswith(("lens", "watchlist", "no_lens", "dropped_by_design")))
            & (R.route == "general")]
    gate_stats = []
    for col in ("ep_gates", "pb_gates", "ncav_gates"):
        recs = [json.loads(x) for x in gen[col]]
        keys = list(recs[0].keys()) if recs else []
        for k in keys:
            vals = [d[k] for d in recs]
            gate_stats.append({"lens": col.split("_")[0].upper(), "gate": k, "pass": sum(v is True for v in vals),
                               "failed": sum(v is False for v in vals), "missing": sum(v is None for v in vals),
                               "design_exception": sum(v == "design_exception" for v in vals)})
    GS = pd.DataFrame(gate_stats)

    stats = {"rows": int(len(R)), "status_counts": counts.to_dict(), "price_to_base": dist_text,
             "lens_counts": {k: int(has_code(R.lenses, k).sum()) for k in ("EP", "PB", "NCAV")},
             "route_counts": {k: int(has_code(R.routes_passed, k).sum()) for k in ("F", "NBFC", "INS", "ASSET", "H")},
             "temp_list": int((R.temp_list == True).sum()),  # noqa: E712
             "candidates": int(len(C)), "reading_list": int((RLd.list == "read_first").sum()) if len(RLd) else 0,
             "reserve": int((RLd.list == "reserve").sum()) if len(RLd) else 0,
             "vs_20261103": R.vs_20261103.value_counts().to_dict(), "hurdle": rate, "y10": y10, "y10_date": y10_date}
    json.dump(stats, open(a.panel_out.replace(".csv", "_stats.json"), "w"), ensure_ascii=False, indent=1, default=str)

    write_notes(a, R, C, RLd, GS, counts, dist_text, rates, enum, rate, margin_b)
    return R, stats


# ----------------------------------------------------------------------------- notes

def md_table(df: pd.DataFrame) -> str:
    cols = list(df.columns)
    out = ["| " + " | ".join(str(c) for c in cols) + " |", "|" + "---|" * len(cols)]
    for _, r in df.iterrows():
        out.append("| " + " | ".join("" if (isinstance(v, float) and math.isnan(v)) or v is None else
                                      (fmt(v, 3) if isinstance(v, float) else str(v)) for v in r.values) + " |")
    return "\n".join(out)


def write_notes(a, R, C, RL, GS, counts, dist_text, rates, enum, rate, margin_b):
    anchors = [("1181643", "studied (Aluma)"), ("1180876", "studied (Paymeant)"), ("1080597", "studied (Gilat Telecom)"),
               ("604611", "large company: Bank Leumi"), ("777037", "large company: Shufersal")]
    an_rows = []
    for sid, why in anchors:
        x = R[R.security_no == sid]
        if not len(x):
            an_rows.append({"security_no": sid, "anchor": why, "final_status": "not in data"}); continue
        r = x.iloc[0]
        g = json.loads(r.ep_gates) if r.route == "general" else (json.loads(r.route_gates) if r.route_gates else {})
        an_rows.append({"security_no": sid, "anchor": why, "name": r["name"], "route": r.route, "price_ils": r.price_ils,
                        "mcap_today_k": r.mcap_today_k, "ttm_basis": r.ttm_basis, "oi_ttm": r.oi_ttm_used, "ni_ttm": r.ni_ttm_used,
                        "pe_ttm": r.pe_ttm, "pb": r.pb, "oi_to_ev": r.oi_to_ev, "final_status": r.final_status,
                        "explanation": (r.final_reason if not str(r.final_status).startswith(("lens", "route:")) else "passes: " + r.final_reason)
                        + ("; gates failed: " + ",".join(failed(g)) if failed(g) else "") + ("; gates missing: " + ",".join(missing(g)) if missing(g) else "")})
    AN = pd.DataFrame(an_rows)

    fun = counts.rename_axis("final_status").reset_index(name="count")
    vs = R[R.vs_20261103 != ""][["security_no", "name", "prev_lane_20261103", "vs_20261103", "final_status", "vs_20261103_reason"]].sort_values(["vs_20261103", "security_no"])
    vs_counts = R.vs_20261103.replace("", np.nan).dropna().value_counts()
    left_reason = R[R.vs_20261103 == "left"].vs_20261103_reason.str.split(":").str[0].value_counts()
    ent_reason = R[R.vs_20261103 == "entered"].vs_20261103_reason.str.split(":").str[0].value_counts()
    lens_counts = {k: int(has_code(R.lenses, k).sum()) for k in ("EP", "PB", "NCAV")}
    route_counts = {k: int(has_code(R.routes_passed, k).sum()) for k in ("F", "NBFC", "INS", "ASSET", "H")}
    basis_counts = R[R.final_status != "no_identifier:ace_row_masked"].ttm_basis.fillna("none").value_counts()
    flag_counts = pd.Series([f for fl in R[(R.lenses != "") | (R.routes_passed != "") | (R.temp_list == True)]["flags"].fillna("") for f in fl.split(";") if f]).value_counts()  # noqa: E712
    rl_show = RL[["list", "order", "chosen_for", "security_no", "name", "price_ils", "price_date", "price_to_rough_base", "why_chosen"]] if len(RL) else RL

    L = []
    L.append("# Israeli screen at current prices: notes")
    L.append("")
    L.append(f"Run date {RUN_DATE}. Prices of the last TASE session, {LAST_SESSION}. Written by `screen_il.py`; every number below is computed by it.")
    L.append("")
    L.append("**This is a reading list, not a buy list.** A pass is a reason to read. The charter allows a purchase only after a full study and its gate (framework (c) steps 3-8). Every Israeli figure here is a data vendor's table (Bizportal), unverified against the filing; Maya and the TASE site are not reachable from this container.")
    L.append("")
    L.append("## Sources")
    L.append("")
    L.append("| Source | What | Date |")
    L.append("|---|---|---|")
    L.append("| Bizportal general-view page per security | price, market value, 90-day average turnover, sector, 52-week range | 27.11.2026 close |")
    L.append("| Bizportal reports tab per security (`/quote/reports/<n>`, rendered in the page) | last five quarters: income statement, balance sheet, cash flow, ratios (ILS thousands) | fetched 28.11.2026 |")
    L.append("| Bizportal general share index composition (index id 2) | enumeration of TASE shares | 27.11.2026 |")
    L.append("| Investor's Ace export | identifiers; trailing figures used only for semi-annual filers and for the 3.11 comparison | 3.11.2026 |")
    L.append(f"| il_rates.json | 10-year shekel yield {rates['il_10y']['value_pct']}% ({rates['il_10y']['date']}, {rates['il_10y']['bond']}); USD/ILS {rates['usd_ils']['value']} ({rates['usd_ils']['date']}) | 27.11.2026 |")
    L.append("")
    L.append(f"Hurdle r = max(10%, y10 + 3 points) = {rate * 100:.1f}% (lib/charter_valuation.hurdle). Data in this scan: five quarters and **no multi-year window**; the yearly view and price history on Bizportal load by script and return an empty body to a plain request, and were not worked around.")
    L.append("")
    L.append("## Enumeration of TASE shares")
    L.append("")
    L.append(f"- The general share index lists {enum['general_share_index_rows']} shares; il_universe.csv holds {enum['enumerated_in_il_universe']} of the {enum['enumerated_shares_total']} enumerated. Missing and added here: {', '.join(enum['missing_security_numbers'])}.")
    L.append(f"- The papers list (`/tradedata/paperslist`) renders only the letter alef in the page; the other letters load from `ajax/biz_papers_helper.ashx`, which returned an empty body. On the alef page, {enum['paperslist_alef_shares_not_in_general_index']} share(s) sit outside the general index (all already in il_universe); {enum['paperslist_alef_pseudo_rows_dropped']} derivative-aggregate and implied-inflation rows were dropped as not shares.")
    L.append(f"- {enum['il_universe_priced_not_in_general_index']} priced universe shares are outside the general index (suffix names, maintenance-list style). Shares outside the index under letters other than alef cannot be counted from here.")
    L.append(f"- The {enum['ace_masked_rows']} masked Ace rows: only {len(enum['missing_security_numbers'])} share in the general index is absent from the identified rows, so the masked rows hold at most that many index shares; most are probably not shares. A re-export on the investor's machine would settle it.")
    L.append("")
    L.append("## Funnel")
    L.append("")
    L.append(f"{len(R)} rows (672 Ace rows plus {len(R) - 672} found by the enumeration). Every row has exactly one final status (`il_funnel.csv`).")
    L.append("")
    L.append(md_table(fun))
    L.append("")
    L.append(f"Lens passes: EP {lens_counts['EP']}, PB {lens_counts['PB']}, NCAV {lens_counts['NCAV']}. Route lists: banks {route_counts['F']}, non-bank credit {route_counts['NBFC']}, insurers {route_counts['INS']}, income property {route_counts['ASSET']}, holdcos {route_counts['H']}. Temporary-problem list: {int((R.temp_list == True).sum())}. Candidates file rows: {len(C)}.")  # noqa: E712
    L.append("")
    L.append("Trailing basis of rows with data:")
    L.append("")
    L.append(md_table(basis_counts.rename_axis("ttm_basis").reset_index(name="count")))
    L.append("")
    L.append("Gate statistics for general-route names that reached the lenses (screen_spec 10.4: failed and missing reported apart):")
    L.append("")
    L.append(md_table(GS) if len(GS) else "(none)")
    L.append("")
    L.append("Flags on candidates:")
    L.append("")
    L.append(md_table(flag_counts.rename_axis("flag").reset_index(name="count")) if len(flag_counts) else "(none)")
    L.append("")
    L.append("## Lenses as implemented")
    L.append("")
    L.append("| Lens | Approximates | Gates (all must pass; missing fails) |")
    L.append("|---|---|---|")
    L.append("| EP | L2-IL / L1-IL / L4-IL | operating profit > 0 in each of the five quarters; trailing OI > 0 and NI to owners > 0; EV / OI <= 10 (EV = market value of 27.11 + bank credit + all long-term liabilities - cash + NCI); P/E <= 15; CFO > 0 and CFO / NI >= 0.80; current ratio >= 1.2 (or >= 0.8 under the negative-working-capital rule) and liabilities / equity <= 1.5; no single quarter above half the trailing OI or NI |")
    L.append("| PB | L3c-IL (Schloss) | P/B <= 0.8; liabilities / equity <= 1.0; trailing NI > 0; trailing CFO > 0 |")
    L.append("| NCAV | L3a-IL (Graham net-net) | NCAV = current assets - all liabilities - NCI > 0; MCap <= 2/3 NCAV; trailing CFO >= 0 or burn <= 10% of NCAV |")
    L.append("| TEMP | L6 (list only) | market value down > 20% since 3.11.2026 or > 35% below the 52-week high; trailing OI > 0; EP balance-sheet gate passes |")
    L.append("| F / NBFC | F.2-F.4, section 8.1 | ROE >= 10%; P/B <= 1.2; equity / assets >= 8%; P/E <= 10; banks also ROA >= 1% |")
    L.append("| INS | INS.3-INS.4, section 8.1 | ROE >= 10%; P/B <= 1.5 or P/E <= 12 |")
    L.append("| ASSET | 4.9 Israel income-producing | equity / assets >= 0.35; P/B <= 0.75 on plain book; trailing CFO > 0; OI / finance expenses >= 2 |")
    L.append("| H | 4.8 (stand-in) | P/B <= 0.8; NAV must be built by hand |")
    L.append("")
    L.append("Thresholds and their sources:")
    L.append("")
    L.append(md_table(pd.DataFrame([(k, v[0], v[1]) for k, v in THR.items()], columns=["threshold", "value", "source"])))
    L.append("")
    L.append(f"Rough value (lens passes): EPV equity = trailing OI x (1 - 23%) / r (d3, with D&A assumed equal to maintenance capex), plus excess cash above two months of operating costs, less bank credit, all long-term liabilities and NCI; NCAV for net-nets. Buy-line fraction shown for orientation only: Tier B with `cycle_window_short` gives {margin_b.buy_fraction:.2f} of base (d11), net-nets 2/3 of NCAV. **One-year, unnormalised screen estimate**: no normalisation, no window, no maintenance capex.")
    L.append("")
    L.append("## Price to the rough base (lens survivors)")
    L.append("")
    L.append(dist_text + ".")
    L.append("")
    L.append("## Reading list")
    L.append("")
    L.append(f"Capped at {READING_CAP}. First the best name of every lens or list with survivors (EP, NCAV, PB, banks, insurers, non-bank credit, income property, holdcos, temporary-problem), so each is represented; then the general lenses (EP, NCAV, PB, TEMP) round-robin, because the financial and asset routes are hypotheses only (screen_spec 8.1); no name twice; then a reserve of {RESERVE_CAP}. Ranks: EP by OI/EV, PB by P/B, NCAV by NCAV/MCap, TEMP by the larger of the fall since 3.11 and the fall from the 52-week high, banks/insurers/non-bank credit by ROE/P/B, property and holdcos by P/B. `il_reading_list.csv` carries why each was chosen and what to check first.")
    L.append("")
    L.append(md_table(rl_show) if len(RL) else "(empty)")
    L.append("")
    L.append("## Sanity anchors")
    L.append("")
    L.append(md_table(AN))
    L.append("")
    L.append("## Against the screen of 3.11.2026")
    L.append("")
    L.append("Method: the 3.11 rules (il_screen_20261103.py) are re-run at today's market value on the 3.11 figures, and on today's vendor figures. A name that left fails at today's price (price), or on the new figures (new quarter), or passes both but fails today's stricter rules. A name that entered fails today's rules at the 3.11 market value (price), or passes the 3.11 rules only on the new figures (new quarter), or comes from a lens or route the 3.11 screen did not have.")
    L.append("")
    L.append(md_table(vs_counts.rename_axis("change").reset_index(name="count")))
    L.append("")
    L.append("Left, by reason: " + ", ".join(f"{k} {v}" for k, v in left_reason.items()) + ". Entered, by reason: " + ", ".join(f"{k} {v}" for k, v in ent_reason.items()) + ".")
    L.append("")
    L.append(md_table(vs))
    L.append("")
    L.append("## Departures from screen_spec.md, with reason and likely effect")
    L.append("")
    dep = [
        ("Frame (section 1)", "Ace export plus the general share index, not Magma's stock map; 113 Ace rows masked", "1 share added; shares outside every index under letters other than alef not countable"),
        ("Fundamentals (2.1)", "Bizportal's five-quarter tables instead of Maya XBRL Tier 1", "vendor data, unverified; no EBIT_adj, one-offs, D&A, capex, leases, share counts"),
        ("Window W (2.2), X4, X10, L1.1-L1.5", "five quarters, no years", "no history gate, no cyclical normalisation, no medians: nothing rankable (rule 4); cyclical peaks pass as cheap"),
        ("NI_norm_IL / pe_norm_IL (2.3)", "trailing reported profit to owners", "one-offs and revaluations move the multiple; flagged where profit far exceeds cash flow or one quarter dominates"),
        ("EV (2.3)", "debt = bank credit + all long-term liabilities (not D_lease); cash = cash line of the latest quarter, zero where missing", "EV overstated for names with deferred tax or other non-debt long-term liabilities: conservative"),
        ("Semi-annual filers", "trailing OI, NI, CFO from Ace of 3.11.2026; positivity on the half-year columns; single-quarter test a design exception", f"{int((R.ttm_basis == 'semi_annual').sum())} rows rest on 3.11 figures that cannot be named by quarter"),
        ("X5 liquidity", "90-day average for the 60-session median", "lenient where a few large trades occur"),
        ("X12", "price_date only when the security traded on 27.11.2026", f"{int(R.all_exclusions.str.contains('excluded:price_undated').sum())} rows fail X12 (some also fail earlier gates) although many may have traded days earlier"),
        ("X1, X3, X6b, X7, X8, X11", "not applied (no text search, no share counts, no Maya); X7 only as a balance-sheet footing flag", "going concern, dilution and late filing must be checked in reading"),
        ("X14", "flag only: our P/E and P/B against the vendor's own ratios outside [0.7, 1.4]", f"{int(R['flags'].fillna('').str.contains('vendor_ratio_outside').sum())} rows flagged; both sides are vendor data, so this is a units check, not an independent one"),
        ("X9 dual listings", "not identified", "dual-listed names (Palo Alto and others) are screened here, not on the US filing"),
        ("Routing (3.1)", "Bizportal sector, bank and insurer layouts, NCI > 25% test", "no sub-branch: producing gas partnerships sit in the exploration route; developers have no list"),
        ("Currency (2.3)", "ratios on vendor ILS translation at each report date", f"foreign-currency reporters off by the shekel move since the report (USD/ILS {rates['usd_ils']['change_pct_since_2026_11_03']:+.1f}% since 3.11, Bank of Israel)"),
        ("L2.3-IL price leg", "EV/OI <= 10 and P/E <= 15 in place of pe_norm_IL <= 8 or 52-week fall", "different selection; the TEMP list carries the price-fall leg"),
        ("L3a.2, L3a.4", "Dempster and dilution tests not available", "net-nets need Dempster in reading"),
        ("4.7 banks and insurers", "trailing ROE, P/B, P/E, equity / assets from the vendor table; F.1 stress years, AOCI gap, combined ratio not available", "a hypothesis list only, as section 8.1 already says"),
        ("4.8 holdcos", "P/B only", "NAV build by hand needed before any judgement"),
        ("4.9 income property", "plain book for EPRA NTA; vendor operating profit may include revaluations", "P/B gate stricter, cover gate looser"),
    ]
    L.append(md_table(pd.DataFrame(dep, columns=["spec item", "here", "likely effect"])))
    L.append("")
    L.append("## How to re-run")
    L.append("")
    L.append("From the repository root, with the scan folder at `$SCAN`:")
    L.append("")
    L.append("```")
    L.append("python3 -I $SCAN/tools/il_enumerate.py $SCAN/dl/il_paperslist $SCAN/il/il_universe.csv $SCAN/il/il_enumerated_shares.csv $SCAN/il/il_enumerated_stats.json")
    L.append("python3 -I $SCAN/tools/il_reports_fetch.py $SCAN/il/il_reports_symbols.txt $SCAN/dl/il_bizportal_reports 300   # resumable, 1 request/s")
    L.append("python3 -I $SCAN/tools/il_reports_fetch.py $SCAN/il/il_reports_symbols_sections.txt $SCAN/dl/il_bizportal_reports 300")
    L.append("python3 -I $SCAN/tools/il_reports_parse.py $SCAN/dl/il_bizportal_reports/raw $SCAN/dl/il_bizportal_reports/fetch_log.csv $SCAN/il/il_reports_long.csv $SCAN/il/il_reports_5q.csv")
    L.append("python3 -I research/scan_20261128/screen_il.py --universe $SCAN/il/il_universe.csv --reports $SCAN/il/il_reports_5q.csv \\")
    L.append("    --pages $SCAN/il/il_reports_5q_pages.csv --missing $SCAN/il/il_bizportal_missing_20261127.csv --enum-stats $SCAN/il/il_enumerated_stats.json \\")
    L.append("    --rates $SCAN/il/il_rates.json --prev $SCAN/il/il_screen_20261103.csv --panel-out $SCAN/il/il_screen_panel_20261127.csv --out-dir research/scan_20261128")
    L.append("python3 -m pytest -q research/scan_20261128/test_screen_il.py")
    L.append("```")
    L.append("")
    L.append(f"Output rows: il_funnel.csv {len(R)}, il_candidates.csv {len(C)}, il_reading_list.csv {len(RL)}.")
    open(os.path.join(a.out_dir, "SCREEN_NOTES_IL.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
