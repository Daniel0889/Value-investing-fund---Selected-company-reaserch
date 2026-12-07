"""Stage 1b - build the cross-sectional panel and compute the screen metrics.

Input : the cache written by s1_fetch.py (Nasdaq listing file, SEC XBRL frames,
        SEC submissions identity records) and a small FX table.
Output: panel.csv  - one row per listed company with five years of reported figures
        and every derived ratio (reported data only; no estimates).
Usage : python3 s1_build.py <cache_dir> <out_dir>
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import warnings

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore", category=pd.errors.PerformanceWarning)

YEARS = [2021, 2022, 2023, 2024, 2025]
INST = ["CY2021Q4I", "CY2022Q4I", "CY2023Q4I", "CY2024Q1I", "CY2024Q2I", "CY2024Q3I", "CY2024Q4I",
        "CY2025Q1I", "CY2025Q2I", "CY2025Q3I", "CY2025Q4I", "CY2026Q1I", "CY2026Q2I", "CY2026Q3I"]
QUARTERLY_FROM = INST.index("CY2024Q1I")      # consecutive quarters start here
IFRS_UNITS = ["USD", "CAD", "EUR", "CNY", "GBP", "ILS", "BRL", "JPY"]

cache, out = Path(sys.argv[1]), Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
FX = json.loads((cache / "fx.json").read_text())       # unit -> USD per unit
FX["USD"] = 1.0


def frame(tax: str, tag: str, unit: str, period: str) -> pd.Series:
    f = cache / "frames" / f"{tax}__{tag}__{unit}__{period}.json"
    if not f.exists():
        return pd.Series(dtype=float)
    data = json.loads(f.read_text()).get("data", [])
    if not data:
        return pd.Series(dtype=float)
    s = pd.DataFrame(data).drop_duplicates("cik").set_index("cik")["val"].astype(float)
    return s * FX.get(unit, 1.0) if unit != "shares" else s


def concept(tags: dict[str, list[str]], period: str, how: str = "max") -> pd.Series:
    """Combine alternative tags for one concept. `how`: max | first | sum."""
    cols = []
    for tax, names in tags.items():
        units = ["USD"] if tax != "ifrs-full" else IFRS_UNITS
        for n in names:
            for u in units:
                s = frame(tax, n, u, period)
                if len(s):
                    cols.append(s.rename(f"{tax}:{n}:{u}"))
    if not cols:
        return pd.Series(dtype=float)
    df = pd.concat(cols, axis=1)
    if how == "max":
        return df.max(axis=1)
    if how == "sum":
        return df.sum(axis=1, min_count=1)
    return df.bfill(axis=1).iloc[:, 0]


G, I = "us-gaap", "ifrs-full"
FLOWS = {
    "rev": ({G: ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax",
                 "RevenueFromContractWithCustomerIncludingAssessedTax", "SalesRevenueNet",
                 "RevenuesNetOfInterestExpense", "RegulatedAndUnregulatedOperatingRevenue"],
             I: ["Revenue"]}, "max"),
    "ebit_rep": ({G: ["OperatingIncomeLoss"], I: ["ProfitLossFromOperatingActivities"]}, "first"),
    "pretax": ({G: ["IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
                    "IncomeLossFromContinuingOperationsBeforeIncomeTaxesMinorityInterestAndIncomeLossFromEquityMethodInvestments"],
                I: ["ProfitLossBeforeTax"]}, "first"),
    "tax": ({G: ["IncomeTaxExpenseBenefit"], I: ["IncomeTaxExpenseContinuingOperations"]}, "first"),
    "ni": ({G: ["NetIncomeLoss", "ProfitLoss"], I: ["ProfitLoss"]}, "first"),
    "da": ({G: ["DepreciationDepletionAndAmortization", "DepreciationAndAmortization",
                "DepreciationAmortizationAndAccretionNet", "Depreciation"],
            I: ["DepreciationAndAmortisationExpense", "AdjustmentsForDepreciationAndAmortisationExpense",
                "DepreciationAmortisationAndImpairmentLossReversalOfImpairmentLossRecognisedInProfitOrLoss"]}, "max"),
    "cfo": ({G: ["NetCashProvidedByUsedInOperatingActivities"], I: ["CashFlowsFromUsedInOperatingActivities"]}, "first"),
    "capex_ppe": ({G: ["PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets",
                       "PaymentsToAcquireOtherPropertyPlantAndEquipment", "PaymentsToAcquireMachineryAndEquipment",
                       "PaymentsForConstructionInProcess", "PaymentsForCapitalImprovements",
                       "PaymentsToAcquireOtherProductiveAssets"],
                   I: ["PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities"]}, "max"),
    "capex_og": ({G: ["PaymentsToAcquireOilAndGasPropertyAndEquipment", "PaymentsToExploreAndDevelopOilAndGasProperties",
                      "PaymentsToAcquireOilAndGasProperty"]}, "max"),
    "capex_mine": ({G: ["PaymentsToAcquireMiningAssets"]}, "max"),
    "capex_redev": ({G: ["PaymentsToDevelopRealEstateAssets", "PaymentsToAcquireAndDevelopRealEstate"]}, "max"),
    "capex_intang": ({G: ["PaymentsToAcquireIntangibleAssets", "PaymentsToDevelopSoftware"],
                      I: ["PurchaseOfIntangibleAssetsClassifiedAsInvestingActivities"]}, "sum"),
    "acq_biz": ({G: ["PaymentsToAcquireBusinessesNetOfCashAcquired"],
                 I: ["CashFlowsUsedInObtainingControlOfSubsidiariesOrOtherBusinessesClassifiedAsInvestingActivities"]}, "first"),
    "acq_other": ({G: ["PaymentsToAcquireRealEstate", "PaymentsToAcquireCommercialRealEstate",
                       "PaymentsToAcquireEquityMethodInvestments",
                       "PaymentsToAcquireInterestInSubsidiariesAndAffiliates"]}, "sum"),
    "rd": ({G: ["ResearchAndDevelopmentExpense"], I: ["ResearchAndDevelopmentExpense"]}, "first"),
    "interest": ({G: ["InterestExpense", "InterestExpenseNonoperating", "InterestExpenseDebt", "InterestPaidNet"],
                  I: ["FinanceCosts", "InterestExpense"]}, "max"),
    "cap_interest": ({G: ["InterestCostsCapitalized", "InterestPaidCapitalized"]}, "max"),
    "buyback": ({G: ["PaymentsForRepurchaseOfCommonStock"], I: ["PaymentsToAcquireOrRedeemEntitysShares"]}, "first"),
    "div": ({G: ["PaymentsOfDividends", "PaymentsOfDividendsCommonStock"],
             I: ["DividendsPaidClassifiedAsFinancingActivities"]}, "max"),
    "issuance": ({G: ["ProceedsFromIssuanceOfCommonStock"]}, "first"),
    "sbc": ({G: ["ShareBasedCompensation"]}, "first"),
    "impair": ({G: ["AssetImpairmentCharges"]}, "first"),
}
STOCKS = {
    "assets": ({G: ["Assets"], I: ["Assets"]}, "first"),
    "cur_liab": ({G: ["LiabilitiesCurrent"], I: ["CurrentLiabilities"]}, "first"),
    "cur_assets": ({G: ["AssetsCurrent"], I: ["CurrentAssets"]}, "first"),
    "equity": ({G: ["StockholdersEquity", "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"],
                I: ["EquityAttributableToOwnersOfParent", "Equity"]}, "first"),
    "cash_only": ({G: ["CashAndCashEquivalentsAtCarryingValue",
                       "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents"],
                   I: ["CashAndCashEquivalents"]}, "first"),
    "cash_sti": ({G: ["CashCashEquivalentsAndShortTermInvestments"]}, "first"),
    "sti": ({G: ["ShortTermInvestments", "MarketableSecuritiesCurrent",
                 "AvailableForSaleSecuritiesDebtSecuritiesCurrent"],
             I: ["OtherCurrentFinancialAssets", "CurrentFinancialAssets"]}, "max"),
    "debt_a": ({G: ["DebtLongtermAndShorttermCombinedAmount"], I: ["Borrowings"]}, "first"),
    "ltd_total": ({G: ["LongTermDebt"]}, "first"),
    "stb": ({G: ["ShortTermBorrowings"], I: ["CurrentBorrowings", "ShorttermBorrowings"]}, "max"),
    "ltd_nc": ({G: ["LongTermDebtNoncurrent"],
                I: ["NoncurrentBorrowings", "LongtermBorrowings", "NoncurrentPortionOfNoncurrentBorrowings"]}, "max"),
    "ltd_cur": ({G: ["LongTermDebtCurrent", "DebtCurrent"], I: ["CurrentPortionOfLongtermBorrowings"]}, "max"),
    "ltd_lease": ({G: ["LongTermDebtAndCapitalLeaseObligations"]}, "first"),
    "ltd_lease_cur": ({G: ["LongTermDebtAndCapitalLeaseObligationsCurrent"]}, "first"),
    "debt_pieces": ({G: ["NotesPayable", "SeniorNotes", "ConvertibleNotesPayable", "LongTermLineOfCredit",
                         "SecuredDebt", "UnsecuredDebt", "ConvertibleDebtNoncurrent",
                         "ConvertibleNotesPayableNoncurrent", "LongTermNotesPayable",
                         "OtherLongTermDebtNoncurrent"]}, "sum"),
    "loc": ({G: ["LineOfCredit"]}, "first"),
    "ppe_net": ({G: ["PropertyPlantAndEquipmentNet",
                     "PropertyPlantAndEquipmentAndFinanceLeaseRightOfUseAssetAfterAccumulatedDepreciationAndAmortization",
                     "OilAndGasPropertyFullCostMethodNet", "OilAndGasPropertySuccessfulEffortMethodNet",
                     "RealEstateInvestmentPropertyNet"],
                 I: ["PropertyPlantAndEquipment"]}, "max"),
    "ppe_gross": ({G: ["PropertyPlantAndEquipmentGross"]}, "first"),
    "cip": ({G: ["ConstructionInProgressGross", "DevelopmentInProcess"], I: ["ConstructionInProgress"]}, "max"),
    "intang": ({G: ["IntangibleAssetsNetExcludingGoodwill", "FiniteLivedIntangibleAssetsNet"],
                I: ["IntangibleAssetsOtherThanGoodwill"]}, "max"),
    "goodwill": ({G: ["Goodwill"], I: ["Goodwill"]}, "first"),
    "rpo": ({G: ["RevenueRemainingPerformanceObligation"]}, "first"),
    "purch_oblig": ({G: ["PurchaseObligation", "UnrecordedUnconditionalPurchaseObligationBalanceSheetAmount"]}, "max"),
    "minority": ({G: ["MinorityInterest"]}, "first"),
    "shares_dei": ({"dei": ["EntityCommonStockSharesOutstanding"]}, "first"),
}


def shares_frame(period: str) -> pd.Series:
    return frame("dei", "EntityCommonStockSharesOutstanding", "shares", period)


# ---------------------------------------------------------------- reported flows
flows = {}
for name, (tags, how) in FLOWS.items():
    flows[name] = pd.concat({y: concept(tags, f"CY{y}", how) for y in YEARS}, axis=1)
stocks = {}
for name, (tags, how) in STOCKS.items():
    if name == "shares_dei":
        stocks[name] = pd.concat({p: shares_frame(p) for p in INST}, axis=1)
    else:
        stocks[name] = pd.concat({p: concept(tags, p, how) for p in INST}, axis=1)
    stocks[name] = stocks[name].reindex(columns=INST)

all_ciks = sorted(set().union(*[set(d.index) for d in flows.values()], set(stocks["assets"].index)))
for d in (flows, stocks):
    for k in d:
        d[k] = d[k].reindex(all_ciks)

A = stocks["assets"]
pos = np.arange(len(INST))
has = A.notna().values
last_idx = np.where(has.any(axis=1), has.shape[1] - 1 - np.argmax(has[:, ::-1], axis=1), -1)
last_idx = pd.Series(last_idx, index=A.index)


def at_latest(df: pd.DataFrame, lookback: int = 0) -> tuple[pd.Series, pd.Series]:
    """Value at the company's latest balance-sheet date, else within `lookback` earlier periods.
    Returns (value, period index used)."""
    v = df.values
    val = np.full(len(df), np.nan)
    used = np.full(len(df), -1)
    for r, li in enumerate(last_idx.values):
        if li < 0:
            continue
        for j in range(li, max(li - lookback, -1) - 1, -1):
            if not np.isnan(v[r, j]):
                val[r], used[r] = v[r, j], j
                break
    return pd.Series(val, index=df.index), pd.Series(used, index=df.index)


def year_before(df: pd.DataFrame, used: pd.Series, quarters: int = 4) -> pd.Series:
    """Value about `quarters` before the period used (annual columns before 2024 count as 4 apart)."""
    v = df.values
    outv = np.full(len(df), np.nan)
    for r, u in enumerate(used.values):
        if u < 0:
            continue
        # walk back through the calendar: quarterly columns from QUARTERLY_FROM, annual before
        yr, q = int(INST[u][2:6]), int(INST[u][7])
        tq = (yr * 4 + q - 1) - quarters
        target = f"CY{tq // 4}Q{tq % 4 + 1}I"
        if target in INST:
            outv[r] = v[r, INST.index(target)]
    return pd.Series(outv, index=df.index)


p = pd.DataFrame(index=all_ciks)
p.index.name = "cik"
p["bs_period"] = last_idx.map(lambda i: INST[i] if i >= 0 else None)

for k in ["assets", "cur_liab", "cur_assets", "equity", "minority"]:
    p[k], _ = at_latest(stocks[k], 1)
cash_only, _ = at_latest(stocks["cash_only"], 1)
sti, _ = at_latest(stocks["sti"], 1)
cash_sti, _ = at_latest(stocks["cash_sti"], 1)
p["cash"] = pd.concat([cash_only.fillna(0) + sti.fillna(0), cash_sti], axis=1).max(axis=1)
p.loc[cash_only.isna() & cash_sti.isna(), "cash"] = np.nan

d = {k: at_latest(stocks[k], 2)[0] for k in ["debt_a", "ltd_total", "stb", "ltd_nc", "ltd_cur", "ltd_lease",
                                              "ltd_lease_cur", "debt_pieces", "loc"]}
cands = pd.concat([
    d["debt_a"],
    d["ltd_total"] + d["stb"].fillna(0),
    d["ltd_nc"] + d["ltd_cur"].fillna(0) + d["stb"].fillna(0),
    d["ltd_lease"] + d["ltd_lease_cur"].fillna(0),
], axis=1)
p["debt"] = cands.max(axis=1)
pieces = d["debt_pieces"].fillna(0) + d["loc"].fillna(0)
p["debt"] = p["debt"].where(p["debt"].notna(), pieces.where(pieces > 0))
p["debt_known"] = p["debt"].notna()
p["debt"] = p["debt"].fillna(0.0)
p["net_debt"] = p["debt"] - p["cash"].fillna(0)

for k in ["ppe_net", "ppe_gross", "cip", "intang", "goodwill", "rpo", "purch_oblig"]:
    val, used = at_latest(stocks[k], 4)
    p[k] = val
    p[k + "_1y_ago"] = year_before(stocks[k], used, 4)
p["ppe_net_3y_ago"] = stocks["ppe_net"]["CY2022Q4I"]
p["ppe_gross_3y_ago"] = stocks["ppe_gross"]["CY2022Q4I"]
p["assets_3y_ago"] = stocks["assets"]["CY2022Q4I"]
sh, used = at_latest(stocks["shares_dei"], 4)
p["shares_dei"] = sh
p["shares_dei_3y_ago"] = stocks["shares_dei"]["CY2022Q4I"].where(stocks["shares_dei"]["CY2022Q4I"].notna(),
                                                                 stocks["shares_dei"]["CY2023Q4I"])

for name, df in flows.items():
    for y in YEARS:
        p[f"{name}_{y}"] = df[y]

# latest fiscal year with revenue reported (2025, else 2024)
p["fy"] = np.where(p["rev_2025"].notna() | p["cfo_2025"].notna(), 2025,
                   np.where(p["rev_2024"].notna() | p["cfo_2024"].notna(), 2024, np.nan))


def fy_val(name: str, lag: int = 0) -> pd.Series:
    out_ = pd.Series(np.nan, index=p.index)
    for y in YEARS:
        m = (p["fy"] - lag) == y
        out_[m] = p.loc[m, f"{name}_{y}"]
    return out_


def capex_year(y: int) -> pd.Series:
    cols = [f"capex_ppe_{y}", f"capex_og_{y}", f"capex_mine_{y}", f"capex_redev_{y}", f"capex_intang_{y}"]
    return p[cols].sum(axis=1, min_count=1)


for y in YEARS:
    p[f"capex_{y}"] = capex_year(y)
    p[f"acq_{y}"] = p[[f"acq_biz_{y}", f"acq_other_{y}"]].sum(axis=1, min_count=1)
    interest = p[f"interest_{y}"]
    ebit = p[f"ebit_rep_{y}"]
    alt = p[f"pretax_{y}"] + interest.fillna(0)
    p[f"ebit_{y}"] = ebit.where(ebit.notna(), alt)
    p[f"ebitda_{y}"] = p[f"ebit_{y}"] + p[f"da_{y}"].fillna(0)
    p[f"fcf_{y}"] = p[f"cfo_{y}"] - p[f"capex_{y}"].fillna(0)

for k in ["rev", "ebit", "ebitda", "ni", "cfo", "fcf", "capex", "da", "rd", "acq", "interest", "tax", "pretax",
          "buyback", "div", "issuance", "sbc", "cap_interest", "impair"]:
    p[k] = fy_val(k)
for k in ["rev", "capex", "da", "rd", "acq", "ebit", "ebitda", "cfo"]:
    p[k + "_l1"] = fy_val(k, 1)
    p[k + "_l2"] = fy_val(k, 2)

# ---------------------------------------------------------------- identity + market data
subs = []
for f in (cache / "submissions").glob("*.json"):
    s = json.loads(f.read_text())
    subs.append({"cik": int(s["cik"]), "sec_name": s.get("name"), "tickers": s.get("tickers") or [],
                 "exchanges": s.get("exchanges") or [], "sic": s.get("sic"), "sic_desc": s.get("sicDescription"),
                 "fye": s.get("fiscalYearEnd"), "category": s.get("category"),
                 "last_10k": next((dt for fm, dt in s.get("recent_forms", []) if fm in ("10-K", "20-F", "40-F")), None),
                 "last_10q": next((dt for fm, dt in s.get("recent_forms", []) if fm in ("10-Q", "6-K")), None)})
subs = pd.DataFrame(subs).set_index("cik")
p = p.join(subs, how="left")

rows = json.loads((cache / "nasdaq_screener.json").read_text())["data"]["rows"]
m = pd.DataFrame(rows)
m["mcap"] = pd.to_numeric(m["marketCap"], errors="coerce")
m["price"] = pd.to_numeric(m["lastsale"].str.replace("$", "", regex=False).str.replace(",", ""), errors="coerce")
m["volume"] = pd.to_numeric(m["volume"], errors="coerce")
m["sym"] = m["symbol"].str.strip().str.replace("/", "-", regex=False)
not_common = re.compile(r"(?:warrant|\bunits?\b|\brights?\b|preferred|depositary shares? (each )?represent\w* (a |an )?\d+/|"
                        r"notes? due|debenture|% |\betn\b|subordinated|trust preferred|contingent value)", re.I)
m["is_common"] = ~m["name"].str.contains(not_common) & ~m["symbol"].str.contains(r"\^")
# partnership common units are ordinary equity; keep them (the pattern above drops "units")
mlp = m["name"].str.contains(r"common units|units representing limited|limited partnership units|class a units",
                             case=False, regex=True) & ~m["name"].str.contains(r"preferred|% ", case=False, regex=True)
m["is_common"] = (m["is_common"] | mlp) & ~m["symbol"].str.contains(r"\^")
tick2cik = {}
for cik, tl in subs["tickers"].items():
    for t in tl:
        tick2cik.setdefault(t.upper(), cik)
m["cik"] = m["sym"].str.upper().map(tick2cik)
listing_stats = {
    "listings_total": int(len(m)),
    "listings_common": int(m["is_common"].sum()),
    "common_with_mcap": int((m["is_common"] & (m["mcap"] > 0)).sum()),
    "common_in_cap_band": int((m["is_common"] & m["mcap"].between(100e6, 5e9)).sum()),
    "common_in_cap_band_mapped_to_cik": int((m["is_common"] & m["mcap"].between(100e6, 5e9) & m["cik"].notna()).sum()),
}
mm = m[m["is_common"] & m["cik"].notna() & (m["mcap"] > 0)].copy()
mm["dollar_vol"] = mm["price"] * mm["volume"]
mm = mm.sort_values(["cik", "dollar_vol"], ascending=[True, False])
agg = mm.groupby("cik").agg(ticker=("sym", "first"), name=("name", "first"), price=("price", "first"),
                            mcap=("mcap", "max"), country=("country", "first"), sector=("sector", "first"),
                            industry=("industry", "first"), dollar_vol=("dollar_vol", "sum"),
                            n_listings=("sym", "count"))
agg.index = agg.index.astype(int)
p = p.join(agg, how="inner")
listing_stats["companies_with_xbrl_and_listing"] = int(len(p))

# ---------------------------------------------------------------- derived ratios
nz = lambda s: s.where(s != 0)
p["ev"] = p["mcap"] + p["net_debt"] + p["minority"].fillna(0)
p["capex_da"] = p["capex"] / nz(p["da"])
p["capex3"] = p[["capex", "capex_l1", "capex_l2"]].sum(axis=1, min_count=1)
p["da3"] = p[["da", "da_l1", "da_l2"]].sum(axis=1, min_count=1)
p["acq3"] = p[["acq", "acq_l1", "acq_l2"]].sum(axis=1, min_count=1).fillna(0)
p["rd3"] = p[["rd", "rd_l1", "rd_l2"]].sum(axis=1, min_count=1)
p["capex_da_3y"] = p["capex3"] / nz(p["da3"])
p["growth_capex3"] = (p["capex3"] - p["da3"].fillna(0)).clip(lower=0)
p["capex_mcap"] = p["capex"] / p["mcap"]
p["capex3_mcap"] = p["capex3"] / p["mcap"]
p["invest3_mcap"] = (p["capex3"].fillna(0) + p["acq3"]) / p["mcap"]
p["growth_invest3_mcap"] = (p["growth_capex3"].fillna(0) + p["acq3"]) / p["mcap"]
p["acq3_mcap"] = p["acq3"] / p["mcap"]
p["cip_ev"] = p["cip"] / nz(p["ev"].clip(lower=1))
p["cip_ppe"] = p["cip"] / nz(p["ppe_net"])
p["cip_growth"] = p["cip"] / nz(p["cip_1y_ago"]) - 1
p["ppe_growth_1y"] = p["ppe_net"] / nz(p["ppe_net_1y_ago"]) - 1
p["ppe_growth_3y"] = p["ppe_net"] / nz(p["ppe_net_3y_ago"]) - 1
p["ppe_gross_growth_3y"] = p["ppe_gross"] / nz(p["ppe_gross_3y_ago"]) - 1
p["rd_rev"] = p["rd"] / nz(p["rev"])
p["rd3_mcap"] = p["rd3"] / p["mcap"]
p["rpo_rev"] = p["rpo"] / nz(p["rev"])
p["rpo_growth"] = p["rpo"] / nz(p["rpo_1y_ago"]) - 1
p["rev_cagr_3y"] = (p["rev"] / nz(p["rev_l2"].where(p["rev_l2"] > 0))) ** 0.5 - 1
p["ebit_margin"] = p["ebit"] / nz(p["rev"])
p["ebitda_margin"] = p["ebitda"] / nz(p["rev"])
eff_tax = (p["tax"] / nz(p["pretax"])).clip(0.0, 0.35).fillna(0.21)
p["nopat"] = p["ebit"] * (1 - eff_tax)
p["invested_capital"] = (p["equity"].fillna(0) + p["minority"].fillna(0) + p["debt"] - p["cash"].fillna(0))
p["roic"] = p["nopat"] / nz(p["invested_capital"].where(p["invested_capital"] > 0))
p["roce"] = p["ebit"] / nz((p["assets"] - p["cur_liab"]).where((p["assets"] - p["cur_liab"]) > 0))
p["int_cover"] = p["ebit"] / nz(p["interest"].where(p["interest"] > 0))
p["nd_ebitda"] = p["net_debt"] / nz(p["ebitda"].where(p["ebitda"] > 0))
p["ev_ebitda"] = p["ev"] / nz(p["ebitda"].where(p["ebitda"] > 0))
p["ev_ebit"] = p["ev"] / nz(p["ebit"].where(p["ebit"] > 0))
p["pe"] = p["mcap"] / nz(p["ni"].where(p["ni"] > 0))
p["p_fcf"] = p["mcap"] / nz(p["fcf"].where(p["fcf"] > 0))
p["p_cfo"] = p["mcap"] / nz(p["cfo"].where(p["cfo"] > 0))
p["fcf_yield"] = p["fcf"] / p["mcap"]
p["cfo_capex"] = p["cfo"] / nz(p["capex"].where(p["capex"] > 0))
p["net_cash_mcap"] = -p["net_debt"] / p["mcap"]
p["pb"] = p["mcap"] / nz(p["equity"].where(p["equity"] > 0))
p["years_ebit_pos"] = sum((p[f"ebit_{y}"] > 0).astype(int) for y in YEARS)
p["years_cfo_pos"] = sum((p[f"cfo_{y}"] > 0).astype(int) for y in YEARS)
p["years_data"] = sum(p[f"rev_{y}"].notna().astype(int) for y in YEARS)
roics = []
for y in YEARS:
    roics.append((p[f"ebit_{y}"] * 0.79) / nz(p["invested_capital"].where(p["invested_capital"] > 0)))
p["nopat_5y_avg_on_ic"] = pd.concat(roics, axis=1).mean(axis=1)
p["share_change_3y"] = p["shares_dei"] / nz(p["shares_dei_3y_ago"]) - 1
p["net_buyback3_mcap"] = sum((p[f"buyback_{y}"].fillna(0) - p[f"issuance_{y}"].fillna(0)) for y in YEARS[-3:]) / p["mcap"]
p["mcap_check"] = (p["price"] * p["shares_dei"]) / p["mcap"]

p.to_csv(out / "panel.csv")
(out / "stage1_coverage.json").write_text(json.dumps(listing_stats, indent=1))
print(json.dumps(listing_stats, indent=1))
print("panel rows", len(p), "cols", p.shape[1])
print(p[["mcap", "rev", "ebit", "capex", "da", "cip", "rpo", "debt", "cash"]].notna().sum().to_string())
