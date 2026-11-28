"""Small checks of screen_il.py (run: python3 -m pytest -q research/scan_20261128/test_screen_il.py).

Fixtures are synthetic: no vendor data is used.
"""
import math
import os
import sys

import pandas as pd
import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import screen_il as s  # noqa: E402


def five_q(sym="1", periods=("Q3/2026", "Q2/2026", "Q1/2026", "Q4/2025", "Q3/2025"), **cols):
    rows = []
    for j, p in enumerate(periods):
        r = {"symbol": sym, "period": p, "col": j, "n_decimal_fields": 0}
        for k, v in cols.items():
            r[k] = v[j]
        rows.append(r)
    return pd.DataFrame(rows)


def pages(sym="1", layout="general"):
    return pd.DataFrame([{"symbol": sym, "layout": layout}])


def test_ttm_picks_the_four_latest_quarters():
    W = five_q(oi=[10, 20, 30, 40, 1000], ni_owners=[1, 2, 3, 4, 500], cfo=[5, 5, 5, 5, 5], equity=[100, 90, 80, 70, 60])
    F = s.build_fundamentals(W, pages()).iloc[0]
    assert F.ttm_basis == "quarterly"
    assert F.oi_ttm == 100 and F.ni_owners_ttm == 10        # the fifth quarter (1000) is not in the sum
    assert F.ttm_quarters == "Q3/2026+Q2/2026+Q1/2026+Q4/2025"
    assert F.equity == 100                                 # latest balance sheet, first column
    assert F.bs_period == "Q3/2026"


def test_missing_quarter_fails_closed():
    # a value missing in one of the four quarters: no TTM, and the five-quarter positivity gate is missing (fails)
    W = five_q(oi=[10, float("nan"), 30, 40, 50], ni_owners=[1, 2, 3, 4, 5], cfo=[1, 1, 1, 1, 1], equity=[1, 1, 1, 1, 1])
    F = s.build_fundamentals(W, pages()).iloc[0].to_dict()
    assert F["oi_ttm"] is None or (isinstance(F["oi_ttm"], float) and math.isnan(F["oi_ttm"]))
    g = s.ep_gates({**F, "oi_ttm_used": None, "ni_ttm_used": 10, "cfo_ttm_used": 5})
    assert g["EP1_oi_positive_every_period"] is None and not s.passes(g)
    # non-consecutive quarters (a gap) never sum
    assert s.ttm_sum([1, 1, 1, 1], ["Q3/2026", "Q2/2026", "Q4/2025", "Q3/2025"]) is None
    assert s.ttm_sum([1, 2, 3, 4], ["Q3/2026", "Q2/2026", "Q1/2026", "Q4/2025"]) == 10


def test_semi_annual_filer_is_recognised():
    W = five_q(periods=("Q2/2026", "Q4/2025", "Q2/2025", "Q4/2024", "Q2/2024"),
               oi=[10, float("nan"), 8, float("nan"), 7], ni_owners=[5, float("nan"), 4, float("nan"), 3],
               cfo=[1, float("nan"), 1, float("nan"), 1], equity=[50, 48, 46, 44, 42])
    F = s.build_fundamentals(W, pages()).iloc[0]
    assert F.ttm_basis == "semi_annual"
    assert F.oi_positive_all_periods == True  # noqa: E712  (on the three half-year columns)


def test_bank_is_routed_away_from_the_general_lenses():
    assert s.route_of("בנקים", "general", None)[0] == "bank"
    assert s.route_of("מסחר", "bank", None)[0] == "bank"          # a bank layout decides, whatever the sector
    assert s.route_of("ביטוח", "general", None)[0] == "insurer"
    assert s.route_of('נדל"ן מניב בישראל', "general", None)[0] == "income_property"
    assert s.route_of("מסחר", "general", 0.40)[0] == "holdco"      # NCI above 25% of equity incl. NCI
    assert s.route_of("מסחר", "general", 0.10)[0] == "general"
    assert s.route_of(None, "general", None)[0] is None             # undetermined: quarantine, never general


def test_net_current_asset_test():
    r = {"mcap_today_k": 100.0, "equity": 300.0, "minority_eq": 10.0, "total_assets": 400.0, "ca": 350.0,
         "cl": 50.0, "ltl": 40.0, "cash": 100.0, "bank_credit": 0.0, "oi_ttm_used": -5.0, "ni_ttm_used": -5.0,
         "cfo_ttm_used": -10.0}
    r.update(s.derive(r))
    assert r["ncav"] == pytest.approx(350 - 90 - 10)               # CA - all liabilities - NCI
    assert r["ncav_to_mcap"] == pytest.approx(2.5)
    g = s.ncav_gates(r)
    assert s.passes(g)                                             # burn 10 <= 10% of 250
    r2 = dict(r, mcap_today_k=200.0); r2.update(s.derive(r2))
    assert not s.passes(s.ncav_gates(r2))                          # 250 / 200 < 1.5: above two-thirds of NCAV
    r3 = dict(r, cfo_ttm_used=-40.0)
    assert s.ncav_gates(r3)["N3_not_burning_the_floor"] is False   # burning 16% of NCAV a year


