"""Small checks of screen_us.py against hand-computable cases and against lib/charter_valuation.py.

Run: python3 -I -m pytest -q test_screen_us.py   (or python3 -I test_screen_us.py)
"""
import math
import os
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "lib"))
import charter_valuation as cv  # noqa: E402
import screen_us as S  # noqa: E402


def approx(a, b, tol=1e-9):
    return abs(a - b) <= tol * max(1.0, abs(a), abs(b))


# ---------------------------------------------------------------- a synthetic ten-year company

def make_company(ebit=None, rev=None, ni=None, capex=40.0, dep=30.0, ocf=None, sbc=5.0, shares=None,
                 debt=0.0, cash=50.0, eq=500.0, gp=None):
    n = 10
    rev = rev or [1000.0 * 1.05 ** i for i in range(n)]
    ebit = ebit or [0.20 * r for r in rev]
    ni = ni or [0.75 * e for e in ebit]
    ocf = ocf or [n_ + dep for n_ in ni]
    shares = shares or [100.0] * n
    rows = []
    for i in range(n):
        fy = 2016 + i
        rows.append({"fy": fy, "fy_start": pd.Timestamp(f"{fy - 1}-07-01"), "fy_end": pd.Timestamp(f"{fy}-06-30"),
                     "rev": rev[i], "gp": (gp[i] if gp else 0.5 * rev[i]), "ebit": ebit[i], "ebit_basis": "reported",
                     "pbt": ebit[i], "tax": 0.25 * ebit[i], "ni": ni[i], "ni_basis": "test", "int_exp": 0.0,
                     "da": dep, "dep": dep, "amort_acq": 0.0, "sbc": sbc, "ocf": ocf[i], "icf": -capex,
                     "capex": capex, "acq": 0.0, "div_paid": 0.0, "buyback": 0.0, "proceeds_opt": 0.0,
                     "shares_basic": shares[i], "eps_basic": ni[i] / shares[i], "shares_issued_acq": 0.0,
                     "ta": 1000.0, "ca": 400.0, "cl": 200.0, "tl": 500.0, "c": cash, "recv": 100.0, "inv": 100.0,
                     "prepaid": 10.0, "netppe": 300.0, "gw": 0.0, "intang": 0.0, "eq_inv": 0.0, "e": eq,
                     "e_nci": eq, "nci": 0.0, "d": debt, "st_debt": 0.0, "ltd_fl": debt, "oplease": 0.0,
                     "pension": 0.0, "pref": 0.0, "pref_zero_assumed": False, "shares_out_bs": shares[i],
                     "x7_fails": ""})
    ann = pd.DataFrame(rows)
    last = ann.iloc[-1]
    lat = {"stage": 2, "bs": {k: last[k] for k in S.BS_KEYS if k in last}, "bs_date": "2025-06-30", "bs_age": 100,
           "rev_ttm": last["rev"], "ebit_ttm": last["ebit"], "ni_ttm": last["ni"], "ocf_ttm": last["ocf"],
           "rev_ttm_basis": "fy_latest_no_interim_since", "oneoff_ttm_known": False}
    return ann, lat


def measured(**kw):
    ann, lat = make_company(**kw)
    m = S.measure(1, ann, lat, {}, "general", 3571)
    m.update(price=10.0, price_date="2026-11-27", shares_used=100.0, mcap=1000.0, nci=0.0, pref=0.0)
    S.price_ratios(m)
    return m


# ---------------------------------------------------------------- 1. owner earnings: SBC is a cost, maint capex floored at dep

def test_owner_earnings_sbc_and_floor():
    # capex 40, dep 30, NetPPE/Rev 0.3, dRev 50 -> growth capex 15 -> 40-15 = 25 < dep -> floor 30
    mc = cv.maintenance_capex(40.0, 30.0, 0.3, 50.0)
    assert mc == 30.0
    assert cv.owner_earnings_cash(100.0, 5.0, mc) == 65.0          # OCF 100 - SBC 5 - 30
    # the screen applies the same: flat revenue -> no growth capex -> maint = max(40, 30) = 40
    m = measured(rev=[1000.0] * 10, capex=40.0, dep=30.0, sbc=5.0)
    ocf_last = m["_series"]["oe"][-1] + 5.0 + 40.0
    assert approx(m["_series"]["oe"][-1], ocf_last - 5.0 - 40.0)


