"""Triage read (30-minute / two-hour step), scan of 28.11.2026: US name, batch 1.

Identifier, name, symbol, price and price date are loaded from the batch file (data, not retyped).
Every filed figure is read from the company's SEC XBRL companyfacts record (data.sec.gov,
saved locally) and printed with its tag and accession number. All arithmetic uses
lib/charter_valuation.py (framework.md section (d)). Assumptions are labelled [assumed].

Run from the repository root:  python3 -I research/scan_20261128/triage/calc/us_896878.py
"""
import datetime as dt
import gzip
import json
import os
import statistics
import sys

ROOT = os.getcwd()
sys.path.insert(0, os.path.join(ROOT, "lib"))
import charter_valuation as cv  # noqa: E402

SCRATCH = ("/tmp/claude-0/-home-user-value-investing-fund---selected-company-reaserch/"
           "8e9bb9a6-b39f-5c24-a635-b21606f1c8ae/scratchpad/scan")
BATCH_FILE = SCRATCH + "/triage_input/read_batches_us.json"
BATCH, POSITION = "1", 1          # this script's name: batch 1, second entry

# ------------------------------------------------------------------ name-specific settings
CFG = {
    # one-offs removed from EBIT (sign-aware: added back); tag -> reason. None identified for Intuit:
    # its restructuring charges (FY2024 and FY2026 layoffs) recur and are endogenous, so they stay in EBIT.
    "oneoff_tags": {},
    "endogenous_tags": ["RestructuringCharges", "GoodwillImpairmentLoss"],  # shown, not added back
    "debt_parts": ["LongTermDebt", "LineOfCredit"],  # INTU: LongTermDebt includes the current part;
                                                     # LineOfCredit = secured facility funding the loan book
    "debt_other_tags": ["LongTermDebtCurrent", "LongTermDebtNoncurrent", "CommercialPaper",
                        "ShortTermBorrowings", "NotesPayable", "SeniorNotes",
                        "SecuredDebt", "ConvertibleNotesPayable", "LongTermNotesPayable",
                        "DebtAndCapitalLeaseObligations", "FinanceLeaseLiability",
                        "DebtInstrumentCarryingAmount", "LongTermLineOfCredit", "UnsecuredDebt"],
    "dep_rule": "Depreciation",
    # acquired intangibles: other acquired intangibles (opex) + acquired technology (cost of revenue)
    "amort_tags": ["AmortizationOfIntangibleAssets", "CostOfGoodsAndServicesSoldAmortization"],
    "capex_tags": ["PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToDevelopSoftware"],
    "guided_ebit": {"low": 7408e6, "high": 7490e6, "period": "FY2027 (to 31.07.2027)",
                    "source": "GAAP operating income guidance, Q1 FY2027 earnings release, 8-K 0000896878-26-000043, 19.11.2026; excludes the pending Mailchimp sale"},
    "roiic_cap": 0.50,    # [assumed] cap on the incremental return used in the reinvestment charge
}


# ------------------------------------------------------------------ load identifiers and price
batch = json.load(open(BATCH_FILE))["batches"][BATCH]
ENTRY = batch[POSITION]
CIK = ENTRY["id"]
SYMBOL = ENTRY["symbol"]
NAME = ENTRY["name"]
PRICE = float(ENTRY["candidates_row"]["price"])
PRICE_DATE = ENTRY["candidates_row"]["price_date"]
PRICE_SRC = "Nasdaq last sale (batch file, screen row)"
Y10, Y10_DATE, Y10_SRC = 0.0494, "2026-11-27", "US Treasury daily par yield curve, 10-year"
R = cv.hurdle(Y10)

facts = json.load(gzip.open(f"{SCRATCH}/dl/us_companyfacts/CIK{int(CIK):010d}.json.gz"))
G = facts["facts"]["us-gaap"]
DEI = facts["facts"]["dei"]


def _days(f):
    if "start" not in f:
        return None
    return (dt.date.fromisoformat(f["end"]) - dt.date.fromisoformat(f["start"])).days


PERIODIC = {"10-K", "10-K/A", "10-KT", "10-Q", "10-Q/A"}


def series(tag, unit="USD"):
    """All facts of a tag, one per (end, duration), latest filing wins (restatements)."""
    if tag not in G or unit not in G[tag]["units"]:
        return {}
    out = {}
    for f in G[tag]["units"][unit]:
        if f.get("form") not in PERIODIC:     # periodic reports only (8-K and proxy re-tags skipped)
            continue
        k = (f["end"], _days(f))
        if k not in out or f["filed"] > out[k]["filed"]:
            out[k] = f
    return out


def near(d1, d2, tol=10):
    return abs((dt.date.fromisoformat(d1) - dt.date.fromisoformat(d2)).days) <= tol


# fiscal-year ends: from the revenue tags' annual facts in 10-K filings
REV_TAGS = ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax", "SalesRevenueNet"]
fy_ends = set()
for t in REV_TAGS:
    for (e, d), f in series(t).items():
        if d and 350 <= d <= 380 and f["form"].startswith("10-K"):
            fy_ends.add(e)
fy_ends = sorted(fy_ends)
fy_ends = [e for i, e in enumerate(fy_ends) if i == 0 or not near(e, fy_ends[i - 1], 40)]
FY = fy_ends[-11:]                     # up to eleven to compute changes over ten


def annual(tag):
    s = series(tag)
    out = {}
    for e in FY:
        c = [f for (fe, d), f in s.items() if d and 350 <= d <= 380 and near(fe, e)]
        if c:
            out[e] = max(c, key=lambda f: f["filed"])
    return out


def instant(tag, unit="USD"):
    s = series(tag, unit)
    return {e: f for (e, d), f in s.items() if d is None}


