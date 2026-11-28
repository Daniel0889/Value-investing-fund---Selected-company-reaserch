"""US mechanical value screen, run of 28.11.2026 (prices of Friday 27.11.2026, a half session).

Implements as much of `screen_spec.md` (Revision 4) as the data built in the cloud on 28.11.2026
allow: section 2.3 derived metrics over the section 2.2 window, the section 3 exclusions and
routing, lenses L1-L6 (section 4.1-4.6), the financial routes (4.7), the holdco test (4.8) and
the REIT route (4.9). Valuation arithmetic comes from `lib/charter_valuation.py`.

Everything this script produces is a SCREEN ESTIMATE that only ranks names for reading. No
output is a buy: the charter allows a purchase only after a full study and its gate.

Two stages
  stage 1  fundamentals from the SEC XBRL frames panel (us_panel.csv.gz, us_latest.csv.gz) and
           a few route-specific frames (dl/us_frames_extra). Gate legs that need data only the
           second stage builds (price history, own-history percentile) are `pending`; data defects
           the second stage can clear (X7 identities, X15 market cap, untagged EBIT) are carried
           as `pending` flags, never as passes.
  stage 2  for the names heading for reading and the next ones by rank (<= --max-stage2 CIKs),
           each company's companyfacts JSON and ten years of Nasdaq daily prices are fetched
           (resumable), the row is rebuilt from the full record and every gate is re-run.
           Pending legs that still cannot be computed fail closed.

Usage (all inputs by path; see SCREEN_NOTES_US.md, "How to re-run"):
  python3 -I screen_us.py --scan-dir <scratchpad/scan> --out-dir <this folder> [--fetch]
"""
from __future__ import annotations

import argparse
import gzip
import json
import math
import os
import statistics
import subprocess
import sys
import time
from datetime import date, datetime

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(REPO, "lib"))
import charter_valuation as cv  # noqa: E402

RUN_DATE = pd.Timestamp("2026-11-28")
LAST_SESSION = pd.Timestamp("2026-11-27")
UA = "value-fund-research/1.0 (research script)"
TAX = 0.25            # framework (d) notation: US federal 21% plus state; 4 points of state is [I]
NAN = float("nan")

# ------------------------------------------------------------------------------------------ helpers


def isnum(x) -> bool:
    return x is not None and isinstance(x, (int, float, np.floating, np.integer)) and not math.isnan(float(x))


def f(x):
    """float or NaN"""
    try:
        if x is None:
            return NAN
        v = float(x)
        return v
    except (TypeError, ValueError):
        return NAN


def nz(x, default=0.0):
    return f(x) if isnum(f(x)) else default


def safe_div(a, b):
    a, b = f(a), f(b)
    if not (isnum(a) and isnum(b)) or b == 0:
        return NAN
    return a / b


def med(xs):
    xs = [x for x in xs if isnum(x)]
    return statistics.median(xs) if xs else NAN


def mean(xs):
    xs = [x for x in xs if isnum(x)]
    return statistics.mean(xs) if xs else NAN


def pstdev(xs):
    xs = [x for x in xs if isnum(x)]
    return statistics.pstdev(xs) if len(xs) >= 2 else NAN


def cagr(a, b, years):
    a, b = f(a), f(b)
    if not (isnum(a) and isnum(b)) or a <= 0 or b <= 0 or years <= 0:
        return NAN
    return (b / a) ** (1.0 / years) - 1


def fy_label(start, end):
    """Stress-year convention (screen_spec 2.2): FY<Y> is the fiscal period containing 30 June of Y."""
    for y in (end.year, end.year - 1):
        j = pd.Timestamp(year=y, month=6, day=30)
        if start <= j <= end:
            return y
    return end.year if end.month >= 7 else end.year - 1


# gate results: 'pass', 'fail', 'missing', 'pending' (stage 1 only: the leg needs stage-2 data)
PASS, FAIL, MISS, PEND = "pass", "fail", "missing", "pending"


def g_cmp(val, op, thr):
    v = f(val)
    if not isnum(v) and not (isinstance(val, float) and math.isinf(val)):
        return MISS
    if op == "<=":
        return PASS if v <= thr else FAIL
    if op == ">=":
        return PASS if v >= thr else FAIL
    if op == "<":
        return PASS if v < thr else FAIL
    if op == ">":
        return PASS if v > thr else FAIL
    raise ValueError(op)


def g_all(*rs):
    """AND of gate legs: fail beats missing beats pending beats pass (fail closed)."""
    if FAIL in rs:
        return FAIL
    if MISS in rs:
        return MISS
    if PEND in rs:
        return PEND
    return PASS


def g_any(*rs):
    """OR of legs: any pass passes; else pending if any pending; else missing if any missing; else fail."""
    if PASS in rs:
        return PASS
    if PEND in rs:
        return PEND
    if MISS in rs:
        return MISS
    return FAIL


# ------------------------------------------------------------------------------------------ tags
# The same tag lists and order as the frames panel (scan/tools/us_frames_tags.py), so the two
# stages differ only in the source of the facts (frames vs the company's full record).
ANNUAL_TAGS = {
    "rev": ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax",
            "RevenueFromContractWithCustomerIncludingAssessedTax", "SalesRevenueNet", "SalesRevenueGoodsNet",
            "SalesRevenueServicesNet", "RevenuesNetOfInterestExpense"],
    "gp": ["GrossProfit"], "costs_and_expenses": ["CostsAndExpenses"], "opex": ["OperatingExpenses"],
    "ebit": ["OperatingIncomeLoss"],
    "pbt": ["IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
            "IncomeLossFromContinuingOperationsBeforeIncomeTaxesMinorityInterestAndIncomeLossFromEquityMethodInvestments"],
    "tax": ["IncomeTaxExpenseBenefit"], "ni_parent": ["NetIncomeLoss"],
    "ni_common": ["NetIncomeLossAvailableToCommonStockholdersBasic"],
    # verification US-9: filers that tag ProfitLoss only (INMD); used only when NCI is nil
    "ni_pl": ["ProfitLoss"], "ni_nci": ["NetIncomeLossAttributableToNoncontrollingInterest"],
    "int_exp": ["InterestExpense", "InterestExpenseDebt", "InterestExpenseNonoperating", "InterestPaidNet"],
    "da_tag": ["DepreciationDepletionAndAmortization", "DepreciationAmortizationAndAccretionNet",
               "DepreciationAndAmortization"],
    "dep": ["Depreciation"], "amort_acq": ["AmortizationOfIntangibleAssets"],
    "sbc": ["ShareBasedCompensation", "AllocatedShareBasedCompensationExpense"],
    "ocf": ["NetCashProvidedByUsedInOperatingActivities", "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations"],
    "icf": ["NetCashProvidedByUsedInInvestingActivities", "NetCashProvidedByUsedInInvestingActivitiesContinuingOperations"],
    "fincf": ["NetCashProvidedByUsedInFinancingActivities", "NetCashProvidedByUsedInFinancingActivitiesContinuingOperations"],
    "fx_cash": ["EffectOfExchangeRateOnCashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents",
                "EffectOfExchangeRateOnCashAndCashEquivalents"],
    "d_cash": ["CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalentsPeriodIncreaseDecreaseIncludingExchangeRateEffect",
               "CashAndCashEquivalentsPeriodIncreaseDecrease",
               "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalentsPeriodIncreaseDecreaseExcludingExchangeRateEffect"],
    "capex_ppe": ["PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets"],
    "capex_int": ["PaymentsToAcquireIntangibleAssets"], "capex_sw": ["PaymentsToDevelopSoftware", "PaymentsForSoftware"],
    "acq": ["PaymentsToAcquireBusinessesNetOfCashAcquired"],
    "div_paid": ["PaymentsOfDividends", "PaymentsOfDividendsCommonStock"],
    "buyback": ["PaymentsForRepurchaseOfCommonStock"], "proceeds_opt": ["ProceedsFromStockOptionsExercised"],
    "gw_impair": ["GoodwillImpairmentLoss"], "int_impair": ["ImpairmentOfIntangibleAssetsExcludingGoodwill"],
    "asset_impair": ["AssetImpairmentCharges", "ImpairmentOfLongLivedAssetsHeldForUse"],
    "restructuring": ["RestructuringCharges"],
    "gain_disp_assets": ["GainLossOnDispositionOfAssets", "GainLossOnSaleOfPropertyPlantEquipment"],
    "gain_disp_business": ["DisposalGroupNotDiscontinuedOperationGainLossOnDisposal", "GainLossOnSaleOfBusiness"],
    "litigation_gain": ["GainLossRelatedToLitigationSettlement"], "litigation_charge": ["LitigationSettlementExpense"],
    "dta_release": ["IncomeTaxReconciliationChangeInDeferredTaxAssetsValuationAllowance"],
    "eq_method_inc": ["IncomeLossFromEquityMethodInvestments"], "eq_sec_fv_gain": ["EquitySecuritiesFvNiGainLoss"],
    "premiums_earned": ["PremiumsEarnedNet"], "policy_claims": ["PolicyholderBenefitsAndClaimsIncurredNet"],
    "realized_gains": ["RealizedInvestmentGainsLosses"],
    "dac_amort": ["DeferredPolicyAcquisitionCostAmortizationExpense"], "other_uw": ["OtherUnderwritingExpense"],
    "re_da": ["RealEstateDepreciationAndAmortization"],
    "gain_sale_re": ["GainsLossesOnSalesOfInvestmentRealEstate", "GainLossOnSaleOfRealEstateInvestmentProperty"],
    "capex_re1": ["PaymentsToAcquireRealEstate"], "capex_re2": ["PaymentsToDevelopRealEstateAssets"],
    "capex_re3": ["PaymentsForCapitalImprovements"], "capex_re4": ["PaymentsToAcquireCommercialRealEstate"],
    "int_div_income": ["InterestAndDividendIncomeOperating"],
}
SHARE_TAGS = {"shares_basic": ["WeightedAverageNumberOfSharesOutstandingBasic"],
              "shares_diluted": ["WeightedAverageNumberOfDilutedSharesOutstanding"],   # verification US-4
              "shares_issued_acq": ["StockIssuedDuringPeriodSharesAcquisitions"]}
EPS_TAGS = {"eps_basic": ["EarningsPerShareBasic", "EarningsPerShareBasicAndDiluted"]}
INSTANT_TAGS = {
    "ta": ["Assets"], "ca": ["AssetsCurrent"], "tle": ["LiabilitiesAndStockholdersEquity"],
    "cash_sti_comb": ["CashCashEquivalentsAndShortTermInvestments"],
    "cash": ["CashAndCashEquivalentsAtCarryingValue", "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents",
             "Cash", "CashAndDueFromBanks"],
    "sti": ["ShortTermInvestments", "MarketableSecuritiesCurrent", "AvailableForSaleSecuritiesDebtSecuritiesCurrent"],
    "recv": ["AccountsReceivableNetCurrent", "ReceivablesNetCurrent"], "inv": ["InventoryNet"],
    "prepaid": ["PrepaidExpenseCurrent", "PrepaidExpenseAndOtherAssetsCurrent"],
    "netppe": ["PropertyPlantAndEquipmentNet"], "gw": ["Goodwill"],
    "intang": ["IntangibleAssetsNetExcludingGoodwill", "FiniteLivedIntangibleAssetsNet"],
    "intang_indef": ["IndefiniteLivedIntangibleAssetsExcludingGoodwill"], "eq_inv": ["EquityMethodInvestments"],
    "tl": ["Liabilities"], "cl": ["LiabilitiesCurrent"],
    "debt_cur": ["DebtCurrent", "LongTermDebtAndCapitalLeaseObligationsCurrent"], "ltd_cur": ["LongTermDebtCurrent"],
    "st_borrow": ["ShortTermBorrowings"], "cp": ["CommercialPaper"],
    "ltd_noncur": ["LongTermDebtNoncurrent", "LongTermDebtAndCapitalLeaseObligations"], "ltd_total": ["LongTermDebt"],
    "oplease_liab": ["OperatingLeaseLiability"], "oplease_liab_cur": ["OperatingLeaseLiabilityCurrent"],
    "oplease_liab_noncur": ["OperatingLeaseLiabilityNoncurrent"], "finlease_liab": ["FinanceLeaseLiability"],
    "finlease_liab_cur": ["FinanceLeaseLiabilityCurrent"], "finlease_liab_noncur": ["FinanceLeaseLiabilityNoncurrent"],
    "pension_funded_status": ["DefinedBenefitPlanFundedStatusOfPlan"],
    "pension_liab_noncur": ["DefinedBenefitPensionPlanLiabilitiesNoncurrent"],
    "defrev_cur": ["ContractWithCustomerLiabilityCurrent"], "e": ["StockholdersEquity"],
    "e_nci": ["StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"], "nci": ["MinorityInterest"],
    "temp_equity": ["TemporaryEquityCarryingAmountAttributableToParent",
                    "TemporaryEquityCarryingAmountIncludingPortionAttributableToNoncontrollingInterests"],
    "redeemable_nci": ["RedeemableNoncontrollingInterestEquityCarryingAmount"],
    "pref": ["PreferredStockValue"], "pref_liq": ["PreferredStockLiquidationPreferenceValue"],
    "treasury": ["TreasuryStockValue", "TreasuryStockCommonValue"],
    "aoci": ["AccumulatedOtherComprehensiveIncomeLossNetOfTax"],
    "htm_fv": ["HeldToMaturitySecuritiesFairValue"],
    "htm_cost": ["HeldToMaturitySecurities", "HeldToMaturitySecuritiesAmortizedCostAfterAllowanceForCreditLoss"],
    "re_net": ["RealEstateInvestmentPropertyNet"],
    # verification US-1: debt tags outside the primary list. Used only when no primary debt tag exists at the date;
    # several overlap (a total and its parts), so the largest single figure is taken: a lower bound, flagged.
    "dbt_comb": ["DebtLongtermAndShorttermCombinedAmount"], "dbt_and_lease": ["DebtAndCapitalLeaseObligations"],
    "dbt_instr": ["DebtInstrumentCarryingAmount"], "dbt_notes_loans": ["NotesAndLoansPayable"],
    "dbt_secured": ["SecuredDebt"], "dbt_unsecured": ["UnsecuredDebt"], "dbt_notes": ["NotesPayable"],
    "dbt_lt_notes": ["LongTermNotesPayable"], "dbt_conv": ["ConvertibleNotesPayable"],
    "dbt_conv_lt": ["ConvertibleLongTermNotesPayable"], "dbt_loc": ["LineOfCredit"], "dbt_loc_lt": ["LongTermLineOfCredit"],
    "dbt_senior": ["SeniorNotes"], "dbt_other_lt": ["OtherLongTermDebt"], "dbt_unsec_lt": ["UnsecuredLongTermDebt"],
    "dbt_sec_lt": ["SecuredLongTermDebt"], "dbt_other_borrow": ["OtherBorrowings"],
}
FALLBACK_DEBT_SINGLE = ["dbt_comb", "dbt_and_lease", "dbt_instr", "dbt_notes_loans", "dbt_senior", "dbt_other_lt",
                        "dbt_unsec_lt", "dbt_sec_lt", "dbt_other_borrow"]
FALLBACK_DEBT_PAIRS = [("dbt_secured", "dbt_unsecured"), ("dbt_notes", "dbt_lt_notes"), ("dbt_conv", "dbt_conv_lt"),
                       ("dbt_loc", "dbt_loc_lt")]
INSTANT_SHARE_TAGS = {"shares_out_bs": ["CommonStockSharesOutstanding"]}
ONEOFF_FIELDS = ["gw_impair", "int_impair", "asset_impair", "restructuring", "gain_disp_assets",
                 "gain_disp_business", "litigation_gain", "litigation_charge"]

# ------------------------------------------------------------------------------------------ balance-sheet aggregates


def bs_aggregates(b: dict) -> dict:
    """The panel's aggregate rules (us_panel_build.py), applied to one balance sheet dict of raw fields."""
    g = lambda k: f(b.get(k))  # noqa: E731
    out = {}
    has_bs = isnum(g("ta"))
    cash = g("cash")
    out["c"] = g("cash_sti_comb") if isnum(g("cash_sti_comb")) else (cash + nz(g("sti")) if isnum(cash) else NAN)
    st_parts = [g("ltd_cur"), g("st_borrow"), g("cp")]
    st = g("debt_cur") if isnum(g("debt_cur")) else (sum(nz(x) for x in st_parts) if any(isnum(x) for x in st_parts) else NAN)
    lt = g("ltd_noncur")
    if not isnum(lt) and isnum(g("ltd_total")):
        lt = g("ltd_total") - nz(g("ltd_cur"))
    finl = g("finlease_liab")
    if not isnum(finl) and (isnum(g("finlease_liab_cur")) or isnum(g("finlease_liab_noncur"))):
        finl = nz(g("finlease_liab_cur")) + nz(g("finlease_liab_noncur"))
    if b.get("ltd_noncur_tag") == "LongTermDebtAndCapitalLeaseObligations":
        finl = NAN
    parts = [st, lt, finl]
    fb = [(k, g(k)) for k in FALLBACK_DEBT_SINGLE if isnum(g(k))]
    fb += [(a + "+" + b_, nz(g(a)) + nz(g(b_))) for a, b_ in FALLBACK_DEBT_PAIRS if isnum(g(a)) or isnum(g(b_))]
    if any(isnum(x) for x in parts):
        out["d"], out["d_basis"] = sum(nz(x) for x in parts), "tagged_components"
    elif fb:
        k, v = max(fb, key=lambda kv: kv[1])
        out["d"], out["d_basis"] = v, f"fallback_tags_lower_bound:{k}"
    elif has_bs:
        out["d"], out["d_basis"] = 0.0, "no_debt_tag_zero"
    else:
        out["d"], out["d_basis"] = NAN, "missing_no_balance_sheet"
    out["st_debt"] = st if isnum(st) else (0.0 if has_bs else NAN)
    out["ltd_fl"] = (nz(lt) + nz(g("finlease_liab_noncur"))) if (isnum(lt) or isnum(g("finlease_liab_noncur"))) else (0.0 if has_bs else NAN)
    ol = g("oplease_liab")
    if not isnum(ol) and (isnum(g("oplease_liab_cur")) or isnum(g("oplease_liab_noncur"))):
        ol = nz(g("oplease_liab_cur")) + nz(g("oplease_liab_noncur"))
    out["oplease"] = ol if isnum(ol) else (0.0 if has_bs else NAN)
    if b.get("intang_tag") == "FiniteLivedIntangibleAssetsNet":
        it = nz(g("intang")) + nz(g("intang_indef")) if (isnum(g("intang")) or isnum(g("intang_indef"))) else NAN
    else:
        it = g("intang") if isnum(g("intang")) else g("intang_indef")
    out["intang"] = it if isnum(it) else (0.0 if has_bs else NAN)
    out["gw"] = g("gw") if isnum(g("gw")) else (0.0 if has_bs else NAN)
    en = g("e_nci")
    if not isnum(en) and isnum(g("e")):
        en = g("e") + nz(g("nci"))
    out["e_nci"] = en
    out["nci"] = g("nci") if isnum(g("nci")) else (0.0 if has_bs else NAN)
    pdf = g("pension_funded_status")
    out["pension"] = max(-pdf, 0.0) if isnum(pdf) else (g("pension_liab_noncur") if isnum(g("pension_liab_noncur")) else (0.0 if has_bs else NAN))
    pr = g("pref_liq") if isnum(g("pref_liq")) else g("pref")
    out["pref_zero_assumed"] = (not isnum(pr)) and has_bs
    out["pref"] = pr if isnum(pr) else (0.0 if has_bs else NAN)
    for k in ("ta", "ca", "cl", "tl", "tle", "recv", "inv", "prepaid", "netppe", "eq_inv", "e", "defrev_cur",
              "treasury", "shares_out_bs", "aoci", "htm_fv", "htm_cost", "re_net", "temp_equity", "redeemable_nci"):
        out[k] = g(k)
    if not isnum(out["tl"]) and isnum(out["ta"]) and isnum(out["e_nci"]):
        out["tl"] = out["ta"] - out["e_nci"] - nz(out["temp_equity"]) - nz(out["redeemable_nci"])
        out["tl_derived"] = True
    return out


BS_KEYS = ["ta", "ca", "cl", "tl", "tle", "c", "recv", "inv", "prepaid", "netppe", "gw", "intang", "eq_inv", "e",
           "e_nci", "nci", "d", "d_basis", "st_debt", "ltd_fl", "oplease", "pension", "pref", "pref_zero_assumed",
           "shares_out_bs", "defrev_cur", "treasury", "aoci", "htm_fv", "htm_cost", "re_net"]

# ------------------------------------------------------------------------------------------ stage 1 loaders


def read_csv(path, **kw):
    return pd.read_csv(path, comment="#", low_memory=False, **kw) if not path.endswith(".gz") else \
        pd.read_csv(path, low_memory=False, compression="gzip", **kw)


def load_extra_frames(extra_dir):
    """Route-specific frames: {field: {cik: {fy_or_instant_end: val}}}; annual facts placed by their own dates."""
    ann_map = {}
    for fld, tags in ANNUAL_TAGS.items():
        for t in tags:
            ann_map[t] = fld
    inst_map = {t: k for k, ts in INSTANT_TAGS.items() for t in ts}
    annual, instant = {}, {}
    if not os.path.isdir(extra_dir):
        return annual, instant
    for fn in sorted(os.listdir(extra_dir)):
        if not fn.endswith(".json.gz"):
            continue
        tax, tag, unit, per = fn[:-8].split("__")
        with gzip.open(os.path.join(extra_dir, fn)) as fh:
            js = json.load(fh)
        for r in js.get("data", []):
            if per.endswith("I"):
                k = inst_map.get(tag)
                if k:
                    instant.setdefault(k, {}).setdefault(int(r["cik"]), []).append((r["end"], f(r["val"]), tag))
            else:
                k = ann_map.get(tag)
                if not k:
                    continue
                s, e = pd.Timestamp(r["start"]), pd.Timestamp(r["end"])
                if not 340 <= (e - s).days <= 390:
                    continue
                annual.setdefault(k, {}).setdefault(int(r["cik"]), {})
                cur = annual[k][int(r["cik"])].get(fy_label(s, e))
                # first tag in the list wins (lists are ordered); keep the first one seen per tag order
                pri = ANNUAL_TAGS[k].index(tag)
                if cur is None or pri < cur[1]:
                    annual[k][int(r["cik"])][fy_label(s, e)] = (f(r["val"]), pri)
    return annual, instant


EXTRA_ANNUAL_FIELDS = ["realized_gains", "dac_amort", "other_uw", "re_da", "gain_sale_re", "capex_re1", "capex_re2",
                       "capex_re3", "capex_re4", "int_div_income"]


def other_filing_ni_suspect(ni, eps, shares, basis):
    """verification data:US-11: net income taken from another filing (a proxy table) is suspect where basic EPS x basic
    shares exists and departs from it by more than 10% (SNOA's sign, PRCT's thousands). Series in, boolean Series out."""
    other = pd.Series(basis).astype(str).str.startswith("other_filing")
    implied = eps * shares
    bad = implied.notna() & implied.ne(0) & ni.notna() & ~(ni / implied.where(implied.ne(0)) - 1).abs().le(0.10)
    return other & bad