def test_liquidity_floor():
    assert s.liquidity_status(49_999) == "below_floor"
    assert s.liquidity_status(50_000) == "clears_floor_price_reliability_note_required"
    assert s.liquidity_status(100_000) == "clears_floor"
    assert s.liquidity_status(None) == "liquidity_unmeasured"
    assert s.liquidity_status(float("nan")) == "liquidity_unmeasured"


def test_yields_against_a_hand_computed_case():
    # MCap 1,000; bank credit 100; long-term liabilities 200; cash 300; NCI 50 -> EV = 1,000 + 300 - 300 + 50 = 1,050
    r = {"mcap_today_k": 1000.0, "equity": 800.0, "minority_eq": 50.0, "total_assets": 1350.0, "ca": 900.0,
         "cl": 300.0, "ltl": 200.0, "cash": 300.0, "bank_credit": 100.0,
         "oi_ttm_used": 210.0, "ni_ttm_used": 100.0, "cfo_ttm_used": 120.0, "fin_exp_ttm": 21.0}
    d = s.derive(r)
    assert d["ev"] == pytest.approx(1050.0)
    assert d["oi_to_ev"] == pytest.approx(0.2)
    assert d["pe_ttm"] == pytest.approx(10.0)
    assert d["cfo_to_mcap"] == pytest.approx(0.12)
    assert d["cfo_to_ni"] == pytest.approx(1.2)
    assert d["pb"] == pytest.approx(1.25)
    assert d["eq_to_assets"] == pytest.approx(850 / 1350)
    assert d["liab_to_equity"] == pytest.approx(500 / 850)
    assert d["current_ratio"] == pytest.approx(3.0)
    assert d["oi_to_fin_exp"] == pytest.approx(10.0)


def test_single_quarter_dominance_fails_the_earnings_lens():
    assert s.max_quarter_share([60, 10, 10, 20]) == pytest.approx(0.6)
    base = {"oi_positive_all_periods": True, "oi_ttm_used": 100.0, "ni_ttm_used": 80.0, "cfo_ttm_used": 90.0,
            "ev": 500.0, "pe_ttm": 5.0, "cfo_to_ni": 1.125, "current_ratio": 2.0, "liab_to_equity": 0.5,
            "oi_q_share_max": 0.3, "ni_q_share_max": 0.3, "ttm_basis": "quarterly"}
    assert s.passes(s.ep_gates(base))
    assert not s.passes(s.ep_gates(dict(base, ni_q_share_max=0.7)))
    assert not s.passes(s.ep_gates(dict(base, ev=1500.0)))          # EV / OI = 15 > 10
    assert not s.passes(s.ep_gates(dict(base, liab_to_equity=None)))  # missing balance sheet fails closed


def test_rough_value_uses_the_library():
    import charter_valuation as cv
    r = {"oi_ttm_used": 100.0, "rev_ttm": 1300.0, "cash": 500.0, "debt_tab": 50.0, "nci": 10.0, "ncav": 40.0, "equity": 300.0}
    v = s.rough_values(r, 0.10)
    assert v["epv_ops_k"] == pytest.approx(100 * 0.77 / 0.10)
    exc = cv.excess_cash(500.0, 1200.0)                              # cash above two months of costs = 300
    assert exc == pytest.approx(300.0)
    assert v["epv_equity_k"] == pytest.approx(770 + 300 - 50 - 10)


def test_old_rules_reproduce_the_3_11_lanes():
    # lane 1: P/E 8, OI yield 12%, CFO yield 8%, CFO/NI 1.0, E/A 0.5, CR 1.5 on a 100m company
    assert s.old_rules(100_000, 12_000, 8_000, 8_000, 8.0, 1.5, 0.5, 1.5) == "1"
    # lane 2: P/B 0.7 with profit and cash flow, E/A 0.4
    assert s.old_rules(100_000, 1_000, 1_000, 1_000, 30.0, 0.7, 0.4, 1.0) == "2"
    assert s.old_rules(40_000, 12_000, 8_000, 8_000, 8.0, 0.7, 0.5, 1.5) == ""   # below ILS 50m
