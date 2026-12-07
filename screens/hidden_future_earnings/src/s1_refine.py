"""Stage 1d - refresh shortlisted companies to trailing twelve months.

For each CIK given, download the SEC XBRL companyfacts record, and compute from
reported facts only:
  * trailing-twelve-month revenue, EBIT, net income, CFO, capex, D&A, acquisitions
  * the latest reported balance sheet (cash, debt, PP&E, CIP)
  * the quarterly capex path -> trailing-4-quarter capex now vs. its peak
Usage: python3 s1_refine.py <cache_dir> <out_dir> <csv with a cik column> [max_rows]
"""
from __future__ import annotations

import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import requests

UA = {"User-Agent": "equity-research-screener/1.0", "Accept-Encoding": "gzip, deflate"}
cache, out, src = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
limit = int(sys.argv[4]) if len(sys.argv) > 4 else None
(cache / "facts").mkdir(exist_ok=True)

DUR = {
    "rev": ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax",
            "RevenueFromContractWithCustomerIncludingAssessedTax", "RevenuesNetOfInterestExpense",
            "RegulatedAndUnregulatedOperatingRevenue", "Revenue"],
    "ebit": ["OperatingIncomeLoss", "ProfitLossFromOperatingActivities"],
    "pretax": ["IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
               "IncomeLossFromContinuingOperationsBeforeIncomeTaxesMinorityInterestAndIncomeLossFromEquityMethodInvestments",
               "ProfitLossBeforeTax"],
    "ni": ["NetIncomeLoss", "ProfitLoss"],
    "cfo": ["NetCashProvidedByUsedInOperatingActivities", "CashFlowsFromUsedInOperatingActivities"],
    "capex": ["PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets",
              "PaymentsToAcquireOilAndGasPropertyAndEquipment", "PaymentsToExploreAndDevelopOilAndGasProperties",
              "PaymentsToAcquireMiningAssets", "PaymentsForCapitalImprovements",
              "PaymentsToDevelopRealEstateAssets", "PaymentsToAcquireAndDevelopRealEstate",
              "PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities"],
    "da": ["DepreciationDepletionAndAmortization", "DepreciationAndAmortization",
           "DepreciationAmortizationAndAccretionNet", "Depreciation",
           "DepreciationAndAmortisationExpense", "AdjustmentsForDepreciationAndAmortisationExpense"],
    "acq": ["PaymentsToAcquireBusinessesNetOfCashAcquired"],
    "interest": ["InterestExpense", "InterestExpenseNonoperating", "InterestExpenseDebt", "FinanceCosts"],
    "buyback": ["PaymentsForRepurchaseOfCommonStock"],
    "div": ["PaymentsOfDividends", "PaymentsOfDividendsCommonStock"],
    "cap_interest": ["InterestCostsCapitalized", "InterestPaidCapitalized"],
}
INSTANT = {
    "cash": ["CashAndCashEquivalentsAtCarryingValue", "CashAndCashEquivalents"],
    "cash_sti": ["CashCashEquivalentsAndShortTermInvestments"],
    "sti": ["ShortTermInvestments", "MarketableSecuritiesCurrent"],
    "ltd_total": ["LongTermDebt", "DebtLongtermAndShorttermCombinedAmount", "Borrowings"],
    "ltd_nc": ["LongTermDebtNoncurrent", "NoncurrentBorrowings", "LongTermDebtAndCapitalLeaseObligations"],
    "ltd_cur": ["LongTermDebtCurrent", "DebtCurrent", "CurrentBorrowings", "ShortTermBorrowings",
                "LongTermDebtAndCapitalLeaseObligationsCurrent"],
    "ppe_net": ["PropertyPlantAndEquipmentNet", "PropertyPlantAndEquipment"],
    "cip": ["ConstructionInProgressGross", "DevelopmentInProcess", "ConstructionInProgress"],
    "rpo": ["RevenueRemainingPerformanceObligation"],
    "equity": ["StockholdersEquity", "EquityAttributableToOwnersOfParent", "Equity"],
    "assets": ["Assets"],
}