def first(tags, getter=annual):
    """Per period, the first tag in priority order that has a value."""
    out = {}
    for t in tags:
        for e, f in getter(t).items():
            if e not in out:
                out[e] = dict(f, tag=t)
    return out


def val(m, e):
    f = m.get(e)
    return None if f is None else f["val"]


def at(m, e):
    """Instant value at a date (within 10 days)."""
    for k, f in m.items():
        if near(k, e):
            return f["val"]
    return None


# ------------------------------------------------------------------ TTM from year-to-date facts
def ttm(tag):
    s = series(tag)
    if not s:
        return None, "absent"
    last_fy = FY[-1]
    fy_f = annual(tag).get(last_fy)
    q = [(e, d, f) for (e, d), f in s.items() if d and 80 <= d <= 285 and e > last_fy]
    if not q:
        return (fy_f["val"] if fy_f else None), f"FY {last_fy} ({fy_f['accn'] if fy_f else 'n/a'})"
    e_max = max(x[0] for x in q)
    cur = max([x for x in q if x[0] == e_max], key=lambda x: x[1])
    prior = [f for (e, d), f in s.items() if d and abs(d - cur[1]) <= 8
             and near(e, (dt.date.fromisoformat(cur[0]) - dt.timedelta(days=364)).isoformat(), 10)]
    if fy_f is None or not prior:
        return None, "TTM not buildable"
    p = max(prior, key=lambda f: f["filed"])
    v = fy_f["val"] + cur[2]["val"] - p["val"]
    return v, f"FY{last_fy} {fy_f['accn']} + YTD to {cur[0]} {cur[2]['accn']} - YTD to {p['end']} {p['accn']}"


# ------------------------------------------------------------------ the record
rev = first(REV_TAGS)
gp = first(["GrossProfit"])
cogs = first(["CostOfRevenue", "CostOfGoodsAndServicesSold"])
ebit = first(["OperatingIncomeLoss"])
pretax = first(["IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
                "IncomeLossFromContinuingOperationsBeforeIncomeTaxesMinorityInterestAndIncomeLossFromEquityMethodInvestments"])
tax = first(["IncomeTaxExpenseBenefit"])
ni = first(["NetIncomeLoss"])
ocf = first(["NetCashProvidedByUsedInOperatingActivities"])
sbc = first(["ShareBasedCompensation", "AllocatedShareBasedCompensationExpense"])
dda = first(["DepreciationDepletionAndAmortization", "DepreciationAmortizationAndAccretionNet",
             "DepreciationAndAmortization"])
depr = first(["Depreciation"])
_am = [annual(t) for t in CFG["amort_tags"]]
amort = {e: {"val": sum(m[e]["val"] for m in _am if e in m)} for e in FY if e in _am[0]}
acq = first(["PaymentsToAcquireBusinessesNetOfCashAcquired"])
buyb = first(["PaymentsForRepurchaseOfCommonStock"])
divs = first(["PaymentsOfDividends", "PaymentsOfDividendsCommonStock"])
dil = {}
for e in FY:
    c = [f for (fe, d), f in series("WeightedAverageNumberOfDilutedSharesOutstanding", "shares").items()
         if d and 350 <= d <= 380 and near(fe, e)]
    if c:
        dil[e] = max(c, key=lambda f: f["filed"])
capex_m = {t: annual(t) for t in CFG["capex_tags"]}
oneoff_m = {t: annual(t) for t in CFG["oneoff_tags"]}
endo_m = {t: annual(t) for t in CFG["endogenous_tags"]}

I = {t: instant(t) for t in ["Assets", "Liabilities", "StockholdersEquity", "MinorityInterest",
                             "LiabilitiesAndStockholdersEquity", "AssetsCurrent", "LiabilitiesCurrent",
                             "CashAndCashEquivalentsAtCarryingValue", "ShortTermInvestments",
                             "CashCashEquivalentsAndShortTermInvestments",
                             "AvailableForSaleSecuritiesDebtSecuritiesCurrent",
                             "DebtSecuritiesAvailableForSaleExcludingAccruedInterestCurrent",
                             "MarketableSecuritiesCurrent", "LongTermInvestments",
                             "Goodwill", "IntangibleAssetsNetExcludingGoodwill", "OtherIntangibleAssetsNet",
                             "FiniteLivedIntangibleAssetsNet", "PropertyPlantAndEquipmentNet",
                             "OperatingLeaseLiability", "OperatingLeaseLiabilityCurrent",
                             "OperatingLeaseLiabilityNoncurrent", "FinanceLeaseLiability",
                             "PreferredStockValue", "AccountsReceivableNetCurrent",
                             "ContractWithCustomerLiabilityCurrent", "ContractWithCustomerLiabilityNoncurrent"]
     + CFG["debt_parts"] + CFG["debt_other_tags"]}


def cash_at(e):
    c = at(I["CashCashEquivalentsAndShortTermInvestments"], e)
    if c is not None:
        return c, "CashCashEquivalentsAndShortTermInvestments"
    c0 = at(I["CashAndCashEquivalentsAtCarryingValue"], e)
    if c0 is None:
        return None, "missing"
    sti = None
    for t in ["ShortTermInvestments", "DebtSecuritiesAvailableForSaleExcludingAccruedInterestCurrent",
              "AvailableForSaleSecuritiesDebtSecuritiesCurrent", "MarketableSecuritiesCurrent"]:
        sti = at(I[t], e)
        if sti is not None:
            return c0 + sti, f"Cash + {t}"
    return c0, "Cash only"


