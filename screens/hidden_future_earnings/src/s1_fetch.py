"""Stage 1a - fetch raw data for the cross-sectional screen.

Sources (all public, structured):
  * Nasdaq stock screener  -> every NYSE / Nasdaq / NYSE American listing with
    price, market cap, country, sector, industry.
  * SEC XBRL "frames" API  -> one call per (tag, period) returns that fact for
    every filer. Five fiscal years of flows plus the latest balance sheets.
  * SEC submissions API    -> CIK -> ticker / exchange / SIC for filers in the frames.

Raw responses are cached on disk; nothing is passed to a language model.
Usage: python3 s1_fetch.py <cache_dir>
"""
from __future__ import annotations

import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

UA = {"User-Agent": "equity-research-screener/1.0", "Accept-Encoding": "gzip, deflate"}
YEARS = [2021, 2022, 2023, 2024, 2025]
# Balance-sheet dates: latest fiscal year-ends and the 2026 quarter-ends.
INSTANTS = ["CY2024Q4I", "CY2025Q1I", "CY2025Q2I", "CY2025Q3I", "CY2025Q4I",
            "CY2026Q1I", "CY2026Q2I", "CY2026Q3I"]

FLOW_TAGS = {
    "us-gaap": [
        "Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax",
        "RevenueFromContractWithCustomerIncludingAssessedTax", "SalesRevenueNet",
        "OperatingIncomeLoss", "NetIncomeLoss", "ProfitLoss",
        "IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
        "IncomeLossFromContinuingOperationsBeforeIncomeTaxesMinorityInterestAndIncomeLossFromEquityMethodInvestments",
        "IncomeTaxExpenseBenefit",
        "DepreciationDepletionAndAmortization", "DepreciationAndAmortization",
        "DepreciationAmortizationAndAccretionNet", "Depreciation",
        "NetCashProvidedByUsedInOperatingActivities",
        "PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets",
        "PaymentsToAcquireOilAndGasPropertyAndEquipment", "PaymentsToAcquireMiningAssets",
        "PaymentsToAcquireRealEstate", "PaymentsToDevelopRealEstateAssets",
        "PaymentsToAcquireOtherPropertyPlantAndEquipment",
        "PaymentsToAcquireBusinessesNetOfCashAcquired", "PaymentsToAcquireIntangibleAssets",
        "PaymentsToDevelopSoftware",
        "ResearchAndDevelopmentExpense",
        "InterestExpense", "InterestExpenseNonoperating", "InterestExpenseDebt",
        "PaymentsForRepurchaseOfCommonStock", "PaymentsOfDividends",
        "PaymentsOfDividendsCommonStock", "ProceedsFromIssuanceOfCommonStock",
        "ShareBasedCompensation",
        # further capital-spending tags used by resource, real-estate and utility filers
        "PaymentsToExploreAndDevelopOilAndGasProperties", "PaymentsToAcquireOilAndGasProperty",
        "PaymentsForCapitalImprovements", "PaymentsToAcquireAndDevelopRealEstate",
        "PaymentsToAcquireCommercialRealEstate", "PaymentsToAcquireMachineryAndEquipment",
        "PaymentsForConstructionInProcess", "PaymentsToAcquireOtherProductiveAssets",
        "PaymentsToAcquireEquipmentOnLease", "PaymentsToAcquireBuildings",
        "CapitalExpendituresIncurredButNotYetPaid",
        "InterestPaidNet", "InterestCostsCapitalized", "InterestPaidCapitalized",
        "AssetImpairmentCharges", "IncomeLossFromEquityMethodInvestments",
        "PaymentsToAcquireEquityMethodInvestments", "PaymentsToAcquireInterestInSubsidiariesAndAffiliates",
        "RevenuesNetOfInterestExpense", "OperatingLeasesIncomeStatementLeaseRevenue",
        "RegulatedAndUnregulatedOperatingRevenue",
    ],
    "ifrs-full": [
        "Revenue", "ProfitLossFromOperatingActivities", "ProfitLoss",
        "ProfitLossBeforeTax", "IncomeTaxExpenseContinuingOperations",
        "DepreciationAndAmortisationExpense", "AdjustmentsForDepreciationAndAmortisationExpense",
        "DepreciationAmortisationAndImpairmentLossReversalOfImpairmentLossRecognisedInProfitOrLoss",
        "CashFlowsFromUsedInOperatingActivities",
        "PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities",
        "PurchaseOfIntangibleAssetsClassifiedAsInvestingActivities",
        "CashFlowsUsedInObtainingControlOfSubsidiariesOrOtherBusinessesClassifiedAsInvestingActivities",
        "ResearchAndDevelopmentExpense", "FinanceCosts", "InterestExpense",
        "PaymentsToAcquireOrRedeemEntitysShares", "DividendsPaidClassifiedAsFinancingActivities",
    ],
}

