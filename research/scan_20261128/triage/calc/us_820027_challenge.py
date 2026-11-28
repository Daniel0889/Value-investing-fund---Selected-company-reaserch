"""Red-team recompute (short form): AMERIPRISE FINANCIAL INC, CIK 820027, symbol AMP.
Date of work: 28.11.2026. Price 507.27 USD, Nasdaq last sale 27.11.2026 (batch file).
Hurdle r = max(10%, 4.94% + 3) = 10% (US 10y Treasury par yield 4.94%, 27.11.2026, Treasury daily curve CSV).
Source record: SEC XBRL companyfacts CIK0000820027 (data.sec.gov), read from the scan's cached copy.
Senior notes 3,350m (30.09.2026) are not tagged in XBRL; taken from the Q3 2026 release as cited by the
first reader (vendor/release figure, not a filing tag), passed in here as a data input.
Departures from screen_spec.md: no screen run here; this is a single-name recompute.
Run: python3 -I us_820027_challenge.py <path to CIK0000820027.json.gz>
"""
import gzip, json, statistics, sys
sys.path.insert(0, "/home/user/value-investing-fund---selected-company-reaserch/lib")
import charter_valuation as cv

CIK = "820027"; NAME = "AMERIPRISE FINANCIAL INC"; PRICE = 507.27; PRICE_DATE = "2026-11-27"
R = cv.hurdle(0.0494)
SENIOR_NOTES_M = 3350.0   # Q3 2026 release (first reader's source), not XBRL
d = json.load(gzip.open(sys.argv[1]))
g = d["facts"]["us-gaap"]

def frames(tag):
    u = list(g[tag]["units"].values())[0]
    return {x["frame"]: x["val"] / 1e6 for x in u if "frame" in x}

def inst(tag, end):
    u = list(g[tag]["units"].values())[0]
    v = [x["val"] / 1e6 for x in u if x["end"] == end and "start" not in x]
    return v[-1] if v else None

REV, PBT, NI, TAX = (frames(t) for t in ["Revenues",
    "IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
    "NetIncomeLoss", "IncomeTaxExpenseBenefit"])
CAPEX, DA = frames("PaymentsToAcquireProductiveAssets"), frames("DepreciationDepletionAndAmortization")
DIL = frames("WeightedAverageNumberOfDilutedSharesOutstanding")
BUY = frames("PaymentsForRepurchaseOfCommonStock")
years = list(range(2016, 2026))
print(f"{NAME} CIK {CIK} price {PRICE} ({PRICE_DATE}) r={R:.2%}")
print("FY   rev_m   pbt_m  margin  tax_rate  capex  D&A")
for y in years:
    k = f"CY{y}"
    print(f"{y} {REV[k]:7.0f} {PBT[k]:7.0f} {PBT[k]/REV[k]:7.1%} {TAX[k]/PBT[k]:8.1%} {CAPEX.get(k,float('nan')):6.0f} {DA.get(k,float('nan')):5.0f}")

def ttm(fr):
    q4 = fr["CY2025"] - fr["CY2025Q1"] - fr["CY2025Q2"] - fr["CY2025Q3"]
    return q4 + fr["CY2026Q1"] + fr["CY2026Q2"] + fr["CY2026Q3"]
rev_ttm, pbt_ttm, ni_ttm = ttm(REV), ttm(PBT), ttm(NI)
print(f"TTM to 30.09.2026: revenue {rev_ttm:.0f}m pretax {pbt_ttm:.0f}m ({pbt_ttm/rev_ttm:.1%}) NI {ni_ttm:.0f}m")

rev_w = [REV[f"CY{y}"] for y in years]; pbt_w = [PBT[f"CY{y}"] for y in years]
ne = cv.normalised_ebit(rev_ttm, pbt_w, rev_w)
m = ne.detail["margins"]
print(f"d2 median pretax margin FY2016-25 {ne.m_norm:.2%}; stdev {statistics.stdev(m):.2%} vs half median {0.5*ne.m_norm:.2%}; cyclical={ne.cyclical}")
print(f"Normalised pretax (levered; corporate interest already deducted) {ne.ebit_norm:.0f}m")
last5 = statistics.median(m[-5:]); print(f"Alt: median margin FY2021-25 {last5:.2%} -> pretax {rev_ttm*last5:.0f}m")