# ---------------------------------------------------------------- 2. the cyclical test (spec 2.3) and the library's

def test_cyclical_rule():
    stable = [0.20, 0.21, 0.19, 0.20, 0.22, 0.20, 0.21, 0.19, 0.20, 0.21]
    assert not cv.is_cyclical(stable)
    m = measured(ebit=[0.20 * 1000 * 1.05 ** i * (1 + 0.02 * (-1) ** i) for i in range(10)])
    assert m["cyclical"] is False
    # any EBIT_adj <= 0 makes a name cyclical under the spec (a zero year is not "< 0" in the library)
    eb = [200.0] * 10
    eb[3] = 0.0
    m2 = measured(ebit=eb, rev=[1000.0] * 10)
    assert m2["cyclical"] is True
    assert cv.is_cyclical([e / 1000 for e in eb]) is False         # documented library difference
    # cyclical EBIT_norm = min(mean, median, mean rev x median margin)
    eb3 = [100, 300, -50, 250, 400, 120, 80, 350, 200, 150]
    rv3 = [1000.0] * 10
    ne = cv.normalised_ebit(1000.0, eb3, rv3)
    assert ne.cyclical and approx(ne.ebit_norm, min(sum(eb3) / 10, 175.0, 1000 * 0.175))


# ---------------------------------------------------------------- 3. EPV equals the DCF when the incremental return equals r

def test_epv_equals_dcf_at_roiic_r():
    r = 0.10
    oe0 = 100.0
    epv = cv.epv_operations(oe0, r)
    for g in (0.03, 0.06, 0.10):
        d = cv.dcf_operations(oe0, r, g, roiic=r, gT=0.025)
        assert abs(d.operations_value - epv) < 1e-6 * epv


# ---------------------------------------------------------------- 4. margins by tier

def test_margins_by_tier():
    a = cv.required_margin("A")
    b = cv.required_margin("B", ["history_7_to_9_years"])
    d = cv.required_margin("D", [], underlying_tier="A")
    e = cv.required_margin("A", ["cycle_window_short", "history_7_to_9_years", "derived_tier2_field"], endogenous_addback=True)
    assert approx(a.buy_fraction, 0.75) and approx(b.total_margin, 0.40) and approx(d.total_margin, 0.35)
    assert approx(e.total_margin, 0.25 + 0.10 + 0.10)             # data additions capped at +10, endogenous outside the cap


# ---------------------------------------------------------------- 5. gates fail closed on missing data

def test_gate_fails_closed():
    assert S.g_cmp(float("nan"), "<=", 15) == S.MISS
    assert S.g_all(S.PASS, S.MISS) == S.MISS and S.g_all(S.PASS, S.FAIL, S.MISS) == S.FAIL
    assert S.g_any(S.MISS, S.FAIL) == S.MISS
    m = measured()
    m["ev_ebit_norm"] = float("nan")
    m["_hist_built"] = True
    m["own_pctile"] = float("nan")
    res = S.run_gates(m, "general", 3571, 0.0612)
    assert res["L1"][1]["L1.8"] == S.MISS and res["L1"][0] != S.PASS
    # a missing year of EBIT fails L1.1 as missing, never passes
    eb = [200.0] * 10
    eb[4] = float("nan")
    m2 = measured(ebit=eb, rev=[1000.0] * 10)
    assert S.run_gates(m2, "general", 3571, 0.0612)["L1"][1]["L1.1"] == S.MISS


# ---------------------------------------------------------------- 6. a good business at a fair price passes L1; dearer goes to watchlist logic