INSTANT_TAGS = {
    "us-gaap": [
        "Assets", "AssetsCurrent", "LiabilitiesCurrent", "Liabilities", "StockholdersEquity",
        "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",
        "CashAndCashEquivalentsAtCarryingValue", "CashCashEquivalentsAndShortTermInvestments",
        "ShortTermInvestments", "MarketableSecuritiesCurrent",
        "AvailableForSaleSecuritiesDebtSecuritiesCurrent",
        "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents",
        "LongTermDebt", "LongTermDebtNoncurrent", "LongTermDebtCurrent", "DebtCurrent",
        "ShortTermBorrowings", "LongTermDebtAndCapitalLeaseObligations",
        "LongTermDebtAndCapitalLeaseObligationsCurrent", "DebtLongtermAndShorttermCombinedAmount",
        "NotesPayable", "SeniorNotes", "ConvertibleNotesPayable", "LineOfCredit",
        "LongTermLineOfCredit", "SecuredDebt", "UnsecuredDebt",
        "ConvertibleDebtNoncurrent", "ConvertibleNotesPayableNoncurrent",
        "LongTermNotesPayable", "OtherLongTermDebtNoncurrent",
        "PropertyPlantAndEquipmentNet", "PropertyPlantAndEquipmentGross",
        "PropertyPlantAndEquipmentAndFinanceLeaseRightOfUseAssetAfterAccumulatedDepreciationAndAmortization",
        "ConstructionInProgressGross", "DevelopmentInProcess",
        "OilAndGasPropertyFullCostMethodNet", "OilAndGasPropertySuccessfulEffortMethodNet",
        "RealEstateInvestmentPropertyNet",
        "IntangibleAssetsNetExcludingGoodwill", "FiniteLivedIntangibleAssetsNet", "Goodwill",
        "RevenueRemainingPerformanceObligation",
        "PurchaseObligation", "UnrecordedUnconditionalPurchaseObligationBalanceSheetAmount",
        "ContractWithCustomerLiability", "ContractWithCustomerLiabilityCurrent",
        "MinorityInterest",
    ],
    "ifrs-full": [
        "Assets", "CurrentAssets", "CurrentLiabilities", "Liabilities", "Equity",
        "EquityAttributableToOwnersOfParent", "CashAndCashEquivalents",
        "Borrowings", "NoncurrentBorrowings", "CurrentBorrowings",
        "LongtermBorrowings", "ShorttermBorrowings",
        "NoncurrentPortionOfNoncurrentBorrowings", "CurrentPortionOfLongtermBorrowings",
        "PropertyPlantAndEquipment", "ConstructionInProgress",
        "IntangibleAssetsOtherThanGoodwill", "Goodwill", "IntangibleAssetsAndGoodwill",
        "OtherCurrentFinancialAssets", "CurrentFinancialAssets",
    ],
}

# ifrs filers may report in other currencies; frames are per unit of measure.
IFRS_UNITS = ["USD", "CAD", "EUR", "CNY", "GBP", "ILS", "BRL", "JPY"]


SUB_KEEP = ["cik", "name", "tickers", "exchanges", "sic", "sicDescription", "fiscalYearEnd",
            "category", "stateOfIncorporation", "entityType"]


def get(url: str, dest: Path, tries: int = 4) -> int:
    if dest.exists() and dest.stat().st_size > 0:
        return 200
    for attempt in range(tries):
        try:
            r = requests.get(url, headers=UA, timeout=90)
        except requests.RequestException:
            time.sleep(2 * (attempt + 1))
            continue
        if r.status_code == 200:
            if "/submissions/" in url:   # keep the identity fields only, plus latest filing dates
                d = r.json()
                slim = {k: d.get(k) for k in SUB_KEEP}
                rec = d.get("filings", {}).get("recent", {})
                forms = rec.get("form", [])[:60]
                slim["recent_forms"] = list(zip(forms, rec.get("filingDate", [])[:60]))
                dest.write_text(json.dumps(slim))
            else:
                dest.write_bytes(r.content)
            return 200
        if r.status_code == 404:          # tag not reported in that period/unit
            dest.write_text('{"data": []}')
            return 404
        if r.status_code in (403, 407):   # policy denial: do not hammer
            return r.status_code
        time.sleep(2 * (attempt + 1))
    return -1


