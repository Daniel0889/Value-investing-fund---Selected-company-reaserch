"""Record builder for the US triage read, batch 2 (scan of 28.11.2026).

Reads a company's SEC XBRL companyfacts JSON (data.sec.gov /api/xbrl/companyfacts/, saved
gzipped in the scan's download folder) and builds fiscal-year and trailing-twelve-month figures.
Every value is returned with its source: tag, form, filing date and accession number.

Rules (framework d1-d3, charter): a missing value stays None and is counted; a total and its
parts are never added together; the share count comes from the latest dei cover fact.
"""
from __future__ import annotations

import datetime as dt
import gzip
import json

FLOW_MIN_DAYS, FLOW_MAX_DAYS = 350, 380
ANNUAL_FORMS = {"10-K", "10-K/A", "20-F", "20-F/A", "40-F", "40-F/A", "10-KT"}

# Tag candidates, first present wins for each period (aliases of one concept, never summed).
FLOW_TAGS = {
    "rev": ["RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues", "SalesRevenueNet",
            "RevenueFromContractWithCustomerIncludingAssessedTax", "SalesRevenueGoodsNet"],
    "cogs": ["CostOfGoodsAndServicesSold", "CostOfRevenue", "CostOfGoodsSold"],
    "gp": ["GrossProfit"],
    "ebit": ["OperatingIncomeLoss"],
    "pretax": ["IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
               "IncomeLossFromContinuingOperationsBeforeIncomeTaxesMinorityInterestAndIncomeLossFromEquityMethodInvestments"],
    "tax": ["IncomeTaxExpenseBenefit"],
    "ni": ["NetIncomeLoss", "ProfitLoss"],
    "ocf": ["NetCashProvidedByUsedInOperatingActivities",
            "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations"],
    "capex": ["PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets"],
    "da": ["DepreciationDepletionAndAmortization", "DepreciationAndAmortization",
           "DepreciationAmortizationAndAccretionNet"],
    "dep": ["Depreciation"],
    "amort": ["AmortizationOfIntangibleAssets"],
    "sbc": ["ShareBasedCompensation", "AllocatedShareBasedCompensationExpense"],
    "dil_sh": ["WeightedAverageNumberOfDilutedSharesOutstanding"],
    "buyback": ["PaymentsForRepurchaseOfCommonStock"],
    "dividends": ["PaymentsOfDividendsCommonStock", "PaymentsOfDividends"],
    "acq": ["PaymentsToAcquireBusinessesNetOfCashAcquired"],
    "restruct": ["RestructuringCostsAndAssetImpairmentCharges", "RestructuringCharges"],
    "impair": ["AssetImpairmentCharges", "GoodwillImpairmentLoss",
               "ImpairmentOfIntangibleAssetsExcludingGoodwill"],
    "interest": ["InterestExpense", "InterestExpenseNonoperating"],
    "inv_income": ["InvestmentIncomeNet", "InvestmentIncomeInterest"],
}
INSTANT_TAGS = {
    "cash": ["CashAndCashEquivalentsAtCarryingValue",
             "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents"],
    "sti": ["ShortTermInvestments", "MarketableSecuritiesCurrent", "AvailableForSaleSecuritiesDebtSecuritiesCurrent"],
    "lti": ["MarketableSecuritiesNoncurrent", "LongTermInvestments", "AvailableForSaleSecuritiesDebtSecuritiesNoncurrent"],
    "ca": ["AssetsCurrent"], "assets": ["Assets"], "cl": ["LiabilitiesCurrent"], "tl": ["Liabilities"],
    "equity": ["StockholdersEquity"],
    "equity_incl_nci": ["StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"],
    "nci": ["MinorityInterest"],
    "pref": ["PreferredStockValue"],
    "goodwill": ["Goodwill"],
    "intang": ["IntangibleAssetsNetExcludingGoodwill", "FiniteLivedIntangibleAssetsNet"],
    "netppe": ["PropertyPlantAndEquipmentNet"],
    "inventory": ["InventoryNet"],
    "recv": ["AccountsReceivableNetCurrent", "ReceivablesNetCurrent"],
    "op_lease": ["OperatingLeaseLiability"],
    "op_lease_cur": ["OperatingLeaseLiabilityCurrent"],
    "op_lease_nc": ["OperatingLeaseLiabilityNoncurrent"],
    "fin_lease": ["FinanceLeaseLiability"],
}
# Debt: groups that are alternative views of one amount are listed together; groups are summed.
DEBT_GROUPS = [
    ("long_term_debt_total", [["LongTermDebt"], ["LongTermDebtNoncurrent", "LongTermDebtCurrent"],
                              ["DebtAndCapitalLeaseObligations"], ["LongTermDebtAndCapitalLeaseObligations"]]),
    ("notes", [["SeniorNotes"], ["NotesPayable"], ["LongTermNotesPayable"], ["ConvertibleNotesPayable"],
               ["SecuredDebt"], ["UnsecuredDebt"]]),
    ("short_term", [["ShortTermBorrowings"], ["LineOfCredit"], ["OtherBorrowings"], ["CommercialPaper"],
                    ["DebtCurrent"]]),
]