def debt_at(e):
    parts = [at(I[t], e) for t in CFG["debt_parts"]]
    if any(p is None for p in parts):
        known = [p for p in parts if p is not None]
        return (sum(known) if known else None), "partial: " + ",".join(
            f"{t}={'n/a' if p is None else p}" for t, p in zip(CFG["debt_parts"], parts))
    return sum(parts), "+".join(CFG["debt_parts"])


def lease_at(e):
    v = at(I["OperatingLeaseLiability"], e)
    if v is None:
        a, b = at(I["OperatingLeaseLiabilityCurrent"], e), at(I["OperatingLeaseLiabilityNoncurrent"], e)
        v = None if a is None or b is None else a + b
    fl = at(I["FinanceLeaseLiability"], e) or 0
    return None if v is None else v + fl


def intang_at(e):
    for t in ["IntangibleAssetsNetExcludingGoodwill", "OtherIntangibleAssetsNet", "FiniteLivedIntangibleAssetsNet"]:
        v = at(I[t], e)
        if v is not None:
            return v
    return None


def dep_of(e):
    if CFG["dep_rule"] == "DDA_minus_intangible_amort":
        a, b = val(dda, e), val(amort, e) or 0
        return None if a is None else a - b
    return val(depr, e)


def capex_of(e):
    vals = [val(capex_m[t], e) for t in CFG["capex_tags"]]
    if vals[0] is None:
        return None
    return sum(v for v in vals if v is not None)


def M(x):
    return "n/a" if x is None else f"{x / 1e6:,.0f}"


P = []                                    # printout lines


def pr(s=""):
    P.append(s)


pr(f"TRIAGE CALCULATION  {NAME}  ({SYMBOL})  CIK {CIK}")
pr(f"run date 2026-11-28; source: SEC XBRL companyfacts (data.sec.gov, saved 28.11.2026), entity '{facts['entityName']}'")
pr(f"price {PRICE} USD on {PRICE_DATE} ({PRICE_SRC}); hurdle r = max(10%, {Y10:.2%} + 3) = {R:.0%}  [{Y10_SRC}, {Y10_DATE}]")
pr("units: USD millions unless stated")
pr()

# ------------------------------------------------------------------ table
cols = FY
pr("FISCAL-YEAR RECORD (10-K annual facts; latest filing wins)")
hdr = f"{'item':<28}" + "".join(f"{e[:7]:>9}" for e in cols)
pr(hdr)


def row(label, fn):
    pr(f"{label:<28}" + "".join(f"{M(fn(e)):>9}" for e in cols))


row("revenue", lambda e: val(rev, e))
row("gross profit", lambda e: val(gp, e))
row("operating income (EBIT)", lambda e: val(ebit, e))
for t, why in CFG["oneoff_tags"].items():
    row(f"  one-off: {t[:18]}", lambda e, t=t: val(oneoff_m[t], e))
for t in CFG["endogenous_tags"]:
    row(f"  endog.: {t[:19]}", lambda e, t=t: val(endo_m[t], e))
row("pre-tax income", lambda e: val(pretax, e))
row("income tax", lambda e: val(tax, e))
row("net income", lambda e: val(ni, e))
row("operating cash flow", lambda e: val(ocf, e))
row("capex (PP&E + software)", capex_of)
row("D&A total (cash-flow tag)", lambda e: val(dda, e) if dda else val(depr, e))
row("  amort. acquired intang.", lambda e: val(amort, e))
row("  depreciation (derived)", dep_of)
row("stock-based compensation", lambda e: val(sbc, e))
row("acquisitions (cash)", lambda e: val(acq, e))
row("buybacks (cash)", lambda e: val(buyb, e))
row("dividends (cash)", lambda e: val(divs, e))
pr(f"{'diluted shares (m)':<28}" + "".join(f"{(val(dil, e) or 0) / 1e6:>9,.1f}" for e in cols))
row("cash + short-term inv.", lambda e: cash_at(e)[0])
row("debt (" + "+".join(t[:12] for t in CFG["debt_parts"]) + ")", lambda e: debt_at(e)[0])
row("operating+finance leases", lease_at)
row("goodwill", lambda e: at(I["Goodwill"], e))
row("intangibles", intang_at)
row("net PP&E", lambda e: at(I["PropertyPlantAndEquipmentNet"], e))
row("equity (parent)", lambda e: at(I["StockholdersEquity"], e))
row("minority interest", lambda e: at(I["MinorityInterest"], e))
row("total assets", lambda e: at(I["Assets"], e))
row("total liabilities", lambda e: at(I["Liabilities"], e))
pr()
pr("Other debt tags present at the latest dates (for double-count check):")
for t in CFG["debt_other_tags"] + CFG["debt_parts"]:
    s = I[t]
    if s:
        last = sorted(s)[-3:]
        pr(f"  {t:<45}" + "  ".join(f"{e}:{M(s[e]['val'])}" for e in last))

# ------------------------------------------------------------------ identities
pr()
pr("ACCOUNTING IDENTITIES (difference, USD m)")
for e in cols:
    a, l, eq = at(I["Assets"], e), at(I["Liabilities"], e), at(I["StockholdersEquity"], e)
    mi = at(I["MinorityInterest"], e) or 0
    d1 = None if None in (a, l, eq) else a - l - eq - mi
    r_, g_, c_ = val(rev, e), val(gp, e), val(cogs, e)
    d2 = None if None in (r_, g_, c_) else r_ - c_ - g_
    p_, t_, n_ = val(pretax, e), val(tax, e), val(ni, e)
    d3 = None if None in (p_, t_, n_) else p_ - t_ - n_
    pr(f"  {e}: A-L-E-NCI={M(d1)}  Rev-COGS-GP={M(d2)}  PBT-tax-NI={M(d3)}")

