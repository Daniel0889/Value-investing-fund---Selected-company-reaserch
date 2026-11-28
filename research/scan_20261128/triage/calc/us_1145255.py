"""Triage read (30-minute / two-hour step), scan of 28.11.2026: US name, batch 6.

Identifier, name, symbol, price and price date are loaded from the batch file (data, not retyped).
Filed figures come from the company's SEC XBRL companyfacts record (data.sec.gov, saved
28.11.2026) and are printed with their tag. Figures from company documents that XBRL does not
carry (AUM, quarterly fee base) are listed in DOC_FIGURES with the document named beside each.
All valuation arithmetic uses lib/charter_valuation.py (framework.md section (d)).
Assumptions are labelled [assumed].

Run from the repository root:  python3 -I research/scan_20261128/triage/calc/us_1145255.py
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
BATCH, POSITION = "6", 0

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

# Figures from company documents (not in XBRL). Source named beside each.
DOC_FIGURES = {
    "aum_2026_06_30": (4_390_624_761, "Q3 FY2026 earnings release, 05.08.2026 (hennessyadvisors.com PDF)"),
    "avg_aum_q3_fy26": (4_261_027_927, "Q3 FY2026 earnings release, 05.08.2026"),
    "rev_q3_fy26": (8_390_476, "Q3 FY2026 earnings release, 05.08.2026"),
    "aum_2026_11_27_est": (3_756_583_286, "hennessyadvisors.com home page, 'Estimated as of November 27, 2026', read 28.11.2026"),
    "aum_2025_09_30": (4_244_768_000, "10-K FY2025 AUM table (USD thousands x 1000), company-site PDF"),
    "aum_2024_09_30": (4_642_363_000, "10-K FY2025 AUM table"),
    "redemptions_fy25": (1_991_232_000, "10-K FY2025 AUM table"),
    "organic_inflows_fy25": (1_356_091_000, "10-K FY2025 AUM table"),
    # quarterly flows FY2026 Q1..Q3 (10-Q Q3 FY2026 AUM table, USD thousands x 1000)
    "inflows_q1_q3_fy26": ([129_602_000, 151_133_000, 121_939_000], "10-Q for 30.06.2026, AUM table"),
    "redemptions_q1_q3_fy26": ([386_594_000, 329_410_000, 223_377_000], "10-Q for 30.06.2026, AUM table"),
    "aum_begin_fy26": (4_244_768_000, "10-Q for 30.06.2026, AUM table"),
    "dividend_quarterly_ps": (0.15, "Q3 FY2026 earnings release (declared 05.08.2026)"),
    "ceo_stake_pct": (0.259, "Proxy statement 2025 (beneficial ownership at 19.11.2025)"),
}

facts = json.load(gzip.open(f"{SCRATCH}/dl/us_companyfacts/CIK{int(CIK):010d}.json.gz"))
G = facts["facts"]["us-gaap"]
DEI = facts["facts"]["dei"]
PERIODIC = {"10-K", "10-K/A", "10-Q", "10-Q/A"}


def _days(f):
    if "start" not in f:
        return None
    return (dt.date.fromisoformat(f["end"]) - dt.date.fromisoformat(f["start"])).days


def series(tag, unit="USD"):
    if tag not in G or unit not in G[tag]["units"]:
        return {}
    out = {}
    for f in G[tag]["units"][unit]:
        if f.get("form") not in PERIODIC:
            continue
        k = (f["end"], _days(f))
        if k not in out or f["filed"] > out[k]["filed"]:
            out[k] = f
    return out


def annual(tag, unit="USD"):
    return {e: f["val"] for (e, d), f in series(tag, unit).items() if d and 350 <= d <= 380}


def instant(tag):
    return {e: f["val"] for (e, d), f in series(tag).items() if d is None}


def first_annual(tags, unit="USD"):
    out = {}
    for t in tags:
        for e, v in annual(t, unit).items():
            out.setdefault(e, v)
    return out


FY = sorted(e for e in first_annual(["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax"])
            if e.endswith("-09-30"))[-10:]
LAST_FY = FY[-1]
BS = "2026-06-30"            # latest balance sheet (10-Q for Q3 FY2026)


def ttm(tags):
    for t in tags:
        s = series(t)
        fy = annual(t).get(LAST_FY)
        cur = s.get((BS, (dt.date.fromisoformat(BS) - dt.date(2025, 10, 1)).days))
        pri = s.get(("2025-06-30", (dt.date(2025, 6, 30) - dt.date(2024, 10, 1)).days))
        if fy is not None and cur is not None and pri is not None:
            return fy + cur["val"] - pri["val"], t
    return None, "not buildable"


rev = first_annual(["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax"])
ebit = first_annual(["OperatingIncomeLoss"])
pretax = first_annual(["IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
                       "IncomeLossFromContinuingOperationsBeforeIncomeTaxesMinorityInterestAndIncomeLossFromEquityMethodInvestments"])
tax = first_annual(["IncomeTaxExpenseBenefit"])
ni = first_annual(["NetIncomeLoss"])
ocf = first_annual(["NetCashProvidedByUsedInOperatingActivities", "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations"])
capex = first_annual(["PaymentsToAcquirePropertyPlantAndEquipment"])
contracts = first_annual(["PaymentsToAcquireIntangibleAssets"])
dep = first_annual(["Depreciation", "DepreciationAndAmortization"])
sbc = first_annual(["ShareBasedCompensation"])
intexp = first_annual(["InterestExpense"])
divs = first_annual(["PaymentsOfDividends"])
buyb = first_annual(["StockRepurchasedDuringPeriodValue", "PaymentsForRepurchaseOfCommonStock"])
dil = first_annual(["WeightedAverageNumberOfDilutedSharesOutstanding"], "shares")

INST = {t: instant(t) for t in [
    "CashAndCashEquivalentsAtCarryingValue", "MarketableSecuritiesCurrent", "Assets", "Liabilities",
    "LiabilitiesAndStockholdersEquity", "StockholdersEquity", "AssetsCurrent", "LiabilitiesCurrent",
    "IndefiniteLivedContractualRights", "OperatingLeaseLiability", "DeferredIncomeTaxLiabilitiesNet",
    "DeferredTaxLiabilitiesNoncurrent", "PreferredStockValue",
    # every debt tag present in this record
    "LongTermNotesPayable", "NotesPayableCurrent", "LongTermDebt", "LongTermDebtCurrent",
    "LongTermDebtNoncurrent", "LongTermLoansPayable", "LoansPayable", "LoansPayableCurrent", "DebtCurrent",
    "DebtInstrumentCarryingAmount"]}
DEBT_FAMILIES = {   # each family is one way the company tagged the same borrowing; take the largest, never add families
    "notes 2021-26": ["LongTermNotesPayable", "NotesPayableCurrent"],
    "term loan (total)": ["LongTermDebt"],
    "term loan (parts)": ["LongTermDebtCurrent", "LongTermDebtNoncurrent"],
    "loans payable": ["LongTermLoansPayable", "LoansPayableCurrent"],
}


def at(tag, e):
    return INST[tag].get(e)


def debt_at(e):
    best, fam = 0.0, "none tagged"
    for name, tags in DEBT_FAMILIES.items():
        v = sum(at(t, e) or 0 for t in tags)
        if v > best:
            best, fam = v, name
    return best, fam


def cash_at(e):
    c = at("CashAndCashEquivalentsAtCarryingValue", e)
    return None if c is None else c + (at("MarketableSecuritiesCurrent", e) or 0)


P = []


def pr(s=""):
    P.append(s)


def M(x):
    return "n/a" if x is None else f"{x / 1e6:,.1f}"


pr(f"TRIAGE CALCULATION  {NAME}  ({SYMBOL})  CIK {CIK}")
pr(f"run date 2026-11-28; source: SEC XBRL companyfacts (data.sec.gov, saved 28.11.2026), entity '{facts['entityName']}'")
pr(f"price {PRICE} USD on {PRICE_DATE} ({PRICE_SRC}); hurdle r = max(10%, {Y10:.2%} + 3) = {R:.0%} [{Y10_SRC}, {Y10_DATE}]")
pr("units: USD millions unless stated; fiscal year ends 30 September")
pr()
pr("FISCAL-YEAR RECORD (10-K annual facts; latest filing wins)")
pr(f"{'item':<30}" + "".join(f"{e[:4]:>8}" for e in FY))


def row(label, fn):
    pr(f"{label:<30}" + "".join(f"{M(fn(e)):>8}" for e in FY))


row("revenue", rev.get)
pr(f"{'gross profit':<30}{'not reported (service business; no cost of revenue line)':>40}")
row("operating income (EBIT)", ebit.get)
row("interest expense", intexp.get)
row("pre-tax income", pretax.get)
row("income tax", tax.get)
row("net income", ni.get)
row("operating cash flow", ocf.get)
row("capex (PP&E)", capex.get)
row("fund-contract purchases", contracts.get)
row("depreciation", dep.get)
row("stock-based compensation", sbc.get)
row("dividends paid", divs.get)
row("buybacks", buyb.get)
pr(f"{'diluted shares (m)':<30}" + "".join(f"{(dil.get(e) or 0) / 1e6:>8.2f}" for e in FY))
row("cash + marketable securities", cash_at)
row("debt (largest family)", lambda e: debt_at(e)[0])
row("operating lease liability", lambda e: at("OperatingLeaseLiability", e))
row("mgmt contracts (intangible)", lambda e: at("IndefiniteLivedContractualRights", e))
row("equity", lambda e: at("StockholdersEquity", e))
row("total assets", lambda e: at("Assets", e))
row("total liabilities", lambda e: at("Liabilities", e))
pr("goodwill: no Goodwill tag in the record; minority interest: none after 2015 (tag absent); preferred: none issued")
pr()
pr("Debt families by year (no double counting: the largest family is used):")
for e in FY + [BS]:
    d, fam = debt_at(e)
    pr(f"  {e}  {M(d):>7}  {fam}")
pr()

# identities
pr("ACCOUNTING IDENTITIES")
for e in FY[-3:] + [BS]:
    a, l, q = at("Assets", e), at("Liabilities", e), at("StockholdersEquity", e)
    if None not in (a, l, q):
        pr(f"  {e}: assets - liabilities - equity = {M(a - l - q)}")
for e in FY[-3:]:
    eps = None
    for f in G["EarningsPerShareDiluted"]["units"]["USD/shares"]:
        if f["end"] == e and _days(f) and _days(f) > 350 and f["form"].startswith("10-K"):
            eps = f["val"]
    if eps and dil.get(e):
        pr(f"  {e}: NI / diluted shares = {ni[e] / dil[e]:.3f} vs filed diluted EPS {eps}")
pr()

# ------------------------------------------------------------------ TTM
rev_ttm, t1 = ttm(["RevenueFromContractWithCustomerExcludingAssessedTax"])
ebit_ttm, _ = ttm(["OperatingIncomeLoss"])
ni_ttm, _ = ttm(["NetIncomeLoss"])
ocf_ttm, _ = ttm(["NetCashProvidedByUsedInOperatingActivities"])
pretax_ttm, _ = ttm(["IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest"])
int_ttm, _ = ttm(["InterestExpense"])
sbc_ttm, _ = ttm(["ShareBasedCompensation"])
dep_ttm, _ = ttm(["Depreciation"])
capex_ttm, _ = ttm(["PaymentsToAcquirePropertyPlantAndEquipment"])
pr(f"TTM to {BS} (FY{LAST_FY[:4]} + 9M FY2026 - 9M FY2025):")
for k, v in [("revenue", rev_ttm), ("EBIT", ebit_ttm), ("interest expense", int_ttm), ("pre-tax", pretax_ttm),
             ("net income", ni_ttm), ("OCF", ocf_ttm), ("SBC", sbc_ttm), ("depreciation", dep_ttm), ("capex", capex_ttm)]:
    pr(f"  {k:<18}{M(v):>8}")
pr("  note: TTM interest includes accelerated financing costs on the notes redeemed 30.06.2026 (10-Q); EBIT is before interest")
pr()

# ------------------------------------------------------------------ shares
cover = sorted(DEI["EntityCommonStockSharesOutstanding"]["units"]["shares"], key=lambda f: f["end"])[-1]
SH = cover["val"]
pr(f"shares: cover page {SH:,} at {cover['end']} ({cover['form']} filed {cover['filed']}); "
   f"balance-sheet count {sorted((e, f['val']) for (e, d), f in series('CommonStockSharesOutstanding', 'shares').items() if d is None)[-1]}")
pr("  no split, buyback or issue after the cover date found in the filing list (Form 4s of Sep 2026 = RSU vesting/grants and"
   " one Form 144 sale; not read, www.sec.gov refuses this container)")
MCAP = PRICE * SH
pr(f"market cap {M(MCAP)}")
pr()

# ------------------------------------------------------------------ AUM and the fee base
aum_now = DOC_FIGURES["aum_2026_11_27_est"][0]
fee_yield = DOC_FIGURES["rev_q3_fy26"][0] * 4 / DOC_FIGURES["avg_aum_q3_fy26"][0]
rev_runrate = fee_yield * aum_now
infl = sum(DOC_FIGURES["inflows_q1_q3_fy26"][0])
red = sum(DOC_FIGURES["redemptions_q1_q3_fy26"][0])
net_flow_rate_ann = (infl - red) / DOC_FIGURES["aum_begin_fy26"][0] * 12 / 9
red_rate_fy25 = DOC_FIGURES["redemptions_fy25"][0] / DOC_FIGURES["aum_2024_09_30"][0]
net_fy25 = (DOC_FIGURES["organic_inflows_fy25"][0] - DOC_FIGURES["redemptions_fy25"][0]) / DOC_FIGURES["aum_2024_09_30"][0]
pr("AUM AND FEE BASE (company documents)")
pr(f"  AUM 30.06.2026 {M(DOC_FIGURES['aum_2026_06_30'][0])}; estimated 27.11.2026 {M(aum_now)}"
   f" ({aum_now / DOC_FIGURES['aum_2026_06_30'][0] - 1:+.1%})")
pr(f"  revenue yield on average AUM, Q3 FY2026 annualised: {fee_yield:.3%}")
pr(f"  run-rate revenue at the 27.11.2026 AUM: {M(rev_runrate)} (vs TTM {M(rev_ttm)}, {rev_runrate / rev_ttm - 1:+.1%})")
pr(f"  FY2025: redemptions {red_rate_fy25:.1%} of opening AUM; net organic flow {net_fy25:+.1%}")
pr(f"  FY2026 9 months: net organic flow {M(infl - red)}, annualised {net_flow_rate_ann:+.1%} of opening AUM")
pr()

# ------------------------------------------------------------------ d1 owner earnings and returns
pr("OWNER EARNINGS (d1: SBC is a cost; maintenance capex >= depreciation; no acquired-intangible amortisation:"
   " the contracts are indefinite-lived)")
oe_rows = {}
for e in FY:
    if None in (ni.get(e), dep.get(e), capex.get(e), ocf.get(e)):
        continue
    mc = cv.maintenance_capex(capex[e], dep[e], 0.0, 0.0)
    oe = cv.owner_earnings(ni[e], dep[e], 0.0, 0.0, mc)        # SBC not added back
    oec = cv.owner_earnings_cash(ocf[e], sbc.get(e, 0) or 0, mc)
    oe_rows[e] = (oe, oec)
    pr(f"  {e[:4]}: OE (NI basis) {M(oe):>6}  OE (cash basis OCF-SBC-maint) {M(oec):>6}  cash/NI {ocf[e] / ni[e]:.2f}"
       f"  OE per diluted share {oe / dil[e]:.2f}")
conv = sum(v[1] for v in oe_rows.values()) / sum(ni[e] for e in oe_rows)
pr(f"  ten-year cash conversion: sum(OE cash) / sum(NI) = {conv:.2f}")
contracts_10y = sum(contracts.get(e, 0) for e in FY)
pr(f"  fund-contract purchases over the ten years: {M(contracts_10y)} (the firm's way of replacing outflows; treated as"
   " acquisitions, not maintenance)")

pr()
pr("RETURN ON TANGIBLE CAPITAL (EBIT / (equity + debt - cash - contract intangibles), year-end)")
rotc = {}
for e in FY:
    q, c, ci = at("StockholdersEquity", e), cash_at(e), at("IndefiniteLivedContractualRights", e)
    if None in (q, c, ci) or ebit.get(e) is None:
        continue
    tc = q + debt_at(e)[0] - c - ci
    rotc[e] = (ebit[e] / tc) if tc > 0 else None
    pr(f"  {e[:4]}: tangible operating capital {M(tc):>6}  EBIT/TC {'negative capital' if tc <= 0 else f'{ebit[e] / tc:.0%}'}"
       f"   EBIT/(TC + contracts at cost) {ebit[e] / (tc + ci):.1%}")
pr("  the tangible capital is near zero or negative, so EBIT/TC is not informative; the return on all capital paid"
   " (contracts at cost included) is the honest measure of the acquisitions")
pr()

# per share growth
fy0, fy1 = FY[0], FY[-1]
n = len(FY) - 1
rps0, rps1 = rev[fy0] / dil[fy0], rev[fy1] / dil[fy1]
g_rev_ps = (rps1 / rps0) ** (1 / n) - 1
oe_ps = {e: oe_rows[e][0] / dil[e] for e in oe_rows}
g_oe_ps = (oe_ps[fy1] / oe_ps[fy0]) ** (1 / n) - 1
pr(f"PER-SHARE GROWTH {fy0[:4]}->{fy1[:4]}: revenue/share {g_rev_ps:+.1%} a year; OE/share {g_oe_ps:+.1%} a year")
pr(f"  diluted shares {dil[fy0] / 1e6:.2f}m -> {dil[fy1] / 1e6:.2f}m")
margins = [ebit[e] / rev[e] for e in FY]
pr("  EBIT margin by year: " + "  ".join(f"{e[2:4]}:{m:.0%}" for e, m in zip(FY, margins)))
med = statistics.median(margins)
pr(f"  latest-year margin {margins[-1]:.1%} vs ten-year median {med:.1%}; latest revenue {M(rev[fy1])} vs ten-year mean "
   f"{M(statistics.mean(rev[e] for e in FY))}, max {M(max(rev[e] for e in FY))}, min {M(min(rev[e] for e in FY))}")
pr()

# ------------------------------------------------------------------ d2 normalised EBIT
ne = cv.normalised_ebit(rev_ttm, [ebit[e] for e in FY], [rev[e] for e in FY])
ne_run = cv.normalised_ebit(rev_runrate, [ebit[e] for e in FY], [rev[e] for e in FY], force_cyclical=False)
pr(f"d2 NORMALISED EBIT: cyclical test (stdev margin > half median, or a loss) -> {ne.cyclical}; m_norm {ne.m_norm:.1%}")
pr(f"  on TTM revenue {M(rev_ttm)}: EBIT_norm {M(ne.ebit_norm)}   (TTM reported EBIT {M(ebit_ttm)})")
pr(f"  on run-rate revenue at 27.11.2026 AUM {M(rev_runrate)}: EBIT_norm {M(ne_run.ebit_norm)}")
pr()

# ------------------------------------------------------------------ d3 EPV with bridge
TAX = 0.27   # [assumed] the ten-year median effective rate is printed below for check
eff = [tax[e] / pretax[e] for e in FY if pretax.get(e)]
pr(f"tax rate used {TAX:.0%} [assumed]; filed effective rates median {statistics.median(eff):.1%}")
cash_bs = cash_at(BS)
debt_bs = debt_at(BS)[0]
lease_bs = at("OperatingLeaseLiability", BS) or 0
opex_ttm = rev_ttm - ebit_ttm
xcash = cv.excess_cash(cash_bs, opex_ttm)
dep_n = dep_ttm
maint_n = max(capex_ttm, dep_ttm)


def equity_ps(ops):
    return cv.equity_bridge(ops, excess_c=xcash, debt=debt_bs, lease_liabilities=lease_bs) / SH


oe_unlev = cv.unlevered_owner_earnings(ne.ebit_norm, 0.0, TAX, dep_n, maint_n) - (sbc_ttm or 0) * (1 - TAX) * 0
oe_unlev_run = cv.unlevered_owner_earnings(ne_run.ebit_norm, 0.0, TAX, dep_n, maint_n)
# SBC is already inside operating income (a cost there), so it is not deducted twice.
epv_ops = cv.epv_operations(oe_unlev, R)
epv_ops_run = cv.epv_operations(oe_unlev_run, R)
pr(f"d3 EPV: cash at {BS} {M(cash_bs)}, two months of TTM operating costs {M(opex_ttm / 6)}, excess cash {M(xcash)};"
   f" debt {M(debt_bs)} (notes redeemed 30.06.2026); leases {M(lease_bs)}; minorities 0; preferred 0")
pr("  deferred tax liability (tax amortisation of fund contracts) "
   f"{M(at('DeferredIncomeTaxLiabilitiesNet', BS))}: payable only on a sale of the contracts; not deducted [assumed]")
pr(f"  OE_unlevered on TTM-revenue EBIT_norm {M(oe_unlev)} -> EPV ops {M(epv_ops)} -> equity/share {equity_ps(epv_ops):.2f}")
pr(f"  OE_unlevered on run-rate EBIT_norm   {M(oe_unlev_run)} -> EPV ops {M(epv_ops_run)} -> equity/share {equity_ps(epv_ops_run):.2f}")
pr("  EPV assumes AUM holds flat in perpetuity; the record shows net outflows every year read, so EPV is the high case")
pr()

# ------------------------------------------------------------------ d4 DCF
g_base = max(g_rev_ps, -0.10)       # ten-year revenue/share record (no reinvestment needed when g < 0)
g_low = net_flow_rate_ann           # FY2026 net organic outflow rate, no market help [assumed as the low case]
dcf_base = cv.dcf_operations(oe_unlev_run, R, g_base, None)
dcf_low = cv.dcf_operations(oe_unlev_run, R, g_low, None, gT=0.0)
dcf_ttm = cv.dcf_operations(oe_unlev, R, g_base, None)
pr("d4 DCF (ten years, r = 10%):")
pr(f"  base: run-rate OE {M(oe_unlev_run)}, g1 = ten-year revenue/share CAGR {g_base:+.1%}, gT 2.5% -> ops {M(dcf_base.operations_value)}"
   f" (terminal share {dcf_base.terminal_share:.0%}) -> equity/share {equity_ps(dcf_base.operations_value):.2f}")
pr(f"  same on TTM OE {M(oe_unlev)} -> equity/share {equity_ps(dcf_ttm.operations_value):.2f}")
pr(f"  low: run-rate OE, g1 = FY2026 annualised net outflow {g_low:+.1%} for ten years, gT 0% -> ops "
   f"{M(dcf_low.operations_value)} -> equity/share {equity_ps(dcf_low.operations_value):.2f}")
pr("  note: margins would fall faster than revenue in the low case (fixed costs); the low case ignores this [assumed]")
pr()

# ------------------------------------------------------------------ d6/d7 assets
ca, tl = at("AssetsCurrent", BS), at("Liabilities", BS)
ncav_v = cv.ncav(ca, tl)
tb = cv.tangible_book(at("StockholdersEquity", BS), 0.0, at("IndefiniteLivedContractualRights", BS))
pr(f"d6/d7 at {BS}: NCAV {M(ncav_v)} ({ncav_v / SH:.2f}/share, mcap/NCAV {MCAP / ncav_v:.1f}x); tangible book {M(tb)}"
   f" ({tb / SH:.2f}/share, price/TB {PRICE / (tb / SH):.1f}x); book {at('StockholdersEquity', BS) / SH:.2f}/share")
pr("  the screen's ptbv 0.77 is price / total book: it counted the fund contracts as tangible")
pr()

# ------------------------------------------------------------------ pre-tax multiple, range, margin
ev = cv.enterprise_value(MCAP, debt_bs, cash_bs, lease_bs)
pm = cv.pretax_multiple(ev, ne_run.ebit_norm)
pr(f"EV {M(ev)}; EV / run-rate EBIT_norm {pm['ev_to_ebit_norm']:.1f}x; EV / TTM-revenue EBIT_norm {ev / ne.ebit_norm:.1f}x")
pr(f"dividend yield at price: {DOC_FIGURES['dividend_quarterly_ps'][0] * 4 / PRICE:.1%}; dividends need "
   f"{M(DOC_FIGURES['dividend_quarterly_ps'][0] * 4 * SH)} a year vs run-rate OE after tax {M(oe_unlev_run)}")
pr()

low = equity_ps(dcf_low.operations_value)
base = equity_ps(dcf_base.operations_value)
high = equity_ps(epv_ops)
margin = cv.required_margin("B")
vr = cv.ValueRange(f"{NAME} ({SYMBOL})", "USD", PRICE, PRICE_DATE, worst_case=low, conservative=low, base=base,
                   optimistic=high, margin=margin,
                   methods={"DCF run-rate, g=10y rev/share CAGR": base, "EPV on TTM-revenue EBIT_norm": high})
pr("VALUE RANGE")
pr(vr.report())
pr("  method spread above 30%: trusted method is the DCF with the record's decline, because revenue per share fell 4.2% a year over"
   " ten years and organic flows were negative in every period read (FY2025, FY2026 Q1-Q3); EPV assumes no decline")
pr("  tier: B on the record (no pricing power, net outflows, revenue below 2016-2018); Tier A requires a durable moat")
ig2 = cv.implied_growth(MCAP - xcash + debt_bs + lease_bs, oe_unlev_run, R, None)
pr(f"d8 implied growth: ten-year OE growth that makes the DCF of run-rate OE ({M(oe_unlev_run)}) at r equal the price of operations"
   f" (mcap - excess cash + debt + leases = {M(MCAP - xcash + debt_bs + lease_bs)}): {ig2:+.1%} a year")
pr()
pr("SENSITIVITY (base DCF, r +/- 1 point, g +/- 2 points, per share)")
grid = cv.sensitivity_grid(lambda r, g: equity_ps(cv.dcf_operations(oe_unlev_run, r, g, None if g <= 0 else 0.5).operations_value),
                           R, g_base)
for k, v in grid["grid"].items():
    pr(f"  r {k[0]:.0%} g {k[1]:+.1%}: {v:.2f}")
pr(f"  grid min {grid['min']:.2f}, max {grid['max']:.2f}; price {PRICE}")

RESULT = {"low": low, "base": base, "high": high, "buy_price": vr.buy_price(), "tier": "B",
          "required_margin": margin.total_margin, "implied_growth": ig2, "price_to_base": PRICE / base}
pr()
pr("RESULT " + json.dumps({k: round(v, 4) if isinstance(v, float) else v for k, v in RESULT.items()}))

out = os.path.join(ROOT, "research/scan_20261128/triage/calc/us_1145255.txt")
with open(out, "w") as fh:
    fh.write("\n".join(P) + "\n")
print("\n".join(P))