def d(s: str) -> date:
    return date.fromisoformat(s)


def fetch(cik: int) -> Path | None:
    dest = cache / "facts" / f"{cik}.json"
    if dest.exists() and dest.stat().st_size > 0:
        return dest
    for attempt in range(4):
        try:
            r = requests.get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json", headers=UA, timeout=120)
        except requests.RequestException:
            time.sleep(2 + 2 * attempt)
            continue
        if r.status_code == 200:
            full = r.json()
            slim: dict = {"cik": cik, "entityName": full.get("entityName"), "facts": {}}
            want = {t for v in DUR.values() for t in v} | {t for v in INSTANT.values() for t in v}
            for tax, tags in full.get("facts", {}).items():
                for tag, body in tags.items():
                    if tag in want or (tax == "dei" and tag == "EntityCommonStockSharesOutstanding"):
                        slim["facts"].setdefault(tax, {})[tag] = body.get("units", {})
            dest.write_text(json.dumps(slim))
            return dest
        if r.status_code in (403, 404, 407):
            return None
        time.sleep(2 + 2 * attempt)
    return None


def series(facts: dict, tags: list[str]) -> list[dict]:
    """All facts for the first tag (in priority order) that has data in the last two years."""
    best: list[dict] = []
    for tag in tags:
        for tax in ("us-gaap", "ifrs-full"):
            units = facts.get(tax, {}).get(tag)
            if not units:
                continue
            unit = "USD" if "USD" in units else next(iter(units))
            rows = [dict(r, unit=unit) for r in units[unit]]
            if rows and max(r["end"] for r in rows) >= "2025-06-30":
                if not best or max(r["end"] for r in rows) > max(r["end"] for r in best):
                    best = rows
                if tags.index(tag) == 0:
                    return best
    return best


def dedupe(rows: list[dict]) -> dict[tuple[str, str], float]:
    outd: dict[tuple[str, str], tuple[str, float]] = {}
    for r in rows:
        if "start" not in r:
            continue
        key = (r["start"], r["end"])
        if key not in outd or r.get("filed", "") > outd[key][0]:
            outd[key] = (r.get("filed", ""), float(r["val"]))
    return {k: v[1] for k, v in outd.items()}


def ttm(rows: list[dict]) -> tuple[float | None, str | None, list[tuple[str, float]]]:
    """Returns (TTM value, period end, quarterly path as [(quarter end, value)])."""
    dd = dedupe(rows)
    if not dd:
        return None, None, []
    annual = sorted([(e, s, v) for (s, e), v in dd.items() if 350 <= (d(e) - d(s)).days <= 380])
    quarters: list[tuple[str, float]] = []
    # quarterly path from year-to-date facts
    by_start: dict[str, list[tuple[str, float]]] = {}
    for (s, e), v in dd.items():
        if (d(e) - d(s)).days <= 380:
            by_start.setdefault(s, []).append((e, v))
    for s, lst in by_start.items():
        lst.sort()
        prev_v, prev_e = 0.0, s
        for e, v in lst:
            span = (d(e) - d(prev_e)).days
            if 75 <= span <= 110:
                quarters.append((e, v - prev_v))
            prev_v, prev_e = v, e
    quarters = sorted(set(quarters))
    if not annual:
        return None, None, quarters
    a_end, a_start, a_val = annual[-1]
    nxt = (d(a_end) + timedelta(days=1)).isoformat()
    ytd = sorted([(e, v) for (s, e), v in dd.items()
                  if abs((d(s) - d(nxt)).days) <= 6 and (d(e) - d(s)).days <= 290])
    if not ytd:
        return a_val, a_end, quarters
    y_end, y_val = ytd[-1]
    span = (d(y_end) - d(nxt)).days
    prev = [v for (s, e), v in dd.items()
            if abs((d(s) - d(a_start)).days) <= 6 and abs((d(e) - d(s)).days - span) <= 8]
    if not prev:
        return a_val, a_end, quarters
    return a_val + y_val - prev[0], y_end, quarters