# ------------------------------------------------------------------ latest twelve months
pr()
pr("LATEST TWELVE MONTHS (FY + YTD - prior YTD)")
T = {}
for key, tag in [("rev", rev[FY[-1]]["tag"]), ("gp", "GrossProfit"), ("ebit", "OperatingIncomeLoss"),
                 ("pretax", pretax[FY[-1]]["tag"]), ("tax", "IncomeTaxExpenseBenefit"),
                 ("ni", "NetIncomeLoss"), ("ocf", "NetCashProvidedByUsedInOperatingActivities"),
                 ("sbc", sbc[FY[-1]]["tag"]), 
                 ("acq", "PaymentsToAcquireBusinessesNetOfCashAcquired"),
                 ("buyb", "PaymentsForRepurchaseOfCommonStock")] + \
        [("capex_" + t, t) for t in CFG["capex_tags"]] + [("amort_" + t, t) for t in CFG["amort_tags"]] + \
        [("oneoff_" + t, t) for t in CFG["oneoff_tags"]] + [("endo_" + t, t) for t in CFG["endogenous_tags"]] + \
        ([("dda", dda[FY[-1]]["tag"])] if dda else []) + ([("depr", "Depreciation")] if depr else []):
    v, src = ttm(tag)
    if key == "pretax" and src.startswith("FY "):
        v, src = None, "no year-to-date fact under this tag"
    T[key] = v
    pr(f"  {key:<34}{M(v):>9}   {tag}: {src}")
if T["pretax"] is None and T["ni"] is not None and T["tax"] is not None:
    T["pretax"] = T["ni"] + T["tax"]
    pr(f"  pretax TTM derived as NI + tax = {M(T['pretax'])}")
T["amort"] = sum(T["amort_" + t] or 0 for t in CFG["amort_tags"])
T["capex"] = sum(T["capex_" + t] or 0 for t in CFG["capex_tags"])
T["dep"] = (T["dda"] - (T["amort"] or 0)) if CFG["dep_rule"] == "DDA_minus_intangible_amort" else T["depr"]
T["oneoff"] = sum(T["oneoff_" + t] or 0 for t in CFG["oneoff_tags"])
T["endo"] = sum(T["endo_" + t] or 0 for t in CFG["endogenous_tags"])
pr(f"  capex TTM {M(T['capex'])}; depreciation TTM (derived) {M(T['dep'])}; one-offs TTM {M(T['oneoff'])}; endogenous TTM {M(T['endo'])}")

# balance sheet at the latest date
BS = max(I["Assets"])
cash, cash_src = cash_at(BS)
debt, debt_src = debt_at(BS)
lease = lease_at(BS)
nci = at(I["MinorityInterest"], BS) or 0
pref = at(I["PreferredStockValue"], BS) or 0
gw, ia = at(I["Goodwill"], BS) or 0, intang_at(BS) or 0
eq = at(I["StockholdersEquity"], BS)
pr(f"  balance sheet {BS}: cash+STI {M(cash)} ({cash_src}); debt {M(debt)} ({debt_src}); leases {M(lease)};"
   f" NCI {M(nci)}; preferred {M(pref)}; goodwill {M(gw)}; intangibles {M(ia)}; equity {M(eq)}")

# ------------------------------------------------------------------ shares
cover = sorted(DEI["EntityCommonStockSharesOutstanding"]["units"]["shares"], key=lambda f: (f["end"], f["filed"]))
cov = cover[-1]
SH = cov["val"]
pr()
pr(f"SHARES: cover page {SH / 1e6:,.1f}m as of {cov['end']} ({cov['form']} {cov['accn']}, filed {cov['filed']})")
pr("  previous cover counts: " + "; ".join(f"{f['end']} {f['val'] / 1e6:,.1f}m" for f in cover[-6:-1]))
lat_dil = [(e, d, f) for (e, d), f in series("WeightedAverageNumberOfDilutedSharesOutstanding", "shares").items()
           if d and 80 <= d <= 100]
lat_dil = max(lat_dil)
pr(f"  latest quarter diluted weighted shares {lat_dil[2]['val'] / 1e6:,.1f}m (quarter to {lat_dil[0]})")
pr(f"  buybacks TTM {M(T['buyb'])} USD m: no split or issue found in the cover-count path (falls each quarter)")
MCAP = PRICE * SH


# ------------------------------------------------------------------ leading indicators and price path
pr()
pr("LEADING INDICATORS (contracted revenue) AND PRICE PATH")
LEAD = {}
for t in ["RevenueRemainingPerformanceObligation", "ContractWithCustomerLiabilityCurrent"]:
    s_ = instant(t)
    if not s_:
        pr(f"  {t}: absent")
        continue
    ds = sorted(s_)
    last = ds[-1]
    yago = [d for d in ds if near(d, (dt.date.fromisoformat(last) - dt.timedelta(days=364)).isoformat(), 12)]
    g_ = (s_[last]["val"] / s_[yago[0]]["val"] - 1) if yago else None
    LEAD[t] = g_
    pr(f"  {t}: " + "  ".join(f"{d}:{M(s_[d]['val'])}" for d in ds[-5:]) +
       (f"   year-on-year {g_:.1%}" if g_ is not None else ""))
for t in CFG["endogenous_tags"]:
    s_ = [(e, d, f) for (e, d), f in series(t).items() if d and e > FY[-1]]
    if s_:
        e, d, f = max(s_, key=lambda x: (x[0], x[1]))
        pr(f"  {t} year-to-date to {e} ({d} days): {M(f['val'])}  ({f['accn']}) - left in EBIT (not added back)")