def frame_jobs(cache: Path) -> list[tuple[str, Path]]:
    jobs = []
    for tax, tags in FLOW_TAGS.items():
        units = ["USD"] if tax == "us-gaap" else IFRS_UNITS
        for tag in tags:
            for unit in units:
                for y in YEARS:
                    jobs.append((f"https://data.sec.gov/api/xbrl/frames/{tax}/{tag}/{unit}/CY{y}.json",
                                 cache / "frames" / f"{tax}__{tag}__{unit}__CY{y}.json"))
    for tax, tags in INSTANT_TAGS.items():
        units = ["USD"] if tax == "us-gaap" else IFRS_UNITS
        for tag in tags:
            for unit in units:
                for p in INSTANTS:
                    jobs.append((f"https://data.sec.gov/api/xbrl/frames/{tax}/{tag}/{unit}/{p}.json",
                                 cache / "frames" / f"{tax}__{tag}__{unit}__{p}.json"))
    # older balance-sheet dates for year-over-year and three-year asset growth
    older = ["CY2021Q4I", "CY2022Q4I", "CY2023Q4I", "CY2024Q1I", "CY2024Q2I", "CY2024Q3I"]
    for tag in ["Assets", "PropertyPlantAndEquipmentNet", "PropertyPlantAndEquipmentGross",
                "ConstructionInProgressGross", "DevelopmentInProcess",
                "RevenueRemainingPerformanceObligation", "StockholdersEquity",
                "RealEstateInvestmentPropertyNet", "OilAndGasPropertyFullCostMethodNet",
                "OilAndGasPropertySuccessfulEffortMethodNet"]:
        for p in older:
            jobs.append((f"https://data.sec.gov/api/xbrl/frames/us-gaap/{tag}/USD/{p}.json",
                         cache / "frames" / f"us-gaap__{tag}__USD__{p}.json"))
    for tag in ["Assets", "PropertyPlantAndEquipment", "ConstructionInProgress", "Equity"]:
        for unit in IFRS_UNITS:
            for p in older:
                jobs.append((f"https://data.sec.gov/api/xbrl/frames/ifrs-full/{tag}/{unit}/{p}.json",
                             cache / "frames" / f"ifrs-full__{tag}__{unit}__{p}.json"))
    for p in older:
        jobs.append((f"https://data.sec.gov/api/xbrl/frames/dei/EntityCommonStockSharesOutstanding/shares/{p}.json",
                     cache / "frames" / f"dei__EntityCommonStockSharesOutstanding__shares__{p}.json"))
    # shares outstanding (cover page)
    for p in INSTANTS:
        jobs.append((f"https://data.sec.gov/api/xbrl/frames/dei/EntityCommonStockSharesOutstanding/shares/{p}.json",
                     cache / "frames" / f"dei__EntityCommonStockSharesOutstanding__shares__{p}.json"))
    return jobs


def throttled(jobs: list[tuple[str, Path]], per_sec: float = 8.0, workers: int = 32) -> dict[int, int]:
    """Stay under the SEC fair-access limit of 10 requests per second."""
    counts: dict[int, int] = {}
    gap = 1.0 / per_sec
    pending = [(u, d) for u, d in jobs if not (d.exists() and d.stat().st_size > 0)]
    print(f"{len(jobs)} files, {len(pending)} to download", flush=True)
    with ThreadPoolExecutor(workers) as ex:
        futures = []
        for u, d in pending:
            futures.append(ex.submit(get, u, d))
            time.sleep(gap)
        for i, f in enumerate(futures):
            c = f.result()
            counts[c] = counts.get(c, 0) + 1
            if i % 500 == 0:
                print(f"  {i}/{len(futures)} {counts}", flush=True)
    return counts


def main(cache: Path) -> None:
    (cache / "frames").mkdir(parents=True, exist_ok=True)
    (cache / "submissions").mkdir(parents=True, exist_ok=True)

    # 1. listing universe
    uni = cache / "nasdaq_screener.json"
    if not uni.exists():
        r = requests.get("https://api.nasdaq.com/api/screener/stocks",
                         params={"tableonly": "true", "limit": 25, "offset": 0, "download": "true"},
                         headers={**UA, "Accept": "application/json"}, timeout=90)
        r.raise_for_status()
        uni.write_bytes(r.content)
    rows = json.loads(uni.read_text())["data"]["rows"]
    print(f"nasdaq screener rows: {len(rows)}", flush=True)

    # 2. XBRL frames
    print("frames:", throttled(frame_jobs(cache)), flush=True)

    # 3. CIK -> ticker map for every filer that reported assets or revenue recently
    ciks: set[int] = set()
    for f in (cache / "frames").glob("*__Assets__*"):
        ciks |= {d["cik"] for d in json.loads(f.read_text()).get("data", [])}
    for f in (cache / "frames").glob("*__Revenue*__CY2025.json"):
        ciks |= {d["cik"] for d in json.loads(f.read_text()).get("data", [])}
    print(f"distinct filer CIKs: {len(ciks)}", flush=True)
    jobs = [(f"https://data.sec.gov/submissions/CIK{c:010d}.json", cache / "submissions" / f"{c}.json")
            for c in sorted(ciks)]
    print("submissions:", throttled(jobs), flush=True)


if __name__ == "__main__" and len(sys.argv) > 1 and not sys.argv[0].endswith("prio_fetch.py"):
    main(Path(sys.argv[1]))