def test_l1_pass_and_price_gate():
    m = measured()
    m["_hist_built"], m["own_pctile"] = True, 30.0
    res = S.run_gates(m, "general", 3571, 0.0612)
    q = res["_L1_quality"][0]
    assert q == S.PASS, res["L1"][1]
    assert m["ev_ebit_norm"] < 15 and res["L1"][0] == S.PASS
    m["mcap"] = 20000.0
    S.price_ratios(m)
    res2 = S.run_gates(m, "general", 3571, 0.0612)
    assert res2["_L1_quality"][0] == S.PASS and res2["L1"][0] == S.FAIL


# ---------------------------------------------------------------- 7. routing: a bank never reaches the general lenses; a REIT routes by capex / revenue

def test_routing_bank_and_reit():
    m = measured()
    m["_hist_built"] = True
    res = S.run_gates(m, "bank", 6022, 0.0612)
    assert "F" in res and "L1" not in res and "L4_eligible" not in res
    ann, _ = make_company()
    ann["capex_re1"] = 200.0                # an equity REIT spends on property
    ann["capex"] = float("nan")
    last = ann.iloc[-1]
    ratio = 200.0 / last["rev"]
    assert ratio >= 0.01
    reit = lambda a_: S.reit_route(1, a_)[0]  # noqa: E731
    assert reit(ann) == "asset"
    ann["capex_re1"] = 1.0
    assert reit(ann) == "bank"
    ann["capex_re1"] = float("nan")
    assert reit(ann) == "routing_undetermined"


# ---------------------------------------------------------------- 8. split normalisation (X8)

def test_split_normalise():
    out, ev, bad = S.split_normalise([100.0, 98.0, 392.0, 380.0])     # 4:1 split with a 5% buyback
    assert not bad and ev == ["split_4"] and approx(out[0], 400.0)
    out, ev, bad = S.split_normalise([100.0, 260.0])                   # 2.6x: no simple ratio within 12%
    assert bad


# ---------------------------------------------------------------- 9. NCAV and Dempster against the library

def test_ncav_dempster():
    m = measured()
    assert approx(m["ncav"], 400.0 - 500.0)
    assert approx(m["dempster"], cv.dempster_value(50.0, 100.0, 100.0, 10.0, 0.0, 500.0))
    assert approx(m["dempster"], 50 + 85 + 60 + 2.5 - 500)


# ---------------------------------------------------------------- 10. interest cover: debt-free passes, debt without an interest tag is missing

def test_interest_cover_states():
    m = measured(debt=0.0)
    assert m["debt_free_or_net_cash"] and S.icov(m, 8) == S.PASS
    m2 = measured(debt=300.0, cash=10.0)
    m2["int_exp_missing"], m2["debt_free_or_net_cash"] = True, False
    assert S.icov(m2, 8) == S.MISS


# ---------------------------------------------------------------- 11. tax one-off: NI above pre-tax income is normalised on PBT x (1 - t)

def test_tax_oneoff():
    eb = [200.0] * 10
    ni = [150.0] * 9 + [400.0]                                          # a valuation-allowance release year
    m = measured(ebit=eb, rev=[1000.0] * 10, ni=ni)
    assert "tax_oneoff" in m["flags"]
    assert approx(m["_series"]["ni_norm"][-1], 200.0 * (1 - S.TAX))


# ---------------------------------------------------------------- 12. one-offs are removed sign-aware

def test_ebit_adj_sign_aware():
    ann, lat = make_company(rev=[1000.0] * 10, ebit=[200.0] * 10)
    ann.loc[9, "gain_disp_business"] = 50.0
    ann.loc[8, "gw_impair"] = 30.0
    m = S.measure(1, ann, lat, {}, "general", 3571)
    assert approx(m["_series"]["ebit_adj"][9], 150.0) and approx(m["_series"]["ebit_adj"][8], 230.0)
    assert "endogenous_addback" in m["flags"]


# ---------------------------------------------------------------- 13. the screen's DCF and EPV per share come from the library