ph = json.load(gzip.open(f"{SCRATCH}/dl/us_price_hist/{SYMBOL}.json.gz"))["data"]["tradesTable"]["rows"]
px = sorted((dt.datetime.strptime(r_["date"], "%m/%d/%Y").date(), float(r_["close"].replace("$", "").replace(",", "")))
            for r_ in ph)
lastd = px[-1][0]
w52 = [c for d, c in px if (lastd - d).days <= 365]
w3y = [c for d, c in px if (lastd - d).days <= 3 * 365]
pr(f"  Nasdaq daily closes on disk: {len(px)} rows, {px[0][0]} to {lastd} (last close {px[-1][1]})")
pr(f"  52-week high {max(w52):,.2f} low {min(w52):,.2f}; 3-year high {max(w3y):,.2f}; ten-year low {min(c for d, c in px):,.2f}")
pr(f"  price {PRICE} = {PRICE / max(w52):.0%} of the 52-week high, {PRICE / max(w3y):.0%} of the 3-year high")

# ------------------------------------------------------------------ owner earnings (d1), per year
pr()
pr("OWNER EARNINGS (d1; SBC is a cost; MaintCapEx = max(CapEx - GrowthCapEx, Dep))")
yrs = [e for e in FY if val(rev, e) is not None]
ppe = I["PropertyPlantAndEquipmentNet"]


def avg_ppe_rev(i):
    xs = []
    for e in yrs[max(0, i - 4): i + 1]:
        p, rv = at(ppe, e), val(rev, e)
        if p is not None and rv:
            xs.append(p / rv)
    return statistics.mean(xs) if xs else None


OE, OEC, OE_PS = {}, {}, {}
pr(f"  {'FY end':<11}{'NI':>8}{'Dep':>7}{'Amort':>7}{'CapEx':>7}{'Maint':>7}{'OE':>8}{'OCF-SBC-M':>11}{'OE/sh':>8}{'FCF-SBC/NI':>11}")
for i, e in enumerate(yrs):
    if i == 0:
        continue
    k = avg_ppe_rev(i)
    dr = val(rev, e) - val(rev, yrs[i - 1])
    cx, dp = capex_of(e), dep_of(e)
    if None in (cx, dp, k, val(ni, e)):
        continue
    mc = cv.maintenance_capex(cx, dp, k, dr)
    oe = cv.owner_earnings(val(ni, e), dp, val(amort, e) or 0, 0.0, mc)
    oec = cv.owner_earnings_cash(val(ocf, e), val(sbc, e) or 0, mc)
    OE[e], OEC[e] = oe, oec
    OE_PS[e] = oe / val(dil, e)
    conv = (val(ocf, e) - (val(sbc, e) or 0) - cx) / val(ni, e)
    pr(f"  {e:<11}{M(val(ni, e)):>8}{M(dp):>7}{M(val(amort, e)):>7}{M(cx):>7}{M(mc):>7}{M(oe):>8}{M(oec):>11}{OE_PS[e]:>8.2f}{conv:>11.2f}")

# ------------------------------------------------------------------ returns on tangible capital
pr()
pr("RETURN ON TANGIBLE CAPITAL (pre-tax EBIT_adj / tangible capital employed)")
pr("  tangible capital = (current assets - cash&STI) - (current liabilities - current debt) + net PP&E")
ROTC = {}
for e in yrs:
    ca, cl, p = at(I["AssetsCurrent"], e), at(I["LiabilitiesCurrent"], e), at(ppe, e)
    c, _ = cash_at(e)
    cd = 0
    for t in ["DebtCurrent", "LongTermDebtCurrent", "CommercialPaper", "ShortTermBorrowings"]:
        if t in I and at(I[t], e) is not None:
            cd = max(cd, at(I[t], e))
    if None in (ca, cl, p, c) or val(ebit, e) is None:
        continue
    tc = (ca - c) - (cl - cd) + p
    eb = val(ebit, e) + sum(val(oneoff_m[t], e) or 0 for t in CFG["oneoff_tags"])
    ROTC[e] = (eb, tc)
    pr(f"  {e}: EBIT_adj {M(eb):>7}  tangible capital {M(tc):>8}  " +
       (f"return {eb / tc:.0%}" if tc > 0 else "capital negative: the business runs on customers' prepayments"))
neg_cap = sum(1 for eb, tc in ROTC.values() if tc <= 0)
pos = [eb / tc for eb, tc in ROTC.values() if tc > 0]
pr(f"  years with negative tangible capital: {neg_cap} of {len(ROTC)}; positive-capital years' returns: "
   + ", ".join(f"{x:.0%}" for x in pos))
# alternative: on equity + debt - cash - goodwill - intangibles (the tangible invested capital)
pr("  alternative: tangible invested capital = equity + debt + leases - cash&STI - goodwill - intangibles")
for e in yrs[-5:]:
    eqe, d_, l_, c_ = at(I["StockholdersEquity"], e), debt_at(e)[0], lease_at(e) or 0, cash_at(e)[0]
    g_, i_ = at(I["Goodwill"], e) or 0, intang_at(e) or 0
    if None in (eqe, d_, c_):
        continue
    tic = eqe + d_ + l_ - c_ - g_ - i_
    pr(f"    {e}: {M(tic)}" + (f" -> pre-tax {ROTC[e][0] / tic:.0%}" if tic > 0 and e in ROTC else ""))

# ------------------------------------------------------------------ growth record per share
pr()
pr("PER-SHARE GROWTH")
ys = [e for e in yrs if e in OE_PS]


def cagr(a, b, n):
    return (b / a) ** (1 / n) - 1 if a and b and a > 0 and b > 0 else None


