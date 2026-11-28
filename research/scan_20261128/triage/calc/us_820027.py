"""Triage calculation (30-minute read + two-hour record): AMERIPRISE FINANCIAL INC (AMP), CIK 820027.

Scan of 28.11.2026, batch 5. Fee-based financial with an insurer and a bank inside (framework f3: fee financials
go through the general lenses; the insurance and bank parts are read for tail risk).
Price: 507.27 USD, Nasdaq last sale, 27.11.2026 (batch file read_batches_us.json; not re-fetched).
Hurdle: r = max(10%, 4.94% + 3) = 10% (US 10-year Treasury par yield 4.94% on 27.11.2026, Treasury daily curve).

Sources:
  [XBRL]   SEC companyfacts CIK0000820027 (data.sec.gov), scan download cache.
  [REL3Q]  Q3 2026 earnings release and statistical supplement, Exhibit 99 to the 8-K of 29.10.2026
           (accession 0000820027-26-000050), read through the last10k.com mirror.
  [AR2025] 2025 Annual Report with Form 10-K (PDF from www.ameriprise.com), Item 1, Item 7, Item 7A.
Run from the repository root:  python3 -I research/scan_20261128/triage/calc/us_820027.py
"""
import gzip
import json
import os
import statistics
import sys
from datetime import date

sys.path.insert(0, os.path.join(os.getcwd(), "lib"))
import charter_valuation as cv  # noqa: E402

CIK, NAME, SYMBOL = "820027", "AMERIPRISE FINANCIAL INC", "AMP"
PRICE, PRICE_DATE = 507.27, "2026-11-27"
Y10, Y10_DATE = 0.0494, "2026-11-27"
R = cv.hurdle(Y10)
CF = ("/tmp/claude-0/-home-user-value-investing-fund---selected-company-reaserch/"
      "8e9bb9a6-b39f-5c24-a635-b21606f1c8ae/scratchpad/scan/dl/us_companyfacts/CIK0000820027.json.gz")
facts = json.load(gzip.open(CF))
G = facts["facts"]["us-gaap"]
M = 1e6


def _days(r):
    return (date.fromisoformat(r["end"]) - date.fromisoformat(r["start"])).days


def fy(tag, unit="USD"):
    out = {}
    for r in sorted(G.get(tag, {}).get("units", {}).get(unit, []), key=lambda r: r["filed"]):
        if r["form"] not in ("10-K", "10-K/A"):
            continue
        if "start" in r and not 350 < _days(r) < 380:
            continue
        out[int(r["end"][:4])] = r["val"]
    return out


def dur(tag, start, end, unit="USD"):
    rs = [r for r in G.get(tag, {}).get("units", {}).get(unit, []) if r.get("start") == start and r["end"] == end]
    return sorted(rs, key=lambda r: r["filed"])[-1]["val"] if rs else None


def inst(tag, end, unit="USD"):
    rs = [r for r in G.get(tag, {}).get("units", {}).get(unit, []) if "start" not in r and r["end"] == end]
    return sorted(rs, key=lambda r: r["filed"])[-1]["val"] if rs else None


YEARS = list(range(2016, 2026))
T = {
    "revenue": fy("Revenues"),
    "pretax": fy("IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest"),
    "tax": fy("IncomeTaxExpenseBenefit"),
    "ni": fy("NetIncomeLoss"),
    "int_borrow": fy("InterestExpenseBorrowings"),
    "ocf": fy("NetCashProvidedByUsedInOperatingActivities"),
    "capex": fy("PaymentsToAcquireProductiveAssets"),
    "dep": fy("DepreciationDepletionAndAmortization"),
    "sbc": fy("ShareBasedCompensation"),
    "buyback": fy("PaymentsForRepurchaseOfCommonStock"),
    "dividends": fy("PaymentsOfDividends"),
    "equity": fy("StockholdersEquity"),
    "aoci": fy("AccumulatedOtherComprehensiveIncomeLossNetOfTax"),
    "goodwill": fy("Goodwill"),
    "intang_fin": fy("FiniteLivedIntangibleAssetsNet"),
    "intang_indef": fy("IndefiniteLivedIntangibleAssetsExcludingGoodwill"),
    "assets": fy("Assets"),
    "liabilities": fy("Liabilities"),
    "dil_shares": fy("WeightedAverageNumberOfDilutedSharesOutstanding", "shares"),
    "eps_dil": fy("EarningsPerShareDiluted", "USD/shares"),
}
# FY2016-2019 indefinite-lived intangibles were tagged as contractual rights + trade names [XBRL]
cr, tn = fy("IndefiniteLivedContractualRights"), fy("IndefiniteLivedTradeNames")
for y in YEARS:
    if y not in T["intang_indef"] and y in cr and y in tn:
        T["intang_indef"][y] = cr[y] + tn[y]