def panel_to_annual(P: pd.DataFrame, extra_ann) -> dict:
    """Panel rows -> {cik: DataFrame of standard annual columns}."""
    P = P[~P["fy_end_after_run_date"].fillna(False).astype(bool)].copy()
    P["fy_end"] = pd.to_datetime(P["fy_end"])
    P["fy_start"] = pd.to_datetime(P["fy_start"])
    # one row per fiscal-year label: keep the latest-ending, annual-length row
    P = P.sort_values(["cik", "fy", "fy_end"]).drop_duplicates(["cik", "fy"], keep="last")
    out = {}
    ren = {"bs_ta": "ta", "bs_ca": "ca", "bs_cl": "cl", "bs_tl": "tl", "bs_recv": "recv", "bs_inv": "inv",
           "bs_prepaid": "prepaid", "bs_netppe": "netppe", "bs_gw": "gw", "bs_eq_inv": "eq_inv", "bs_e": "e",
           "bs_nci": "nci", "bs_shares_out_bs": "shares_out_bs", "bs_defrev_cur": "defrev_cur",
           "bs_treasury": "treasury", "c_cash_sti": "c", "d_total": "d", "d_basis": "d_basis",
           "oplease_liab": "oplease", "intang_total": "intang", "e_nci_used": "e_nci", "pension_deficit": "pension",
           "pref_used": "pref", "ltd_noncur_incl_finlease": "ltd_fl", "da_used": "da", "opex_total": "opex_panel"}
    P = P.drop(columns=[c for c in ren.values() if c in P.columns and c not in ren], errors="ignore")
    P = P.rename(columns=ren)
    assert not P.columns.duplicated().any(), "duplicate panel columns after renaming"
    st_parts = P[["bs_ltd_cur", "bs_st_borrow", "bs_cp"]]
    P["st_debt"] = P["bs_debt_cur"].fillna(st_parts.sum(axis=1, min_count=1))
    P.loc[P["st_debt"].isna() & P["ta"].notna(), "st_debt"] = 0.0
    for k in ("gw", "intang", "nci", "oplease", "pension", "ltd_fl"):
        P.loc[P[k].isna() & P["ta"].notna(), k] = 0.0
    # net income used: to common where tagged; DEF 14A rows that could not be repaired count as missing
    suspect = P["ni_basis"].eq("suspect_other_filing_unrepaired")
    # verification US-11: a figure taken from another filing (a proxy table) counts as missing where basic EPS x
    # basic shares exists and departs from it by more than 10% (the thousands-scale and sign errors of SNOA, PRCT)
    suspect = suspect | other_filing_ni_suspect(P["ni"], P["eps_basic"], P["shares_basic"], P["ni_basis"])
    ni_p = P["ni"].where(~suspect)
    # NetIncomeLoss primary; NI to common only where lower (preferred dividends), never where higher (US-11)
    use_common = P["ni_common"].notna() & (ni_p.isna() | (P["ni_common"] < ni_p))
    P["ni_used"] = P["ni_common"].where(use_common, ni_p)
    P["ni_used_basis"] = np.where(use_common, "NetIncomeLossAvailableToCommonStockholdersBasic",
                                  np.where(P["ni"].notna() & suspect, "missing:other_filing_unconfirmed",
                                           np.where(ni_p.notna(), "NetIncomeLoss:" + P["ni_basis"].astype(str), "missing")))
    # EBIT: reported; where untagged, the labelled proxy (pre-tax income + interest expense), flagged
    P["ebit_basis"] = np.where(P["ebit"].notna(), "reported",
                               np.where(P["ebit_alt_pbt_plus_intexp"].notna(), "proxy_pbt_plus_intexp", "missing"))
    P["ebit_used"] = P["ebit"].fillna(P["ebit_alt_pbt_plus_intexp"])
    x7cols = ["x7_bs_le_test", "x7_bs_sum_test", "x7_cf_foot_test", "x7_eps_test", "x7_ebit_gt_gp_test"]
    P["x7_fails"] = P[x7cols].apply(lambda r: ";".join(c[3:-5] for c in x7cols if r[c] == "fail"), axis=1)
    keep = ["fy", "fy_start", "fy_end", "rev", "gp", "ebit_used", "ebit_basis", "pbt", "tax", "ni_used", "ni_used_basis",
            "int_exp", "da", "dep", "amort_acq", "sbc", "ocf", "icf", "capex", "acq", "div_paid", "buyback",
            "proceeds_opt", "dta_release", "eq_method_inc", "eq_sec_fv_gain", "premiums_earned", "policy_claims",
            "shares_basic", "eps_basic", "shares_issued_acq", "x7_fails", "basis_ifrs", "rev_tag_conflict"] + \
        ONEOFF_FIELDS + BS_KEYS
    keep = [k for k in keep if k in P.columns]
    P = P[["cik"] + keep].rename(columns={"ebit_used": "ebit", "ni_used": "ni", "ni_used_basis": "ni_basis"})
    for fld in EXTRA_ANNUAL_FIELDS:
        m = extra_ann.get(fld, {})
        P[fld] = [m.get(c, {}).get(y, (NAN, 0))[0] for c, y in zip(P["cik"], P["fy"])]
    for cik, g in P.groupby("cik", sort=False):
        out[int(cik)] = g.drop(columns=["cik"]).sort_values("fy").reset_index(drop=True)
    return out


def latest_from_frames(L: pd.Series, ann: pd.DataFrame, extra_inst) -> dict:
    """Latest balance sheet, TTM and share count from us_latest (stage 1)."""
    lat = {"stage": 1}
    raw = {}
    for k in list(INSTANT_TAGS) + ["shares_out_bs"]:
        raw[k] = L.get("lbs_" + k)
    raw["ltd_noncur_tag"] = L.get("lbs_ltd_noncur_tag")
    raw["intang_tag"] = L.get("lbs_intang_tag")
    cik = int(L["cik"])
    bsd = L.get("latest_bs_date")
    for k in ("aoci", "htm_fv", "htm_cost", "re_net"):
        rows = extra_inst.get(k, {}).get(cik, [])
        if rows:
            best = [r for r in rows if isinstance(bsd, str) and r[0] == bsd] or sorted(rows)[-1:]
            raw[k] = best[0][1]
    lat["bs"] = bs_aggregates(raw)
    lat["bs_date"] = bsd if isinstance(bsd, str) else None
    for fld in ("rev", "ebit", "ni", "ocf"):
        lat[fld + "_ttm"] = f(L.get("ttm_" + fld))
        lat[fld + "_ttm_basis"] = L.get("ttm_" + fld + "_basis") if isinstance(L.get("ttm_" + fld + "_basis"), str) else "missing"
        lat[fld + "_ttm_end"] = L.get("ttm_" + fld + "_end")
    lat["oneoff_ttm_known"] = False
    lat["dei_shares"] = f(L.get("dei_shares"))
    lat["dei_shares_date"] = L.get("dei_shares_date")
    lat["dei_stale"] = bool(L.get("dei_shares_stale_flag")) if not pd.isna(L.get("dei_shares_stale_flag")) else False
    lat["dei_age"] = f(L.get("dei_shares_age_days"))
    lat["bs_age"] = f(L.get("latest_bs_age_days"))
    return lat


# ------------------------------------------------------------------------------------------ stage 2: companyfacts


def ni_choice(ni_parent, ni_common, ni_pl, ni_nci, nci_bs):
    """Net income used (spec 2.1 NI). NetIncomeLoss is primary; NI available to common replaces it only when it is
    lower (preferred dividends): a higher figure (a preferred redemption gain, GM FY2025) is not used and is
    labelled (verification US-11). Where neither is tagged, ProfitLoss stands in only when NCI is nil, both in
    the income statement and on the balance sheet (verification US-9, INMD); otherwise NI is missing."""
    p, c, pl = f(ni_parent), f(ni_common), f(ni_pl)
    if isnum(p):
        if isnum(c) and c < p:
            return c, "cf:NetIncomeLossAvailableToCommonStockholdersBasic"
        if isnum(c) and c > p:
            return p, "cf:NetIncomeLoss:common_above_ni_not_used"
        return p, "cf:NetIncomeLoss"
    if isnum(c):
        return c, "cf:NetIncomeLossAvailableToCommonStockholdersBasic"
    if isnum(pl) and nz(ni_nci) == 0 and nz(nci_bs) == 0:
        return pl, "cf:ProfitLoss:no_nci"
    return NAN, "missing" if not isnum(pl) else "missing:ProfitLoss_with_nci"


def history_break_text(rev, yrs) -> str:
    """verification data:US-3: a revenue fall of more than half in one year that NO later year of the window undoes
    (revenue never comes back above half the pre-fall level) breaks the history: a divestiture whose earlier years
    were not restated (VISN), a wind-down (SITC). A fall in the latest year has no later year and breaks the
    history too (fail closed). A fall that recovers is a cycle, not a break (BKNG FY2020: 15.07bn -> 6.80bn ->
    10.96bn). Returns the description of the last such fall, or ''."""
    out = ""
    n = len(rev)
    for i in range(1, n):
        if isnum(rev[i]) and isnum(rev[i - 1]) and rev[i - 1] > 0 and rev[i] < 0.5 * rev[i - 1]:
            later = [x for x in rev[i + 1:] if isnum(x)]
            if any(x >= 0.5 * rev[i - 1] for x in later):
                continue
            out = f"revenue FY{yrs[i - 1]} {rev[i - 1]:.4g} -> FY{yrs[i]} {rev[i]:.4g} ({rev[i] / rev[i - 1] - 1:.0%}), not recovered"
    return out


FORMS_K = {"10-K", "10-K/A", "10-KT", "10-KT/A", "20-F", "20-F/A", "40-F", "40-F/A"}
FORMS_Q = {"10-Q", "10-Q/A"}


def cf_annual_and_latest(js: dict, fallback_ifrs=False):
    """Rebuild the annual table and the latest dict from a companyfacts JSON (stage 2).

    Proper fiscal years: the annual (340-390 day) duration facts of the 10-K family, clustered by end
    date; latest-filed value per period (restatement-aware, never a proxy statement). True TTM:
    FY + year-to-date of the latest 10-Q - the same year-to-date a year earlier, for every duration
    field. Latest balance sheet: the latest instant date among the balance-sheet tags.
    """
    facts = js.get("facts", {})
    gaap = facts.get("us-gaap", {})
    dei = facts.get("dei", {})
    unit_used = "USD"

    def rows(tag, unit="USD"):
        t = gaap.get(tag)
        if not t:
            return []
        return t.get("units", {}).get(unit, [])

    # fiscal-year ends from the 10-K family, key duration tags
    ends = []
    for tag in ["NetIncomeLoss", "Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax", "OperatingIncomeLoss",
                "NetCashProvidedByUsedInOperatingActivities", "ProfitLoss"]:
        for r in rows(tag):
            if r.get("form") in FORMS_K and "start" in r:
                s, e = pd.Timestamp(r["start"]), pd.Timestamp(r["end"])
                if 340 <= (e - s).days <= 390:
                    ends.append((e, s))
    if not ends:
        return None, None
    ends.sort()
    clusters = []
    for e, s in ends:
        if clusters and (e - clusters[-1][0]).days <= 10:
            clusters[-1][2].append(s)
            if e > clusters[-1][0]:
                clusters[-1][0] = e
            continue
        clusters.append([e, e, [s]])
    fys = []
    for e_max, e_min, starts in clusters:
        s = min(starts)
        if e_max > RUN_DATE:
            continue
        fys.append({"fy_end": e_max, "fy_start": s, "fy": fy_label(s, e_max)})
    if not fys:
        return None, None
    fydf = pd.DataFrame(fys).drop_duplicates("fy", keep="last").sort_values("fy").reset_index(drop=True)

    def pick_duration(tags, unit, e, kind="annual", start=None):
        """Latest-filed fact for the first tag that has one; annual: 340-390 days ending within 10 days of e."""
        for tag in tags:
            best = None
            for r in rows(tag, unit):
                if "start" not in r:
                    continue
                s, en = pd.Timestamp(r["start"]), pd.Timestamp(r["end"])
                if abs((en - e).days) > 10:
                    continue
                d = (en - s).days
                if kind == "annual":
                    if not 340 <= d <= 390 or r.get("form") not in FORMS_K | FORMS_Q:
                        continue
                else:
                    if start is None or abs((s - start).days) > 10 or r.get("form") not in FORMS_K | FORMS_Q:
                        continue
                if best is None or r["filed"] > best["filed"]:
                    best = r
            if best is not None:
                return f(best["val"]), tag, best
        return NAN, None, None

    def pick_instant(tags, unit, e, tol=7):
        for tag in tags:
            best = None
            for r in rows(tag, unit):
                if "start" in r:
                    continue
                en = pd.Timestamp(r["end"])
                if abs((en - e).days) > tol or r.get("form") not in FORMS_K | FORMS_Q:
                    continue
                if best is None or r["filed"] > best["filed"]:
                    best = r
            if best is not None:
                return f(best["val"]), tag
        return NAN, None

    recs = []
    for _, fr in fydf.iterrows():
        e = fr["fy_end"]
        rec = {"fy": int(fr["fy"]), "fy_start": fr["fy_start"], "fy_end": e}
        tagsrc = {}
        for fld, tags in ANNUAL_TAGS.items():
            if fld == "rev":
                # verification US-12: revenue net of excise and sales taxes (pick_revenue)
                v = pick_revenue([pick_duration([t], "USD", e) for t in tags])
                if v:
                    rec["rev"], tagsrc["rev"] = v[0], v[1]
                else:
                    rec["rev"] = NAN
                continue
            v, t, _ = pick_duration(tags, "USD", e)
            rec[fld], tagsrc[fld] = v, t
        for fld, tags in SHARE_TAGS.items():
            rec[fld] = pick_duration(tags, "shares", e)[0]
        rec["eps_basic"] = pick_duration(EPS_TAGS["eps_basic"], "USD/shares", e)[0]
        braw = {}
        for k, tags in INSTANT_TAGS.items():
            braw[k], t = pick_instant(tags, "USD", e)
            if k in ("ltd_noncur", "intang"):
                braw[k + "_tag"] = t
        braw["shares_out_bs"] = pick_instant(INSTANT_SHARE_TAGS["shares_out_bs"], "shares", e)[0]
        rec.update(bs_aggregates(braw))
        rec["tle"] = braw["tle"]
        # derived annual fields, same rules as the panel
        cap = [rec["capex_ppe"], rec["capex_int"], rec["capex_sw"]]
        rec["capex"] = sum(nz(x) for x in cap) if any(isnum(x) for x in cap) else NAN
        rec["da"] = rec["da_tag"] if isnum(rec["da_tag"]) else (rec["dep"] + nz(rec["amort_acq"]) if isnum(rec["dep"]) else NAN)
        # net income (10-K/10-Q facts only, never a proxy): see ni_choice (verification US-9, US-11)
        rec["ni"], rec["ni_basis"] = ni_choice(rec["ni_parent"], rec["ni_common"], rec["ni_pl"], rec["ni_nci"], rec.get("nci"))
        # EBIT: reported; where untagged, from filed components (spec 2.1 defines EBIT as operating income):
        #   Revenues - CostsAndExpenses, else GrossProfit - OperatingExpenses; the PBT + interest proxy
        #   is kept only as a labelled last resort, and a pass resting on it fails closed later.
        if isnum(rec["ebit"]):
            rec["ebit_basis"] = "reported"
        elif isnum(rec["rev"]) and isnum(rec["costs_and_expenses"]):
            rec["ebit"], rec["ebit_basis"] = rec["rev"] - rec["costs_and_expenses"], "components:rev_minus_costs_and_expenses"
        elif isnum(rec["gp"]) and isnum(rec["opex"]):
            rec["ebit"], rec["ebit_basis"] = rec["gp"] - rec["opex"], "components:gp_minus_operating_expenses"
        elif isnum(rec["pbt"]):
            rec["ebit"], rec["ebit_basis"] = rec["pbt"] + abs(nz(rec["int_exp"])), "proxy_pbt_plus_intexp"
        else:
            rec["ebit_basis"] = "missing"
        rec["x7_fails"] = x7_row(rec)
        rec["basis_ifrs"] = False
        recs.append(rec)
    ann = pd.DataFrame(recs).sort_values("fy").reset_index(drop=True)

    # ---------------- latest: balance sheet at the latest instant, TTM from year-to-date facts
    lat = {"stage": 2}
    inst_dates = []
    for tag in ["Assets", "LiabilitiesAndStockholdersEquity", "StockholdersEquity"]:
        for r in rows(tag):
            if "start" not in r and r.get("form") in FORMS_K | FORMS_Q:
                inst_dates.append(pd.Timestamp(r["end"]))
    if inst_dates:
        bd = max(d for d in inst_dates if d <= RUN_DATE)
        braw = {}
        for k, tags in INSTANT_TAGS.items():
            braw[k], t = pick_instant(tags, "USD", bd, tol=3)
            if k in ("ltd_noncur", "intang"):
                braw[k + "_tag"] = t
        braw["shares_out_bs"] = pick_instant(INSTANT_SHARE_TAGS["shares_out_bs"], "shares", bd, tol=3)[0]
        lat["bs"] = bs_aggregates(braw)
        lat["bs_date"] = bd.strftime("%Y-%m-%d")
        lat["bs_age"] = (RUN_DATE - bd).days
    else:
        lat["bs"], lat["bs_date"], lat["bs_age"] = bs_aggregates({}), None, NAN
    last = ann.iloc[-1]
    fy_end, fy_start = last["fy_end"], last["fy_start"]
    # latest 10-Q year-to-date window after the FY
    ytd_end = None
    for r in rows("NetIncomeLoss") + rows("Revenues") + rows("RevenueFromContractWithCustomerExcludingAssessedTax") + \
            rows("NetCashProvidedByUsedInOperatingActivities"):
        if r.get("form") in FORMS_Q and "start" in r:
            s, e = pd.Timestamp(r["start"]), pd.Timestamp(r["end"])
            if e > fy_end and abs((s - (fy_end + pd.Timedelta(days=1))).days) <= 10 and e <= RUN_DATE:
                if ytd_end is None or e > ytd_end:
                    ytd_end = e
    ytd_start = fy_end + pd.Timedelta(days=1)
    lat["ttm_end"] = (ytd_end or fy_end).strftime("%Y-%m-%d")
    dur_fields = list(ANNUAL_TAGS)
    ttm = {}
    for fld in dur_fields + ["shares_basic", "shares_diluted"]:
        tags = SHARE_TAGS[fld] if fld.startswith("shares_") else ANNUAL_TAGS[fld]
        unit = "shares" if fld.startswith("shares_") else "USD"
        fyv = last.get(fld)
        if ytd_end is None:
            ttm[fld], ttm[fld + "_basis"] = f(fyv), "fy_latest_no_interim_since"
            continue
        if fld == "rev":
            cands = []
            for t in tags:
                a = pick_duration([t], unit, ytd_end, kind="ytd", start=ytd_start)[0]
                b = pick_duration([t], unit, ytd_end - pd.Timedelta(days=364), kind="ytd",
                                  start=ytd_start - pd.Timedelta(days=364))[0]
                if isnum(a) and isnum(b):
                    cands.append((a, b))
            if cands and isnum(fyv):
                a, b = max(cands, key=lambda x: x[0])
                ttm[fld], ttm[fld + "_basis"] = fyv + a - b, "fy_plus_ytd_minus_prior_ytd"
            else:
                ttm[fld], ttm[fld + "_basis"] = f(fyv), "fy_annual_ytd_missing"
            continue
        a = pick_duration(tags, unit, ytd_end, kind="ytd", start=ytd_start)[0]
        if fld.startswith("shares_"):
            ttm[fld], ttm[fld + "_basis"] = (a, "ytd_weighted") if isnum(a) else (f(fyv), "fy")
            continue
        b = pick_duration(tags, unit, ytd_end - pd.Timedelta(days=364), kind="ytd",
                          start=ytd_start - pd.Timedelta(days=364))[0]
        if isnum(fyv) and isnum(a) and isnum(b):
            ttm[fld], ttm[fld + "_basis"] = fyv + a - b, "fy_plus_ytd_minus_prior_ytd"
        elif isnum(fyv) and not isnum(a) and not isnum(b):
            # the tag is not reported in the interims: a zero one-off is a zero, a cash line is annual
            ttm[fld], ttm[fld + "_basis"] = f(fyv), "fy_annual_ytd_untagged"
        else:
            ttm[fld], ttm[fld + "_basis"] = f(fyv), "fy_annual_ytd_incomplete"
    # EBIT TTM follows the annual basis rule
    eb = last.get("ebit_basis")
    if eb == "reported":
        pass
    elif isinstance(eb, str) and eb.startswith("components:rev_minus_costs"):
        ttm["ebit"] = ttm["rev"] - ttm["costs_and_expenses"] if isnum(ttm.get("costs_and_expenses")) else f(last["ebit"])
    elif isinstance(eb, str) and eb.startswith("components:gp_minus"):
        ttm["ebit"] = ttm["gp"] - ttm["opex"] if isnum(ttm.get("gp")) and isnum(ttm.get("opex")) else f(last["ebit"])
    else:
        ttm["ebit"] = f(last["ebit"])
    ni_ttm, ni_ttm_src = ni_choice(ttm.get("ni_parent"), ttm.get("ni_common") if isnum(last.get("ni_common")) else NAN,
                                   ttm.get("ni_pl"), ttm.get("ni_nci"), lat["bs"].get("nci"))
    lat["rev_ttm"], lat["rev_ttm_basis"] = ttm["rev"], ttm["rev_basis"]
    lat["ebit_ttm"], lat["ebit_ttm_basis"] = ttm["ebit"], ttm.get("ebit_basis", "derived")
    nb_key = "ni_common_basis" if "AvailableToCommon" in ni_ttm_src else ("ni_pl_basis" if "ProfitLoss" in ni_ttm_src else "ni_parent_basis")
    lat["ni_ttm"], lat["ni_ttm_basis"], lat["ni_ttm_source"] = ni_ttm, ttm.get(nb_key, ttm["ni_parent_basis"]), ni_ttm_src
    lat["ocf_ttm"], lat["ocf_ttm_basis"] = ttm["ocf"], ttm["ocf_basis"]
    for k in ("sbc", "pbt", "int_exp", "dta_release", "capex_ppe", "re_da", "gain_sale_re", "da_tag", "dep",
              "amort_acq") + tuple(ONEOFF_FIELDS):
        lat[k + "_ttm"] = ttm.get(k, NAN)
        lat[k + "_ttm_basis"] = ttm.get(k + "_basis", "missing")
    lat["oneoff_ttm_known"] = ytd_end is not None
    lat["ttm_detail"] = {k: v for k, v in ttm.items() if k.endswith("_basis")}
    # shares: the latest cover-page count (non-dimensional), else balance-sheet shares, else weighted
    dei_rows = dei.get("EntityCommonStockSharesOutstanding", {}).get("units", {}).get("shares", [])
    lat["dei_shares"], lat["dei_shares_date"], lat["dei_n_values"] = NAN, None, 0
    if dei_rows:
        latest_accn = max(dei_rows, key=lambda r: r["filed"])["accn"]
        same = [r for r in dei_rows if r["accn"] == latest_accn]
        end = max(r["end"] for r in same)
        vals = sorted({f(r["val"]) for r in same if r["end"] == end})     # identical duplicates counted once
        lat["dei_shares"] = sum(vals)
        lat["dei_shares_date"] = end
        lat["dei_n_values"] = len(vals)
    lat["dei_age"] = (RUN_DATE - pd.Timestamp(lat["dei_shares_date"])).days if lat["dei_shares_date"] else NAN
    lat["dei_stale"] = False
    lat["shares_basic_ttm"] = ttm.get("shares_basic", NAN)
    lat["shares_diluted_ttm"] = ttm.get("shares_diluted", NAN)
    # filed dates of annual facts, for the point-in-time own-history percentile
    filed = {}
    for r in rows("NetIncomeLoss") + rows("OperatingIncomeLoss"):
        if r.get("form") in FORMS_K and "start" in r:
            e = pd.Timestamp(r["end"])
            if 340 <= (e - pd.Timestamp(r["start"])).days <= 390:
                filed[e] = min(filed.get(e, r["filed"]), r["filed"])
    lat["fy_filed"] = filed
    return ann, lat


def x7_row(r: dict) -> str:
    """X7 identities on one annual row (same tests and tolerances as us_panel_build.py)."""
    fails = []
    ta, tle = f(r.get("ta")), f(r.get("tle"))
    if isnum(ta) and isnum(tle) and abs(ta - tle) > 0.01 * abs(ta):
        fails.append("bs_le")
    tl, en = f(r.get("tl")), f(r.get("e_nci"))
    if isnum(ta) and isnum(tl) and isnum(en) and not r.get("tl_derived"):
        side = tl + en + nz(r.get("temp_equity")) + nz(r.get("redeemable_nci"))
        if abs(ta - side) > 0.01 * abs(ta):
            fails.append("bs_sum")
    flows = [f(r.get(k)) for k in ("ocf", "icf", "fincf")]
    dc = f(r.get("d_cash"))
    if all(isnum(x) for x in flows) and isnum(dc):
        tot = sum(flows) + nz(r.get("fx_cash"))
        scale = sum(abs(x) for x in flows) + abs(nz(r.get("fx_cash")))
        if abs(tot - dc) > 0.01 * scale:
            fails.append("cf_foot")
    # the EPS identity is on NI to common where tagged (spec X7), whichever NI the screen uses
    ni = f(r.get("ni_common")) if isnum(f(r.get("ni_common"))) else f(r.get("ni"))
    eps, sh = f(r.get("eps_basic")), f(r.get("shares_basic"))
    if isnum(ni) and isnum(eps) and isnum(sh) and abs(eps) >= 0.10 and sh > 0:
        ratio = (ni / eps) / sh
        if not 0.9 <= ratio <= 1.1:
            fails.append("eps")
    gp, eb, rv = f(r.get("gp")), f(r.get("ebit")), f(r.get("rev"))
    if r.get("ebit_basis") == "reported" and isnum(gp) and isnum(eb) and eb > gp + 0.005 * abs(nz(rv)):
        fails.append("ebit_gt_gp")
    return ";".join(fails)


# ------------------------------------------------------------------------------------------ X8 split normalisation