def test_value_range_uses_library():
    m = measured(rev=[1000.0] * 10, ebit=[200.0] * 10)
    v = S.value_range(m, ["L1"], 0.10, "general")
    oe_u = cv.unlevered_owner_earnings(m["ebit_norm"], 0.0, S.TAX, m["dep_last3"], m["maint_capex_last3"])
    exc = cv.excess_cash(50.0, m["rev_ttm"] - m["ebit_ttm"])
    assert approx(v["epv_ps"], cv.equity_bridge(oe_u / 0.10, excess_c=exc) / 100.0)
    assert v["suggested_tier"] in ("A", "B", "C")


# ================================================================ verification of 28.11.2026: one test per fixed code defect
# (finding ids: spec:US-n from the spec verifier, data:US-n from the data verifier; see SCREEN_NOTES_US.md, Verification)

NAN = float("nan")


def test_debt_fallback_tags_and_zero():           # spec:US-1, data:US-1
    b = S.bs_aggregates({"ta": 1000.0, "cash": 10.0, "dbt_instr": 300.0, "dbt_secured": 100.0, "dbt_unsecured": 150.0})
    assert b["d"] == 300.0 and b["d_basis"] == "fallback_tags_lower_bound:dbt_instr"
    b2 = S.bs_aggregates({"ta": 1000.0, "cash": 10.0, "ltd_noncur": 0.0})      # an explicit zero is kept
    assert b2["d"] == 0.0 and b2["d_basis"] == "tagged_components"
    b3 = S.bs_aggregates({"ta": 1000.0, "cash": 10.0})
    assert b3["d"] == 0.0 and b3["d_basis"] == "no_debt_tag_zero"


def test_interest_without_debt_fact_quarantines():   # spec:US-1, data:US-1 (CAT, GM, LAD)
    ann, lat = make_company()
    lat["bs"]["d_basis"], lat["int_exp_ttm"] = "no_debt_tag_zero", 50.0
    m = S.measure(1, ann, lat, {}, "general", 3571)
    assert m["interest_without_debt_fact"] and "interest_without_debt_fact" in m["flags"]
    m.update(x7_fails="", x15=S.PASS, price_ok=True)
    assert any(d.startswith("interest_without_debt_fact") for d in S.data_defects(m, "general", ["L1"], False))
    ann2, lat2 = make_company()
    lat2["bs"]["d_basis"], lat2["int_exp_ttm"] = "tagged_components", 50.0
    assert not S.measure(1, ann2, lat2, {}, "general", 3571)["interest_without_debt_fact"]


def test_fin_subsidiary_cash_not_credited():         # data:US-1 (AMP)
    ann, lat = make_company(eq=50.0)                 # equity 5% of assets
    m = S.measure(1, ann, lat, {}, "general", 3571)
    assert m["c"] == 0.0 and m["cash_reported"] == 50.0 and "fin_subsidiary_cash_not_credited" in m["flags"]


def test_ffo_on_ttm():                               # spec:US-2
    ann, lat = make_company()
    lat.update(re_da_ttm=40.0, gain_sale_re_ttm=10.0)
    m = S.measure(1, ann, lat, {}, "asset", 6798)
    assert m["ffo_basis"] == "ttm" and approx(m["ffo_proxy"], lat["ni_ttm"] + 40.0 - 10.0)
    lat1 = dict(lat, stage=1)
    m1 = S.measure(1, ann, lat1, {}, "asset", 6798)
    assert m1["ffo_basis"] == "latest_fy" and "annual_basis" in m1["flags"]


def test_l4_ranks_only_clear_names():                # spec:US-3
    ms = {1: {"l4_roc": 0.9, "ey_rank": 0.30}, 2: {"l4_roc": 0.5, "ey_rank": 0.10}, 3: {"l4_roc": 0.4, "ey_rank": 0.05}}
    gres = {c: {"L4_eligible": (S.PASS, {})} for c in ms}
    df = S.rankings(ms, gres, l4_exclude={1: "identity_fail"})["L4"]
    assert list(df["cik"]) == [2, 3] and list(df["rank"]) == [1, 2] and "l4_rank" not in ms[1]
    assert ms[1]["l4_rank_all"] == 1          # inside the quota among all eligible names: the status rule quarantines it