# FY2016 dep: DepreciationDepletionAndAmortization missing before 2019; use Depreciation [XBRL]
dep_alt = fy("Depreciation")
for y in YEARS:
    T["dep"].setdefault(y, dep_alt.get(y))

print(f"{NAME} ({SYMBOL}) CIK {CIK}  price {PRICE} USD on {PRICE_DATE}; r = {R:.0%} (y10 {Y10:.2%} on {Y10_DATE})")
print("Annual figures: SEC companyfacts [XBRL], latest-filed 10-K value per fiscal year; USD m.\n")
print(f"{'item':<14}" + "".join(f"{y:>8}" for y in YEARS))
for k in ["revenue", "pretax", "tax", "ni", "int_borrow", "ocf", "capex", "dep", "sbc", "buyback", "dividends",
          "equity", "aoci", "goodwill", "intang_fin", "intang_indef", "assets", "liabilities"]:
    print(f"{k:<14}" + "".join(f"{T[k][y]/M:>8.0f}" if T[k].get(y) is not None else f"{'-':>8}" for y in YEARS))
print(f"{'dil_sh (m)':<14}" + "".join(f"{T['dil_shares'][y]/M:>8.1f}" for y in YEARS))
print(f"{'eps_dil':<14}" + "".join(f"{T['eps_dil'][y]:>8.2f}" for y in YEARS))
print("\nIdentity assets - liabilities - equity (USD m; any residual = noncontrolling/CIE equity):",
      {y: round((T['assets'][y] - T['liabilities'][y] - T['equity'][y]) / M) for y in YEARS})
print("Identity pretax - tax - NI (USD m):", {y: round((T['pretax'][y] - T['tax'][y] - T['ni'][y]) / M) for y in YEARS})

# ------------------------------------------------------------------ derived record
margins = [T["pretax"][y] / T["revenue"][y] for y in YEARS]
tang = {y: T["equity"][y] - T["aoci"][y] - T["goodwill"][y] - T["intang_fin"][y] - T["intang_indef"][y] for y in YEARS}
print("\nFY    pretax margin  ROTCE ex-AOCI*  OCF/NI  capex/dep  returned/NI")
for i, y in enumerate(YEARS):
    print(f"{y}  {margins[i]:>12.1%}  {T['ni'][y] / tang[y]:>13.0%}  {T['ocf'][y] / T['ni'][y]:>6.2f}"
          f"  {T['capex'][y] / T['dep'][y]:>9.2f}  {(T['buyback'][y] + T['dividends'][y]) / T['ni'][y]:>11.2f}")
print("  *NI / year-end tangible equity excluding AOCI (equity - AOCI - goodwill - intangibles).")
print("  OCF of an insurer/bank holding company mixes policyholder and deposit flows; it is not owner cash.")
n = len(YEARS) - 1
g_ni = (T["ni"][2025] / T["ni"][2016]) ** (1 / n) - 1
g_eps = (T["eps_dil"][2025] / T["eps_dil"][2016]) ** (1 / n) - 1
g_rev = (T["revenue"][2025] / T["revenue"][2016]) ** (1 / n) - 1
g_sh = (T["dil_shares"][2025] / T["dil_shares"][2016]) ** (1 / n) - 1
print(f"\nGrowth FY2016-2025 a year: revenue {g_rev:.1%}; net income {g_ni:.1%}; diluted EPS {g_eps:.1%}; "
      f"diluted shares {g_sh:.1%}")
ret = sum(T["buyback"][y] + T["dividends"][y] for y in YEARS) / sum(T["ni"][y] for y in YEARS)
print(f"Capital returned / net income FY2016-2025: {ret:.2f}")

# ------------------------------------------------------------------ TTM and balance sheet
Q, QP = ("2026-01-01", "2026-09-30"), ("2025-01-01", "2025-09-30")
ttm = {}
for k, tag in [("revenue", "Revenues"),
               ("pretax", "IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest"),
               ("ni", "NetIncomeLoss"), ("sbc", "ShareBasedCompensation"), ("buyback", "PaymentsForRepurchaseOfCommonStock"),
               ("capex", "PaymentsToAcquireProductiveAssets")]:
    a, b = dur(tag, *Q), dur(tag, *QP)
    ttm[k] = None if a is None or b is None else T[k][2025] + a - b