SIMPLE_RATIOS = [2, 3, 4, 5, 6, 7, 8, 10, 12, 15, 20, 25, 30, 40, 50, 100, 1000]


def split_normalise(shares: list[float]):
    """X8: a year-on-year jump above 1.8x or below 0.55x is a split signature when it lies within 12% of a
    simple ratio (2, 3, 4, 5, 10, 20 ... or the reverse; 1000 is a thousands-scale tagging error): the
    12% band leaves room for the year's own buybacks or issuance, which stay in the series. Earlier
    years are rescaled to the latest basis by the simple ratio. Any other jump leaves the per-share
    metrics quarantined (`x8_split_suspect`). Returns (normalised list, events, suspect flag)."""
    s = [f(x) for x in shares]
    out = s[:]
    events, suspect = [], False
    for i in range(len(s) - 1, 0, -1):
        # the previous year WITH a value: a missing year between two counts must not hide a split
        # (verification US-7: UHAL.B, FY2022 untagged around the 2022 bonus issue)
        prev = [j for j in range(i - 1, -1, -1) if isnum(out[j]) and out[j] > 0]
        if not prev:
            continue
        a, b = out[prev[0]], out[i]
        if not (isnum(a) and isnum(b)) or a <= 0 or b <= 0:
            continue
        q = b / a
        if 0.55 <= q <= 1.8:
            continue
        best = None
        for rr in SIMPLE_RATIOS:
            for cand in (rr, 1.0 / rr):
                dev = abs(q / cand - 1)
                if dev <= 0.12 and (best is None or dev < best[1]):
                    best = (cand, dev)
        if best is None:
            suspect = True
            events.append(f"jump_{q:.3f}_unresolved")
            continue
        for j in range(0, i):
            if isnum(out[j]):
                out[j] = out[j] * best[0]
        events.append(f"split_{best[0]:.4g}")
    return out, events, suspect


# ------------------------------------------------------------------------------------------ the measurement


def measure(cik: int, ann: pd.DataFrame, lat: dict, mk: dict, route: str, sic) -> dict:
    """Section 2.3 metrics on the section 2.2 window. Returns a flat dict of metrics, flags and series."""
    m = {"cik": cik, "stage": lat.get("stage")}
    flags = set()
    latest_fy = int(ann["fy"].max())
    W = ann[(ann["fy"] >= latest_fy - 9)].copy().reset_index(drop=True)
    has = W[["rev", "ebit", "ni"]].notna().any(axis=1)
    W = W[has].reset_index(drop=True)
    n = len(W)
    m["latest_fy"], m["latest_fy_end"], m["n_years"] = latest_fy, ann["fy_end"].max(), n
    m["fy_list"] = ",".join(str(int(x)) for x in W["fy"])
    if n == 0:
        m["flags"] = flags
        return m
    yrs = list(W["fy"].astype(int))
    # history (X4)
    need = set(range(2020, latest_fy + 1))
    m["x4_history"] = PASS if (need.issubset(set(yrs)) and latest_fy >= 2022) else FAIL
    m["days_since_fy"] = (RUN_DATE - pd.Timestamp(m["latest_fy_end"])).days
    col = lambda c: [f(x) for x in W[c]] if c in W else [NAN] * n  # noqa: E731
    rev, ebit, ni, pbt = col("rev"), col("ebit"), col("ni"), col("pbt")
    nib = [str(x) for x in W["ni_basis"]] if "ni_basis" in W else []
    if any("common_above_ni" in x for x in nib) or "common_above_ni" in str(lat.get("ni_ttm_source")):
        flags.add("ni_common_above_ni_not_used")
    if any("ProfitLoss" in x for x in nib) or "ProfitLoss" in str(lat.get("ni_ttm_source")):
        flags.add("ni_from_profitloss_no_nci")
    ebit_basis = list(W["ebit_basis"]) if "ebit_basis" in W else ["missing"] * n
    m["ebit_proxy_years"] = sum(1 for b in ebit_basis if b == "proxy_pbt_plus_intexp")
    m["ebit_components_years"] = sum(1 for b in ebit_basis if isinstance(b, str) and b.startswith("components"))
    if m["ebit_proxy_years"]:
        flags.add("ebit_proxy")
    if m["ebit_components_years"]:
        flags.add("ebit_from_components")
    # one-offs (sign-aware): impairments and restructuring added back, disposal and litigation gains removed
    adj, endo = [], False
    for i in range(n):
        r = W.iloc[i]
        imp = max(nz(r.get("gw_impair")) + nz(r.get("int_impair")), nz(r.get("asset_impair")))
        a = imp + nz(r.get("restructuring")) - nz(r.get("gain_disp_assets")) - nz(r.get("gain_disp_business")) \
            - nz(r.get("litigation_gain")) + nz(r.get("litigation_charge"))
        adj.append(a)
        if isnum(ebit[i]) and imp > 0.05 * max(abs(ebit[i]), 1.0):
            endo = True
    restr_years = sum(1 for i in range(n) if nz(W.iloc[i].get("restructuring")) > 0)
    if restr_years >= 3:
        endo = True
    ebit_adj = [ebit[i] + adj[i] if isnum(ebit[i]) else NAN for i in range(n)]
    if endo:
        flags.add("endogenous_addback")
    # net income normalised
    ni_norm, taxone = [], False
    for i in range(n):
        r = W.iloc[i]
        if not isnum(ni[i]):
            ni_norm.append(NAN)
            continue
        dta = f(r.get("dta_release"))
        dta_hit = isnum(dta) and dta < 0 and abs(dta) > 0.05 * max(abs(ni[i]), 1.0)
        # spec 2.3: NI > PBT, or NI > EBIT, or a DTA release, whatever the sign of NI (verification S-US-8: loss years
        # with a tax benefit are normalised too)
        if (isnum(pbt[i]) and ni[i] > pbt[i]) or (isnum(ebit[i]) and ni[i] > ebit[i]) or dta_hit:
            if isnum(pbt[i]):
                ni_norm.append((pbt[i] + adj[i]) * (1 - TAX))
            else:
                ni_norm.append(NAN)
            if i == n - 1:
                taxone = True
        else:
            ni_norm.append(ni[i] + adj[i] * (1 - TAX))
    if taxone:
        flags.add("tax_oneoff")
    # margins
    marg = [ebit_adj[i] / rev[i] if isnum(ebit_adj[i]) and isnum(rev[i]) and rev[i] > 0 else NAN for i in range(n)]
    mv = [x for x in marg if isnum(x)]
    m["op_margin_med"], m["op_margin_min"], m["op_margin_sd"] = med(mv), (min(mv) if mv else NAN), pstdev(mv)
    m["op_margin_latest"] = marg[-1]
    m["margin_cv"] = m["op_margin_sd"] / m["op_margin_med"] if isnum(m["op_margin_med"]) and m["op_margin_med"] > 0 and isnum(m["op_margin_sd"]) else NAN
    m["cyclical"] = bool((isnum(m["margin_cv"]) and m["margin_cv"] > 0.5) or any(isnum(x) and x <= 0 for x in ebit_adj)
                         or not isnum(m["margin_cv"]))
    gpm = [f(W.iloc[i].get("gp")) / rev[i] if isnum(f(W.iloc[i].get("gp"))) and isnum(rev[i]) and rev[i] > 0 else NAN for i in range(n)]
    gv = [x for x in gpm if isnum(x)]
    m["gp_years"] = len(gv)
    m["gm_sd_pts"] = pstdev(gv) * 100 if len(gv) >= 2 else NAN
    # verification US-3: a revenue fall of more than half in one year (a divestiture whose earlier years were not
    # restated, a spin-off, a collapse) breaks the window: earlier years do not describe the business that remains
    m["history_break"] = history_break_text(rev, yrs)
    if m["history_break"]:
        flags.add("history_break")
    # TTM
    basis_annual = False
    rev_ttm = f(lat.get("rev_ttm"))
    if not isnum(rev_ttm):
        rev_ttm, basis_annual = rev[-1], True
    # a TTM equal to the latest FY because no interim has been filed since is a true TTM; a TTM that
    # could not be built although interims exist falls back to the FY and carries `annual_basis`
    if lat.get("rev_ttm_basis") in ("fy_annual_ytd_missing", "fy_annual_ytd_incomplete"):
        basis_annual = True
    ebit_ttm = f(lat.get("ebit_ttm"))
    if lat.get("stage") == 1 and ebit_basis[-1] != "reported":
        ebit_ttm = NAN
    if not isnum(ebit_ttm):
        ebit_ttm, basis_annual = ebit[-1], True
    # TTM one-offs: stage 2 has year-to-date one-off facts; stage 1 uses the FY figure only on an annual basis
    if lat.get("oneoff_ttm_known"):
        r = {k: lat.get(k + "_ttm") for k in ONEOFF_FIELDS}
        imp = max(nz(r["gw_impair"]) + nz(r["int_impair"]), nz(r["asset_impair"]))
        adj_ttm = imp + nz(r["restructuring"]) - nz(r["gain_disp_assets"]) - nz(r["gain_disp_business"]) \
            - nz(r["litigation_gain"]) + nz(r["litigation_charge"])
    elif lat.get("ebit_ttm_basis") in (None, "missing", "latest_fy_annual") or basis_annual:
        adj_ttm = adj[-1]
    else:
        adj_ttm = 0.0
        if abs(adj[-1]) > 0:
            flags.add("ttm_oneoffs_unadjusted")
    ebit_adj_ttm = ebit_ttm + adj_ttm if isnum(ebit_ttm) else NAN
    ni_ttm = f(lat.get("ni_ttm"))
    if not isnum(ni_ttm) or (lat.get("stage") == 1 and "suspect" in str(W.iloc[-1].get("ni_basis"))):
        ni_ttm, basis_annual = ni[-1], True
    if taxone and lat.get("stage") == 1:
        ni_norm_ttm = ni_norm[-1]
    else:
        pbt_t, nit = f(lat.get("pbt_ttm")), ni_ttm
        dta_t = f(lat.get("dta_release_ttm"))
        if lat.get("stage") == 2 and isnum(nit) and isnum(pbt_t) and ((nit > pbt_t) or (isnum(ebit_ttm) and nit > ebit_ttm)
                                                                         or (isnum(dta_t) and dta_t < 0 and abs(dta_t) > 0.05 * max(abs(nit), 1))):
            ni_norm_ttm = (pbt_t + adj_ttm) * (1 - TAX)
            flags.add("tax_oneoff")
        else:
            ni_norm_ttm = nit + adj_ttm * (1 - TAX) if isnum(nit) else NAN
    ocf_ttm = f(lat.get("ocf_ttm"))
    if not isnum(ocf_ttm):
        ocf_ttm = col("ocf")[-1]
    if basis_annual:
        flags.add("annual_basis")
    m.update(rev_ttm=rev_ttm, ebit_ttm=ebit_ttm, ebit_adj_ttm=ebit_adj_ttm, ni_ttm=ni_ttm, ni_norm_ttm=ni_norm_ttm,
             ocf_ttm=ocf_ttm, adj_ttm=adj_ttm, ttm_end=lat.get("ttm_end") or lat.get("ebit_ttm_end") or lat.get("rev_ttm_end"))
    # normalised EBIT (library d2; the cyclical rule as spec 2.3 defines it: population sd, any EBIT_adj <= 0)
    idx = [i for i in range(n) if isnum(ebit_adj[i]) and isnum(rev[i]) and rev[i] > 0]
    m["ebit_norm"] = NAN
    if len(idx) >= 3 and isnum(rev_ttm):
        ne = cv.normalised_ebit(rev_ttm, [ebit_adj[i] for i in idx], [rev[i] for i in idx], force_cyclical=m["cyclical"])
        m["ebit_norm"] = ne.ebit_norm
        m["m_norm"] = ne.m_norm
        m["lib_is_cyclical"] = cv.is_cyclical(ne.detail["margins"])
    m["ebit_rank"] = min(ebit_adj_ttm, m["ebit_norm"]) if isnum(ebit_adj_ttm) and isnum(m["ebit_norm"]) else NAN
    if isnum(m["ebit_norm"]) and m["ebit_norm"] > 0 and isnum(ebit_adj_ttm):
        if abs(ebit_ttm - ebit_adj_ttm) > 0.10 * m["ebit_norm"]:
            flags.add("oneoff_ttm")
        if ebit_adj_ttm < 0.7 * m["ebit_norm"]:
            flags.add("ttm_below_norm")
        if ebit_adj_ttm > 1.5 * m["ebit_norm"]:
            flags.add("ttm_above_norm")
    if n >= 5 and isnum(m["op_margin_med"]) and m["op_margin_med"] > 0:
        last3 = [x for x in marg[-3:] if isnum(x)]
        rises = sum(1 for i in range(n - 5, n - 1) if isnum(marg[i]) and isnum(marg[i + 1]) and marg[i + 1] > marg[i])
        if last3 and mean(last3) > 1.3 * m["op_margin_med"] and rises >= 4:
            flags.add("margin_expansion")
    # cash earnings
    prior = ann[ann["fy"] == yrs[0] - 1]
    prior_rev = prior["rev"].iloc[0] if len(prior) else NAN
    ocf, capex, sbc = col("ocf"), [abs(x) if isnum(x) else NAN for x in col("capex")], col("sbc")
    da, dep, amort = col("da"), col("dep"), col("amort_acq")
    netppe = col("netppe")
    if any(not isnum(x) for x in sbc) and any(isnum(x) for x in ocf):
        flags.add("sbc_zero_assumed_some_years")
    sbc0 = [nz(x) for x in sbc]
    floor = []
    for i in range(n):
        if isnum(dep[i]):
            floor.append(dep[i])
        elif isnum(da[i]):
            floor.append(da[i] - nz(amort[i]) if isnum(amort[i]) else da[i])
        else:
            floor.append(NAN)
    maint, gcc = [], False
    for i in range(n):
        if not isnum(capex[i]):
            maint.append(NAN)
            continue
        lo = max(0, i - 4)
        ratios = [netppe[j] / rev[j] for j in range(lo, i + 1) if isnum(netppe[j]) and isnum(rev[j]) and rev[j] > 0]
        prev_rev = rev[i - 1] if i > 0 else f(prior_rev)
        if ratios and isnum(floor[i]) and isnum(rev[i]):
            d_rev = rev[i] - prev_rev if isnum(prev_rev) else 0.0      # first year with no prior: no growth credited
            maint.append(cv.maintenance_capex(capex[i], floor[i], mean(ratios), d_rev))
        else:
            maint.append(capex[i])
            gcc = True
    if gcc:
        flags.add("growth_capex_charged")
    oe = [cv.owner_earnings_cash(ocf[i], sbc0[i], maint[i]) if isnum(ocf[i]) and isnum(maint[i]) else NAN for i in range(n)]
    fcf = [ocf[i] - capex[i] - sbc0[i] if isnum(ocf[i]) and isnum(capex[i]) else NAN for i in range(n)]
    # verification S-US-4: the L1.4 rescue counterfactual. In each year where full capex was charged, charge only the
    # depreciation floor (capped at capex), or nothing where no floor exists (the most lenient reading); other years
    # keep the screen's maintenance capex. A name that fails even so does not fail "only under growth_capex_charged".
    oe_df = []
    for i in range(n):
        if not (isnum(ocf[i]) and isnum(maint[i])):
            oe_df.append(NAN)
            continue
        full = isnum(capex[i]) and maint[i] == capex[i]
        mc = (min(capex[i], floor[i]) if isnum(floor[i]) else 0.0) if full else maint[i]
        oe_df.append(ocf[i] - sbc0[i] - mc)
    pos_ni = sum(x for x in ni if isnum(x) and x > 0)
    m["oe_years_pos_depfloor"] = sum(1 for x in oe_df if isnum(x) and x > 0)
    m["oe_conversion_depfloor"] = sum(oe_df) / pos_ni if pos_ni > 0 and all(isnum(x) for x in oe_df) else NAN
    m["oe_years_pos"] = sum(1 for x in oe if isnum(x) and x > 0)
    m["oe_missing_years"] = sum(1 for x in oe if not isnum(x))
    m["oe_conversion"] = sum(x for x in oe if isnum(x)) / pos_ni if pos_ni > 0 and m["oe_missing_years"] == 0 else NAN
    fv = [x for x in fcf if isnum(x)]
    m["fcf_avg_w"] = mean(fv) if len(fv) >= 3 else NAN
    m["fcf_avg5"] = mean(fcf[-5:]) if len([x for x in fcf[-5:] if isnum(x)]) >= 3 else NAN
    m["fcf_sum5"] = sum(x for x in fcf[-5:] if isnum(x)) if len([x for x in fcf[-5:] if isnum(x)]) >= 3 else NAN
    acq = [nz(x) for x in col("acq")]
    socf = sum(x for x in ocf if isnum(x))
    m["acq_intensity"] = sum(acq) / socf if socf > 0 else NAN
    if isnum(m["acq_intensity"]) and m["acq_intensity"] > 0.5:
        flags.add("acquirer")
    m["fcf_post_acq"] = sum(fcf[i] - acq[i] for i in range(n) if isnum(fcf[i])) if fv else NAN
    ta_l = f(lat["bs"].get("ta"))
    m["accruals"] = (ni_ttm - ocf_ttm) / ta_l if isnum(ni_ttm) and isnum(ocf_ttm) and isnum(ta_l) and ta_l > 0 else NAN
    m["maint_capex_last3"] = mean(maint[-3:])
    m["dep_last3"] = mean(floor[-3:])
    m["amort_last"] = nz(amort[-1])
    m["oe_last3"] = mean(oe[-3:])
    # growth and dilution, with X8 split normalisation
    sh_raw = col("shares_basic")
    eps_b = col("eps_basic")
    implied = 0
    for i in range(n):
        if not isnum(sh_raw[i]) and isnum(ni[i]) and isnum(eps_b[i]) and abs(eps_b[i]) >= 0.10:
            sh_raw[i] = ni[i] / eps_b[i] if ni[i] / eps_b[i] > 0 else NAN
            implied += 1
    if implied:
        flags.add("shares_implied_from_eps")
    sh, events, suspect = split_normalise(sh_raw)
    m["x8_events"] = ";".join(events)
    m["x8_split_suspect"] = suspect
    if suspect:
        flags.add("x8_split_suspect")
    if events and not suspect:
        flags.add("split_normalised")
    span = lambda i, j: (pd.Timestamp(W["fy_end"].iloc[j]) - pd.Timestamp(W["fy_end"].iloc[i])).days / 365.25  # noqa: E731
    m["rev_cagr"] = cagr(rev[0], rev[-1], span(0, n - 1)) if n >= 2 else NAN
    m["rev_cagr_5"] = cagr(rev[-6], rev[-1], span(n - 6, n - 1)) if n >= 6 else NAN
    si = [i for i in range(n) if isnum(sh[i]) and sh[i] > 0]
    m["shares_cagr"] = cagr(sh[si[0]], sh[si[-1]], span(si[0], si[-1])) if len(si) >= 2 and not suspect else NAN
    m["rev_ps_cagr"] = (1 + m["rev_cagr"]) / (1 + m["shares_cagr"]) - 1 if isnum(m["rev_cagr"]) and isnum(m["shares_cagr"]) else NAN
    eps_n = [ni_norm[i] / sh[i] if isnum(ni_norm[i]) and isnum(sh[i]) and sh[i] > 0 else NAN for i in range(n)]
    m["eps_cagr_3yavg"], m["eps_growth_sign"] = NAN, NAN
    if n >= 6 and not suspect:
        a, b = mean(eps_n[:3]), mean(eps_n[-3:])
        if len([x for x in eps_n[:3] if isnum(x)]) == 3 and len([x for x in eps_n[-3:] if isnum(x)]) == 3:
            m["eps_growth_sign"] = 1.0 if b >= a else -1.0
            m["eps_cagr_3yavg"] = cagr(a, b, n - 3)
    so = col("shares_out_bs")
    so_n, _, so_susp = split_normalise(so)
    m["shares_chg_5"] = so_n[-1] / so_n[-6] - 1 if n >= 6 and isnum(so_n[-1]) and isnum(so_n[-6]) and so_n[-6] > 0 and not so_susp else NAN
    m["shares_chg_5_basis"] = "CommonStockSharesOutstanding_at_FY_end"
    if not isnum(m["shares_chg_5"]) and n >= 6 and isnum(sh[-1]) and isnum(sh[-6]) and sh[-6] > 0 and not suspect:
        m["shares_chg_5"], m["shares_chg_5_basis"] = sh[-1] / sh[-6] - 1, "weighted_basic"
    m["shares_chg_3"] = sh[-1] / sh[-4] - 1 if n >= 4 and isnum(sh[-1]) and isnum(sh[-4]) and sh[-4] > 0 and not suspect else NAN
    bb = [nz(x) for x in col("buyback")[-5:]]
    po = [nz(x) for x in col("proceeds_opt")[-5:]]
    m["net_buyback_5"] = sum(bb) - sum(po)
    # dei latest-FY jump (X3 flag)
    if n >= 2 and isnum(sh[-1]) and isnum(sh[-2]) and sh[-2] > 0 and sh[-1] / sh[-2] - 1 > 0.10 and nz(W.iloc[-1].get("shares_issued_acq")) == 0:
        flags.add("x3_latest_fy_jump")
    # returns on capital
    C, D, E_nci = col("c"), col("d"), col("e_nci")
    gw, it, ca, cl, std = col("gw"), col("intang"), col("ca"), col("cl"), col("st_debt")
    roic_t, roic_i, rotc, ic_l, capneg = [], [], [], [], 0
    for i in range(n):
        if not (isnum(D[i]) and isnum(E_nci[i]) and isnum(C[i]) and isnum(ebit_adj[i])):
            roic_t.append(NAN), roic_i.append(NAN), rotc.append(NAN), ic_l.append(NAN)
            continue
        opc = rev[i] - ebit[i] if isnum(rev[i]) and isnum(ebit[i]) else NAN
        exc = cv.excess_cash(C[i], opc) if isnum(opc) else max(C[i], 0.0)
        ic = D[i] + E_nci[i] - exc
        ic_l.append(ic)
        tang = ic - nz(gw[i]) - nz(it[i])
        if tang <= 0:
            if ebit_adj[i] > 0:
                roic_t.append(math.inf)
                capneg += 1
            else:
                roic_t.append(-math.inf)
        else:
            roic_t.append(ebit_adj[i] / tang)
        roic_i.append(ebit_adj[i] / ic if ic > 0 else NAN)
        if isnum(ca[i]) and isnum(cl[i]) and isnum(netppe[i]):
            nwc = max(0.0, (ca[i] - C[i]) - (cl[i] - nz(std[i])))
            base = nwc + netppe[i]
            rotc.append(ebit_adj[i] / base if base > 0 else (math.inf if ebit_adj[i] > 0 else NAN))
        else:
            rotc.append(NAN)
    rt = [x for x in roic_t if isnum(x) or (isinstance(x, float) and math.isinf(x))]
    m["roic_years"] = len(rt)
    if capneg:
        flags.add("capital_negative")
    if m["roic_years"] >= n - 1 and rt:
        m["roic_tang_med"], m["roic_tang_min"] = statistics.median(rt), min(rt)
    else:
        m["roic_tang_med"], m["roic_tang_min"] = NAN, NAN
    m["roic_incl_med"] = med(roic_i)
    if isnum(m["roic_tang_med"]) and isnum(m["roic_incl_med"]) and m["roic_incl_med"] > 0 and m["roic_tang_med"] > 2 * m["roic_incl_med"]:
        flags.add("acquired_returns")
    rv = [x for x in rotc if isnum(x) or (isinstance(x, float) and math.isinf(x))]
    m["rotc_med"] = statistics.median(rv) if len(rv) >= n - 1 and rv else NAN
    m["rotc_min"] = min(rv) if len(rv) >= n - 1 and rv else NAN
    m["roe_med"] = med([ni_norm[i] / f(W.iloc[i].get("e")) for i in range(n) if isnum(ni_norm[i]) and isnum(f(W.iloc[i].get("e"))) and f(W.iloc[i].get("e")) > 0])
    # reinvestment returns: dEBIT_adj / d invested capital over W
    m["reinv_return"] = NAN
    if n >= 4:
        a_e, b_e = mean(ebit_adj[:2]), mean(ebit_adj[-2:])
        a_i, b_i = mean(ic_l[:2]), mean(ic_l[-2:])
        if isnum(a_e) and isnum(b_e) and isnum(a_i) and isnum(b_i):
            d_ic = b_i - a_i
            if d_ic > 0:
                m["reinv_return"] = (b_e - a_e) / d_ic
            elif b_e > a_e:
                m["reinv_return"] = math.inf
        sum_nopat = sum(x * (1 - TAX) for x in ebit_adj if isnum(x))
        m["reinv_rate"] = (b_i - a_i) / sum_nopat if isnum(a_i) and isnum(b_i) and sum_nopat > 0 else NAN
    # pre-problem record (L6): W excluding the last two FYs
    if n >= 7:
        pre = list(range(0, n - 2))
        pr = [roic_t[i] for i in pre if isnum(roic_t[i]) or (isinstance(roic_t[i], float) and math.isinf(roic_t[i]))]
        m["pre_roic_med"] = statistics.median(pr) if len(pr) >= len(pre) - 1 and pr else NAN
        m["pre_ebit_pos"] = all(isnum(ebit_adj[i]) and (ebit_adj[i] > 0 or yrs[i] == 2020) for i in pre)
        pidx = [i for i in pre if isnum(ebit_adj[i]) and isnum(rev[i]) and rev[i] > 0]
        if len(pidx) >= 3:
            pn = cv.normalised_ebit(rev[pidx[-1]], [ebit_adj[i] for i in pidx], [rev[i] for i in pidx])
            m["pre_ebit_norm"] = pn.ebit_norm
        else:
            m["pre_ebit_norm"] = NAN
        m["pre_ebit_avg"] = mean([ebit_adj[i] for i in pre])
    # latest balance sheet
    b = lat["bs"]
    Cl, Dl, OL = f(b.get("c")), f(b.get("d")), f(b.get("oplease"))
    m["bs_date"] = lat.get("bs_date")
    m["d_basis"] = b.get("d_basis")
    if str(b.get("d_basis")).startswith("fallback_tags"):
        flags.add("debt_fallback_lower_bound")
    if isnum(f(lat.get("bs_age"))) and f(lat.get("bs_age")) > 275:
        flags.add("bs_older_than_9_months")       # verification US-4 (CTRM: 31.12.2025 balance sheet)
    # verification US-1: an operating company whose equity is under 10% of assets [I] carries a bank, insurer or
    # captive-finance balance sheet; that cash is not free, so no cash is credited in EV, net debt or the bridge (AMP)
    en0, ta0 = f(b.get("e_nci")), f(b.get("ta"))
    m["cash_reported"] = Cl
    if route in ("general", "fee_fin") and isnum(en0) and isnum(ta0) and ta0 > 0 and 0 < en0 < 0.10 * ta0 and isnum(Cl):
        Cl = 0.0
        flags.add("fin_subsidiary_cash_not_credited")
    m["c"], m["d"], m["oplease"] = Cl, Dl, OL
    m["d_lease"] = Dl + nz(OL) if isnum(Dl) else NAN
    m["net_debt"] = m["d_lease"] - Cl if isnum(m["d_lease"]) and isnum(Cl) else NAN
    m["ebit_avg5"] = mean(ebit_adj[-5:]) if len([x for x in ebit_adj[-5:] if isnum(x)]) >= 3 else NAN
    m["nd_to_ebit5"] = m["net_debt"] / m["ebit_avg5"] if isnum(m["net_debt"]) and isnum(m["ebit_avg5"]) and m["ebit_avg5"] > 0 else NAN
    ie = f(lat.get("int_exp_ttm")) if isnum(f(lat.get("int_exp_ttm"))) else col("int_exp")[-1]
    m["int_exp"] = ie
    m["debt_free_or_net_cash"] = bool(isnum(Dl) and (Dl == 0 or (isnum(m["net_debt"]) and m["net_debt"] <= 0 and isnum(m["ebit_avg5"]) and Dl <= 0.5 * m["ebit_avg5"])))
    m["interest_cover"] = ebit_adj_ttm / abs(ie) if isnum(ie) and ie != 0 and isnum(ebit_adj_ttm) else NAN
    m["int_exp_missing"] = bool(isnum(Dl) and Dl > 0 and not isnum(ie))
    # verification US-1: no debt fact at all while interest is paid: the zero is not a measurement (fail closed)
    m["interest_without_debt_fact"] = bool(b.get("d_basis") == "no_debt_tag_zero" and isnum(ie) and
                                           abs(ie) > 0.01 * max(abs(nz(ebit_adj_ttm)), 1.0))
    if m["interest_without_debt_fact"]:
        flags.add("interest_without_debt_fact")
    ca_l, cl_l, tl_l, e_l = f(b.get("ca")), f(b.get("cl")), f(b.get("tl")), f(b.get("e"))
    m["current_ratio"] = ca_l / cl_l if isnum(ca_l) and isnum(cl_l) and cl_l > 0 else NAN
    dr = f(b.get("defrev_cur"))
    m["ca_to_cl_ex_defrev"] = ca_l / (cl_l - nz(dr)) if isnum(ca_l) and isnum(cl_l) and cl_l - nz(dr) > 0 else NAN
    m["eq_to_assets"] = f(b.get("e_nci")) / ta_l if isnum(f(b.get("e_nci"))) and isnum(ta_l) and ta_l > 0 else NAN
    pref = nz(b.get("pref"))
    if b.get("pref_zero_assumed"):
        flags.add("pref_zero_assumed")
    m["ncav"] = cv.ncav(ca_l, tl_l, pref) if isnum(ca_l) and isnum(tl_l) else NAN
    rc, inv_, pp = f(b.get("recv")), f(b.get("inv")), f(b.get("prepaid"))
    m["dempster"] = cv.dempster_value(Cl, nz(rc), nz(inv_), nz(pp), 0.0, tl_l, pref) if isnum(Cl) and isnum(tl_l) else NAN
    m["nwc"] = ca_l - cl_l if isnum(ca_l) and isnum(cl_l) else NAN
    m["tbv"] = cv.tangible_book(e_l, nz(b.get("gw")), nz(b.get("intang"))) if isnum(e_l) else NAN
    m["e"], m["e_nci"], m["nci"], m["pref"], m["pension"] = e_l, f(b.get("e_nci")), nz(b.get("nci")), pref, nz(b.get("pension"))
    m["ltd_fl"], m["ta"], m["tl"], m["st_debt"] = f(b.get("ltd_fl")), ta_l, tl_l, f(b.get("st_debt"))
    m["eq_inv"] = f(b.get("eq_inv"))
    m["ocf_mean3"] = mean(ocf[-3:])
    m["ni_norm_last5_pos"] = all(isnum(x) and x > 0 for x in ni_norm[-5:]) if n >= 5 else False
    m["ni_norm_pos_3of5"] = sum(1 for x in ni_norm[-5:] if isnum(x) and x > 0) >= 3
    m["ni_norm_mean3"] = mean(ni_norm[-3:]) if len([x for x in ni_norm[-3:] if isnum(x)]) == 3 else NAN
    m["ni_norm_last"] = ni_norm[-1]
    # X10 persistent losses, X2 negative equity
    m["x10"] = bool(isnum(ebit_adj_ttm) and ebit_adj_ttm <= 0 and sum(1 for x in ebit_adj[-3:] if isnum(x) and x <= 0) >= 2)
    en_l = f(b.get("e_nci"))
    m["x2"] = bool(isnum(en_l) and en_l <= 0 and isnum(Dl) and Dl > 0)
    m["neg_equity_distributions"] = False
    if m["x2"]:
        dist = sum(nz(x) for x in col("buyback")) + sum(nz(x) for x in col("div_paid"))
        ok = dist >= abs(en_l) and all(isnum(x) and x > 0 for x in ebit_adj) and \
            isnum(m["interest_cover"]) and m["interest_cover"] >= 8 and isnum(m["nd_to_ebit5"]) and m["nd_to_ebit5"] <= 3.0
        m["neg_equity_distributions"] = bool(ok)
        if ok:
            flags.add("neg_equity_distributions")
    # holdco test (4.8)
    m["holdco"] = False
    if isnum(en_l) and en_l > 0 and nz(b.get("nci")) > 0.25 * en_l:
        m["holdco"], m["holdco_basis"] = True, "nci_gt_25pct_e_nci"
    elif isnum(m["eq_inv"]) and isnum(ta_l) and ta_l > 0 and m["eq_inv"] > 0.30 * ta_l:
        m["holdco"], m["holdco_basis"] = True, "eqinv_gt_30pct_ta"
    else:
        emi = f(W.iloc[-1].get("eq_method_inc"))
        if isnum(emi) and isnum(pbt[-1]) and pbt[-1] > 0 and emi > 0.30 * pbt[-1]:
            m["holdco"], m["holdco_basis"] = True, "equity_income_gt_30pct_pbt"
    # identity failures on the latest FY (X7)
    m["x7_fails"] = str(W.iloc[-1].get("x7_fails") or "") if not pd.isna(W.iloc[-1].get("x7_fails")) else ""
    # bank / insurer / REIT inputs
    E_y, TA_y = col("e"), col("ta")
    m["fin_ni_pos_all"] = n >= 1 and all(isnum(x) and x > 0 for x in ni) and {2020, 2022}.issubset(set(yrs))
    m["fin_roe_med"] = med([ni[i] / E_y[i] for i in range(n) if isnum(ni[i]) and isnum(E_y[i]) and E_y[i] > 0])
    m["fin_roa_med"] = med([ni[i] / TA_y[i] for i in range(n) if isnum(ni[i]) and isnum(TA_y[i]) and TA_y[i] > 0])
    htm_fv, htm_cost = f(b.get("htm_fv")), f(b.get("htm_cost"))
    htm_loss = max(0.0, htm_cost - htm_fv) if isnum(htm_fv) and isnum(htm_cost) else 0.0
    if not (isnum(htm_fv) and isnum(htm_cost)):
        m["htm_zero_assumed"] = True
    m["e_econ"] = e_l - htm_loss * (1 - TAX) if isnum(e_l) else NAN
    m["eq_to_assets_rep"] = e_l / ta_l if isnum(e_l) and isnum(ta_l) and ta_l > 0 else NAN
    m["eq_to_assets_econ"] = m["e_econ"] / ta_l if isnum(m["e_econ"]) and isnum(ta_l) and ta_l > 0 else NAN
    if htm_loss > 0:
        flags.add("aoci_gap")
    rg = col("realized_gains")
    efv = col("eq_sec_fv_gain")
    ni_op = [ni[i] - (nz(efv[i]) + nz(rg[i])) * (1 - TAX) if isnum(ni[i]) else NAN for i in range(n)]
    m["ins_niop_pos_years"] = sum(1 for x in ni_op if isnum(x) and x > 0)
    m["ins_niop_last"] = ni_op[-1]
    m["ins_oproe_med"] = med([ni_op[i] / E_y[i] for i in range(n) if isnum(ni_op[i]) and isnum(E_y[i]) and E_y[i] > 0])
    prem, clm, dac, ouw = col("premiums_earned"), col("policy_claims"), col("dac_amort"), col("other_uw")
    crs = [(clm[i] + nz(dac[i]) + nz(ouw[i])) / prem[i] if isnum(prem[i]) and prem[i] > 0 and isnum(clm[i]) and (isnum(dac[i]) or isnum(ouw[i])) else NAN for i in range(n)]
    m["ins_cr_years"] = sum(1 for x in crs if isnum(x))
    m["ins_cr_below100"] = sum(1 for x in crs if isnum(x) and x < 1.0)
    re_da = f(W.iloc[-1].get("re_da"))
    gsre = f(W.iloc[-1].get("gain_sale_re"))
    # verification S-US-2: FFO_proxy on the TTM (spec 0.2); the latest FY only where no TTM exists, flagged
    ffo_fy = ni[-1] + (re_da if isnum(re_da) else nz(da[-1])) - (gsre if isnum(gsre) else nz(f(W.iloc[-1].get("gain_disp_assets")))) if isnum(ni[-1]) else NAN
    m["ffo_basis"] = "latest_fy"
    m["ffo_proxy"] = ffo_fy
    if lat.get("stage") == 2 and isnum(f(lat.get("ni_ttm"))):
        da_t = f(lat.get("re_da_ttm"))
        if not isnum(da_t):
            da_t = f(lat.get("da_tag_ttm")) if isnum(f(lat.get("da_tag_ttm"))) else (f(lat.get("dep_ttm")) + nz(lat.get("amort_acq_ttm")) if isnum(f(lat.get("dep_ttm"))) else NAN)
        g_t = f(lat.get("gain_sale_re_ttm"))
        g_t = g_t if isnum(g_t) else nz(lat.get("gain_disp_assets_ttm"))
        if isnum(da_t):
            m["ffo_proxy"], m["ffo_basis"] = f(lat["ni_ttm"]) + da_t - g_t, "ttm"
            if any(str(lat.get(k + "_ttm_basis", "")).startswith("fy_annual") for k in ("re_da", "gain_sale_re")):
                m["ffo_basis"] = "ttm_with_annual_components"
    if m["ffo_basis"] == "latest_fy" and route == "asset":
        flags.add("annual_basis")
    capre = [f(W.iloc[-1].get(k)) for k in ("capex_re1", "capex_re2", "capex_re3", "capex_re4")] + [capex[-1]]
    den = rev[-1] if isnum(rev[-1]) and rev[-1] > 0 else f(W.iloc[-1].get("int_div_income"))
    m["reit_capex_to_rev"] = sum(nz(x) for x in capre) / den if any(isnum(x) for x in capre) and isnum(den) and den > 0 else NAN
    # store series for the valuation and the robustness test
    m["_series"] = {"fy": yrs, "rev": rev, "ebit_adj": ebit_adj, "ni_norm": ni_norm, "ni": ni, "oe": oe, "fcf": fcf,
                    "roic_tang": roic_t, "margin": marg, "ebit_basis": ebit_basis, "ic": ic_l, "shares": sh}
    m["flags"] = flags
    return m


