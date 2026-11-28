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


# ----------------------------------------------------------------------------- final edit of 28.11.2026: one test per fixed defect

def test_holdco_is_quarantined_not_passed():
    # spec:IL-1: a holdco never passes on consolidated P/B; it is quarantined for the NAV build (manual queue)
    x = s.holdco_exclusion("holdco", "Bizportal sector השקעה ואחזקות")
    assert x and x[0][0] == "quarantined:holdco_nav_not_built"
    assert s.holdco_exclusion("general", "") == []


def test_public_columns_carry_no_vendor_values():
    # spec:IL-2: the repository tables carry derived ratios and statuses, never vendor statement values or Ace fields
    for cols in (s.FUNNEL_PUB_COLS, s.CAND_PUB_COLS):
        assert not (set(cols) & s.PUBLIC_FORBIDDEN)
        assert not [c for c in cols if c.startswith("ace_")]
    assert "price_ils" not in s.FUNNEL_PUB_COLS and "mcap_today_k" not in s.FUNNEL_PUB_COLS
    assert {"price_ils", "price_date", "mcap_today_k", "oi_to_ev", "pe_ttm", "pb", "cfo_to_ni", "eq_to_assets", "price_to_rough_base"} <= set(s.CAND_PUB_COLS)


def test_blank_bank_credit_is_carried_not_zero():
    # spec:IL-3: a blank latest bank-credit line carries the latest reported figure (flagged), not zero
    W = five_q(oi=[10, 10, 10, 10, 10], ni_owners=[5, 5, 5, 5, 5], cfo=[5, 5, 5, 5, 5], equity=[100] * 5,
               bank_credit=[float("nan"), 99.0, 80.0, 70.0, 60.0])
    F = s.build_fundamentals(W, pages()).iloc[0]
    assert F.bank_credit == 99.0 and F.bank_credit_carried_from == "Q2/2026"
    r = {"mcap_today_k": 1000.0, "equity": 500.0, "cash": 0.0, "bank_credit": F.bank_credit, "ltl": 0.0, "cl": 100.0, "total_assets": 600.0}
    assert s.derive(r)["ev"] == pytest.approx(1099.0)
    W2 = five_q(oi=[10] * 5, ni_owners=[5] * 5, cfo=[5] * 5, equity=[100] * 5, bank_credit=[float("nan")] * 5)
    F2 = s.build_fundamentals(W2, pages()).iloc[0]
    assert F2.bank_credit_carried_from is None and not F2.bank_credit_reported_any


def test_pb_lens_needs_the_52_week_low_leg():
    # spec:IL-4: L3c.3, price within 15% of the 52-week low; missing fails
    base = {"pb": 0.6, "liab_to_equity": 0.5, "ni_ttm_used": 10.0, "cfo_ttm_used": 10.0}
    assert s.passes(s.pb_gates(dict(base, px_vs_52w_low=1.10)))
    assert not s.passes(s.pb_gates(dict(base, px_vs_52w_low=2.99)))
    assert s.pb_gates(base)["PB5_within_15pct_of_52w_low"] is None and not s.passes(s.pb_gates(base))
    assert s.derive({"price_ils": 5.0, "price_52w_low_ils": 2.5})["px_vs_52w_low"] == pytest.approx(2.0)


def test_table_header_line(tmp_path):
    # spec:IL-5: each public CSV starts with a '#' line with what, date, sources and rows
    p = tmp_path / "t.csv"
    s.write_table(pd.DataFrame({"a": [1, 2, 3]}), str(p), "t.csv: test", "run 2026-11-28; sources x")
    first = p.read_text(encoding="utf-8-sig").splitlines()[0]
    assert first.startswith("# t.csv: test") and "2026-11-28" in first and first.endswith("rows=3")
    assert len(s.read_commented_csv(str(p))) == 3


def test_studied_name_needs_its_buy_line():
    # spec:IL-6: a studied name takes no slot unless the price is at or below the study's buy line
    st = {"111": {"study": "x", "buy_line": 0.5, "study_price": 0.8, "study_date": None},
          "222": {"study": "y", "buy_line": None, "study_price": 3.0, "study_date": None}}
    assert s.studied_reading_rule("111", 0.72, st)[0] is False
    assert s.studied_reading_rule("111", 0.50, st)[0] is True
    assert s.studied_reading_rule("222", 0.01, st)[0] is False        # no buy line: price never reopens it
    assert s.studied_reading_rule("333", 1.0, st) == (True, "")        # not studied