def latest_instant(facts: dict, tags: list[str]) -> tuple[float | None, str | None]:
    best = (None, None)
    for tag in tags:
        for tax in ("us-gaap", "ifrs-full"):
            units = facts.get(tax, {}).get(tag)
            if not units:
                continue
            unit = "USD" if "USD" in units else next(iter(units))
            rows = [r for r in units[unit] if "start" not in r]
            if not rows:
                continue
            r = max(rows, key=lambda x: (x["end"], x.get("filed", "")))
            if best[1] is None or r["end"] > best[1]:
                best = (float(r["val"]), r["end"])
    return best


def process(cik: int) -> dict:
    f = fetch(cik)
    row: dict = {"cik": cik}
    if f is None:
        row["facts_ok"] = False
        return row
    facts = json.loads(f.read_text())["facts"]
    row["facts_ok"] = True
    for k, tags in DUR.items():
        if k in ("capex", "da"):                       # alternative tags: take the largest series
            vals = []
            for tag in tags:
                v, end, q = ttm(series(facts, [tag]))
                if v is not None and end and end >= "2025-09-30":
                    vals.append((v, end, q))
            if vals:
                latest = max(v[1] for v in vals)
                vals = [v for v in vals if v[1] == latest]
                v, end, q = max(vals, key=lambda x: x[0])
            else:
                v, end, q = None, None, []
        else:
            v, end, q = ttm(series(facts, tags))
        if end is not None and end < "2025-09-30":      # stale series: treat as not reported
            v, end = None, None
        row[f"ttm_{k}"], row[f"ttm_{k}_end"] = v, end
        if k == "capex" and q:
            qs = pd.Series(dict(q)).sort_index()
            t4 = qs.rolling(4).sum().dropna()
            if len(t4):
                row["capex_t4q_now"] = float(t4.iloc[-1])
                row["capex_t4q_peak"] = float(t4.iloc[-12:].max())
                row["capex_t4q_peak_end"] = t4.iloc[-12:].idxmax()
                row["capex_last_q"] = float(qs.iloc[-1])
                row["capex_q_path"] = ";".join(f"{e[2:7]}:{v / 1e6:.0f}" for e, v in qs.iloc[-10:].items())
    for k, tags in INSTANT.items():
        row[f"bs_{k}"], row[f"bs_{k}_date"] = latest_instant(facts, tags)
    ref = row.get("bs_assets_date")
    if ref:                                            # drop balance-sheet facts older than ~15 months
        floor = (d(ref) - timedelta(days=460)).isoformat()
        for k in INSTANT:
            if row[f"bs_{k}_date"] and row[f"bs_{k}_date"] < floor:
                row[f"bs_{k}"], row[f"bs_{k}_date"] = None, None
    sh = facts.get("dei", {}).get("EntityCommonStockSharesOutstanding", {}).get("shares", [])
    if sh:
        r = max(sh, key=lambda x: (x["end"], x.get("filed", "")))
        row["shares_latest"], row["shares_date"] = float(r["val"]), r["end"]
    return row


ciks = pd.read_csv(src)["cik"].astype(int).tolist()
if limit:
    ciks = ciks[:limit]
rows = []
with ThreadPoolExecutor(6) as ex:
    futs = []
    for c in ciks:
        futs.append(ex.submit(process, c))
        time.sleep(0.45)
    for i, fu in enumerate(futs):
        try:
            rows.append(fu.result())
        except Exception as e:          # keep going; record the failure
            rows.append({"cik": ciks[i], "facts_ok": False, "error": repr(e)[:200]})
        if i % 50 == 0:
            print(i, len(futs), flush=True)
df = pd.DataFrame(rows).set_index("cik")
df.to_csv(out / "stage1_ttm.csv")
print("refined", len(df), "ok", int(df["facts_ok"].sum()))