# ------------------------------------------------------------------------------------------ prices and market value


def market_value(m: dict, lat: dict, u: pd.Series, class_prices: dict) -> None:
    """MCap = shares x the dated price, with the basis stated (spec 2.1 MCap; X15 test against Nasdaq)."""
    price, pdate = f(u["last_sale"]), u["price_date"]
    m["price"], m["price_date"] = price, pdate
    # spec 0.3 / X12 checked here as well (verification S-US-9): no ratio on an undated or stale price
    m["price_ok"] = price_date_ok(pdate)
    multi = bool(u.get("multi_class"))
    sh, basis = NAN, None
    dei, dage = f(lat.get("dei_shares")), f(lat.get("dei_age"))
    so, bage = f(lat["bs"].get("shares_out_bs")), f(lat.get("bs_age"))
    if lat.get("stage") == 2 and isnum(dei) and isnum(dage) and dage <= 200 and lat.get("dei_n_values", 1) >= 1 and not multi:
        sh, basis = dei, "dei_cover_shares"
    elif lat.get("stage") == 1 and isnum(dei) and not lat.get("dei_stale") and isnum(dage) and dage <= 200 and not multi:
        sh, basis = dei, "dei_cover_shares"
    elif isnum(so) and isnum(bage) and bage <= 200:
        sh, basis = so, "balance_sheet_shares_outstanding"
    else:
        sb = f(lat.get("shares_basic_ttm"))
        if not isnum(sb):
            ss = m.get("_series", {}).get("shares", [])
            sb = ss[-1] if ss else NAN
        if isnum(sb):
            sh, basis = sb, "weighted_basic_latest"
    m["shares_used"], m["shares_basis"] = sh, basis
    # classes: one price for all classes only when the listed classes trade within 5% of each other
    cps = [class_prices.get(s) for s in str(u.get("common_symbols") or "").split(";") if class_prices.get(s)]
    m["class_price_spread"] = (max(cps) / min(cps) - 1) if len(cps) >= 2 and min(cps) > 0 else 0.0
    m["mcap"] = sh * price if isnum(sh) and isnum(price) else NAN
    m["mcap_basis"] = f"{basis} x primary price" if basis else "none"
    nas = f(u.get("market_cap_at_last_sale"))
    m["nasdaq_mcap_at_last_sale"] = nas
    m["x15_ratio"] = m["mcap"] / nas if isnum(m["mcap"]) and isnum(nas) and nas > 0 else NAN
    x15 = PASS
    if not isnum(m["mcap"]):
        x15 = MISS
    elif isnum(m["x15_ratio"]) and not (0.75 <= m["x15_ratio"] <= 1.25):
        x15 = FAIL
    if multi and m["class_price_spread"] > 0.05:
        x15 = FAIL
    m["x15"] = x15
    if x15 == FAIL:
        # carried conservatively: the larger of the two caps (makes every price ratio dearer)
        m["mcap"] = max(m["mcap"], nas) if isnum(nas) else m["mcap"]
        m["mcap_basis"] += "; x15 mismatch: larger of rebuilt and Nasdaq cap used"
        m["flags"].add("x15_mismatch")
    if multi:
        m["flags"].add("multi_class")
    # verification US-4: as-converted shares where the dilutive adjustment exceeds 10% of basic (CTRM's convertible
    # preferred); otherwise redeemable (temporary) equity is carried as debt-like in EV and the bridge
    sb_, sd_ = f(lat.get("shares_basic_ttm")), f(lat.get("shares_diluted_ttm"))
    m["diluted_to_basic"] = sd_ / sb_ if isnum(sb_) and isnum(sd_) and sb_ > 0 else NAN
    te = f(lat["bs"].get("temp_equity"))
    if isnum(m["diluted_to_basic"]) and m["diluted_to_basic"] > 1.10 and isnum(m["shares_used"]):
        m["shares_used"] = m["shares_used"] * m["diluted_to_basic"]
        m["mcap"] = max(nz(m["mcap"]), m["shares_used"] * price) if isnum(price) else m["mcap"]
        m["shares_basis"] = f"{basis} x diluted/basic {m['diluted_to_basic']:.3f} (as converted)"
        m["mcap_basis"] += f"; as converted: diluted/basic {m['diluted_to_basic']:.3f}"
        m["flags"].add("as_converted_shares")
    elif isnum(te) and te > 0:
        m["pref"] = nz(m.get("pref")) + te
        m["flags"].add("temp_equity_debt_like")
    if str(u.get("x15_mcap", "")).startswith("rebuild_required:adr"):
        m["flags"].add("adr")


def price_date_ok(pdate) -> bool:
    """X12: a price is usable only with a date no more than five sessions before the last session."""
    if pdate is None or (isinstance(pdate, float) and math.isnan(pdate)) or str(pdate) in ("", "nan", "None"):
        return False
    try:
        d = pd.Timestamp(str(pdate)).date()
    except (ValueError, TypeError):
        return False
    return 0 <= int(np.busday_count(d, LAST_SESSION.date())) <= 5


def price_ratios(m: dict) -> None:
    mc = m["mcap"] if m.get("price_ok", True) else NAN
    m["ev"] = cv.enterprise_value(mc, m["d_lease"], m["c"], 0.0, m["nci"], m["pref"]) if isnum(mc) and isnum(m["d_lease"]) and isnum(m["c"]) else NAN
    ev = m["ev"]
    if isnum(ev) and ev <= 0:
        m["flags"].add("ev_negative")      # net cash above market value: every EV multiple reads as <= 0 (cheapest)
    m["ev_ebit_norm"] = ev / m["ebit_norm"] if isnum(ev) and isnum(m.get("ebit_norm")) and m["ebit_norm"] > 0 else NAN
    m["ev_ebit_ttm"] = ev / m["ebit_adj_ttm"] if isnum(ev) and isnum(m["ebit_adj_ttm"]) and m["ebit_adj_ttm"] > 0 else NAN
    m["ev_fcf_w"] = ev / m["fcf_avg_w"] if isnum(ev) and isnum(m["fcf_avg_w"]) and m["fcf_avg_w"] > 0 else NAN
    m["ey_rank"] = m["ebit_rank"] / ev if isnum(ev) and ev > 0 and isnum(m["ebit_rank"]) else NAN
    m["pe_norm"] = mc / m["ni_norm_ttm"] if isnum(mc) and isnum(m["ni_norm_ttm"]) and m["ni_norm_ttm"] > 0 else NAN
    m["pe_3y"] = mc / m["ni_norm_mean3"] if isnum(mc) and isnum(m["ni_norm_mean3"]) and m["ni_norm_mean3"] > 0 else NAN
    m["pb"] = mc / m["e"] if isnum(mc) and isnum(m["e"]) and m["e"] > 0 else NAN
    m["ptbv"] = mc / m["tbv"] if isnum(mc) and isnum(m["tbv"]) and m["tbv"] > 0 else NAN
    m["ncav_to_mcap"] = m["ncav"] / mc if isnum(mc) and mc > 0 and isnum(m["ncav"]) else NAN
    m["dempster_to_mcap"] = m["dempster"] / mc if isnum(mc) and mc > 0 and isnum(m["dempster"]) else NAN
    m["ffo_multiple"] = (mc + m["d"]) / m["ffo_proxy"] if isnum(mc) and isnum(m["d"]) and isnum(m["ffo_proxy"]) and m["ffo_proxy"] > 0 else NAN
    m["d_to_ta"] = m["d"] / m["ta"] if isnum(m["d"]) and isnum(m["ta"]) and m["ta"] > 0 else NAN
    m["ev_pre_ebit_norm"] = ev / m["pre_ebit_norm"] if isnum(ev) and isnum(m.get("pre_ebit_norm")) and m["pre_ebit_norm"] > 0 else NAN


# ------------------------------------------------------------------------------------------ gates


def wc_pass(m, thr):
    cr = g_cmp(m["current_ratio"], ">=", thr)
    if cr == PASS:
        return PASS
    alt = PASS if (isnum(m["net_debt"]) and m["net_debt"] <= 0 and isnum(m["ca_to_cl_ex_defrev"]) and m["ca_to_cl_ex_defrev"] >= 1.0) else FAIL
    if alt == PASS:
        return PASS
    return cr


def icov(m, thr):
    if m["debt_free_or_net_cash"]:
        return PASS
    if m["int_exp_missing"]:
        return MISS
    return g_cmp(m["interest_cover"], ">=", thr)


def hist_leg(m, key, op, thr):
    v = m.get(key)
    if v is None or (isinstance(v, float) and math.isnan(v) and m["stage"] == 1 and not m.get("_hist_built")):
        return PEND
    return g_cmp(v, op, thr)