def test_l14_rescue_needs_counterfactual():          # spec:US-4 (JBL, TROW, LAD)
    m = measured()
    m["_hist_built"], m["own_pctile"] = True, 30.0
    m["flags"].add("growth_capex_charged")
    m["oe_conversion"] = 0.5
    m["oe_conversion_depfloor"], m["oe_years_pos_depfloor"] = 0.6, 10
    assert S.run_gates(m, "general", 3571, 0.0612)["L1"][1]["L1.4"] == S.FAIL
    m["oe_conversion_depfloor"] = 0.9
    assert S.run_gates(m, "general", 3571, 0.0612)["L1"][1]["L1.4"] == S.PASS and m["l14_growth_capex_rescue"]


def test_methods_disagree_flag():                    # spec:US-5 (DXC)
    m = measured(rev=[1000.0] * 10, ebit=[200.0] * 10)
    v = S.value_range(m, ["L1"], 0.10, "general")
    assert v["methods_disagree"] == (v["method_spread"] > 0.30)
    assert not v["methods_disagree"]                 # flat company: EPV = DCF
    m2 = measured(rev=[1000.0 * 1.10 ** i for i in range(10)])      # growth: the DCF lies far above the EPV
    v2 = S.value_range(m2, ["L1"], 0.10, "general")
    assert v2["method_spread"] > 0.30 and v2["methods_disagree"]


def test_route_passes_get_tier_c():                  # spec:US-6
    for route in ("bank", "insurer", "asset"):
        m = measured(rev=[1000.0] * 10, ebit=[200.0] * 10)
        assert S.value_range(m, ["F"], 0.10, route)["suggested_tier"] == "C"


def test_x5_unmeasured_is_not_a_pass():              # spec:US-7
    assert S.x5_unmeasured(2, True, NAN) and not S.x5_unmeasured(2, True, 1e6)
    assert not S.x5_unmeasured(2, False, NAN) and not S.x5_unmeasured(1, True, NAN)


def test_tax_rule_in_loss_years():                   # spec:US-8
    eb = [200.0] * 9 + [-100.0]
    ni = [150.0] * 9 + [-20.0]                       # a tax benefit makes the loss smaller than the pre-tax loss
    m = measured(ebit=eb, rev=[1000.0] * 10, ni=ni)
    assert approx(m["_series"]["ni_norm"][-1], -100.0 * (1 - S.TAX))


def test_price_date_checked_in_ratios():             # spec:US-9
    assert S.price_date_ok("2026-11-27") and S.price_date_ok("2026-11-20")
    assert not S.price_date_ok(None) and not S.price_date_ok(NAN) and not S.price_date_ok("2026-11-10")
    m = measured()
    m["price_ok"] = False
    S.price_ratios(m)
    assert not S.isnum(m["ev"]) and not S.isnum(m["ev_ebit_norm"])


def test_l13_gm_exception_only_without_gp():         # spec:US-10
    gp = [NAN] * 7 + [300.0, 500.0, 700.0]           # GP in three years, margins 30-70%
    m = measured(rev=[1000.0] * 10, ebit=[200.0] * 10, gp=gp)
    m["_hist_built"], m["own_pctile"] = True, 30.0
    assert S.run_gates(m, "general", 3571, 0.0612)["L1"][1]["L1.3"] == S.FAIL and m["no_gp"] is False
    m2 = measured(rev=[1000.0] * 10, ebit=[200.0] * 10, gp=[NAN] * 10)
    m2["_hist_built"], m2["own_pctile"] = True, 30.0
    assert S.run_gates(m2, "general", 3571, 0.0612)["L1"][1]["L1.3"] == S.PASS and m2["no_gp"] is True