first3 = statistics.mean(OE_PS[e] for e in ys[:3])
last3 = statistics.mean(OE_PS[e] for e in ys[-3:])
n_span = len(ys) - 3
g_oe_ps = cagr(first3, last3, n_span)
eps = {e: val(ni, e) / val(dil, e) for e in yrs}
eps_l = [eps[e] for e in yrs]
g_eps = cagr(statistics.mean(eps_l[:3]), statistics.mean(eps_l[-3:]), len(eps_l) - 3)
rev_ps = {e: val(rev, e) / val(dil, e) for e in yrs}
g_rev_ps = cagr(rev_ps[yrs[0]], rev_ps[yrs[-1]], len(yrs) - 1)
g_rev = cagr(val(rev, yrs[0]), val(rev, yrs[-1]), len(yrs) - 1)
g_sh = cagr(val(dil, yrs[0]), val(dil, yrs[-1]), len(yrs) - 1)
g_rev_last = val(rev, yrs[-1]) / val(rev, yrs[-2]) - 1
g_rev_ttm = T["rev"] / val(rev, yrs[-1]) - 1
pr(f"  owner earnings per share, 3-yr averages {ys[0][:4]}-{ys[2][:4]} -> {ys[-3][:4]}-{ys[-1][:4]} ({n_span} yrs): "
   f"{first3:.2f} -> {last3:.2f}, CAGR {g_oe_ps:.1%}")
pr(f"  EPS diluted (NI/diluted shares), 3-yr averages: CAGR {g_eps:.1%}")
pr(f"  revenue CAGR {yrs[0][:4]}-{yrs[-1][:4]} {g_rev:.1%}; revenue per share {g_rev_ps:.1%}; diluted shares {g_sh:.1%} a year")
pr(f"  revenue growth latest FY {g_rev_last:.1%}; TTM vs latest FY {g_rev_ttm:.1%}")
_rq = [(e, d, f) for t in REV_TAGS for (e, d), f in series(t).items() if d and 80 <= d <= 100]
_le = max(x[0] for x in _rq)
_cur = [x for x in _rq if x[0] == _le][0]
_py = [x for x in _rq if near(x[0], (dt.date.fromisoformat(_le) - dt.timedelta(days=364)).isoformat(), 10)]
if _py:
    pr(f"  latest quarter revenue {M(_cur[2]['val'])} (to {_le}) vs {M(_py[0][2]['val'])} a year earlier: "
       f"{_cur[2]['val'] / _py[0][2]['val'] - 1:.1%}")

# ------------------------------------------------------------------ d2 normalised EBIT
pr()
pr("NORMALISED EBIT (d2)")
w = yrs[-10:]
eb_adj = [val(ebit, e) + sum(val(oneoff_m[t], e) or 0 for t in CFG["oneoff_tags"]) for e in w]
rv_w = [val(rev, e) for e in w]
T["ebit_adj"] = T["ebit"] + T["oneoff"]
ne = cv.normalised_ebit(T["rev"], eb_adj, rv_w)
margins = ne.detail["margins"]
pr("  window " + ", ".join(f"{e[:4]}:{m:.1%}" for e, m in zip(w, margins)))
pr(f"  median margin {ne.m_norm:.2%}; stdev {statistics.stdev(margins):.2%}; cyclical (stdev > median/2 or a loss): {ne.cyclical}")
pr(f"  EBIT_norm = TTM revenue {M(T['rev'])} x {ne.m_norm:.2%} = {M(ne.ebit_norm)}")
m_ttm = T["ebit_adj"] / T["rev"]
m_last3 = statistics.mean(margins[-3:])
pr(f"  TTM EBIT_adj margin {m_ttm:.2%} (EBIT_adj TTM {M(T['ebit_adj'])}); last-3-FY mean margin {m_last3:.2%}")
pr(f"  latest year vs norm: TTM margin / median = {m_ttm / ne.m_norm:.2f}  (margin expanded with scale; d2 'margin expansion')")
ne_hi = T["rev"] * m_last3

# ------------------------------------------------------------------ tax
eff = [val(tax, e) / val(pretax, e) for e in yrs[-5:] if val(pretax, e)]
TAX = max(0.21, statistics.median(eff))
pr(f"  effective tax rates last 5 FY: " + ", ".join(f"{x:.1%}" for x in eff) +
   f"; t used = max(21% federal statutory, median) = {TAX:.1%}  [state tax not added: stated departure]")