def run_gates(m: dict, route: str, sic, y_aaa: float) -> dict:
    """Section 4 lenses and 4.7/4.9 routes. Returns {lens: (result, {gate: result}), ...}."""
    res = {}
    n = m["n_years"]
    flags = m["flags"]
    s = m["_series"]
    ea = s["ebit_adj"]
    gen = route in ("general", "fee_fin")
    x10 = m["x10"]
    # ---------------- L1
    if gen and not (m["x2"] and not m["neg_equity_distributions"]):
        g = {}
        g["hist"] = PASS if n >= 7 else FAIL
        loss = [(s["fy"][i]) for i in range(n) if not (isnum(ea[i]) and ea[i] > 0)]
        miss = any(not isnum(x) for x in ea)
        g["L1.1"] = MISS if miss else (PASS if (len(loss) == 0 or loss == [2020]) and isnum(m["ebit_adj_ttm"]) and m["ebit_adj_ttm"] > 0 else FAIL)
        if m["neg_equity_distributions"]:
            g["L1.2"] = g_all(g_cmp(m["rotc_med"], ">=", 0.15), g_cmp(m["rotc_min"], ">=", 0.08))
        else:
            g["L1.2"] = g_all(g_cmp(m["roic_tang_med"], ">=", 0.15), g_cmp(m["roic_tang_min"], ">=", 0.08))
        stab = g_any(g_cmp(m["margin_cv"], "<=", 0.35),
                     PASS if (isnum(m["roic_tang_min"]) and isnum(m["roic_tang_med"]) and m["roic_tang_min"] >= 0.5 * m["roic_tang_med"]
                              and isnum(m["op_margin_min"]) and m["op_margin_min"] > 0) else FAIL)
        # design exception only where GP is never reported (spec L1.3, counted as no_gp; verification S-US-10);
        # GP in a single year leaves gm_sd undefined, which is missing and fails closed
        m["no_gp"] = m["gp_years"] == 0
        gm = PASS if m["no_gp"] else g_cmp(m["gm_sd_pts"], "<=", 5.0)
        g["L1.3"] = g_all(stab, gm)
        l14 = g_all(g_cmp(m["oe_conversion"], ">=", 0.80), PASS if m["oe_years_pos"] >= n - 1 else FAIL)
        # spec L1.4: a name failing ONLY because full capex was charged is rescued: the counterfactual charging just
        # the depreciation floor in every year must pass (verification S-US-4); the acquirer leg is never rescued
        if l14 == FAIL and "growth_capex_charged" in flags:
            cf_ = g_all(g_cmp(m.get("oe_conversion_depfloor"), ">=", 0.80),
                        PASS if m.get("oe_years_pos_depfloor", 0) >= n - 1 else FAIL)
            if cf_ == PASS:
                l14 = PASS
                m["l14_growth_capex_rescue"] = True
        if "acquirer" in flags:
            l14 = g_all(l14, g_cmp(m["fcf_post_acq"], ">", 0))
        g["L1.4"] = l14
        g["L1.5"] = g_all(g_cmp(m["rev_ps_cagr"], ">=", 0),
                          g_cmp(m["eps_cagr_3yavg"], ">=", 0) if isnum(m["eps_cagr_3yavg"]) else g_cmp(m["eps_growth_sign"], ">=", 0),
                          g_cmp(m["rev_cagr_5"], ">=", -0.02))
        g["L1.6"] = g_cmp(m["shares_cagr"], "<=", 0.02)
        ndl = 3.0 if m["neg_equity_distributions"] else 2.0
        nd = PASS if (isnum(m["net_debt"]) and m["net_debt"] <= 0) else g_cmp(m["nd_to_ebit5"], "<=", ndl)
        g["L1.7"] = g_all(nd, icov(m, 8))
        if "x8_split_suspect" in flags:
            g["L1.5"] = MISS if g["L1.5"] != FAIL else FAIL
        quality = g_all(*[g[k] for k in ("hist", "L1.1", "L1.2", "L1.3", "L1.4", "L1.5", "L1.6", "L1.7")])
        price = g_all(g_cmp(m["ev_ebit_norm"], "<=", 15), hist_leg(m, "own_pctile", "<=", 60))
        g["L1.8"] = price
        exp_pass = "margin_expansion" in flags and g_cmp(m["ev_ebit_ttm"], "<=", 15) == PASS
        growth = g_all(PASS if (isnum(m["ev_ebit_norm"]) and 15 < m["ev_ebit_norm"] <= 22) else FAIL,
                       g_cmp(m["reinv_return"], ">=", 0.20) if not (isinstance(m["reinv_return"], float) and math.isinf(m["reinv_return"])) else PASS)
        res["L1"] = (g_all(quality, g_any(price, PASS if exp_pass else FAIL)), g)
        res["L1-growth"] = (g_all(quality, growth), {"growth": growth})
        res["_L1_quality"] = (quality, {})
    # ---------------- L2
    if gen and not m["x2"] and not x10:
        g = {"hist": PASS if n >= 7 else FAIL}
        g["L2.1"] = g_all(PASS if sum(1 for x in ea if isnum(x) and x > 0) >= n - 2 else FAIL,
                          g_cmp(m["op_margin_med"], ">", 0), g_cmp(m["roic_tang_med"], ">=", 0.10))
        nd = PASS if (isnum(m["net_debt"]) and m["net_debt"] <= 0) else g_cmp(m["nd_to_ebit5"], "<=", 1.0)
        g["L2.2"] = g_all(nd, wc_pass(m, 1.5), icov(m, 10))
        a = hist_leg(m, "px_vs_3y_high", "<=", 0.60)
        b = hist_leg(m, "own_pctile", "<=", 20)
        c = g_cmp(m["ev_ebit_norm"], "<=", 7)
        if a == PEND or b == PEND:
            l23 = PEND if c == PASS else FAIL       # stage 1: the measured leg must hold; others pending
        else:
            legs = [a, b, c]
            if a == MISS and b == MISS:
                l23 = g_cmp(m["ev_ebit_norm"], "<=", 6)
                if l23 == PASS:
                    m["flags"].add("l23_single_leg")
            else:
                l23 = PASS if legs.count(PASS) >= 2 else (MISS if legs.count(PASS) + legs.count(MISS) >= 2 else FAIL)
        m["l23_legs"] = f"a={a};b={b};c={c}"
        g["L2.3"] = l23
        g["L2.4"] = g_all(g_cmp(m["fcf_avg_w"], ">", 0), g_cmp(m["ev_fcf_w"], "<=", 6))
        g["L2.5"] = g_all(g_cmp(m["rev_cagr_5"], ">=", -0.05), FAIL if (m["cyclical"] and "ttm_above_norm" in flags) else PASS)
        res["L2"] = (g_all(*g.values()), g)
    # ---------------- L2-cyc (X10 does not apply)
    if gen and not m["x2"]:
        g = {"L2c.1": PASS if sum(1 for x in ea if isnum(x) and x > 0) >= 7 else FAIL,
             "L2c.2": PASS if (isnum(m["ebit_adj_ttm"]) and (m["ebit_adj_ttm"] <= 0 or (isnum(mean(ea)) and m["ebit_adj_ttm"] <= 0.5 * mean(ea)))) else (MISS if not isnum(m["ebit_adj_ttm"]) else FAIL),
             "L2c.3": PASS if (isnum(m["net_debt"]) and m["net_debt"] <= 0) else (MISS if not isnum(m["net_debt"]) else FAIL),
             "L2c.4": g_cmp(m["ptbv"], "<=", 1.0)}
        res["L2-cyc"] = (g_all(*g.values()), g)
    # ---------------- L3a net-nets (X10 does not apply)
    if gen:
        g = {"L3a.1": g_all(g_cmp(m["ncav"], ">", 0), g_cmp(m["ncav_to_mcap"], ">=", 1.5)),
             "L3a.2": g_cmp(m["dempster_to_mcap"], ">=", 1.0)}
        burn = PASS if (isnum(m["ocf_mean3"]) and m["ocf_mean3"] >= 0) else (
            PASS if (isnum(m["ocf_mean3"]) and isnum(m["ncav"]) and m["ncav"] > 0 and -m["ocf_mean3"] <= 0.10 * m["ncav"]) else
            (MISS if not isnum(m["ocf_mean3"]) else FAIL))
        g["L3a.3"] = burn
        g["L3a.4"] = g_cmp(m["shares_chg_3"], "<=", 0.05)
        res["L3a"] = (g_all(*g.values()), g)
    # ---------------- L3b Graham
    if gen and not x10 and not m["x2"]:
        cap = cv.graham_pe_cap(y_aaa)
        g = {"L3b.1": g_all(PASS if (isnum(m["pe_norm"]) and 1 / m["pe_norm"] >= 2 * y_aaa) else (MISS if not isnum(m["ni_norm_ttm"]) else FAIL),
                            g_cmp(m["pe_norm"], "<=", cap)),
             "L3b.2": PASS if m["ni_norm_last5_pos"] else FAIL,
             "L3b.3": wc_pass(m, 1.5),
             "L3b.4": PASS if (isnum(m["ltd_fl"]) and isnum(m["nwc"]) and m["ltd_fl"] <= 1.1 * m["nwc"]) else (MISS if not (isnum(m["ltd_fl"]) and isnum(m["nwc"])) else FAIL),
             "L3b.5": g_cmp(m["eq_to_assets"], ">=", 0.50),
             "L3b.6": g_cmp(m["ptbv"], "<=", 1.2),
             "L3b.7": g_all(FAIL if "ttm_above_norm" in flags else PASS,
                            PASS if (isnum(m["op_margin_latest"]) and isnum(m["op_margin_med"]) and m["op_margin_latest"] <= 1.5 * m["op_margin_med"]) else (MISS if not isnum(m["op_margin_latest"]) else FAIL))}
        res["L3b"] = (g_all(*g.values()), g)
    # ---------------- L3c Schloss (X10 applies)
    if gen and not x10 and not m["x2"]:
        g = {"L3c.1": g_cmp(m["ptbv"], "<=", 1.0),
             "L3c.2": PASS if (isnum(m["d_lease"]) and isnum(m["e"]) and m["e"] > 0 and m["d_lease"] / m["e"] <= 0.5) else (MISS if not isnum(m["d_lease"]) else FAIL),
             "L3c.3": hist_leg(m, "px_vs_10y_low", "<=", 1.20),
             "L3c.4": PASS if n >= 10 else FAIL,
             "L3c.5": g_all(g_any(PASS if m["ni_norm_pos_3of5"] else FAIL, g_cmp(m["ocf_mean3"], ">=", 0)), g_cmp(m["shares_chg_3"], "<=", 0.05))}
        res["L3c"] = (g_all(*g.values()), g)
    # ---------------- L4 universe (ranking done across names)
    util = isnum(f(sic)) and (4911 <= f(sic) <= 4941 or f(sic) == 4991)
    if gen and not util and not x10 and not m["x2"]:
        roc = m.get("rotc_latest")
        m["l4_roc"] = m["rotc_latest"] if isnum(m.get("rotc_latest")) or (isinstance(roc, float) and math.isinf(roc)) else NAN
        if not (isnum(m["l4_roc"]) or (isinstance(m["l4_roc"], float) and math.isinf(m["l4_roc"]))):
            rt = s["roic_tang"][-1] if s["roic_tang"] else NAN
            m["l4_roc"] = rt
            m["flags"].add("roc_fallback")
        roc_ok = isnum(m["l4_roc"]) or (isinstance(m["l4_roc"], float) and m["l4_roc"] == math.inf)
        ok = isnum(m["ebit_rank"]) and m["ebit_rank"] > 0 and isnum(m["ey_rank"]) and roc_ok
        res["L4_eligible"] = (PASS if ok else FAIL, {})
    # ---------------- L5 cannibals
    if gen and not x10 and (not m["x2"] or m["neg_equity_distributions"]):
        d_nd = m.get("net_debt_chg5", NAN)
        g = {"L5.1": g_cmp(m["shares_chg_5"], "<=", -0.15),
             "L5.2": g_all(PASS if (isnum(m["fcf_sum5"]) and m["net_buyback_5"] <= m["fcf_sum5"]) else (MISS if not isnum(m["fcf_sum5"]) else FAIL),
                           PASS if (isnum(d_nd) and isnum(m["ebit_avg5"]) and d_nd <= 1.0 * m["ebit_avg5"]) else (MISS if not isnum(d_nd) else FAIL)),
             "L5.3": g_all(g_cmp(m["rotc_med"] if m["neg_equity_distributions"] else m["roic_tang_med"], ">=", 0.12),
                           PASS if (n >= 5 and all(isnum(x) and x > 0 for x in ea[-5:])) else FAIL),
             "L5.4": g_cmp(m["ev_ebit_norm"], "<=", 12)}
        res["L5"] = (g_all(*g.values()), g)
    # ---------------- L6 (X10 does not apply)
    if gen and not m["x2"] and n >= 7:
        g = {"L6.1": g_all(g_cmp(m.get("pre_roic_med"), ">=", 0.15), PASS if m.get("pre_ebit_pos") else FAIL)}
        pen = m.get("pre_ebit_norm")
        g["L6.2"] = PASS if (isnum(m["ebit_adj_ttm"]) and (m["ebit_adj_ttm"] <= 0 or (isnum(pen) and m["ebit_adj_ttm"] < 0.5 * pen))) else (MISS if not isnum(m["ebit_adj_ttm"]) else FAIL)
        pav = m.get("pre_ebit_avg")
        g["L6.3"] = g_all(PASS if (isnum(m["net_debt"]) and isnum(pav) and pav > 0 and m["net_debt"] <= 3 * pav) else (MISS if not isnum(m["net_debt"]) else FAIL),
                          PASS if (isnum(m["st_debt"]) and isnum(m["c"]) and m["st_debt"] <= m["c"]) else (MISS if not isnum(m["st_debt"]) else FAIL))
        g["L6.4"] = g_any(hist_leg(m, "px_vs_3y_high", "<=", 0.60), g_cmp(m["ev_pre_ebit_norm"], "<=", 8))
        res["L6"] = (g_all(*g.values()), g)
        res["_L6_watch"] = (g_all(g["L6.1"], g["L6.2"], g["L6.3"]), {})
    # ---------------- routes
    if route == "bank":
        g = {"F.1": PASS if m["fin_ni_pos_all"] else FAIL,
             "F.2": g_all(g_cmp(m["fin_roe_med"], ">=", 0.10), g_cmp(m["fin_roa_med"], ">=", 0.01)),
             "F.3": g_all(g_cmp(m["eq_to_assets_rep"], ">=", 0.08), g_cmp(m["eq_to_assets_econ"], ">=", 0.08)),
             "F.4": g_all(g_cmp(m["ptbv"], "<=", 1.2), g_cmp(m["pe_norm"], "<=", 10))}
        res["F"] = (g_all(*g.values()), g)
    if route == "insurer":
        life = isnum(f(sic)) and 6311 <= f(sic) <= 6312
        if life:
            m["flags"].add("life")
        g = {"INS.1": PASS if m["ins_niop_pos_years"] >= n - 1 and n >= 1 else FAIL,
             "INS.2": PASS if life else (PASS if m["ins_cr_below100"] >= 7 else (MISS if m["ins_cr_years"] < 7 else FAIL)),
             "INS.3": g_cmp(m["ins_oproe_med"], ">=", 0.10),
             "INS.4": g_any(g_cmp(m["ptbv"], "<=", 1.5),
                            PASS if (isnum(m["mcap"]) and isnum(m["ins_niop_last"]) and m["ins_niop_last"] > 0 and m["mcap"] / m["ins_niop_last"] <= 12) else FAIL)}
        res["INS"] = (g_all(*g.values()), g)
    if route == "asset":
        g = {"A.1": g_cmp(m["ffo_multiple"], "<=", 12), "A.2": g_cmp(m["d_to_ta"], "<=", 0.5)}
        res["ASSET"] = (g_all(*g.values()), g)
    return res


# ------------------------------------------------------------------------------------------ valuation (screen estimate)


def suggested_tier(m, lenses):
    if any(l in lenses for l in ("L3a",)):
        return "C"
    if "L6" in lenses or m.get("_l6_watch"):
        base = "A" if (isnum(m.get("pre_roic_med")) and m["pre_roic_med"] >= 0.20) else "B"
        return "D:" + base
    rm, rmin = m.get("roic_tang_med"), m.get("roic_tang_min")
    nde = m["net_debt"] / m["ebit_norm"] if isnum(m.get("net_debt")) and isnum(m.get("ebit_norm")) and m["ebit_norm"] > 0 else NAN
    netcash = isnum(m.get("net_debt")) and m["net_debt"] <= 0
    if (isnum(rm) or math.isinf(f(rm) if rm is not None else 0)) and f(rm) >= 0.20 and f(rmin) >= 0.10 and (netcash or (isnum(nde) and nde <= 1)) and m["n_years"] >= 10:
        return "A"
    if any(l in lenses for l in ("L2-cyc", "L3b", "L3c")):
        return "C"
    if f(rm) >= 0.12 and (netcash or (isnum(nde) and nde <= 2)):
        return "B"
    return "C"


def value_range(m: dict, lenses: list, r: float, route: str) -> dict:
    """Mechanical value range per share with the library (screen estimate only)."""
    v = {}
    sh, price = m.get("shares_used"), m.get("price")
    if not (isnum(sh) and sh > 0 and isnum(price)):
        v["value_note"] = "no share count or price"
        return v
    excess = cv.excess_cash(m["c"], (m["rev_ttm"] - m["ebit_ttm"])) if isnum(m.get("c")) and isnum(m.get("rev_ttm")) and isnum(m.get("ebit_ttm")) else (m["c"] if isnum(m.get("c")) else 0.0)
    bridge = dict(excess_c=nz(excess), debt=nz(m.get("d")), lease_liabilities=nz(m.get("oplease")),
                  pension_deficit=nz(m.get("pension")), nci=nz(m.get("nci")), preferred=nz(m.get("pref")))
    ops_ev = nz(m.get("mcap")) + bridge["debt"] + bridge["lease_liabilities"] + bridge["pension_deficit"] + bridge["nci"] + bridge["preferred"] - bridge["excess_c"]
    methods = {}
    if route in ("general", "fee_fin") and isnum(m.get("ebit_norm")) and m["ebit_norm"] > 0:
        dep, maint = m.get("dep_last3"), m.get("maint_capex_last3")
        dep = dep if isnum(dep) else 0.0
        maint = maint if isnum(maint) else dep
        oe_u = cv.unlevered_owner_earnings(m["ebit_norm"], m.get("amort_last", 0.0), TAX, dep, maint)
        v["oe_unlevered_norm"] = oe_u
        epv_ops = cv.epv_operations(oe_u, r)
        epv_eq = cv.equity_bridge(epv_ops, **bridge)
        methods["epv"] = epv_eq / sh
        g_hist = m.get("eps_cagr_3yavg") if isnum(m.get("eps_cagr_3yavg")) else None
        rr = m.get("reinv_rate") if isnum(m.get("reinv_rate")) and m["reinv_rate"] > 0 else None
        ro = m.get("reinv_return")
        roiic = None
        if isinstance(ro, float) and math.isinf(ro):
            roiic, v["roiic_capped"] = 1.0, True
        elif isnum(ro) and ro > 0:
            roiic = min(ro * (1 - TAX), 1.0)
        g1 = cv.growth_cap(g_hist, rr, roiic) if g_hist is not None or (rr and roiic) else 0.0
        if g1 > 0 and roiic is None:
            g1 = 0.0
        if g_hist is None and not (rr and roiic):
            g1 = 0.0
        v["g1"], v["roiic"] = g1, roiic
        if oe_u > 0:
            d = cv.dcf_operations(oe_u, r, g1, roiic if g1 > 0 else None)
            methods["dcf"] = cv.equity_bridge(d.operations_value, **bridge) / sh
            v["dcf_terminal_share"] = d.terminal_share
            v["implied_growth"] = cv.implied_growth(ops_ev, oe_u, r, roiic)
    if route == "bank" and isnum(m.get("ni_norm_ttm")):
        base_ni = min(m["ni_norm_ttm"], med(m["_series"]["ni_norm"][-5:])) if isnum(med(m["_series"]["ni_norm"][-5:])) else m["ni_norm_ttm"]
        methods["epv_bank_ni"] = base_ni / r / sh
    if route == "insurer" and isnum(m.get("ins_niop_last")):
        methods["epv_ins_niop"] = m["ins_niop_last"] / r / sh
    if route == "asset" and isnum(m.get("ffo_proxy")):
        methods["epv_ffo"] = (m["ffo_proxy"] / r - nz(m.get("d")) + nz(m.get("c"))) / sh
    if isnum(m.get("ncav")):
        v["ncav_ps"] = m["ncav"] / sh
    if isnum(m.get("dempster")):
        v["dempster_ps"] = m["dempster"] / sh
    tier = suggested_tier(m, lenses)
    if route in ("bank", "insurer", "asset"):
        # verification S-US-6: ROIC_tang rests on an EBIT proxy for these routes; no route-specific tiering exists,
        # so the most conservative mechanical tier is used and the real tier is assigned in reading
        tier = "C"
        v["tier_note"] = "route pass: Tier C mechanically; assigned in reading"
    v["suggested_tier"] = tier
    flags = []
    if 7 <= m["n_years"] <= 9:
        flags.append("history_7_to_9_years")
    endo = "endogenous_addback" in m["flags"]
    if tier == "C" and "L3a" in lenses:
        nn = cv.netnet_buy_test(m["mcap"], m["ncav"], m["dempster"]) if isnum(m.get("ncav")) and isnum(m.get("dempster")) else None
        base = v.get("ncav_ps", NAN)
        v["base_ps"] = base
        v["required_margin"] = 1 / 3
        v["buy_price"] = min(2 / 3 * base, v.get("dempster_ps", NAN)) if isnum(base) else NAN
        v["netnet_passes"] = nn["passes"] if nn else None
        v["data_additions"] = 0.0
    else:
        if tier.startswith("D:"):
            mr = cv.required_margin("D", flags, endo, underlying_tier=tier[2:])
        else:
            mr = cv.required_margin(tier, flags if tier != "C" else [], endo)
        if tier in ("A", "B") or tier.startswith("D"):
            base = methods.get("dcf", methods.get("epv", methods.get("epv_bank_ni", methods.get("epv_ins_niop", methods.get("epv_ffo", NAN)))))
        else:
            base = methods.get("epv", methods.get("epv_bank_ni", methods.get("epv_ins_niop", methods.get("epv_ffo", NAN))))
        v["base_ps"] = base
        v["required_margin"] = mr.total_margin
        v["data_additions"] = mr.data_addition + mr.endogenous_addition
        v["buy_price"] = base * mr.buy_fraction if isnum(base) else NAN
        v["no_thesis"] = mr.no_thesis
    v.update({k + "_ps": val for k, val in methods.items()})
    vals = [x for x in methods.values() if isnum(x) and x > 0]
    v["method_spread"] = (max(vals) / min(vals) - 1) if len(vals) >= 2 else NAN
    # verification S-US-5: two methods more than 30% apart must be reconciled before the base is used (framework d)
    v["methods_disagree"] = bool(isnum(v["method_spread"]) and v["method_spread"] > 0.30)
    b = v.get("base_ps")
    v["price_to_base"] = price / b if isnum(b) and b > 0 else NAN
    if isnum(v["price_to_base"]) and (v["price_to_base"] < 0.2 or v["price_to_base"] > 5):
        v["value_outlier"] = True          # a price-to-base this far out is first a data question
    v["price_to_buy"] = price / v["buy_price"] if isnum(v.get("buy_price")) and v["buy_price"] > 0 else NAN
    return v


# ------------------------------------------------------------------------------------------ price history (stage 2)


def fetch_url(url, path, min_interval, state):
    if os.path.exists(path):
        return "cached"
    backoff = 5
    for _ in range(6):
        w = min_interval - (time.time() - state.get("last", 0))
        if w > 0:
            time.sleep(w)
        state["last"] = time.time()
        tmp = path + ".part"
        r = subprocess.run(["curl", "-s", "--compressed", "-A", UA, "-o", tmp, "-w", "%{http_code}", "--max-time", "90", url],
                           capture_output=True, text=True)
        code = r.stdout.strip()
        if code == "200":
            with open(tmp, "rb") as fh, gzip.open(path + ".gzpart", "wb") as g:
                g.write(fh.read())
            os.replace(path + ".gzpart", path)
            os.remove(tmp)
            return "200"
        if code == "404":
            open(path[:-8] + ".404", "w").close() if path.endswith(".json.gz") else None
            return "404"
        time.sleep(backoff)
        backoff = min(backoff * 2, 120)
    return "failed:" + code


def load_hist(path):
    try:
        with gzip.open(path) as fh:
            js = json.load(fh)
        rows = js["data"]["tradesTable"]["rows"]
    except Exception:  # noqa: BLE001 - an unreadable history is recorded as missing
        return None
    out = []
    for r in rows:
        try:
            out.append((pd.Timestamp(datetime.strptime(r["date"], "%m/%d/%Y")), float(r["close"].replace("$", "").replace(",", "")),
                        float(str(r["volume"]).replace(",", "")) if r.get("volume") not in (None, "N/A", "") else NAN))
        except (ValueError, KeyError, AttributeError):
            continue
    if not out:
        return None
    return pd.DataFrame(out, columns=["date", "close", "volume"]).sort_values("date").reset_index(drop=True)


def history_metrics(m: dict, h: pd.DataFrame, ann: pd.DataFrame, lat: dict, usd_ils: float):
    """px_vs_3y_high, px_vs_10y_low, X5 60-session median traded value, and own_pctile (simplified)."""
    m["_hist_built"] = True
    if h is None or h.empty:
        m["px_vs_3y_high"] = m["px_vs_10y_low"] = m["own_pctile"] = NAN
        m["x5_median_traded_usd"] = NAN
        return
    p = m["price"]
    last = h["date"].max()
    h3 = h[h["date"] >= last - pd.Timedelta(days=3 * 365)]
    m["px_vs_3y_high"] = p / h3["close"].max() if len(h3) else NAN
    h10 = h[h["date"] >= last - pd.Timedelta(days=int(10 * 365.25) - 5)]
    m["hist_years"] = (h["date"].max() - h["date"].min()).days / 365.25
    m["px_vs_10y_low"] = p / h10["close"].min() if len(h10) and m["hist_years"] >= 9.5 else NAN
    tv = (h["close"] * h["volume"]).tail(60)
    m["x5_median_traded_usd"] = float(tv.median()) if len(tv) >= 40 else NAN
    m["x5_floor_usd"] = 50000.0 / usd_ils
    # own_pctile: month-end EV / EBIT_adj of the latest FY filed by then (filed date from companyfacts,
    # else FY end + 90 days), shares split-normalised to the price basis; EBIT <= 0 ranks above every positive multiple
    s = m["_series"]
    # put the fiscal-year share series on the basis of today's share count (a split after the latest FY)
    factor = 1.0
    sh_last, sh_now = (s["shares"][-1] if s["shares"] else NAN), f(m.get("shares_used"))
    if isnum(sh_last) and isnum(sh_now) and sh_last > 0:
        q = sh_now / sh_last
        if not 0.55 <= q <= 1.8:
            adj, _, bad = split_normalise([sh_last, sh_now])
            if bad:
                m["own_pctile"], m["own_pctile_note"] = NAN, f"share basis jump {q:.2f} since the latest FY unresolved"
                return
            factor = adj[0] / sh_last
            m["flags"].add("split_after_latest_fy")
    fy_end = list(ann["fy_end"])
    filed = lat.get("fy_filed", {})
    pts = []
    me = h.set_index("date")["close"].resample("ME").last().dropna()
    for dt, px in me.items():
        if dt < last - pd.Timedelta(days=int(10 * 365.25)):
            continue
        avail = [i for i, e in enumerate(fy_end) if pd.Timestamp(filed.get(pd.Timestamp(e), (pd.Timestamp(e) + pd.Timedelta(days=90)).strftime("%Y-%m-%d"))) <= dt]
        if not avail:
            continue
        i = avail[-1]
        fy = int(ann["fy"].iloc[i])
        if fy not in s["fy"]:
            continue
        k = s["fy"].index(fy)
        sh, eb = s["shares"][k], s["ebit_adj"][k]
        row = ann.iloc[i]
        if not (isnum(sh) and isnum(eb)):
            continue
        evt = px * sh * factor + nz(row.get("d")) + nz(row.get("oplease")) - nz(row.get("c")) + nz(row.get("nci")) + nz(row.get("pref"))
        pts.append(evt / eb if eb > 0 else math.inf)
    eb_now = s["ebit_adj"][-1]
    m["own_pctile_n"] = len(pts)
    if len(pts) >= 36 and isnum(m.get("ev")) and isnum(eb_now):
        now = m["ev"] / eb_now if eb_now > 0 else math.inf
        m["ev_ebit_latest_fy"] = now
        m["own_pctile"] = 100.0 * sum(1 for x in pts if x < now) / len(pts)
        m["flags"].add("own_pctile_simplified")
    else:
        m["own_pctile"] = NAN