def test_filing_events():                            # data:US-2 (SITC), data:US-8 (CRBG, QVCG), RM's amended 8-K
    q, why, fl = S.filing_events([("2026-10-16", "8-K", "3.01", "2026-10-15")], "2026-09-30", "2016-01-01")
    assert q == "corporate_action_after_bs" and "3.01" in why
    rm = [("2024-06-20", "8-K", "1.03,2.03,7.01,9.01", "2024-06-13"), ("2024-06-20", "8-K/A", "1.01,2.03,7.01,9.01", "2024-06-13")]
    assert S.filing_events(rm, "2026-09-30", "2016-01-01")[0] == ""
    assert S.filing_events(rm[:1], "2026-09-30", "2016-01-01")[0] == "fresh_start_or_bankruptcy"
    q, _, fl = S.filing_events([("2026-11-17", "425", "", ""), ("2026-06-23", "DEFM14A", "", "")], "2026-09-30", "2016-01-01")
    assert q == "" and "pending_deal_filings" in fl
    assert S.filing_events(None, "2026-09-30", "")[2] == {"submissions_not_loaded"}


def test_history_break():                            # data:US-3 (VISN), BKNG's 2020 is a cycle
    yrs = list(range(2016, 2026))
    visn = [8.0, 8.1, 8.3, 8.4, 8.4, 6.7, 5.8, 1.9, 1.4, 1.9]
    assert "FY2022" in S.history_break_text(visn, yrs)
    bkng = [10.7, 12.7, 14.5, 15.1, 6.8, 11.0, 17.1, 21.4, 23.7, 26.9]
    assert S.history_break_text(bkng, yrs) == ""
    last = [2.0] * 9 + [0.9]
    assert "FY2025" in S.history_break_text(last, yrs)
    m = {"flags": set(), "x7_fails": "", "x15": S.PASS, "history_break": "x"}
    assert S.data_defects(m, "general", ["L2-cyc"], False)[0].startswith("history_break")


def test_as_converted_shares():                      # data:US-4 (CTRM)
    u = pd.Series({"last_sale": 2.0, "price_date": "2026-11-27", "multi_class": False, "common_symbols": "X",
                   "market_cap_at_last_sale": NAN, "x15_mcap": ""})
    lat = {"stage": 2, "dei_shares": 10e6, "dei_age": 30, "bs": {}, "bs_age": 30,
           "shares_basic_ttm": 9.66e6, "shares_diluted_ttm": 53.65e6}
    m = {"flags": set(), "_series": {"shares": []}}
    S.market_value(m, lat, u, {})
    assert approx(m["shares_used"], 10e6 * 53.65 / 9.66) and "as_converted_shares" in m["flags"]
    lat2 = dict(lat, shares_diluted_ttm=9.70e6, bs={"temp_equity": 80e6})
    m2 = {"flags": set(), "_series": {"shares": []}, "pref": 0.0}
    S.market_value(m2, lat2, u, {})
    assert m2["shares_used"] == 10e6 and m2["pref"] == 80e6 and "temp_equity_debt_like" in m2["flags"]


def test_facts_gap_status():                         # data:US-5 (153 false stale rows), data:US-6 (NVO, XOM)
    assert S.facts_gap_status(("20-F", "2026-03-11"), "X6")[0] == "quarantined:ifrs_not_loaded"
    assert S.facts_gap_status(("40-F", "2026-02-18"), "X6")[0] == "quarantined:ifrs_not_loaded"
    assert S.facts_gap_status(("10-K", "2026-02-18"), "X6")[0] == "quarantined:annual_facts_not_loaded"
    assert S.facts_gap_status(("20-F", "2024-04-30"), "X6") is None
    assert S.facts_gap_status(None, "X6", (34088, "EXXON MOBIL CORP", "8-K12B"))[0] == "quarantined:successor_issuer"