def test_semi_annual_half_year_dominance():
    # data:IL-1: semi-annual filers run the dominance test on half-years
    W = five_q(periods=("Q2/2026", "Q1/2026", "Q4/2025", "Q2/2025", "Q1/2025"),
               oi=[25.0, 45.0, float("nan"), 46.0, 38.0], ni_owners=[5.0, 36.0, float("nan"), 64.0, 32.0],
               cfo=[1.0, 1.0, float("nan"), 1.0, 1.0], equity=[50.0] * 5)
    F = s.build_fundamentals(W, pages()).iloc[0]
    assert F.ttm_basis == "semi_annual" and F.h1_oi_2026 == 70.0          # Q1 + Q2 shown apart
    W2 = five_q(periods=("Q2/2026", "Q4/2025", "Q2/2025", "Q4/2024", "Q2/2024"), oi=[10, float("nan"), 8, float("nan"), 7],
                ni_owners=[5, float("nan"), 4, float("nan"), 3], cfo=[1, float("nan"), 1, float("nan"), 1], equity=[50] * 5)
    assert s.build_fundamentals(W2, pages()).iloc[0].h1_oi_2026 == 10.0   # the six-month column
    base = {"oi_positive_all_periods": True, "oi_ttm_used": 300.0, "ni_ttm_used": 200.0, "cfo_ttm_used": 200.0,
            "ev": 1000.0, "pe_ttm": 5.0, "cfo_to_ni": 1.0, "current_ratio": 2.0, "liab_to_equity": 0.5, "ttm_basis": "semi_annual"}
    ok = dict(base, oi_h_share_max=0.55, ni_h_share_max=0.6)
    assert s.passes(s.ep_gates(ok))
    assert not s.passes(s.ep_gates(dict(ok, oi_h_share_max=0.77)))          # one half supplies 77%
    assert s.ep_gates(base)["EP8_no_single_quarter_dominates"] is None     # missing half-year: fails closed
    # the rough base uses the conservative minimum when passed in
    v = s.rough_values({"oi_ttm_used": 300.0, "oi_base_for_value": 140.0}, 0.10)
    assert v["epv_ops_k"] == pytest.approx(140 * 0.77 / 0.10)


def test_operating_loss_with_profit_routes_to_holdco():
    # data:IL-2: OI <= 0 with NI > 0 is the equity-method holdco proxy (then quarantined)
    assert s.route_of("אנרגיה", "general", 0.0, -4.0, 300.0)[0] == "holdco"
    assert s.route_of("אנרגיה", "general", 0.0, 10.0, 300.0)[0] == "general"
    assert s.route_of("אנרגיה", "general", 0.0, -4.0, -1.0)[0] == "general"


def test_oi_above_gross_profit_is_flagged_and_capped():
    # data:IL-2: X7 for IFRS, OI above GP includes other operating income
    r = {"oi_ttm_used": 195.0, "gp_ttm_used": 22.0}
    fl = s.x7_adjust(r, "general")
    assert "ebit_includes_other_income" in fl and r["oi_ttm_used"] == 22.0 and r["oi_ttm_reported"] == 195.0
    r2 = {"oi_ttm_used": 195.0, "gp_ttm_used": 22.0}
    assert s.x7_adjust(r2, "income_property") == ["ebit_includes_other_income"] and r2["oi_ttm_used"] == 195.0
    r3 = {"oi_ttm_used": 10.0, "gp_ttm_used": None}
    assert s.x7_adjust(r3, "general") == [] and r3["oi_ttm_used"] == 10.0   # no gross profit reported: no test


def test_dual_listed_share_is_quarantined():
    # data:IL-3: screened once, on the US filing
    x = s.dual_exclusion({"dual": True, "dual_arbitrage_link": True, "foreign_ticker": "GILT"}, {"GILT": "no_lens"})
    assert x[0][0] == "quarantined:dual_listed_screen_on_us_filing" and "GILT: no_lens" in x[0][1]
    y = s.dual_exclusion({"dual": True, "dual_arbitrage_link": False, "foreign_ticker": None}, {})
    assert y[0][0] == "quarantined:dual_listed_foreign_filing_unidentified"
    assert s.dual_exclusion({"dual": False}, {}) == []


def test_route_precedence_sector_over_holdco():
    # data:IL-4: a sector route (insurer) wins over the NCI holdco test; owners-only equity to assets is shown
    assert s.route_of("ביטוח", "general", 0.33)[0] == "insurer"
    d = s.derive({"mcap_today_k": 100.0, "equity": 146.0, "minority_eq": 71.0, "total_assets": 2488.0})
    assert d["eq_owners_to_assets"] == pytest.approx(146 / 2488) and d["eq_to_assets"] == pytest.approx(217 / 2488)