print("\nTTM to 30.09.2026 [XBRL] (USD m):", {k: (round(v / M) if v is not None else "missing") for k, v in ttm.items()})
ADJ_OP_TTM = 4164e6          # [REL3Q] adjusted operating earnings, twelve months to 30.09.2026
ADJ_OP_TTM_EXUNLOCK = 4238e6  # [REL3Q] same, excluding unlocking
SENIOR_NOTES = 3350e6        # [REL3Q] long-term debt summary, senior notes, 30.09.2026 (no XBRL debt tag)
EQ_10_DOWN = -379e6          # [AR2025] Item 7A: 10% equity decline, net impact on pretax adjusted operating income
RATE_DOWN_100 = -(40e6 + 52e6)  # [AR2025] Item 7A: +100bp adds 40 (bank deposits) + 52 (brokerage cash); sign reversed for -100bp [I]
BS = "2026-09-30"
eq, aoci = inst("StockholdersEquity", BS), inst("AccumulatedOtherComprehensiveIncomeLossNetOfTax", BS)
gw_int = T["goodwill"][2025] + T["intang_fin"][2025] + T["intang_indef"][2025]   # FY2025 values (not tagged in 10-Q)
SH = max(facts["facts"]["dei"]["EntityCommonStockSharesOutstanding"]["units"]["shares"], key=lambda r: r["end"])
shares = SH["val"]
print(f"Balance sheet 30.09.2026 [XBRL]: equity {eq/M:.0f}, AOCI {aoci/M:.0f}, equity ex-AOCI {(eq-aoci)/M:.0f}; "
      f"goodwill+intangibles (FY2025) {gw_int/M:.0f}; senior notes [REL3Q] {SENIOR_NOTES/M:.0f}")
print(f"  cover shares {shares:,} as of {SH['end']} ({SH['form']} filed {SH['filed']}); [REL3Q] 87.0m common at 30.09.2026")
mcap = PRICE * shares
print(f"  market cap {mcap/M:.0f}m; P/E on TTM GAAP NI {mcap/ttm['ni']:.1f}; on TTM adjusted operating {mcap/ADJ_OP_TTM:.1f}")
print(f"  price / tangible equity ex-AOCI {mcap / (eq - aoci - gw_int):.1f}x; senior notes / TTM pretax {SENIOR_NOTES/ttm['pretax']:.2f}x")

# ------------------------------------------------------------------ d2 normalised pretax earnings
ne = cv.normalised_ebit(ttm["revenue"], [T["pretax"][y] for y in YEARS], [T["revenue"][y] for y in YEARS])
TAX = 0.21   # [REL3Q] adjusted operating effective tax rate Q3 2026 21.0%; statutory 21%
print(f"\nd2: pretax margins FY2016-2025 median {ne.m_norm:.1%}; cyclical={ne.cyclical}; "
      f"normalised pretax = TTM revenue {ttm['revenue']/M:.0f} x median = {ne.ebit_norm/M:.0f}m")
print("  (pretax is after interest on the 3.35bn senior notes: for this holding company the debt is serviced inside the")
print("   earnings that are capitalised, so it is not deducted again in the bridge; no excess capital is added because")
print("   the parent's excess capital was not read.)")
dep_t, capex_t = T["dep"][2025], ttm["capex"]
maint = cv.maintenance_capex(capex_t, dep_t, 0.0, 0.0)  # capex-light: growth capex taken as nil [I]
oe_norm = ne.ebit_norm * (1 - TAX) + dep_t - maint       # SBC already expensed in GAAP pretax (d1)
oe_ttm_adj = ADJ_OP_TTM + (dep_t - maint) * (1 - 0)      # adjusted operating, same capex charge
print(f"  owner earnings normalised: {ne.ebit_norm/M:.0f} x (1-{TAX:.0%}) + dep {dep_t/M:.0f} - maint capex {maint/M:.0f} "
      f"= {oe_norm/M:.0f}m ({oe_norm/shares:.2f}/share); TTM adjusted operating {ADJ_OP_TTM/M:.0f}m")