# ------------------------------------------------------------------ d3 EPV
pr()
pr("EARNINGS-POWER VALUE (d3)")
k5 = avg_ppe_rev(len(yrs) - 1)
dRev = T["rev"] - val(rev, yrs[-1])
maint = cv.maintenance_capex(T["capex"], T["dep"], k5, dRev)
oe_u = cv.unlevered_owner_earnings(ne.ebit_norm, T["amort"] or 0, TAX, T["dep"], maint)
epv_ops = cv.epv_operations(oe_u, R)
opcost = T["rev"] - T["ebit"]
xc = cv.excess_cash(cash, opcost)
epv_eq = cv.equity_bridge(epv_ops, xc, 0.0, debt, lease or 0, 0.0, nci, pref)
epv_ps = epv_eq / SH
pr(f"  MaintCapEx TTM = max(CapEx {M(T['capex'])} - growth capex, Dep {M(T['dep'])}) = {M(maint)}")
pr(f"  OE_unlevered_norm = (EBIT_norm {M(ne.ebit_norm)} + Amort_acq {M(T['amort'])}) x (1-{TAX:.1%}) + Dep - Maint = {M(oe_u)}")
pr(f"  EPV operations at r={R:.0%}: {M(epv_ops)}")
pr(f"  bridge: + excess cash {M(xc)} (cash {M(cash)} - 2 months of costs {M(opcost / 6)}) - debt {M(debt)} - leases {M(lease)} - NCI {M(nci)} - preferred {M(pref)}")
pr(f"  EPV equity {M(epv_eq)}  per share {epv_ps:,.2f}  (price/EPV {PRICE / epv_ps:.2f})")
oe_u_hi = cv.unlevered_owner_earnings(ne_hi, T["amort"] or 0, TAX, T["dep"], maint)
epv_hi_ps = cv.equity_bridge(cv.epv_operations(oe_u_hi, R), xc, 0, debt, lease or 0, 0, nci, pref) / SH
oe_u_ttm = cv.unlevered_owner_earnings(T["ebit_adj"], T["amort"] or 0, TAX, T["dep"], maint)
epv_ttm_ps = cv.equity_bridge(cv.epv_operations(oe_u_ttm, R), xc, 0, debt, lease or 0, 0, nci, pref) / SH
pr(f"  EPV per share on last-3-FY margin: {epv_hi_ps:,.2f};  on TTM EBIT_adj: {epv_ttm_ps:,.2f}")
# cash cross-check of earnings power
oe_cash_ttm = cv.owner_earnings_cash(T["ocf"], T["sbc"], maint)
pr(f"  cross-check: OCF - SBC - Maint TTM = {M(T['ocf'])} - {M(T['sbc'])} - {M(maint)} = {M(oe_cash_ttm)} "
   f"(vs OE_unlevered_norm {M(oe_u)}); market cap {M(MCAP)} -> owner-earnings yield {oe_cash_ttm / MCAP:.1%}")

# ------------------------------------------------------------------ d4 DCF
pr()
pr("TEN-YEAR DCF (d4)")
# reinvestment rate x incremental return, last five fiscal years
y5 = yrs[-6:]
nopat = {e: (val(ebit, e) + sum(val(oneoff_m[t], e) or 0 for t in CFG["oneoff_tags"])) * (1 - TAX) for e in y5}
reinv = sum((capex_of(e) - dep_of(e)) + (val(acq, e) or 0) for e in y5[1:])
d_nopat = nopat[y5[-1]] - nopat[y5[0]]
sum_nopat = sum(nopat[e] for e in y5[1:])
roiic = d_nopat / reinv if reinv > 0 else None
rr = reinv / sum_nopat
pr(f"  reinvestment {y5[1][:4]}-{y5[-1][:4]} (capex - dep + acquisitions) {M(reinv)}; sum NOPAT {M(sum_nopat)}; "
   f"reinvestment rate {rr:.1%}")
pr(f"  increase in NOPAT {M(d_nopat)} -> incremental return {roiic:.0%}" if roiic else "  incremental return n/a")
g_rec = min(x for x in (g_oe_ps, g_eps) if x is not None)
g1 = cv.growth_cap(g_rec, rr, roiic)
roiic_used = min(roiic, CFG["roiic_cap"]) if roiic else R
pr(f"  g1 = min(per-share record {g_rec:.1%} [lower of OE/sh and EPS], reinvestment x return {rr * roiic:.1%}, 10%) = {g1:.1%}")
pr(f"  ROIIC used in the reinvestment charge: min(measured, {CFG['roiic_cap']:.0%} [assumed cap]) = {roiic_used:.0%}")


def dcf_ps(oe0, g, r=R, roi=roiic_used):
    d = cv.dcf_operations(oe0, r, g, roi)
    eqv = cv.equity_bridge(d.operations_value, cv.excess_cash(cash, opcost), 0, debt, lease or 0, 0, nci, pref)
    return eqv / SH, d


dcf_base_ps, dres = dcf_ps(oe_u, g1)
pr(f"  base: OE0 {M(oe_u)}, g1 {g1:.1%}, gT 2.5%: operations {M(dres.operations_value)}, terminal share {dres.terminal_share:.0%}"
   + (" ** above 75% **" if dres.terminal_warning else ""))
pr(f"  DCF equity per share {dcf_base_ps:,.2f}  (price/DCF {PRICE / dcf_base_ps:.2f})")
g_low = max(0.0, g1 / 2)
dcf_low_ps, _ = dcf_ps(oe_u, g_low)
dcf_hi_ps, _ = dcf_ps(oe_u_hi, g1)
pr(f"  half growth ({g_low:.1%}) on OE_norm: {dcf_low_ps:,.2f};  full growth on last-3-FY margin: {dcf_hi_ps:,.2f}")
g_rpo = LEAD.get("RevenueRemainingPerformanceObligation")
if g_rpo is not None:
    v_rpo, _ = dcf_ps(oe_u, min(g_rpo, g1))
    mA = cv.required_margin("A", [] if len(yrs) >= 10 else ["history_7_to_9_years"])
    pr(f"  at g1 = year-on-year growth of contracted revenue (RPO) {g_rpo:.1%}: {v_rpo:,.2f} per share; "
       f"lane A line on it {v_rpo * mA.buy_fraction:,.2f}")
if CFG["guided_ebit"]:
    gmid = (CFG["guided_ebit"]["low"] + CFG["guided_ebit"]["high"]) / 2
    oe_u_g = cv.unlevered_owner_earnings(gmid, T["amort"] or 0, TAX, T["dep"], maint)
    v_g, _ = dcf_ps(oe_u_g, g1)
    epv_g = cv.equity_bridge(cv.epv_operations(oe_u_g, R), xc, 0, debt, lease or 0, 0, nci, pref) / SH
    mA = cv.required_margin("A", [] if len(yrs) >= 10 else ["history_7_to_9_years"])
    pr(f"  SCENARIO on management guidance (not a record figure): EBIT {M(gmid)} [{CFG['guided_ebit']['period']}; "
       f"{CFG['guided_ebit']['source']}]")
    pr(f"    -> EPV {epv_g:,.2f}/sh; DCF at g1 {g1:.0%} {v_g:,.2f}/sh; lane A line on it {v_g * mA.buy_fraction:,.2f}")