# ------------------------------------------------------------------------------------------ robustness (stage 2)


def unusual_year_test(m: dict, route, sic, y_aaa, lens_before: set) -> str:
    """Re-gate with each year's EBIT_adj and NI_norm capped at 1.5x the window median of positive years
    (and the TTM capped the same way). A lens that disappears rested on one unusual year."""
    import copy
    mm = copy.deepcopy({k: v for k, v in m.items() if k != "flags"})
    mm["flags"] = set(m["flags"])
    s = mm["_series"]
    lost = []
    for key in ("ebit_adj", "ni_norm"):
        pos = [x for x in s[key] if isnum(x) and x > 0]
        if len(pos) < 3:
            continue
        cap = 1.5 * statistics.median(pos)
        s[key] = [min(x, cap) if isnum(x) else x for x in s[key]]
        if key == "ebit_adj":
            mm["ebit_adj_ttm"] = min(mm["ebit_adj_ttm"], cap) if isnum(mm["ebit_adj_ttm"]) else mm["ebit_adj_ttm"]
            mm["ebit_rank"] = min(mm["ebit_rank"], cap) if isnum(mm["ebit_rank"]) else mm["ebit_rank"]
            mm["ebit_avg5"] = mean(s["ebit_adj"][-5:])
        else:
            mm["ni_norm_ttm"] = min(mm["ni_norm_ttm"], cap) if isnum(mm["ni_norm_ttm"]) else mm["ni_norm_ttm"]
            mm["ni_norm_mean3"] = mean(s["ni_norm"][-3:])
    if isnum(mm.get("ebit_norm")):
        mm["ebit_norm"] = min(mm["ebit_norm"], mm["ebit_rank"] * 10 if False else mm["ebit_norm"])
    price_ratios(mm)
    res = run_gates(mm, route, sic, y_aaa)
    after = {k for k, (r_, _) in res.items() if not k.startswith("_") and k != "L4_eligible" and r_ == PASS}
    lost = sorted(lens_before - after - {"L4"})
    return ";".join(lost)


def data_defects(m: dict, rt: str, lenses, final: bool, sub_rows=None) -> list:
    """Data defects that keep a would-be pass (or watchlist name) out until read: each becomes a quarantine.
    `lenses` None means the question is asked for L4 eligibility; `final` adds the stage-2 checks (corporate actions
    from the submissions index `sub_rows`, the X5 floor)."""
    fl = m["flags"]
    d = []
    if m["x7_fails"]:
        d.append(f"identity_fail({m['x7_fails']})")
    if "x15_mismatch" in fl:
        d.append(f"x15_mcap_mismatch(ratio {m['x15_ratio']:.2f})" if isnum(m.get("x15_ratio")) else "x15_mcap_mismatch")
    if m.get("x15") == MISS:
        d.append("no_share_count")
    if not m.get("price_ok", True):
        d.append(f"price_undated(price_date {m.get('price_date')})")
    if "ebit_proxy" in fl and (lenses is None or any(l not in ("F", "INS", "ASSET", "L3a") for l in lenses)):
        d.append("ebit_proxy_pbt_plus_intexp")
    if m.get("interest_without_debt_fact") and rt in ("general", "fee_fin", "asset"):
        d.append(f"interest_without_debt_fact(interest {m['int_exp']:.4g}, no debt tag at {m.get('bs_date')})")
    if m.get("int_exp_missing") and not m.get("debt_free_or_net_cash") and rt in ("general", "fee_fin"):
        d.append("int_exp_missing(debt > 0, no interest tag)")
    if m.get("history_break"):
        d.append(f"history_break({m['history_break']})")
    if "life" in fl and (lenses is None or "INS" in lenses):
        d.append("life_insurer_ni_op_not_built(INS.2 has no life metric; NI_op keeps derivative and MRB marks)")
    if final:
        q, why, efl = filing_events(sub_rows, m.get("bs_date"), f"{m['latest_fy'] - 9}-01-01" if m.get("latest_fy") else "")
        fl |= efl
        if q:
            d.append(f"{q}({why})")
        if m.get("x5_below_floor"):
            d.append("x5_below_floor")
    return d


def facts_gap_status(annual_filed, why_default, succ_entry=None, run_date=RUN_DATE):
    """verification data:US-5, data:US-6: a filer whose recent annual report exists (within 550 days) but whose facts
    the frames panel lacks is a load gap (a quarantine), not stale and not factless. `annual_filed` is (form, date)
    or None; `succ_entry` is (predecessor_cik, name, evidence) for a new holding company. None when no gap applies."""
    if succ_entry is not None:
        pc, pn, ev = succ_entry
        return ("quarantined:successor_issuer", f"new holding company of CIK {pc} ({pn}); the history is filed under "
                f"the predecessor ({ev}); X4 history_predecessor not built")
    af = annual_filed
    if af and af[1] >= (pd.Timestamp(run_date) - pd.Timedelta(days=550)).strftime("%Y-%m-%d"):
        if af[0] in ("20-F", "40-F"):
            return ("quarantined:ifrs_not_loaded", f"{why_default}; but a {af[0]} was filed {af[1]}: its ifrs-full or "
                    "non-USD facts are not loaded from companyfacts [BUILD]")
        return ("quarantined:annual_facts_not_loaded", f"{why_default}; but a {af[0]} was filed {af[1]}: its annual facts "
                "are not in the frames panel and companyfacts was not rebuilt for it")
    return None


def x5_unmeasured(stage: int, has_pass_or_watch: bool, x5) -> bool:
    """X5 (verification spec:US-7): a final pass or watchlist name with no measured 60-session turnover is
    liquidity_unmeasured, never a pass."""
    return stage == 2 and has_pass_or_watch and not isnum(f(x5))


def pick_revenue(vals):
    """vals: [(value, tag)] of the revenue tags at one period. Revenue net of excise and sales taxes; the gross tag
    RevenueFromContractWithCustomerIncludingAssessedTax only when nothing else exists (verification data:US-12, SAM);
    the largest remaining figure otherwise."""
    vals = [v for v in vals if isnum(v[0])]
    net_ = [v for v in vals if v[1] != "RevenueFromContractWithCustomerIncludingAssessedTax"]
    vals = net_ or vals
    return max(vals, key=lambda x: x[0]) if vals else None


DELIST_FORMS = {"25", "25-NSE", "25/A", "25-NSE/A"}
DEREG_FORMS = {"15-12B", "15-12G", "15-15D", "15-12B/A", "15-12G/A"}
DEAL_FORMS = {"DEFM14A", "PREM14A", "DEFM14C", "PREM14C", "425", "SC TO-T", "SC TO-T/A", "SC TO-C", "SC 14D9",
              "SC 14D9/A", "SC 13E3", "SC 13E3/A", "SCHEDULE TO-T", "SCHEDULE TO-T/A", "SCHEDULE 14D9", "SCHEDULE 14D9/A",
              "SCHEDULE 13E3", "S-4", "S-4/A", "F-4", "F-4/A"}


def load_submissions(path):
    try:
        with gzip.open(path) as fh:
            js = json.load(fh)
        r = js["filings"]["recent"]
        k = len(r["form"])
        return list(zip(r["filingDate"], r["form"], r.get("items", [""] * k), r.get("reportDate", [""] * k)))
    except (OSError, ValueError, KeyError):
        return None


def filing_events(rows, bs_date, w_start, run_date=RUN_DATE):
    """Corporate actions from the submissions index (verification US-2, US-8).
    Returns (quarantine code or '', reason, flags). Quarantine: a deregistration form (15-12B/G, 15-15D), or an 8-K
    item 3.01 (delisting notice) or 1.03 (bankruptcy), filed after the balance-sheet date; a Form 25 alone is a flag (the price and the book
    describe different companies); an 8-K item 1.03 anywhere since the window start (a post-bankruptcy equity:
    the history belongs to a class that no longer exists, X4 history_predecessor not built). Flags: deal filings
    in the last 365 days (merger proxy, 425, tender offer, S-4), and 8-K items 2.01 or 8.01 after the balance
    sheet (an asset sale or a special distribution may lie between the book and the price)."""
    if rows is None:
        return "", "", {"submissions_not_loaded"}
    bs = str(bs_date or "")[:10]
    ws = str(w_start or "")[:10]
    yr = (pd.Timestamp(run_date) - pd.Timedelta(days=365)).strftime("%Y-%m-%d")
    q, why, fl = "", [], set()
    rows = [tuple(r_) + ("",) * (4 - len(r_)) for r_ in rows]
    # an 8-K/A for the same report date replaces the original's item list (RM: the 8-K of 20.06.2024 tagged item
    # 1.03 by mistake and the 8-K/A filed the same day carries 1.01 instead)
    amended = {}
    for d, form, items, rep in rows:
        if form == "8-K/A" and rep:
            amended.setdefault(rep, set()).update(str(items or "").split(","))
    for d, form, items, rep in rows:
        it = set(str(items or "").split(","))
        if form == "8-K" and rep in amended:
            it &= amended[rep]
            items = ",".join(sorted(x for x in it if x))
        after = bool(bs) and d > bs
        if after and (form in DEREG_FORMS or (form.startswith("8-K") and it & {"3.01", "1.03"})):
            q = q or "corporate_action_after_bs"
            why.append(f"{form}{' ' + items if items else ''} filed {d} after the balance sheet of {bs}"
                       + (" (item 3.01: a delisting notice or a listing transfer)" if "3.01" in it else ""))
        elif after and form in DELIST_FORMS:
            # a Form 25 alone may delist one class only (notes, preferred): a flag for reading, not a quarantine
            fl.add("form25_after_bs")
        if form.startswith("8-K") and "1.03" in it and ws and d >= ws:
            q = q or "fresh_start_or_bankruptcy"
            why.append(f"8-K item 1.03 (bankruptcy) filed {d}")
        if form in DEAL_FORMS and d >= yr:
            fl.add("pending_deal_filings")
        if after and form.startswith("8-K") and it & {"2.01", "8.01"}:
            fl.add("8k_2.01_or_8.01_after_bs")
    return q, "; ".join(dict.fromkeys(why)), fl


def property_route(route, basis, sic, bs):
    """verification US-14: SIC 6500-6553 goes to the asset route only when income property (RealEstateInvestment-
    PropertyNet) is more than half of total assets; a measured smaller share goes to the general lenses (a
    brokerage or service firm, DOUG); no property tag fails closed (routing_undetermined)."""
    if route != "asset" or not (isnum(f(sic)) and 6500 <= f(sic) <= 6553):
        return route, basis
    re_, ta_ = f(bs.get("re_net")), f(bs.get("ta"))
    if not isnum(ta_) or ta_ <= 0:
        return "routing_undetermined", f"SIC {int(f(sic))}: no total assets for the property-share test"
    if not isnum(re_):
        return "routing_undetermined", f"SIC {int(f(sic))}: no RealEstateInvestmentPropertyNet for the property-share test (> 50% of TA)"
    if re_ > 0.5 * ta_:
        return "asset", f"SIC {int(f(sic))}: income property {re_ / ta_:.0%} of total assets"
    return "general", f"SIC {int(f(sic))}: income property only {re_ / ta_:.0%} of total assets: general lenses"


def reit_route(c, ann):
    """Spec 3.1: SIC 6798 with capex / revenue below 1% is a mortgage REIT (bank), else an equity REIT (asset);
    capex includes the real-estate acquisition and development tags; missing data fail closed (undetermined)."""
    last = ann.iloc[-1]
    capre = [f(last.get(k)) for k in ("capex_re1", "capex_re2", "capex_re3", "capex_re4", "capex")]
    den = f(last.get("rev"))
    if not (isnum(den) and den > 0):
        den = f(last.get("int_div_income"))
    if not any(isnum(x) for x in capre) or not (isnum(den) and den > 0):
        return "routing_undetermined", "SIC 6798: capex or revenue missing for the capex/revenue test"
    ratio = sum(nz(x) for x in capre) / den
    return ("asset", f"SIC 6798 capex/revenue {ratio:.3f} >= 1%: equity REIT") if ratio >= 0.01 else \
        ("bank", f"SIC 6798 capex/revenue {ratio:.4f} < 1%: mortgage REIT")



# ------------------------------------------------------------------------------------------ the run


LENS_ORDER = ["L1", "L1-growth", "L2", "L2-cyc", "L3a", "L3b", "L3c", "L4", "L5", "L6", "F", "INS", "ASSET"]
QUOTA = {"L1": 25, "L1-growth": 5, "L2": 20, "L2-cyc": 10, "L3a": 30, "L3b": 15, "L3c": 10, "L4": 30, "L5": 15,
         "L6": 10, "F": 5, "INS": 5, "ASSET": 10}
RANK_KEY = {  # (metric, ascending)
    "L1": ("score_L1", False), "L1-growth": ("roic_tang_med", False), "L2": ("ev_fcf_w", True),
    "L2-cyc": ("ptbv", True), "L3a": ("ncav_to_mcap", False), "L3b": ("ey_3y", False), "L3c": ("ptbv", True),
    "L4": ("l4_rank_sum", True), "L5": ("l5_score", False), "L6": ("pre_roic_med", False),
    "F": ("f_score", False), "INS": ("ins_score", False), "ASSET": ("ffo_multiple", True)}
WHY = {"L1": "wonderful business at a fair price (L1)", "L1-growth": "high-return reinvestor, growth sub-quota (L1-growth)",
       "L2": "durable business, depressed price, strong balance sheet (L2)", "L2-cyc": "trough cyclical below tangible book (L2-cyc)",
       "L3a": "net-net below 2/3 NCAV and Dempster value (L3a)", "L3b": "Graham low P/E with balance-sheet strength (L3b)",
       "L3c": "Schloss: at or below tangible book, near a 10-year low (L3c)", "L4": "Greenblatt return on capital plus earnings yield (L4)",
       "L5": "cannibal: large share shrinkage funded by free cash (L5)", "L6": "franchise with a recent problem (L6)",
       "F": "bank route (4.7)", "INS": "insurer route (4.7)", "ASSET": "REIT route (4.9)", "watchlist": "L1 quality gates passed, price gate failed (watchlist)"}


def pct_rank(series: pd.Series, higher_better=True):
    s = series.replace([np.inf], 1e18).replace([-np.inf], -1e18)
    return s.rank(pct=True, ascending=higher_better)


def evaluate(ms: dict, routes: dict, sics: dict, y_aaa: float):
    """Run gates for every measured CIK and do the cross-name rankings. Returns results dict."""
    out = {}
    for cik, m in ms.items():
        if "error" in m:
            continue
        out[cik] = run_gates(m, routes[cik], sics.get(cik), y_aaa)
    return out


def rankings(ms: dict, gres: dict, l4_exclude=frozenset()):
    """Lens survivors and ranks. Returns {lens: DataFrame(cik, rank_metric, rank)} (pass or pending).
    L4 ranks only names that section 3 and the data-defect checks leave clear (`l4_exclude` holds the rest)."""
    lens_df = {}
    rows = []
    for cik, res in gres.items():
        m = ms[cik]
        for lens, (r, _) in res.items():
            if lens.startswith("_") or lens == "L4_eligible":
                continue
            if r in (PASS, PEND):
                rows.append((lens, cik, r))
    surv = pd.DataFrame(rows, columns=["lens", "cik", "result"])
    for lens in LENS_ORDER:
        if lens == "L4":
            elig_all = [c for c, res in gres.items() if res.get("L4_eligible", (FAIL,))[0] == PASS]
            elig = [c for c in elig_all if c not in l4_exclude]
            for c, res in gres.items():
                if c in l4_exclude:
                    ms[c].pop("l4_rank", None)
            # the rank a blocked name would hold among ALL eligible names: a blocked name inside the quota there would
            # have reached L4, so its defect is a quarantine, not a silent no_lens
            if elig_all:
                da = pd.DataFrame({"cik": elig_all})
                da["roc"] = [f(ms[c]["l4_roc"]) if not (isinstance(ms[c]["l4_roc"], float) and math.isinf(ms[c]["l4_roc"])) else 1e18 for c in elig_all]
                da["ey"] = [ms[c]["ey_rank"] for c in elig_all]
                da["rs"] = da["roc"].rank(ascending=False) + da["ey"].rank(ascending=False)
                da = da.sort_values("rs").reset_index(drop=True)
                for i_, c in enumerate(da["cik"]):
                    ms[c]["l4_rank_all"] = i_ + 1
            if not elig:
                continue
            df = pd.DataFrame({"cik": elig})
            df["roc"] = [f(ms[c]["l4_roc"]) if not (isinstance(ms[c]["l4_roc"], float) and math.isinf(ms[c]["l4_roc"])) else 1e18 for c in elig]
            df["ey"] = [ms[c]["ey_rank"] for c in elig]
            df["l4_rank_sum"] = df["roc"].rank(ascending=False) + df["ey"].rank(ascending=False)
            df = df.sort_values("l4_rank_sum").reset_index(drop=True)
            df["rank"] = np.arange(1, len(df) + 1)
            df["result"] = PASS
            for c, v in zip(df["cik"], df["l4_rank_sum"]):
                ms[c]["l4_rank_sum"] = v
                ms[c]["l4_rank"] = int(df.loc[df["cik"] == c, "rank"].iloc[0])
            df = df[df["rank"] <= QUOTA["L4"]]
            lens_df["L4"] = df[["cik", "l4_rank_sum", "rank", "result"]]
            continue
        sub = surv[surv["lens"] == lens]
        if sub.empty:
            continue
        df = sub[["cik", "result"]].copy()
        if lens == "L1":
            x = lambda k: pd.Series([ms[c].get(k, NAN) for c in df["cik"]], index=df.index)  # noqa: E731
            ey = pd.Series([safe_div(ms[c]["ebit_rank"], ms[c]["ev"]) for c in df["cik"]], index=df.index)
            df["score_L1"] = (0.30 * pct_rank(x("roic_tang_med")) + 0.15 * pct_rank(x("roic_tang_min")) + 0.25 * pct_rank(ey)
                              + 0.10 * pct_rank(x("oe_conversion")) + 0.10 * pct_rank(x("eps_cagr_3yavg").fillna(0))
                              + 0.10 * pct_rank(-x("margin_cv")))
            for c, v in zip(df["cik"], df["score_L1"]):
                ms[c]["score_L1"] = v
        if lens == "L3b":
            for c in df["cik"]:
                ms[c]["ey_3y"] = 1 / ms[c]["pe_3y"] if isnum(ms[c]["pe_3y"]) else NAN
        if lens == "L5":
            for c in df["cik"]:
                mm = ms[c]
                mm["l5_score"] = safe_div(mm["fcf_avg5"], mm["mcap"]) + (-mm["shares_chg_5"] / 5 if isnum(mm["shares_chg_5"]) else NAN)
        if lens == "F":
            for c in df["cik"]:
                ms[c]["f_score"] = safe_div(ms[c]["fin_roe_med"], ms[c]["ptbv"])
        if lens == "INS":
            for c in df["cik"]:
                ms[c]["ins_score"] = safe_div(ms[c]["ins_oproe_med"], ms[c]["ptbv"])
        key, asc = RANK_KEY[lens]
        df[key] = [ms[c].get(key, NAN) for c in df["cik"]]
        df["_k"] = df[key].replace([np.inf], 1e18)
        if lens == "L2":
            df["_t"] = [-safe_div(ms[c]["net_debt"], ms[c]["mcap"]) for c in df["cik"]]
            df = df.sort_values(["_k", "_t"], ascending=[True, False], na_position="last")
        else:
            df = df.sort_values("_k", ascending=asc, na_position="last")
        df = df.drop(columns=["_k"] + (["_t"] if "_t" in df else [])).reset_index(drop=True)
        df["rank"] = np.arange(1, len(df) + 1)
        lens_df[lens] = df
    return lens_df


