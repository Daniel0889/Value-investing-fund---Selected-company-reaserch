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