grid = cv.sensitivity_grid(lambda rr_, gg: dcf_ps(oe_u, max(gg, 0.0), rr_)[0], R, g1)
pr("  sensitivity r +/-1pt, g +/-2pt: " + "; ".join(f"r{k[0]:.0%} g{k[1]:.0%}:{v:,.0f}" for k, v in grid["grid"].items()))

# ------------------------------------------------------------------ d5, d6/d7, d8
pr()
EV = cv.enterprise_value(MCAP, debt, cash, lease or 0, nci, pref)
pm = cv.pretax_multiple(EV, ne.ebit_norm)
pr(f"PRE-TAX RULE (d5): EV {M(EV)} = mcap {M(MCAP)} + debt + leases - cash; EV/EBIT_norm {pm['ev_to_ebit_norm']:.1f}x "
   f"(pre-tax yield {pm['pretax_yield']:.1%}); EV/TTM EBIT_adj {EV / T['ebit_adj']:.1f}x")
ca, tl = at(I["AssetsCurrent"], BS), at(I["Liabilities"], BS)
tb = cv.tangible_book(eq, gw, ia)
pr(f"ASSET VALUES (d6/d7): NCAV {M(cv.ncav(ca, tl, pref))} ({cv.ncav(ca, tl, pref) / SH:,.2f}/sh); "
   f"tangible book {M(tb)} ({tb / SH:,.2f}/sh): not an asset case")
ig = cv.implied_growth(EV, oe_u, R, roiic_used)
ig_free = cv.implied_growth(EV, oe_u, R, None)
pr(f"REVERSE DCF (d8): growth implied by EV at r={R:.0%} on OE_norm {M(oe_u)}: {ig:.1%} a year for ten years "
   f"(reinvestment at {roiic_used:.0%}); free growth: {ig_free:.1%}")
pr(f"  vs record: OE/share {g_oe_ps:.1%}, EPS {g_eps:.1%}, revenue/share {g_rev_ps:.1%}")
ig_ttm = cv.implied_growth(EV, oe_u_ttm, R, roiic_used)
pr(f"  on TTM EBIT_adj earnings power instead: {ig_ttm:.1%}")

# ------------------------------------------------------------------ tier and margin (d11)
pr()
pr("TIER AND MARGIN (d11)")
nd = debt + (lease or 0) - cash
pr(f"  net debt with leases {M(nd)} = {nd / ne.ebit_norm:.2f}x EBIT_norm (Tier A test: <= 1x)")
pr(f"  history: {len(yrs)} fiscal years in XBRL ({yrs[0]} to {yrs[-1]})")
pr(f"  tangible capital negative in {neg_cap}/{len(ROTC)} years; positive-year pre-tax returns min "
   f"{min(pos):.0%}" if pos else "  tangible capital negative in every year")
flags = [] if len(yrs) >= 10 else ["history_7_to_9_years"]
for lane, tier, und in [("A", "A", None), ("D", "D", "A")]:
    mr = cv.required_margin(tier, flags, False, und)
    pr(f"  lane {lane}: tier {tier}{'/' + und if und else ''} margin {mr.total_margin:.0%} -> max price on base")

# ------------------------------------------------------------------ value range
pr()
pr("VALUE RANGE (per share)")
methods = {"EPV (no growth, median margin)": epv_ps, "DCF base (d4)": dcf_base_ps}
spread = max(methods.values()) / min(methods.values()) - 1
pr(f"  EPV {epv_ps:,.2f}; DCF {dcf_base_ps:,.2f}; spread {spread:.0%}" + ("  ** above 30% **" if spread > 0.30 else ""))
dcf_ttm_ps, _ = dcf_ps(oe_u_ttm, g1)
pr(f"  DCF on TTM EBIT_adj earnings power: {dcf_ttm_ps:,.2f}")
LOW, BASE, HIGH = epv_ps, dcf_base_ps, max(dcf_hi_ps, dcf_ttm_ps, dcf_base_ps)
pr("  choice: base = DCF. The EPV is a no-growth floor; the record shows the incremental return far above r")
pr("  (growth with little capital) and per-share growth above 10%, so d3 says growth adds value; the DCF caps it at")
pr("  10% (or the record) and charges the reinvestment. Low = EPV; high = the higher of the DCF on")
pr("  the last-3-FY margin and the DCF on TTM EBIT_adj.")
for lane, tier, und in [("A", "A", None), ("D", "D", "A")]:
    mr = cv.required_margin(tier, flags, False, und)
    vr = cv.ValueRange(f"{NAME} lane {lane}", "USD", PRICE, PRICE_DATE, worst_case=dcf_low_ps if dcf_low_ps < LOW else LOW,
                       conservative=LOW, base=BASE, optimistic=HIGH, margin=mr, methods=methods)
    pr(vr.report())
pr()
mrA = cv.required_margin("A", flags)
pr(f"SUMMARY  low {LOW:,.2f}  base {BASE:,.2f}  high {HIGH:,.2f}  price {PRICE} ({PRICE_DATE})  price/base {PRICE / BASE:.2f}")
pr(f"SUMMARY  lane A max price {BASE * mrA.buy_fraction:,.2f}; implied growth {ig:.1%}")

out = os.path.join(os.path.dirname(os.path.abspath(__file__)), f"us_{CIK}.txt")
open(out, "w").write("\n".join(P) + "\n")
print("\n".join(P))