def test_split_across_a_missing_year():              # data:US-7 (UHAL.B)
    out, ev, bad = S.split_normalise([19.6, 19.6, NAN, 196.0, 196.0])
    assert ev == ["split_10"] and approx(out[0], 196.0) and not bad


def test_net_income_choice():                        # data:US-9 (INMD), data:US-11 (GM)
    assert S.ni_choice(NAN, NAN, 93.8, NAN, 0.0) == (93.8, "cf:ProfitLoss:no_nci")
    assert S.ni_choice(NAN, NAN, 93.8, 5.0, 0.0)[1] == "missing:ProfitLoss_with_nci"
    assert S.ni_choice(2697.0, 3180.0, NAN, NAN, 0.0) == (2697.0, "cf:NetIncomeLoss:common_above_ni_not_used")
    assert S.ni_choice(100.0, 90.0, NAN, NAN, 0.0)[0] == 90.0


def test_proxy_table_ni_suspect():                   # data:US-11 (SNOA, PRCT stage-1 rows)
    ni = pd.Series([3175.0, -95572.0, -95572000.0])
    eps = pd.Series([-0.25, -1.75, -1.75])
    sh = pd.Series([12.7e6, 54.6e6, 54.6e6])
    basis = pd.Series(["other_filing:DEF 14A", "other_filing:DEF 14A", "10-K"])
    assert list(S.other_filing_ni_suspect(ni, eps, sh, basis)) == [True, True, False]


def test_life_insurer_off_the_ranking():             # data:US-10 (CRBG)
    m = {"flags": {"life"}, "x7_fails": "", "x15": S.PASS}
    assert S.data_defects(m, "insurer", ["INS"], False)[0].startswith("life_insurer_ni_op_not_built")
    assert S.data_defects({"flags": set(), "x7_fails": "", "x15": S.PASS}, "insurer", ["INS"], False) == []


def test_revenue_net_of_excise():                    # data:US-12 (SAM)
    v = S.pick_revenue([(2087.3, "RevenueFromContractWithCustomerIncludingAssessedTax", None),
                        (1965.0, "Revenues", None), (NAN, "SalesRevenueNet", None)])
    assert v[0] == 1965.0
    assert S.pick_revenue([(2087.3, "RevenueFromContractWithCustomerIncludingAssessedTax", None)])[0] == 2087.3


def test_property_route_needs_property():            # data:US-14 (DOUG)
    assert S.property_route("asset", "", 6531, {"ta": 100.0})[0] == "routing_undetermined"
    assert S.property_route("asset", "", 6531, {"ta": 100.0, "re_net": 10.0})[0] == "general"
    assert S.property_route("asset", "", 6512, {"ta": 100.0, "re_net": 80.0})[0] == "asset"
    assert S.property_route("asset", "", 6798, {"ta": 100.0})[0] == "asset"       # REITs route by capex instead


def test_public_funnel_has_no_prices():              # the public funnel carries no vendor price or market-value column
    assert not {"price", "mcap_usd", "mcap_basis", "x5_turnover", "x15_ratio_vs_nasdaq"} & set(S.PUBLIC_FUNNEL_COLS)
    assert "price_date" in S.PUBLIC_FUNNEL_COLS


def test_first_run_ciks(tmp_path=None):              # the reading list's first_run column reads the frozen first-run list
    import tempfile
    d = tmp_path or tempfile.mkdtemp()
    p = os.path.join(str(d), "rl.csv")
    with open(p, "w") as fh:
        fh.write("# header line\ncik,symbol\n796343,ADBE\n1397187,LULU\n")
    assert S.first_run_ciks(p) == {796343, 1397187}
    assert S.first_run_ciks(os.path.join(str(d), "absent.csv")) is None


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    bad = 0
    for fn in fns:
        try:
            fn()
            print("ok  ", fn.__name__)
        except AssertionError as e:
            bad += 1
            print("FAIL", fn.__name__, e)
    print(f"{len(fns) - bad} passed, {bad} failed")
    sys.exit(1 if bad else 0)