stress_pre = ne.ebit_norm + 2 * EQ_10_DOWN + RATE_DOWN_100
oe_stress = stress_pre * (1 - TAX) + dep_t - maint
print(f"  stress: normalised pretax {ne.ebit_norm/M:.0f} with equities -20% ({2*EQ_10_DOWN/M:.0f}) and rates -100bp "
      f"({RATE_DOWN_100/M:.0f}) -> pretax {stress_pre/M:.0f}, OE {oe_stress/M:.0f}m")

# ------------------------------------------------------------------ EPV and DCF
epv_base = cv.epv_operations(oe_norm, R)
epv_low = cv.epv_operations(min(oe_stress, oe_norm), R)
reinv = max(0.0, 1 - ret)
roiic = statistics.median([T["ni"][y] / tang[y] for y in YEARS])
g_cap = cv.growth_cap(g_eps, reinv, roiic)
print(f"\nd4 growth cap: min(EPS record {g_eps:.1%}, reinvestment {reinv:.1%} x ROIIC {roiic:.0%} = {reinv*roiic:.1%}, 10%) = {g_cap:.1%}")
print("  The business grows client assets with almost no retained capital, so the charter's reinvestment route gives")
print("  little growth; market-driven growth of fee assets is not capital-funded and is not credited in the base.")
G_BASE = g_cap
G_HIGH = min(g_ni, cv.MAX_GROWTH)          # business-level NI record, capped
dcf_base = cv.dcf_operations(oe_norm, R, G_BASE, roiic) if G_BASE > 0 else None
dcf_high = cv.dcf_operations(oe_norm, R, G_HIGH, roiic)
base_val = dcf_base.operations_value if dcf_base else epv_base
print(f"EPV (no growth) per share: normalised {epv_base/shares:.2f}; stressed {epv_low/shares:.2f}")
if dcf_base:
    print(f"DCF base g1 {G_BASE:.1%} at ROIIC {roiic:.0%}: {dcf_base.operations_value/shares:.2f} "
          f"(terminal share {dcf_base.terminal_share:.0%})")
print(f"DCF high g1 {G_HIGH:.1%} (business NI record) at ROIIC {roiic:.0%}: {dcf_high.operations_value/shares:.2f} "
      f"(terminal share {dcf_high.terminal_share:.0%})")
dcf_mid = cv.dcf_operations(oe_norm, R, 0.05, roiic)
print(f"Sensitivity: DCF g1 5.0% (about half the NI record) at ROIIC {roiic:.0%}: {dcf_mid.operations_value/shares:.2f}")
epv_adj = cv.epv_operations(ADJ_OP_TTM_EXUNLOCK, R)
print(f"Cross-check: TTM adjusted operating earnings ex-unlocking / r = {epv_adj/shares:.2f} per share")
low_ps, base_ps, high_ps = epv_low / shares, base_val / shares, dcf_high.operations_value / shares
print(f"\nValue per share: low {low_ps:.2f} | base {base_ps:.2f} | high {high_ps:.2f}")
print(f"Method spread high/base - 1 = {high_ps/base_ps - 1:.0%}: the base (charter growth cap) is trusted; the high case")
print("  rests on a ten-year bull market in the assets on which fees are charged.")
for tier, flags in (("A", ["derived_tier2_field"]), ("B", ["derived_tier2_field"])):
    m = cv.required_margin(tier, flags)
    print(f"Tier {tier}: required margin {m.total_margin:.0%} -> highest price {base_ps * m.buy_fraction:.2f}")
m = cv.required_margin("A", ["derived_tier2_field"])
print(f"Price / base {PRICE / base_ps:.2f}; chosen tier A (see memo), buy line {base_ps * m.buy_fraction:.2f}")
print(f"Base value needed for the price to leave the Tier A margin: {PRICE / m.buy_fraction:.2f} (above the high case "
      f"{high_ps:.2f}: {PRICE / m.buy_fraction > high_ps})")
ig = cv.implied_growth(mcap, oe_norm, R, roiic)
print(f"Implied ten-year growth of normalised owner earnings at {PRICE}: {ig:.1%} a year (ROIIC {roiic:.0%}); "
      f"EPS record {g_eps:.1%}, NI record {g_ni:.1%}")
ig_adj = cv.implied_growth(mcap, ADJ_OP_TTM_EXUNLOCK, R, roiic)
print(f"Implied growth on TTM adjusted operating earnings ex-unlocking: {ig_adj:.1%} a year")