def load_studied(path):
    names = {}
    try:
        js = json.load(open(path))
        for n in js.get("names", []):
            ident = n.get("identifier", "")
            if "CIK" in ident:
                c = ident.split("CIK")[-1].strip().split()[0]
                names[int(c)] = n.get("name")
    except (OSError, ValueError):
        pass
    return names


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--scan-dir", required=True)
    ap.add_argument("--out-dir", default=HERE)
    ap.add_argument("--universe"), ap.add_argument("--prices"), ap.add_argument("--panel"), ap.add_argument("--latest")
    ap.add_argument("--nonusd"), ap.add_argument("--extra-frames"), ap.add_argument("--studied")
    ap.add_argument("--treasury-csv"), ap.add_argument("--fx-csv")
    ap.add_argument("--y-aaa", type=float, default=0.0612, help="Moody's Aaa, monthly average (see notes)")
    ap.add_argument("--y-aaa-date", default="2026-10")
    ap.add_argument("--fetch", action="store_true", help="fetch stage-2 companyfacts and price histories (resumable)")
    ap.add_argument("--max-stage2", type=int, default=300)
    ap.add_argument("--work-dir")
    ap.add_argument("--first-run-list", help="frozen first-run us_reading_list.csv (default: scan/triage_input/v1)")
    a = ap.parse_args()
    S = a.scan_dir
    U = a.universe or os.path.join(S, "us", "us_universe.csv")
    PR = a.prices or os.path.join(S, "us", "us_prices.csv")
    PN = a.panel or os.path.join(S, "us", "us_panel.csv.gz")
    LT = a.latest or os.path.join(S, "us", "us_latest.csv.gz")
    NU = a.nonusd or os.path.join(S, "us", "us_nonusd_reporters.csv")
    XF = a.extra_frames or os.path.join(S, "dl", "us_frames_extra")
    ST = a.studied or os.path.join(S, "studied", "studied_reprice.json")
    TC = a.treasury_csv or os.path.join(S, "dl", "treasury", "ust_2026.csv")
    FX = a.fx_csv or os.path.join(S, "dl", "il_rates", "boi_usd.csv")
    WK = a.work_dir or os.path.join(S, "us", "screen")
    CF = os.path.join(S, "dl", "us_companyfacts")
    SUB = os.path.join(S, "dl", "us_submissions")
    HD = os.path.join(S, "dl", "us_price_hist")
    for d in (WK, CF, HD, a.out_dir):
        os.makedirs(d, exist_ok=True)
    log = open(os.path.join(WK, "screen_us.log"), "a")

    def say(*x):
        s_ = " ".join(str(i) for i in x)
        print(s_, flush=True)
        log.write(s_ + "\n")
        log.flush()

    say(f"=== screen_us.py run {datetime.now(tz=None).isoformat(timespec='seconds')}Z")
    # ---------------- X13: rates carry dates
    ust = pd.read_csv(TC)
    ust["Date"] = pd.to_datetime(ust["Date"])
    row = ust.sort_values("Date").iloc[-1]
    y10, y10_date = float(row["10 Yr"]) / 100, row["Date"]
    sess_age = int(np.busday_count(y10_date.date(), LAST_SESSION.date()))
    assert sess_age <= 10, f"X13: y10 dated {y10_date} is older than ten sessions: the run stops"
    r = cv.hurdle(y10)
    fx = pd.read_csv(FX)
    fx = fx.sort_values("TIME_PERIOD").iloc[-1]
    usd_ils, fx_date = float(fx["OBS_VALUE"]), fx["TIME_PERIOD"]
    say(f"y10 {y10:.4f} dated {y10_date.date()} (Treasury daily par curve); r = {r:.4f}; USD/ILS {usd_ils} dated {fx_date} (Bank of Israel)")
    say(f"y_AAA {a.y_aaa:.4f} = Moody's Aaa monthly average {a.y_aaa_date} (search summary of FRED; UNVERIFIED; older than ten sessions, X13 departure for L3b)")
    run_meta = {"y10": y10, "y10_date": str(y10_date.date()), "r": r, "usd_ils": usd_ils, "fx_date": fx_date,
                "y_aaa": a.y_aaa, "y_aaa_date": a.y_aaa_date}

    # ---------------- inputs
    uni = read_csv(U)
    uni["cik"] = uni["cik"].astype(int)
    prices = read_csv(PR)
    class_prices = dict(zip(prices["symbol"], prices["last_sale"]))
    nonusd = read_csv(NU) if os.path.exists(NU) else pd.DataFrame(columns=["cik"])
    say(f"universe {len(uni)} CIKs; price symbols {len(prices)}")
    s1_cache = os.path.join(WK, "stage1_inputs.pkl")
    if os.path.exists(s1_cache) and os.path.getmtime(s1_cache) > max(os.path.getmtime(PN), os.path.getmtime(LT)):
        annual, latest_rows, extra_inst = pd.read_pickle(s1_cache)
        say("stage-1 inputs read from cache", s1_cache)
    else:
        extra_ann, extra_inst = load_extra_frames(XF)
        P = read_csv(PN)
        P["cik"] = P["cik"].astype(int)
        P = P[P["cik"].isin(set(uni["cik"]))]
        annual = panel_to_annual(P, extra_ann)
        Lt = read_csv(LT)
        Lt["cik"] = Lt["cik"].astype(int)
        latest_rows = {int(c): r_ for c, r_ in Lt[Lt["cik"].isin(set(uni["cik"]))].set_index("cik", drop=False).iterrows()}
        pd.to_pickle((annual, latest_rows, extra_inst), s1_cache)
    say(f"panel CIKs in universe {len(annual)}; latest rows {len(latest_rows)}")
    studied = load_studied(ST)

    # ---------------- section 3 pre-measure statuses (universe-level)
    pre = {}
    routes = {}
    sics = {}
    nonusd_units = {}
    if "cik" in nonusd:
        for _, rr in nonusd.iterrows():
            nonusd_units[int(rr["cik"])] = str(rr.get("units", rr.get("unit", "")))
    for _, u in uni.iterrows():
        c = int(u["cik"])
        sics[c] = u.get("sic")
        rt = u["route"]
        routes[c] = rt
        if u["x9_security_type"] != "pass":
            pre[c] = (f"excluded:{u['x9_security_type'].split(':', 1)[-1]}", "X9 security type")
        elif bool(u["out_of_mandate"]) or any(k in nonusd_units.get(c, "") for k in ("CNY", "HKD")):
            pre[c] = ("excluded:out_of_mandate", "X11: " + (str(u.get("x11_basis")) if not pd.isna(u.get("x11_basis")) else "CNY/HKD reporting currency"))
        elif bool(u["late_filer"]):
            pre[c] = ("quarantined:late_filer", f"X6b: NT form {u.get('latest_nt_date')} after the latest periodic report")
        elif u["x12_price"] != "pass":
            pre[c] = ("quarantined:price_undated", f"X12: {u['x12_price']}")
    say("pre-measure statuses:", pd.Series([v[0] for v in pre.values()]).value_counts().to_dict())

    # ---------------- REIT routing (3.1): SIC 6798 split on capex / revenue now that the REIT capex tags exist
    route_basis = dict(zip(uni["cik"], uni["route_basis"]))
    for c in annual:
        if routes.get(c) == "routing_undetermined" and f(sics.get(c)) == 6798:
            routes[c], route_basis[c] = reit_route(c, annual[c])

    # ---------------- stage 1 measurement
    def measure_all(cik_list, src):
        ms = {}
        for c in cik_list:
            if c in pre or c not in src[0]:
                continue
            ann, lat = src[0][c], src[1][c]
            try:
                m = measure(c, ann, lat, {}, routes[c], sics.get(c))
            except Exception as e:  # noqa: BLE001 - recorded as a quarantine, never dropped
                ms[c] = {"error": repr(e)}
                continue
            if m.get("n_years", 0) == 0:
                ms[c] = {"error": "no annual rows with revenue, EBIT or NI"}
                continue
            u = uni_by[c]
            market_value(m, lat, u, class_prices)
            # ROTC latest (L4)
            ser = m["_series"]
            b = lat["bs"]
            ca_, cl_, c_, ppe = f(b.get("ca")), f(b.get("cl")), f(b.get("c")), f(b.get("netppe"))
            if isnum(ca_) and isnum(cl_) and isnum(c_) and isnum(ppe) and isnum(m["ebit_rank"]):
                base = max(0.0, (ca_ - c_) - (cl_ - nz(b.get("st_debt")))) + ppe
                m["rotc_latest"] = m["ebit_rank"] / base if base > 0 else (math.inf if m["ebit_rank"] > 0 else NAN)
            else:
                m["rotc_latest"] = NAN
            # net debt change over five years (L5.2)
            a5 = ann[ann["fy"] <= m["latest_fy"] - 5]
            if len(a5):
                r5 = a5.iloc[-1]
                nd5 = nz(r5.get("d")) + nz(r5.get("oplease")) - nz(r5.get("c")) if isnum(f(r5.get("d"))) and isnum(f(r5.get("c"))) else NAN
                m["net_debt_chg5"] = m["net_debt"] - nd5 if isnum(nd5) and isnum(m["net_debt"]) else NAN
            else:
                m["net_debt_chg5"] = NAN
            price_ratios(m)
            ms[c] = m
        return ms

    uni_by = {int(r_["cik"]): r_ for _, r_ in uni.iterrows()}
    lat1 = {}
    for c in annual:
        if c in latest_rows:
            lat1[c] = latest_from_frames(latest_rows[c], annual[c], extra_inst)
    src1 = ({c: annual[c] for c in lat1}, lat1)
    for c in lat1:
        routes[c], route_basis[c] = property_route(routes.get(c), route_basis.get(c), sics.get(c), lat1[c]["bs"])
    t0 = time.time()
    ms1 = measure_all(list(uni_by), src1)
    say(f"stage 1 measured {len(ms1)} CIKs in {time.time() - t0:.0f}s")

    succ = {}
    SL = os.path.join(S, "us", "us_successor_links.csv")
    if os.path.exists(SL):
        for _, rr in read_csv(SL).iterrows():
            succ[int(rr["cik"])] = (int(rr["predecessor_cik"]), str(rr["predecessor_name"]), str(rr["evidence"]))
    sub_cache = {}

    def subs(c):
        if c not in sub_cache:
            sub_cache[c] = load_submissions(os.path.join(SUB, f"{c}.json.gz"))
        return sub_cache[c]

    def annual_filed(c):
        """Latest annual report form and date from the universe (EDGAR submissions)."""
        u = uni_by[c]
        best = None
        for col, form in (("latest_10k_date", "10-K"), ("latest_20f_date", "20-F"), ("latest_40f_date", "40-F")):
            d = u.get(col)
            if isinstance(d, str) and d and (best is None or d > best[1]):
                best = (form, d)
        return best

    def facts_not_loaded(c, why_default):
        """verification US-5, US-6: see facts_gap_status."""
        return facts_gap_status(annual_filed(c), why_default, succ.get(c))

    def section3(c, ms):
        """Section 3 before any lens: (status, reason) for a name that cannot reach a lens, else None."""
        if c in pre:
            return pre[c]
        if c not in ms:
            why = "no fundamentals in the frames panel" if c not in annual else "no latest record"
            if c in nonusd_units:
                why = f"reports in {nonusd_units[c]}: non-USD facts not loaded (frames are USD only)"
            return facts_not_loaded(c, why) or ("no_facts", why)
        m = ms[c]
        if "error" in m:
            if m["error"].startswith("no annual rows"):
                return facts_not_loaded(c, m["error"]) or ("no_facts", m["error"])
            return ("quarantined:measure_error", m["error"])
        if m["days_since_fy"] > 550:
            why = f"X6: latest FY ends {pd.Timestamp(m['latest_fy_end']).date()}, {m['days_since_fy']} days before the run"
            return facts_not_loaded(c, why + " in the loaded facts") or ("excluded:stale", why)
        rt = routes[c]
        if rt == "routing_undetermined":
            return ("quarantined:routing_undetermined", route_basis.get(c, ""))
        if m["x4_history"] != PASS:
            return ("excluded:history_gate", f"X4: fiscal years {m['fy_list']} do not cover FY2020-FY{m['latest_fy']}")
        if m["x2"] and not m["neg_equity_distributions"] and rt in ("general", "fee_fin"):
            return ("excluded:neg_equity_debt", f"X2: equity incl. NCI {m['e_nci']:.4g} <= 0 with debt {m['d']:.4g}")
        if isnum(m["shares_cagr"]) and m["shares_cagr"] > 0.05:
            return ("excluded:chronic_dilution", f"X3: basic shares CAGR {m['shares_cagr']:.1%} over W" +
                    (f" (X8 events {m['x8_events']})" if m.get("x8_events") else ""))
        if m["holdco"] and rt in ("general", "fee_fin"):
            return ("quarantined:holdco_nav_not_built", f"route holdco ({m['holdco_basis']}); H.1 look-through NAV needs 13D/13G holdings [BUILD]")
        return None

    def defects_of(c, m, lenses, final):
        """Data defects that keep a would-be pass (or watchlist name) out until read: see data_defects."""
        return data_defects(m, routes[c], lenses, final, subs(c) if final else None)

    l4_why = {}

    def l4_block(ms, final):
        """Names that section 3 or a data defect keeps out of L4: ranked only among clear names (verification S-US-3).
        Returns {cik: reason}; the reasons are kept for the no_lens text."""
        out = {}
        for c, m in ms.items():
            s3 = section3(c, ms) if "error" not in m else ("error", m["error"])
            if s3 is not None:
                out[c] = s3[0]
                continue
            d = defects_of(c, m, None, final)
            if d:
                out[c] = d[0].split("(")[0]
            elif final and not isnum(m.get("x5_median_traded_usd")):
                out[c] = "X5 liquidity unmeasured (stage-1 row)"
        l4_why.clear()
        l4_why.update(out)
        return out

    def statuses(ms, gres, lens_df, stage, stage2_set=frozenset()):
        """Exactly one status per universe CIK, with its reason."""
        st = {}
        lens_members = {}
        for lens, df in lens_df.items():
            for c, rk, res in zip(df["cik"], df["rank"], df["result"]):
                lens_members.setdefault(c, []).append((lens, int(rk), res))
        for c in uni_by:
            s3 = section3(c, ms)
            if s3 is not None:
                st[c] = s3
                continue
            m = ms[c]
            fl = m["flags"]
            rt = routes[c]
            mem = lens_members.get(c, [])
            res = gres.get(c, {})
            watch = res.get("_L1_quality", (None,))[0] == PASS or res.get("_L6_watch", (None,))[0] == PASS
            defects = defects_of(c, m, [l[0] for l in mem], stage == 2)
            passes = [x for x in mem if x[2] == PASS]
            pend = [x for x in mem if x[2] == PEND]
            # verification spec:US-3: a name kept out of the L4 ranking by a data defect, which would have ranked inside
            # the quota among all eligible names, is quarantined for that defect (not a silent no_lens)
            l4_hit = (not mem and res.get("L4_eligible", (FAIL,))[0] == PASS and c in l4_why
                      and isnum(f(m.get("l4_rank_all"))) and m["l4_rank_all"] <= QUOTA["L4"])
            reach = ",".join(l[0] for l in mem) or ("watchlist" if watch else "") or \
                (f"L4 (rank {m.get('l4_rank_all')} among all eligible names)" if l4_hit else "")
            if (mem or watch or l4_hit) and defects:
                st[c] = (f"quarantined:{defects[0].split('(')[0]}",
                         f"would reach {reach} but: {'; '.join(defects)}" + ("" if stage == 2 else " (stage 2 not run for this CIK)" if c not in stage2_set else ""))
                continue
            # X5 (verification S-US-7): a pass or a watchlist name with no measured turnover is not analysed
            if x5_unmeasured(stage, bool(passes or watch or l4_hit), m.get("x5_median_traded_usd")):
                st[c] = ("liquidity_unmeasured", "X5: no 60-session traded value measured (stage-1 row or no price history); would reach "
                         + (",".join(l[0] for l in passes) or reach or "watchlist"))
                continue
            if passes:
                labs = [l[0] for l in passes]
                st[c] = ("lens:" + ";".join(sorted(set(labs), key=LENS_ORDER.index)) if not set(labs) <= {"F", "INS", "ASSET"} else
                         "route:" + ";".join(sorted(set(labs), key=LENS_ORDER.index)),
                         "; ".join(f"{l} rank {k}" for l, k, _ in passes))
                if pend:
                    st[c] = (st[c][0], st[c][1] + "; pending: " + ",".join(l[0] for l in pend))
                continue
            if pend:
                st[c] = ("pending_stage2", "passes every measured gate of " + ",".join(l[0] for l in pend) + "; price-history legs not yet built")
                continue
            if res.get("_L1_quality", (None,))[0] == PASS:
                st[c] = ("watchlist", f"L1.1-L1.7 pass; L1.8 failed: EV/EBIT_norm {m['ev_ebit_norm']:.1f}" + (f", own_pctile {m.get('own_pctile'):.0f}" if isnum(m.get("own_pctile")) else ""))
                continue
            if res.get("_L6_watch", (None,))[0] == PASS:
                st[c] = ("watchlist", "L6.1-L6.3 pass; L6.4 price failed")
                continue
            if m["x10"]:
                sic_ = f(sics.get(c))
                cat = "pre_profit_biotech" if isnum(sic_) and 2833 <= sic_ <= 2836 else "persistent_losses"
                st[c] = (f"dropped_by_design:{cat}", "X10: EBIT_adj TTM <= 0 and <= 0 in two of the last three FYs; failed L3a, L2-cyc and L6")
                continue
            # no lens: the first failing gate of each lens tried, failed vs missing
            parts = []
            for lens, (r_, g) in res.items():
                if lens.startswith("_"):
                    continue
                if lens == "L4_eligible":
                    if r_ == PASS and isnum(f(m.get("l4_rank"))):
                        parts.append(f"L4: rank {int(m['l4_rank'])} outside quota {QUOTA['L4']}")
                    elif r_ == PASS:
                        parts.append(f"L4: eligible but not ranked ({l4_why.get(c, 'section-3 status or data defect')})")
                    continue
                bad = [(k, v) for k, v in g.items() if v in (FAIL, MISS)]
                if bad:
                    parts.append(f"{lens}:{bad[0][0]}={bad[0][1]}")
                elif r_ == PASS and lens == "L1":
                    parts.append("L1:outside quota")
            if not res:
                parts.append(f"route {rt}: no gates defined")
            st[c] = ("no_lens", "; ".join(parts) if parts else "passed no lens")
        return st, lens_members

    gres1 = evaluate(ms1, routes, sics, a.y_aaa)
    lens1 = rankings(ms1, gres1, l4_block(ms1, False))
    st1, mem1 = statuses(ms1, gres1, lens1, 1)
    c1 = pd.Series([v[0].split(":")[0] if not v[0].startswith(("lens", "route")) else "lens_or_route" for v in st1.values()]).value_counts()
    say("stage 1 statuses:", c1.to_dict())
    say("stage 1 lens survivors (pass+pending):", {k: len(v) for k, v in lens1.items()})

    # ---------------- stage 2 selection: every lens/route survivor (in quota order), the watchlist, the anchors,
    # then the next names by rank, up to --max-stage2
    order = []
    for lens in LENS_ORDER:
        if lens in lens1:
            order += list(lens1[lens]["cik"][: QUOTA[lens] + 10])
    anchors_sym = ["GOOGL", "JPM", "MU", "RIVN", "MNST"]
    sym2cik = dict(zip(uni["primary_symbol"], uni["cik"]))
    anchors = [int(sym2cik[s_]) for s_ in anchors_sym if s_ in sym2cik]
    wl = [c for c, v in st1.items() if v[0] == "watchlist"]
    wl.sort(key=lambda c: -f(ms1[c].get("roic_tang_med")) if isnum(ms1[c].get("roic_tang_med")) else 0)
    quarantined_pass = [c for c, v in st1.items() if v[0].startswith("quarantined:") and c in mem1]
    seen = []
    for c in anchors + list(studied) + order + wl[:40] + quarantined_pass:
        if c not in seen and c in uni_by:
            seen.append(c)
    head = len(seen)
    for lens in LENS_ORDER:
        if lens in lens1:
            for c in lens1[lens]["cik"][QUOTA[lens] + 10:]:
                if c not in seen:
                    seen.append(c)
    for c in wl[40:]:
        if c not in seen:
            seen.append(c)
    stage2 = seen[: a.max_stage2]
    say(f"stage 2 set: {len(stage2)} CIKs ({head} survivors, watchlist, quarantined passes, anchors and studied names first; then by rank)")
    with open(os.path.join(WK, "stage2_ciks.txt"), "w") as fh:
        fh.write("\n".join(str(c) for c in stage2))

    # ---------------- fetch (resumable; SEC <= 5/s one connection; Nasdaq ~1/s)
    if a.fetch:
        state_sec, state_nq = {}, {}
        for i, c in enumerate(stage2):
            p = os.path.join(CF, f"CIK{c:010d}.json.gz")
            if not os.path.exists(p) and not os.path.exists(p[:-8] + ".404"):
                rr = fetch_url(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{c:010d}.json", p, 0.5, state_sec)   # at most 2 requests a second (shared host)
                if i % 25 == 0:
                    say(f"companyfacts {i}/{len(stage2)} {c} {rr}")
        for i, c in enumerate(stage2):
            sym = str(uni_by[c]["primary_symbol"])
            safe = sym.replace("/", "_")
            p = os.path.join(HD, f"{safe}.json.gz")
            if not os.path.exists(p):
                url = f"https://api.nasdaq.com/api/quote/{sym}/historical?assetclass=stocks&fromdate=2016-11-25&todate=2026-11-28&limit=9999"
                rr = fetch_url(url, p, 1.0, state_nq)
                if i % 25 == 0:
                    say(f"price history {i}/{len(stage2)} {sym} {rr}")

    # ---------------- stage 2 rebuild
    ann2, lat2 = {}, {}
    cf_missing = []
    for c in stage2:
        p = os.path.join(CF, f"CIK{c:010d}.json.gz")
        if not os.path.exists(p):
            cf_missing.append(c)
            continue
        try:
            with gzip.open(p) as fh:
                js = json.load(fh)
            A2, L2 = cf_annual_and_latest(js)
        except Exception as e:  # noqa: BLE001
            say(f"companyfacts parse error {c}: {e!r}")
            A2, L2 = None, None
        if A2 is None or A2.empty:
            cf_missing.append(c)
            continue
        ann2[c], lat2[c] = A2, L2
    say(f"stage 2 rebuilt {len(ann2)} of {len(stage2)}; companyfacts missing or unusable {len(cf_missing)}")
    for c in ann2:
        if f(sics.get(c)) == 6798 and routes.get(c) in ("routing_undetermined", "bank", "asset"):
            routes[c], route_basis[c] = reit_route(c, ann2[c])
        if isnum(f(sics.get(c))) and 6500 <= f(sics.get(c)) <= 6553 and routes.get(c) in ("asset", "general", "routing_undetermined") \
                and uni_by[c]["route"] == "asset":
            routes[c], route_basis[c] = property_route("asset", route_basis.get(c), sics.get(c), lat2[c]["bs"])
    ms2 = measure_all(list(ann2), (ann2, lat2))
    for c, m in ms2.items():
        if "error" in m:
            continue
        sym = str(uni_by[c]["primary_symbol"]).replace("/", "_")
        h = load_hist(os.path.join(HD, f"{sym}.json.gz"))
        history_metrics(m, h, ann2[c], lat2[c], usd_ils)
        if isnum(m.get("x5_median_traded_usd")) and m["x5_median_traded_usd"] < m["x5_floor_usd"]:
            m["x5_below_floor"] = True
    # merge: stage-2 rows replace stage-1 rows; history legs not built for stage-1 rows stay pending -> fail closed in final
    msF = dict(ms1)
    msF.update(ms2)
    for c, m in msF.items():
        if "error" not in m and not m.get("_hist_built"):
            m["_hist_built"] = True     # final evaluation: an unbuilt history leg is missing, not pending
            m["stage"] = 1
            m.setdefault("px_vs_3y_high", NAN)
            m.setdefault("px_vs_10y_low", NAN)
            m.setdefault("own_pctile", NAN)
    for c, m in msF.items():
        if "error" not in m:
            m["stage"] = 2 if c in ms2 else 1
    gresF = evaluate(msF, routes, sics, a.y_aaa)
    lensF = rankings(msF, gresF, l4_block(msF, True))
    stF, memF = statuses(msF, gresF, lensF, 2, frozenset(ms2))
    # X5 below floor overrides a pass, a quarantine for the floor, and the other measured statuses (stage 2 only)
    for c, m in ms2.items():
        if "error" not in m and m.get("x5_below_floor") and stF[c][0].startswith(("lens", "route", "watchlist", "no_lens", "dropped_by_design", "quarantined:x5_below_floor", "liquidity_unmeasured")):
            stF[c] = ("below_floor", f"X5: median traded value of 60 sessions USD {m['x5_median_traded_usd']:,.0f} < ILS 50,000 = USD {m['x5_floor_usd']:,.0f} at {usd_ils} ({fx_date})")
    # unusual-year robustness on every stage-2 pass
    for c, m in ms2.items():
        if "error" in m or c not in memF:
            continue
        before = {l for l, k, rres in memF[c] if rres == PASS}
        if before:
            lost = unusual_year_test(m, routes[c], sics.get(c), a.y_aaa, before)
            m["unusual_year_dependence"] = lost
            if lost:
                m["flags"].add("passes_on_unusual_year")
    # status changes between the stages
    changes = []
    for c in stage2:
        s1_, sF_ = st1.get(c, ("", ""))[0], stF.get(c, ("", ""))[0]
        if s1_ != sF_:
            changes.append({"cik": c, "symbol": uni_by[c]["primary_symbol"], "name": uni_by[c]["sec_name"],
                            "stage1_status": s1_, "stage2_status": sF_, "stage1_reason": st1[c][1], "stage2_reason": stF[c][1],
                            "why": change_reason(ms1.get(c), msF.get(c), c in ms2)})
    pd.to_pickle({"ms1": ms1, "msF": msF, "st1": st1, "stF": stF, "lens1": lens1, "lensF": lensF, "routes": routes,
                  "route_basis": route_basis, "stage2": stage2, "changes": changes, "gresF": gresF, "run_meta": run_meta},
                 os.path.join(WK, "screen_state.pkl"))
    write_outputs(a, uni_by, msF, stF, lensF, gresF, routes, route_basis, st1, changes, stage2, ms2, studied, anchors_sym,
                  sym2cik, run_meta, say, cf_missing)


def change_reason(m1, m2, rebuilt):
    if not rebuilt:
        return "companyfacts not available: stage-1 row kept; pending history legs fail closed"
    if m1 is None or "error" in (m1 or {}):
        return "stage 1 had no usable row"
    diffs = []
    for k, lab in (("ebit_norm", "EBIT_norm"), ("ebit_adj_ttm", "EBIT_adj TTM"), ("mcap", "MCap"), ("roic_tang_med", "median ROIC_tang"),
                   ("oe_conversion", "OE conversion"), ("ni_norm_ttm", "NI_norm TTM"), ("ev_ebit_norm", "EV/EBIT_norm")):
        a_, b_ = f(m1.get(k)), f(m2.get(k))
        if isnum(a_) and isnum(b_) and abs(b_ - a_) > 0.10 * max(abs(a_), 1e-9):
            diffs.append(f"{lab} {a_:.4g}->{b_:.4g}")
        elif isnum(a_) != isnum(b_):
            diffs.append(f"{lab} {'missing' if not isnum(a_) else f'{a_:.4g}'}->{'missing' if not isnum(b_) else f'{b_:.4g}'}")
    if (m1.get("x7_fails") or "") != (m2.get("x7_fails") or ""):
        diffs.append(f"X7 '{m1.get('x7_fails')}'->'{m2.get('x7_fails')}'")
    for k in ("px_vs_3y_high", "own_pctile", "px_vs_10y_low"):
        if isnum(f(m2.get(k))):
            diffs.append(f"{k} {f(m2.get(k)):.2f}")
    fl1, fl2 = m1.get("flags", set()), m2.get("flags", set())
    if fl1 != fl2:
        diffs.append("flags +" + ",".join(sorted(fl2 - fl1)) + " -" + ",".join(sorted(fl1 - fl2)))
    return "; ".join(diffs[:8])


def fmt(x, nd=4):
    if isinstance(x, float) and math.isinf(x):
        return "inf" if x > 0 else "-inf"
    if isnum(x):
        return round(float(x), nd)
    return x


PUBLIC_FUNNEL_COLS = ["cik", "symbol", "name", "status", "reason", "stage1_status", "route", "route_basis", "sic", "price_date"]


def first_run_ciks(path):
    """CIKs on the frozen first-run reading list (triage_input/v1); None when the file is absent."""
    if not path or not os.path.exists(path):
        return None
    return {int(x) for x in pd.read_csv(path, comment="#")["cik"]}


def write_outputs(a, uni_by, ms, st, lens_df, gres, routes, route_basis, st1, changes, stage2, ms2, studied, anchors_sym,
                  sym2cik, run_meta, say, cf_missing):
    out = a.out_dir
    stamp = f"run 2026-11-28; prices of {LAST_SESSION.date()} (Nasdaq /info, else the 2026-11-25 list price, per row); " \
            f"fundamentals SEC XBRL frames (stage 1) and companyfacts (stage 2) fetched 2026-11-28; r={run_meta['r']:.2%} " \
            f"(y10 {run_meta['y10']:.2%} on {run_meta['y10_date']}); SCREEN ESTIMATES that rank names for reading, not buy signals"
    r = run_meta["r"]
    # ---------------- funnel
    fun = []
    for c, u in uni_by.items():
        s_, why = st[c]
        m = ms.get(c, {})
        fun.append({"cik": c, "symbol": u["primary_symbol"], "name": u["sec_name"], "status": s_, "reason": why,
                    "stage1_status": st1.get(c, ("",))[0], "route": routes.get(c), "route_basis": route_basis.get(c),
                    "sic": u.get("sic"), "price": u["last_sale"], "price_date": u["price_date"],
                    "mcap_usd": fmt(m.get("mcap"), 0) if "error" not in m else None,
                    "mcap_basis": m.get("mcap_basis") if "error" not in m else None,
                    "stage_of_row": m.get("stage") if "error" not in m else None,
                    "x15_ratio_vs_nasdaq": fmt(m.get("x15_ratio"), 3) if "error" not in m else None,
                    "x1_going_concern": "not_checked", "x5_turnover": (fmt(m.get("x5_median_traded_usd"), 0) if isnum(m.get("x5_median_traded_usd")) else "unmeasured")})
    F = pd.DataFrame(fun).sort_values(["status", "cik"])
    counts = F["status"].map(lambda s_: s_ if not s_.startswith(("lens:", "route:")) else s_.split(":")[0] + ":*").value_counts()
    # the public funnel carries no price, market value or turnover column (a whole-universe price list is a vendor
    # table); the full funnel stays in the work folder
    wk = a.work_dir or os.path.join(a.scan_dir, "us", "screen")
    os.makedirs(wk, exist_ok=True)
    with open(os.path.join(wk, "us_funnel_full.csv"), "w") as fh:
        fh.write(f"# us_funnel_full.csv (work copy, not public): every CIK with status, reason, price, market value and turnover; {stamp}; rows={len(F)}\n")
        F.to_csv(fh, index=False)
    with open(os.path.join(out, "us_funnel.csv"), "w") as fh:
        fh.write(f"# us_funnel.csv: every CIK of the US universe with one final status and its reason (no prices or market values: "
                 f"those stay in the work copy); {stamp}; rows={len(F)}\n")
        F[PUBLIC_FUNNEL_COLS].to_csv(fh, index=False)
    say("FINAL status counts:")
    for k, v in counts.items():
        say(f"  {k:<45}{v:>6}")
    detail = F["status"].value_counts()
    # ---------------- candidates
    cands = {c for c, v in st.items() if v[0].startswith(("lens:", "route:")) or v[0] == "watchlist"}
    rows = []
    for c in cands:
        m = ms[c]
        lenses = st[c][0].split(":", 1)[1].split(";") if st[c][0].startswith(("lens", "route")) else []
        if "watchlist" == st[c][0]:
            m["_l6_watch"] = gres[c].get("_L6_watch", (None,))[0] == PASS and gres[c].get("_L1_quality", (None,))[0] != PASS
        v = value_range(m, lenses, r, routes[c])
        u = uni_by[c]
        ranks = {l: k for l, k, res in [(x[0], x[1], x[2]) for x in []]}
        rk = {}
        for lens, df in lens_df.items():
            hit = df[df["cik"] == c]
            if len(hit):
                rk[lens] = int(hit["rank"].iloc[0])
        fl = set(m["flags"])
        if len(lenses) >= 3:
            fl.add("multi_lens")
        if 7 <= m["n_years"] <= 9:
            fl.add("history_lt10")
        if isnum(m.get("roic_tang_med")) and f(m["roic_tang_med"]) >= 0.20 and f(m["roic_tang_min"]) >= 0.10:
            fl.add("tierA_candidate")
        rows.append({
            "cik": c, "symbol": u["primary_symbol"], "all_common_symbols": u.get("common_symbols"), "name": u["sec_name"],
            "status": st[c][0], "lens_ranks": ";".join(f"{k}={v_}" for k, v_ in rk.items()), "route": routes[c],
            "sic": u.get("sic"), "industry": u.get("industry"), "stage_of_row": m["stage"],
            "price": m["price"], "price_date": m["price_date"], "currency": "USD", "fx_used": "none (USD reporter)",
            "shares_used": fmt(m.get("shares_used"), 0), "shares_basis": m.get("shares_basis"),
            "mcap_usd_m": fmt(m["mcap"] / 1e6, 1) if isnum(m["mcap"]) else None, "mcap_basis": m["mcap_basis"],
            "x15_ratio_vs_nasdaq": fmt(m.get("x15_ratio"), 3), "ev_usd_m": fmt(m["ev"] / 1e6, 1) if isnum(m["ev"]) else None,
            "latest_fy": m["latest_fy"], "latest_fy_end": str(pd.Timestamp(m["latest_fy_end"]).date()), "n_years": m["n_years"],
            "ttm_end": m.get("ttm_end"), "bs_date": m.get("bs_date"), "rev_ttm_m": fmt(m["rev_ttm"] / 1e6, 1) if isnum(m["rev_ttm"]) else None,
            "ebit_adj_ttm_m": fmt(m["ebit_adj_ttm"] / 1e6, 1) if isnum(m["ebit_adj_ttm"]) else None,
            "ebit_norm_m": fmt(m["ebit_norm"] / 1e6, 1) if isnum(m.get("ebit_norm")) else None, "cyclical": m["cyclical"],
            "op_margin_med": fmt(m["op_margin_med"]), "margin_cv": fmt(m["margin_cv"]),
            "roic_tang_med": fmt(m["roic_tang_med"]), "roic_tang_min": fmt(m["roic_tang_min"]), "rotc_med": fmt(m["rotc_med"]),
            "oe_conversion": fmt(m["oe_conversion"]), "rev_cagr_5": fmt(m["rev_cagr_5"]), "rev_ps_cagr": fmt(m["rev_ps_cagr"]),
            "eps_cagr_3yavg": fmt(m["eps_cagr_3yavg"]), "shares_cagr": fmt(m["shares_cagr"]), "shares_chg_5": fmt(m["shares_chg_5"]),
            "net_debt_m": fmt(m["net_debt"] / 1e6, 1) if isnum(m["net_debt"]) else None, "nd_to_ebit5": fmt(m["nd_to_ebit5"]),
            "interest_cover": fmt(m["interest_cover"], 2) if not m["debt_free_or_net_cash"] else "debt_free_or_net_cash",
            "current_ratio": fmt(m["current_ratio"], 2), "ev_ebit_norm": fmt(m["ev_ebit_norm"], 2), "ev_ebit_ttm": fmt(m["ev_ebit_ttm"], 2),
            "ev_fcf_w": fmt(m["ev_fcf_w"], 2), "pe_norm": fmt(m["pe_norm"], 2), "ptbv": fmt(m["ptbv"], 2),
            "ncav_to_mcap": fmt(m["ncav_to_mcap"], 2), "dempster_to_mcap": fmt(m["dempster_to_mcap"], 2),
            "own_pctile": fmt(m.get("own_pctile"), 1), "px_vs_3y_high": fmt(m.get("px_vs_3y_high"), 3), "px_vs_10y_low": fmt(m.get("px_vs_10y_low"), 3),
            "x5_median_traded_usd": fmt(m.get("x5_median_traded_usd"), 0),
            "fin_roe_med": fmt(m["fin_roe_med"]), "fin_roa_med": fmt(m["fin_roa_med"]), "eq_to_assets": fmt(m["eq_to_assets"]),
            "ffo_multiple": fmt(m["ffo_multiple"], 2),
            "suggested_tier": v.get("suggested_tier"), "required_margin": fmt(v.get("required_margin"), 3),
            "data_additions": fmt(v.get("data_additions"), 3), "epv_ps": fmt(v.get("epv_ps"), 2), "dcf_ps": fmt(v.get("dcf_ps"), 2),
            "ncav_ps": fmt(v.get("ncav_ps"), 2), "dempster_ps": fmt(v.get("dempster_ps"), 2),
            "other_value_ps": fmt(v.get("epv_bank_ni_ps", v.get("epv_ins_niop_ps", v.get("epv_ffo_ps"))), 2),
            "base_value_ps": fmt(v.get("base_ps"), 2), "screen_buy_price": fmt(v.get("buy_price"), 2),
            "price_to_base": fmt(v.get("price_to_base"), 3), "price_to_buy": fmt(v.get("price_to_buy"), 3),
            "method_spread": fmt(v.get("method_spread"), 3), "g1_used": fmt(v.get("g1"), 4), "roiic_used": fmt(v.get("roiic"), 4),
            "implied_growth": fmt(v.get("implied_growth"), 4), "dcf_terminal_share": fmt(v.get("dcf_terminal_share"), 3),
            "flags": ";".join(sorted(fl | ({"value_outlier"} if v.get("value_outlier") else set()) | ({"methods_disagree"} if v.get("methods_disagree") else set()))),
            "unusual_year_dependence": m.get("unusual_year_dependence", ""), "debt_basis": m.get("d_basis"), "ffo_basis": m.get("ffo_basis") if routes[c] == "asset" else "",
            "x7_fails_latest_fy": m.get("x7_fails", ""), "x8_events": m.get("x8_events", ""),
            "ebit_basis_latest": m["_series"]["ebit_basis"][-1], "already_studied": studied.get(c, ""),
            "x1_going_concern": "not_checked", "status_reason": st[c][1]})
    C = pd.DataFrame(rows)
    if not C.empty:
        C["_o"] = C["status"].map(lambda s_: 0 if s_.startswith("lens") else (1 if s_.startswith("route") else 2))
        C = C.sort_values(["_o", "price_to_base"], na_position="last").drop(columns=["_o"])
    with open(os.path.join(out, "us_candidates.csv"), "w") as fh:
        fh.write(f"# us_candidates.csv: every lens or route pass and the watchlist, with metrics, flags and a mechanical value range; {stamp}; rows={len(C)}\n")
        C.to_csv(fh, index=False)
    # ---------------- price-to-base distribution of lens survivors
    lens_rows = C[C["status"].str.startswith(("lens", "route"))] if not C.empty else C
    ptb = pd.to_numeric(lens_rows["price_to_base"], errors="coerce").dropna() if not C.empty else pd.Series(dtype=float)
    dist = {"n_survivors": int(len(lens_rows)), "n_with_base": int(len(ptb))}
    if len(ptb):
        dist.update({"q25": round(float(ptb.quantile(0.25)), 3), "median": round(float(ptb.median()), 3), "q75": round(float(ptb.quantile(0.75)), 3),
                     "min": round(float(ptb.min()), 3), "max": round(float(ptb.max()), 3)})
        for t in (0.5, 0.67, 0.75, 1.0):
            dist[f"below_{t}"] = int((ptb < t).sum())
    say("price-to-base distribution of lens and route survivors:", dist)
    # ---------------- reading list: round robin over lenses with survivors, best first; no duplicates; studied names skipped
    pool = {lens: [c for c in df["cik"] if st.get(c, ("",))[0].startswith(("lens", "route")) and lens in st[c][0].split(":", 1)[1].split(";")]
            for lens, df in lens_df.items()}
    chosen, why_lens = [], {}
    ptr = {lens: 0 for lens in pool}
    while len(chosen) < 36:
        progressed = False
        for lens in LENS_ORDER:
            if lens not in pool:
                continue
            while ptr[lens] < len(pool[lens]):
                c = pool[lens][ptr[lens]]
                ptr[lens] += 1
                if c in chosen or c in studied:
                    continue
                chosen.append(c)
                why_lens[c] = lens
                progressed = True
                break
            if len(chosen) >= 36:
                break
        if not progressed:
            break
    if len(chosen) < 36:
        wlc = C[C["status"] == "watchlist"].sort_values("roic_tang_med", ascending=False) if not C.empty else C
        for c in wlc["cik"] if not C.empty else []:
            if c not in chosen and c not in studied and len(chosen) < 36:
                chosen.append(c)
                why_lens[c] = "watchlist"
    RL = []
    for i, c in enumerate(chosen):
        m = ms[c]
        row = C[C["cik"] == c].iloc[0]
        checks = reading_checks(m, row, routes[c])
        RL.append({"order": i + 1, "list": "read_first" if i < 24 else "reserve", "cik": c, "symbol": row["symbol"], "name": row["name"],
                   "chosen_for": WHY.get(why_lens[c], why_lens[c]), "lens_ranks": row["lens_ranks"], "status": row["status"],
                   "price": row["price"], "price_date": row["price_date"], "mcap_usd_m": row["mcap_usd_m"],
                   "ev_ebit_norm": row["ev_ebit_norm"], "roic_tang_med": row["roic_tang_med"], "ptbv": row["ptbv"],
                   "suggested_tier": row["suggested_tier"], "base_value_ps": row["base_value_ps"], "price_to_base": row["price_to_base"],
                   "method_spread": row["method_spread"], "screen_buy_price": row["screen_buy_price"], "flags": row["flags"], "check_first": checks})
    RLd = pd.DataFrame(RL)
    fr = first_run_ciks(a.first_run_list or os.path.join(a.scan_dir, "triage_input", "v1", "us_reading_list.csv"))
    if not RLd.empty:
        RLd["first_run"] = ["unknown" if fr is None else ("yes" if int(c_) in fr else "no") for c_ in RLd["cik"]]
    with open(os.path.join(out, "us_reading_list.csv"), "w") as fh:
        fh.write(f"# us_reading_list.csv: 24 names to read first (each lens with survivors represented, no name twice, studied names left out) plus a reserve of 12; first_run = yes when the name was on the first run's list (frozen copy triage_input/v1); {stamp}; rows={len(RLd)}\n")
        RLd.to_csv(fh, index=False)
    # ---------------- stage changes
    CH = pd.DataFrame(changes)
    with open(os.path.join(out, "us_stage_changes.csv"), "w") as fh:
        fh.write(f"# us_stage_changes.csv: names whose status changed between stage 1 (frames) and stage 2 (companyfacts + price history); {stamp}; rows={len(CH)}\n")
        CH.to_csv(fh, index=False)
    # ---------------- gate statistics (failed vs missing; spec 10.4)
    gs = {}
    for c, res in gres.items():
        if st.get(c, ("",))[0].startswith(("excluded", "no_facts")):
            continue
        for lens, (r_, g) in res.items():
            if lens.startswith("_"):
                continue
            for k, v in g.items():
                gs.setdefault((lens, k), {PASS: 0, FAIL: 0, MISS: 0, PEND: 0})[v] += 1
    GS = pd.DataFrame([{"lens": k[0], "gate": k[1], **v} for k, v in gs.items()])
    with open(os.path.join(out, "us_gate_stats.csv"), "w") as fh:
        fh.write(f"# us_gate_stats.csv: per gate, names that passed, failed, or were missing the data (fail closed), final stage; {stamp}; rows={len(GS)}\n")
        GS.to_csv(fh, index=False)
    # ---------------- anchors
    anc = []
    for s_ in anchors_sym:
        c = sym2cik.get(s_)
        if c is None:
            continue
        c = int(c)
        m = ms.get(c, {})
        res = gres.get(c, {})
        anc.append({"symbol": s_, "cik": c, "name": uni_by[c]["sec_name"], "status": st[c][0], "reason": st[c][1],
                    "route": routes.get(c), "stage_of_row": m.get("stage"),
                    "gates": "; ".join(f"{l}:" + ",".join(f"{k}={v}" for k, v in g.items()) for l, (rr_, g) in res.items() if not l.startswith("_") and g),
                    "ev_ebit_norm": fmt(m.get("ev_ebit_norm"), 2), "roic_tang_med": fmt(m.get("roic_tang_med")), "roic_tang_min": fmt(m.get("roic_tang_min")),
                    "margin_cv": fmt(m.get("margin_cv")), "oe_conversion": fmt(m.get("oe_conversion")), "own_pctile": fmt(m.get("own_pctile"), 1),
                    "px_vs_3y_high": fmt(m.get("px_vs_3y_high"), 3), "net_debt_m": fmt(f(m.get("net_debt")) / 1e6, 0),
                    "ebit_norm_m": fmt(f(m.get("ebit_norm")) / 1e6, 0), "ebit_adj_ttm_m": fmt(f(m.get("ebit_adj_ttm")) / 1e6, 0),
                    "ni_ttm_m": fmt(f(m.get("ni_ttm")) / 1e6, 0), "mcap_m": fmt(f(m.get("mcap")) / 1e6, 0),
                    "flags": ";".join(sorted(m.get("flags", set()))) if m else "", "unusual_year_dependence": m.get("unusual_year_dependence", "")})
        if m and "error" not in m and st[c][0] not in ("watchlist",) and not st[c][0].startswith(("lens", "route")):
            v = value_range(m, [], r, routes[c]) if routes.get(c) in ("general", "fee_fin", "bank") else {}
            anc[-1].update({"base_value_ps": fmt(v.get("base_ps"), 2), "price_to_base": fmt(v.get("price_to_base"), 3), "epv_ps": fmt(v.get("epv_ps"), 2),
                            "dcf_ps": fmt(v.get("dcf_ps"), 2), "implied_growth": fmt(v.get("implied_growth"), 4)})
        else:
            row = C[C["cik"] == c]
            if len(row):
                anc[-1].update({"base_value_ps": row["base_value_ps"].iloc[0], "price_to_base": row["price_to_base"].iloc[0],
                                "epv_ps": row["epv_ps"].iloc[0], "dcf_ps": row["dcf_ps"].iloc[0], "implied_growth": row["implied_growth"].iloc[0]})
    AN = pd.DataFrame(anc)
    with open(os.path.join(out, "us_anchors.csv"), "w") as fh:
        fh.write(f"# us_anchors.csv: sanity anchors (a wide-moat compounder studied in October, a bank, a deep cyclical, a loss-maker, a net-cash compounder); {stamp}; rows={len(AN)}\n")
        AN.to_csv(fh, index=False)
    summ = {"status_counts": {k: int(v) for k, v in detail.items()}, "status_groups": {k: int(v) for k, v in counts.items()},
            "price_to_base": dist, "lens_survivors": {k: int(len(pool.get(k, []))) for k in LENS_ORDER},
            "n_candidates": int(len(C)), "n_reading": int(len(RLd)), "stage2_n": len(stage2), "stage2_rebuilt": len(ms2),
            "stage2_cf_missing": len(cf_missing), "stage_changes": int(len(CH)), "run_meta": run_meta,
            "flag_counts_survivors": flag_counts(C),
            "design_exceptions": {"L1.3_no_gp_skipped": int(sum(1 for c_, m_ in ms.items() if "error" not in m_ and m_.get("no_gp")
                                                                and not st[c_][0].startswith(("excluded", "no_facts", "quarantined")))),
                                  "L1.4_growth_capex_rescue": int(sum(1 for m_ in ms.values() if m_.get("l14_growth_capex_rescue")))}}
    with open(os.path.join(out, "us_screen_summary.json"), "w") as fh:
        json.dump(summ, fh, indent=1, default=str)
    say("lens survivors (final):", summ["lens_survivors"])
    say(f"candidates {len(C)}; reading list {len(RLd)}; stage changes {len(CH)}")


def flag_counts(C):
    out = {}
    if C.empty:
        return out
    surv = C[C["status"].str.startswith(("lens", "route"))]
    for fl in surv["flags"].fillna(""):
        for x in fl.split(";"):
            if x:
                out[x] = out.get(x, 0) + 1
    out["_n"] = int(len(surv))
    return out


def reading_checks(m, row, route):
    """What a reader must check first, from the row's own flags and data gaps."""
    ch = ["X1: read the auditor's report and every filing since the period end for going-concern doubt (not screened)"]
    fl = m["flags"]
    rf = str(row.get("flags"))
    if "methods_disagree" in rf:
        ch.append(f"valuation methods differ by {float(row['method_spread']):.0%} (> 30%): reconcile EPV and DCF before using the base")
    if "pending_deal_filings" in fl:
        ch.append("merger, tender or S-4 filings in the last year: the price may follow a deal, not the business")
    if "8k_2.01_or_8.01_after_bs" in fl:
        ch.append("8-K item 2.01 or 8.01 after the balance sheet: asset sale or special distribution between the book and the price?")
    if "as_converted_shares" in fl or "temp_equity_debt_like" in fl:
        ch.append("convertible or redeemable securities: rebuild the share count and the equity bridge from the filing")
    if "fin_subsidiary_cash_not_credited" in fl:
        ch.append("equity under 10% of assets: financial subsidiary consolidated; value the parent's own cash and debt")
    if m.get("d_basis") == "no_debt_tag_zero" and route in ("general", "fee_fin"):
        ch.append("no debt tag on the balance sheet: debt read as zero; confirm from the debt note")
    if "debt_fallback_lower_bound" in fl:
        ch.append("debt taken from a fallback tag (a lower bound): rebuild total debt from the debt note")
    if "bs_older_than_9_months" in fl:
        ch.append("balance sheet older than nine months: read the latest interim (6-K) before any ratio")
    if route in ("bank", "insurer", "asset"):
        ch.append("route pass: the tier (and so the margin) is assigned in reading; the screen uses Tier C")
    if "value_outlier" in rf:
        ch.append("price-to-base below 0.2 or above 5: check shares, the price and the latest filing before anything else")
    if "ev_negative" in fl:
        ch.append("EV <= 0 (cash above market value): is the cash real, unencumbered and outside a burn?")
    if m.get("unusual_year_dependence"):
        ch.append(f"passes {m['unusual_year_dependence']} only with one unusual year: confirm it is recurring earning power")
    if "tax_oneoff" in fl:
        ch.append("tax one-off (NI above pre-tax income or a valuation-allowance release): NI_norm rests on PBT x (1-t)")
    if "endogenous_addback" in fl:
        ch.append("impairment or recurring restructuring added back: burden of proof that EBIT_adj is forward earning power (+10 margin)")
    if "ebit_from_components" in fl or "ebit_proxy" in fl:
        ch.append("operating income not tagged: EBIT built from components or a proxy; rebuild from the income statement")
    if "ttm_below_norm" in fl:
        ch.append("TTM EBIT below 70% of normalised: is the fall cyclical or the franchise?")
    if "ttm_above_norm" in fl:
        ch.append("TTM EBIT above 150% of normalised: possible peak")
    if "margin_expansion" in fl:
        ch.append("margin expansion: is the higher margin permanent?")
    if "x15_mismatch" in fl or "multi_class" in fl or "adr" in fl:
        ch.append("share count: rebuild MCap per class (and the ADS ratio) from the cover page")
    if "growth_capex_charged" in fl:
        ch.append("full capex charged in some years (NetPPE or depreciation missing): owner earnings understated")
    if "sbc_zero_assumed_some_years" in fl:
        ch.append("SBC untagged in some years and read as zero: check the cash-flow statement")
    if "acquirer" in fl:
        ch.append("acquirer: owner earnings after acquisitions, goodwill quality")
    if "annual_basis" in fl:
        ch.append("ratios on the annual figure (no interim TTM): read the latest 10-Q")
    if "l23_single_leg" in fl:
        ch.append("L2.3 passed on EV/EBIT_norm alone")
    if route == "bank":
        ch.append("bank: loan-loss stress test (how much of the book can go bad before earnings reach zero)")
    if route == "insurer":
        ch.append("insurer: reserve development, cost of float, investment leverage")
    if route == "asset":
        ch.append("REIT: FFO proxy is NI + D&A - gains; check AFFO, lease maturities and debt maturities")
    if m.get("stage") == 1:
        ch.append("stage-1 (frames) row: companyfacts not rebuilt for this name")
    return " | ".join(ch[:9])


if __name__ == "__main__":
    main()