def _ok_form(form: str) -> bool:
    """Periodic reports only (10-K, 10-Q, 20-F, 40-F and amendments); proxy and other filings
    that carry tagged figures are not used."""
    return form in ANNUAL_FORMS or form.startswith("10-Q")


def _days(a: str, b: str) -> int:
    return (dt.date.fromisoformat(b) - dt.date.fromisoformat(a)).days


class Facts:
    def __init__(self, path: str):
        with gzip.open(path) as fh:
            self.d = json.load(fh)
        self.name = self.d.get("entityName")
        self.g = self.d["facts"].get("us-gaap", {})
        self.dei = self.d["facts"].get("dei", {})

    def _units(self, tag):
        t = self.g.get(tag)
        if not t:
            return []
        for u in ("USD", "shares"):
            if u in t["units"]:
                return t["units"][u]
        return []

    # ------------------------------------------------------------------ fiscal years
    def fy_ends(self):
        """Fiscal year ends: end dates of annual-form, fp FY, one-year revenue or net income facts."""
        ends = set()
        for key in ("rev", "ni"):
            for tag in FLOW_TAGS[key]:
                for x in self._units(tag):
                    if x.get("start") and x["form"] in ANNUAL_FORMS and x.get("fp") == "FY" and \
                            FLOW_MIN_DAYS <= _days(x["start"], x["end"]) <= FLOW_MAX_DAYS:
                        ends.add(x["end"])
        # collapse ends within 10 days (52/53-week years reported once)
        out = []
        for e in sorted(ends):
            if out and _days(out[-1], e) < 300:
                continue
            out.append(e)
        return out

    def flow(self, key, start=None, end=None, min_days=FLOW_MIN_DAYS, max_days=FLOW_MAX_DAYS):
        """Value of a flow concept for the period ending `end` with the given duration.
        Latest-filed fact wins. Returns (val, source) or (None, None)."""
        for tag in FLOW_TAGS[key]:
            best = None
            for x in self._units(tag):
                if not x.get("start") or x["end"] != end or not _ok_form(x["form"]):
                    continue
                n = _days(x["start"], x["end"])
                if not (min_days <= n <= max_days):
                    continue
                if start and x["start"] != start:
                    continue
                if best is None or x["filed"] > best["filed"]:
                    best = x
            if best is not None:
                return best["val"], f"{tag} {best['form']} filed {best['filed']} ({best['start']}..{best['end']})"
        return None, None

    def instant(self, key_or_tags, end):
        tags = INSTANT_TAGS[key_or_tags] if isinstance(key_or_tags, str) and key_or_tags in INSTANT_TAGS \
            else key_or_tags
        for tag in tags:
            best = None
            for x in self._units(tag):
                if x.get("start") or x["end"] != end or not _ok_form(x["form"]):
                    continue
                if best is None or x["filed"] > best["filed"]:
                    best = x
            if best is not None:
                return best["val"], f"{tag} {best['form']} filed {best['filed']} @{end}"
        return None, None

    def debt(self, end):
        """Sum of debt groups at `end`; within a group the first view that is present is used
        (a total before its parts). Returns (total, detail list)."""
        total, detail, any_found = 0.0, [], False
        for gname, views in DEBT_GROUPS:
            used = None
            for view in views:
                vals = [self.instant([t], end) for t in view]
                if all(v[0] is not None for v in vals):
                    used = (view, vals)
                    break
                if len(view) > 1 and any(v[0] is not None for v in vals):
                    used = (view, [v for v in vals if v[0] is not None])
                    break
            if used:
                any_found = True
                s = sum(v[0] for v in used[1])
                total += s
                detail.append((gname, s, "; ".join(v[1] for v in used[1])))
            else:
                detail.append((gname, None, "no tag present"))
        return (total if any_found else None), detail

    def debt_tags_present(self):
        names = set()
        for _, views in DEBT_GROUPS:
            for view in views:
                for t in view:
                    if t in self.g:
                        names.add(t)
        return sorted(names)

    def cover_shares(self):
        x = self.dei.get("EntityCommonStockSharesOutstanding", {}).get("units", {}).get("shares", [])
        if not x:
            return None, None, []
        last_end = max(i["end"] for i in x)
        rows = [i for i in x if i["end"] == last_end]
        best = max(rows, key=lambda i: i["filed"])
        return best["val"], f"dei:EntityCommonStockSharesOutstanding {best['form']} filed {best['filed']} @{last_end}", rows

    # ------------------------------------------------------------------ TTM
    def latest_ytd(self):
        """Latest interim (10-Q) year-to-date period after the last fiscal year: (start, end, days)."""
        fy = self.fy_ends()
        last = fy[-1] if fy else "0000"
        best = None
        for tag in FLOW_TAGS["rev"] + FLOW_TAGS["ni"]:
            for x in self._units(tag):
                if x.get("start") and x["form"].startswith("10-Q") and x["end"] > last and \
                        _days(last, x["start"]) < 10:
                    if best is None or x["end"] > best[1]:
                        best = (x["start"], x["end"], _days(x["start"], x["end"]))
        return best

    def ttm(self, key):
        """TTM = last FY + current YTD - prior-year YTD (same length). Falls back to the FY."""
        fy = self.fy_ends()
        ytd = self.latest_ytd()
        fy_val, fy_src = self.flow(key, end=fy[-1])
        if not ytd:
            return fy_val, f"FY only: {fy_src}"
        s, e, n = ytd
        cur, cs = self.flow(key, start=s, end=e, min_days=n - 3, max_days=n + 3)
        # prior-year YTD ends about one year before e
        prior = None
        for tag in FLOW_TAGS[key]:
            for x in self._units(tag):
                if x.get("start") and abs(_days(x["end"], e) - 364) <= 8 and \
                        abs(_days(x["start"], x["end"]) - n) <= 7 and _days(x["start"], fy[-1]) > 300:
                    if prior is None or x["filed"] > prior["filed"]:
                        prior = x
            if prior:
                break
        if fy_val is None or cur is None or prior is None:
            return None, f"TTM incomplete (fy={fy_val}, ytd={cur}, prior_ytd={prior and prior['val']})"
        return fy_val + cur - prior["val"], f"{fy_src} + YTD {cs} - prior YTD {prior['form']} filed {prior['filed']}"


def fmt(v, scale=1e6, nd=1):
    if v is None:
        return "n/a"
    return f"{v / scale:,.{nd}f}"