tax = statistics.median([TAX[f"CY{y}"]/PBT[f"CY{y}"] for y in years[-5:]])
dep = statistics.mean([DA[f"CY{y}"] for y in years[-5:]])
capex = statistics.mean([CAPEX[f"CY{y}"] for y in years[-5:]])
maint = max(capex, dep)   # no PP&E/revenue growth-capex split available; floor at D&A, use capex if higher (fail closed)
print(f"Tax median FY2021-25 {tax:.1%}; D&A avg {dep:.0f}m; capex avg {capex:.0f}m; maint capex used {maint:.0f}m")

shares = d["facts"]["dei"]["EntityCommonStockSharesOutstanding"]["units"]["shares"][-1]
sh = shares["val"] / 1e6
print(f"Shares: dei cover {sh:.3f}m at {shares['end']}; Q3 2026 diluted weighted {DIL['CY2026Q3']:.1f}m")

def per_share(pretax, label):
    oe = pretax * (1 - tax) + dep - maint
    eq = oe / R
    print(f"  {label}: owner earnings {oe:.0f}m -> EPV equity {eq:.0f}m -> {eq/sh:.2f}/share")
    return eq / sh
print("Base value (levered EPV, pretax after interest, no debt deducted again):")
base = per_share(ne.ebit_norm, "median FY2016-25 margin (base)")
alt5 = per_share(rev_ttm * last5, "median FY2021-25 margin")
ttmv = per_share(pbt_ttm, "TTM pretax (peak-market)")
# check: unlevered variant, add back nothing (interest not separable from XBRL) but deduct notes + leases
lease = inst("OperatingLeaseLiability", "2025-12-31")
print(f"Debt check: senior notes {SENIOR_NOTES_M:.0f}m (release) = {SENIOR_NOTES_M/pbt_ttm:.2f}x TTM pretax; leases {lease:.0f}m (FY2025)")

eqty = inst("StockholdersEquity", "2026-09-30"); aoci = inst("AccumulatedOtherComprehensiveIncomeLossNetOfTax", "2026-09-30")
eq_q2 = inst("StockholdersEquity", "2026-06-30"); aoci_q2 = inst("AccumulatedOtherComprehensiveIncomeLossNetOfTax", "2026-06-30")
print(f"Equity 30.06.2026 {eq_q2:.0f}m -> 30.09.2026 {eqty:.0f}m; AOCI {aoci_q2:.0f}m -> {aoci:.0f}m (change {aoci-aoci_q2:.0f}m in one quarter)")

mr = cv.required_margin("A", ["derived_tier2_field"])
print(f"Tier A + derived field: margin {mr.total_margin:.0%}; line = base x {mr.buy_fraction:.2f}")
for lab, v in [("base", base), ("FY2021-25 margin", alt5), ("TTM", ttmv)]:
    print(f"  line on {lab}: {v*mr.buy_fraction:.2f}; price/value {PRICE/v:.2f}")
first_line = 252.05
print(f"First reader line {first_line}; mine {base*mr.buy_fraction:.2f}; diff {base*mr.buy_fraction/first_line-1:+.1%}")
print(f"Price / first reader line = {PRICE/first_line:.2f} (>1.25 -> short form)")
buy_cum = sum(BUY[f"CY{y}"] for y in years); ni_cum = sum(NI[f"CY{y}"] for y in years)
print(f"Buybacks FY2016-25 {buy_cum:.0f}m vs NI {ni_cum:.0f}m ({buy_cum/ni_cum:.2f}x, dividends excluded)")
print(f"Diluted shares CAGR FY2016-25 {(DIL['CY2025']/DIL['CY2016'])**(1/9)-1:.2%}")
