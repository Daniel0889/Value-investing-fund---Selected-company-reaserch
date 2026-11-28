"""Triage calculation (30-minute read + two-hour record): BREAD FINANCIAL HOLDINGS, INC. (BFH), CIK 1101215.

Scan of 28.11.2026, batch 5. Route F (bank), framework f3 and screen_spec section 4.7.
Price: 94.15 USD, Nasdaq last sale, 27.11.2026 (from the batch file read_batches_us.json; not re-fetched).
Hurdle: r = max(10%, 4.94% + 3) = 10% (US 10-year Treasury par yield 4.94% on 27.11.2026, Treasury daily curve).

Sources (named beside each figure below):
  [XBRL]  SEC companyfacts CIK0001101215 (data.sec.gov), read from the scan's download cache.
  [REL3Q] Bread Financial Q3 2026 earnings release, Exhibit 99.1 to the 8-K of 22.10.2026
          (accession 0001101215-26-000087), read through the last10k.com mirror.
  [WEB]   Press/legal reports found by web search (Law360, Bloomberg Law summaries) on the
          Loyalty Ventures (LVI) liquidating trustee's claims.
Not read: the 10-K text itself (www.sec.gov refuses this container; the investor site returns 403;
the last10k.com 10-K page shows only the Q4 release text behind a member wall).

Run from the repository root:  python3 -I research/scan_20261128/triage/calc/us_1101215.py
"""
import gzip
import json
import os
import statistics
import sys
from datetime import date

sys.path.insert(0, os.path.join(os.getcwd(), "lib"))
import charter_valuation as cv  # noqa: E402

CIK = "1101215"
NAME = "BREAD FINANCIAL HOLDINGS, INC."
SYMBOL = "BFH"
PRICE, PRICE_DATE = 94.15, "2026-11-27"          # batch file (Nasdaq last sale)
Y10, Y10_DATE = 0.0494, "2026-11-27"              # Treasury daily par curve
R = cv.hurdle(Y10)

CF = ("/tmp/claude-0/-home-user-value-investing-fund---selected-company-reaserch/"
      "8e9bb9a6-b39f-5c24-a635-b21606f1c8ae/scratchpad/scan/dl/us_companyfacts/CIK0001101215.json.gz")
facts = json.load(gzip.open(CF))
G = facts["facts"]["us-gaap"]


def _days(r):
    return (date.fromisoformat(r["end"]) - date.fromisoformat(r["start"])).days


def fy(tag, unit="USD"):
    """Annual values by fiscal-year end from 10-K filings; the latest-filed value wins (restatements)."""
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


M = 1e6
YEARS = list(range(2016, 2026))
T = {
    "pretax": fy("IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest"),
    "ni": fy("NetIncomeLoss"),
    "ni_cont": fy("IncomeLossFromContinuingOperations"),
    "provision": fy("ProvisionForLoanLossesExpensed"),
    "nii": fy("InterestIncomeExpenseNet"),
    "rev_net": fy("RevenuesNetOfInterestExpense"),
    "nonint_exp": fy("NoninterestExpense"),
    "net_principal_losses": fy("FinancingReceivableAllowanceForCreditLossesWriteOffs"),
    "allowance": fy("FinancingReceivableAllowanceForCreditLosses"),
    "loans": fy("NotesReceivableGross"),
    "ocf": fy("NetCashProvidedByUsedInOperatingActivities"),
    "dep_amort": fy("DepreciationAndAmortization"),
    "sbc": fy("ShareBasedCompensation"),
    "buyback": fy("PaymentsForRepurchaseOfCommonStock"),
    "dil_shares": fy("WeightedAverageNumberOfDilutedSharesOutstanding", "shares"),
    "eps_dil": fy("EarningsPerShareDiluted", "USD/shares"),
    "equity": fy("StockholdersEquity"),
    "goodwill": fy("Goodwill"),
    "intang": fy("IntangibleAssetsNetExcludingGoodwill"),
    "assets": fy("Assets"),
    "liabilities": fy("Liabilities"),
    "deposits": fy("Deposits"),
    "lt_debt": fy("LongTermDebt"),
    "cash": fy("CashAndCashEquivalentsAtCarryingValue"),
    "op_lease": fy("OperatingLeaseLiability"),
}
# 2019 loan balance: NotesReceivableGross starts in FY2020; FY2019 revolving card loans from FinancingReceivableRevolving [XBRL]
T["loans"].setdefault(2019, fy("FinancingReceivableRevolving").get(2019))

print(f"{NAME} ({SYMBOL}) CIK {CIK}  price {PRICE} USD on {PRICE_DATE}; r = {R:.0%} (y10 {Y10:.2%} on {Y10_DATE})")
print("Source of every annual figure: SEC companyfacts [XBRL], latest-filed 10-K value per fiscal year; USD m.\n")
print("NOTE: FY2016-2018 are Alliance Data Systems (with Epsilon and LoyaltyOne); Epsilon was sold in 2019 and")
print("LoyaltyOne spun off in Nov 2021. Only FY2019 onwards resemble today's card bank; FY2019-2020 still")
print("contain LoyaltyOne in continuing operations as tagged. The record used for normalisation is FY2020-TTM.\n")

hdr = ["FY"] + [str(y) for y in YEARS]
rows = ["pretax", "ni", "provision", "nii", "rev_net", "nonint_exp", "net_principal_losses", "allowance", "loans",
        "ocf", "dep_amort", "sbc", "buyback", "equity", "goodwill", "intang", "assets", "liabilities", "deposits",
        "lt_debt", "cash", "op_lease"]
print(f"{'item':<20}" + "".join(f"{h:>9}" for h in hdr[1:]))
for k in rows:
    vals = [T[k].get(y) for y in YEARS]
    print(f"{k[:20]:<20}" + "".join(f"{(v / M):>9.0f}" if v is not None else f"{'-':>9}" for v in vals))
for k in ("dil_shares",):
    print(f"{'dil_shares (m)':<20}" + "".join(f"{(T[k][y] / M):>9.1f}" if y in T[k] else f"{'-':>9}" for y in YEARS))
print(f"{'eps_dil':<20}" + "".join(f"{T['eps_dil'][y]:>9.2f}" if y in T['eps_dil'] else f"{'-':>9}" for y in YEARS))

# identity check: assets = liabilities + equity (no NCI tagged)
print("\nIdentity check assets - liabilities - equity (USD m):",
      {y: round((T['assets'][y] - T['liabilities'][y] - T['equity'][y]) / M, 1) for y in YEARS
       if y in T['assets'] and y in T['liabilities'] and y in T['equity']})

# ------------------------------------------------------------------ latest twelve months (to 30.09.2026)
Q = ("2026-01-01", "2026-09-30")
QP = ("2025-01-01", "2025-09-30")
ttm = {}
for k, tag in [("pretax", "IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest"),
               ("ni", "NetIncomeLoss"), ("provision", "ProvisionForLoanLossesExpensed"),
               ("net_principal_losses", "FinancingReceivableAllowanceForCreditLossesWriteOffs"),
               ("rev_net", "RevenuesNetOfInterestExpense"), ("sbc", "ShareBasedCompensation"),
               ("ocf", "NetCashProvidedByUsedInOperatingActivities"), ("buyback", "PaymentsForRepurchaseOfCommonStock")]:
    a, b, c = dur(tag, *Q), dur(tag, *QP), T[k].get(2025)
    ttm[k] = None if None in (a, b, c) else c + a - b
print("\nTTM to 30.09.2026 = FY2025 + 9M2026 - 9M2025 [XBRL] (USD m):",
      {k: (round(v / M, 1) if v is not None else "missing") for k, v in ttm.items()})

BS = "2026-09-30"
eq = inst("StockholdersEquity", BS)
gw_int = inst("IntangibleAssetsNetIncludingGoodwill", BS)
pref_book = inst("PreferredStockValueOutstanding", BS)
pref_liq = inst("PreferredStockLiquidationPreferenceValue", BS)
liab = inst("Liabilities", BS)
deps = inst("Deposits", BS)
oth_l = inst("OtherLiabilities", BS)
rwa = inst("RiskWeightedAssets", BS)
cash_bs = inst("CashAndCashEquivalentsAtCarryingValue", BS)
shares_cover = None
for r in facts["facts"]["dei"]["EntityCommonStockSharesOutstanding"]["units"]["shares"]:
    if shares_cover is None or r["end"] > shares_cover[0]:
        shares_cover = (r["end"], r["val"], r["form"], r["filed"])
SH = shares_cover[1]
debt_derived = liab - deps - oth_l   # no debt tag at 30.09.2026: liabilities - deposits - other liabilities
tce = eq - pref_book - gw_int
print(f"\nBalance sheet 30.09.2026 [XBRL 10-Q]: equity {eq/M:.0f}; goodwill+intangibles {gw_int/M:.0f}; preferred (book) "
      f"{pref_book/M:.0f}, liquidation {pref_liq/M:.0f}; TCE {tce/M:.0f}")
print(f"  liabilities {liab/M:.0f} = deposits {deps/M:.0f} + other liabilities {oth_l/M:.0f} + borrowings (derived, untagged) "
      f"{debt_derived/M:.0f}; cash {cash_bs/M:.0f}; RWA {rwa/M:.0f}")
print(f"  cover shares {SH:,} as of {shares_cover[0]} ({shares_cover[2]} filed {shares_cover[3]}) [XBRL dei]")
tbv_ps = tce / SH
print(f"  TBV per share (XBRL TCE / cover shares) {tbv_ps:.2f}; [REL3Q] states 66.95 (on period-end shares)")
print(f"  P/TBV at {PRICE}: {PRICE / tbv_ps:.2f}  (route F gate F.4 needs <= 1.2); P/B {PRICE * SH / eq:.2f}")
CET1_REL = 0.131          # [REL3Q] CET1 ratio 30.09.2026
LOANS_EOP_REL = 18.9e9    # [REL3Q] end-of-period credit card and other loans
LOANS_AVG_REL = 18.6e9    # [REL3Q] Q3 2026 average loans
print(f"  [REL3Q] CET1 {CET1_REL:.1%}; EOP loans {LOANS_EOP_REL/1e9:.1f}bn; Q3 average loans {LOANS_AVG_REL/1e9:.1f}bn "
      f"(XBRL NotesReceivableGross {inst('NotesReceivableGross', BS)/M:.0f}m: tag scope narrower than the release figure)")
print(f"  equity / assets {eq / inst('Assets', BS):.1%}; TCE / assets {tce / inst('Assets', BS):.1%}")

# ------------------------------------------------------------------ the card-bank record FY2020-TTM
W = [2020, 2021, 2022, 2023, 2024, 2025]
avg_loans = {y: (T["loans"][y] + T["loans"][y - 1]) / 2 for y in W}
nlr = {y: T["net_principal_losses"][y] / avg_loans[y] for y in W}
ppnr = {y: T["pretax"][y] + T["provision"][y] for y in W}
ppnr_rate = {y: ppnr[y] / avg_loans[y] for y in W}
avg_eq_tce = {}
for y in W:
    tce_y = T["equity"][y] - T["goodwill"][y] - T["intang"][y]
    tce_p = T["equity"][y - 1] - T["goodwill"][y - 1] - T["intang"][y - 1]
    avg_eq_tce[y] = (tce_y + tce_p) / 2
rotce = {y: T["ni_cont"][y] / avg_eq_tce[y] for y in W}
print("\nCard-bank record (USD m; rates on average XBRL loans):")
print(f"{'FY':<6}{'avg loans':>10}{'NPL':>8}{'NLR':>8}{'PPNR':>8}{'PPNR/L':>8}{'pretax':>8}{'ROTCE*':>8}")
for y in W:
    print(f"{y:<6}{avg_loans[y]/M:>10.0f}{T['net_principal_losses'][y]/M:>8.0f}{nlr[y]:>8.2%}{ppnr[y]/M:>8.0f}"
          f"{ppnr_rate[y]:>8.2%}{T['pretax'][y]/M:>8.0f}{rotce[y]:>8.1%}")
print("  NPL = FinancingReceivableAllowanceForCreditLossesWriteOffs, which equals the release's 'net principal losses'")
print("  (9M2026: 947 in both). *ROTCE here = continuing income / average (equity - goodwill - intangibles), before")
print("  preferred; FY2023 includes the gain on a portfolio sale (amount not read from the filing).")
ppnr_ttm = ttm["pretax"] + ttm["provision"]
nlr_ttm = ttm["net_principal_losses"] / ((T["loans"][2025] + inst("NotesReceivableGross", BS)) / 2)
print(f"  TTM: PPNR {ppnr_ttm/M:.0f}; NPL {ttm['net_principal_losses']/M:.0f}; NLR on XBRL loans {nlr_ttm:.2%}; "
      f"[REL3Q] Q3 NLR 6.40%, 2026 guide below 7.0%")

# ------------------------------------------------------------------ normalised earnings (d2 adapted to a lender)
nlr_med = statistics.median(list(nlr.values()) + [nlr_ttm])
ppnr_rate_med = statistics.median(list(ppnr_rate.values()))
TAX = 0.255   # [REL3Q]/[XBRL] effective tax rate 9M2026 25.5%; guide 25-27%
PREF_DIV = 0.08625 * 75e6 + 0.08875 * (pref_liq - 75e6)   # Series A 8.625% on 75m; Series B 8.875% [WEB/8-K 12.05.2026]
print(f"\nNormalisation: median NLR FY2020-TTM {nlr_med:.2%}; median PPNR/avg loans FY2020-2025 {ppnr_rate_med:.2%}")
print(f"  preferred dividends on 210m liquidation (A 75m at 8.625%, B rest at 8.875%) {PREF_DIV/M:.1f}m/yr;"
      " Series C issued Nov 2026: size not read -> not deducted (gap)")


def earnings(ppnr_rate_used, nlr_used, loans=LOANS_AVG_REL):
    pretax = (ppnr_rate_used - nlr_used) * loans
    ni = pretax * (1 - TAX)
    return pretax, ni, ni - PREF_DIV


cases = {}
for label, pr, lr in [("norm: median PPNR rate, median NLR", ppnr_rate_med, nlr_med),
                      ("TTM PPNR rate, median NLR", ppnr_ttm / LOANS_AVG_REL, nlr_med),
                      ("median PPNR rate, NLR 8.0% (FY2024-like)", ppnr_rate_med, 0.08),
                      ("median PPNR rate, NLR 10% (recession)", ppnr_rate_med, 0.10)]:
    p, n, nc = earnings(pr, lr)
    cases[label] = (p, n, nc)
    print(f"  {label:<45} pretax {p/M:>7.0f}  NI {n/M:>6.0f}  to common {nc/M:>6.0f}  EPS {nc/SH:>6.2f}  "
          f"ROTCE {nc/tce:>6.1%}")

# stress test (BH1990 / route F): the loss rate at which pretax earnings reach zero
be_ttm = ppnr_ttm / LOANS_AVG_REL
be_med = ppnr_rate_med
print(f"\nLoan-loss stress test: pretax reaches zero at a net loss rate of {be_med:.2%} (median PPNR) or {be_ttm:.2%} (TTM PPNR)")
print("  of average loans, before any CECL reserve build. A recession that raises the reserve rate from 11.12% [REL3Q]")
for rr in (0.12, 0.13):
    print(f"  to {rr:.0%} adds a one-time provision of {(rr - 0.1112) * LOANS_EOP_REL / M:.0f}m")
loss_capacity = tce + ppnr_rate_med * LOANS_AVG_REL
print(f"  One-year loss absorbed before TCE is exhausted: (TCE + one year median PPNR) / loans = "
      f"{loss_capacity / LOANS_EOP_REL:.1%} of loans (plus the existing allowance of {inst('FinancingReceivableAllowanceForCreditLosses', BS)/M:.0f}m)")

# ------------------------------------------------------------------ value
cet1_capital = CET1_REL * rwa
excess_cap = max(cet1_capital - 0.12 * rwa, 0)     # above a 12% CET1 working level [I]
print(f"\nCET1 capital ~ {cet1_capital/M:.0f}m; excess above 12% of RWA {excess_cap/M:.0f}m (management target not read)")
LVI = 750e6   # [WEB] LVI liquidating trustee seeks about 750m plus interest (Texas and Delaware actions)

_, _, nc_norm = cases["norm: median PPNR rate, median NLR"]
_, _, nc_ttmp = cases["TTM PPNR rate, median NLR"]
_, _, nc_8 = cases["median PPNR rate, NLR 8.0% (FY2024-like)"]
epv_base = nc_norm / R + excess_cap
epv_low = nc_8 / R + excess_cap - LVI * 0.5      # half the LVI claim as an expected-value haircut [I]
# high: TTM PPNR rate, 4% loan growth for ten years with reinvestment charged at ROTCE (d4)
g_hi = 0.04                                       # [REL3Q] 2026 average loan growth guide ~4%
roiic = nc_ttmp / tce
dcf_hi = cv.dcf_operations(nc_ttmp, R, g_hi, roiic)
hi = dcf_hi.operations_value + excess_cap
low_ps, base_ps, high_ps = epv_low / SH, epv_base / SH, hi / SH
print(f"Value (equity, no-growth EPV of normalised earnings to common at r plus excess capital):")
print(f"  low  {low_ps:7.2f}  (NLR 8.0%, half the LVI trustee claim deducted)")
print(f"  base {base_ps:7.2f}  (median PPNR rate and median NLR FY2020-TTM)")
print(f"  high {high_ps:7.2f}  (TTM PPNR rate, median NLR, 4% growth at ROIIC {roiic:.1%}, d4 DCF; terminal share {dcf_hi.terminal_share:.0%})")
pb_just = (nc_norm / tce) / R
print(f"  cross-check: justified P/TBV = normalised ROTCE / r = {pb_just:.2f}x -> {pb_just * tbv_ps:.2f} per share")

# ------------------------------------------------------------------ tier, margin, implied growth
mr = cv.required_margin("B", ["history_7_to_9_years", "derived_tier2_field"])
buy = base_ps * mr.buy_fraction
print(f"\nTier B (cyclical card lender, ROTCE above 20% in good years, unsecured consumer credit; not A: no ten-year")
print(f"  comparable record, earnings fall near zero at a 10% loss rate). Data additions: history_7_to_9_years (card-bank")
print(f"  record FY2020 on), derived_tier2_field (borrowings derived, loans from the release).")
print(f"  required margin {mr.total_margin:.0%} -> highest price leaving the margin {buy:.2f}; price/base {PRICE / base_ps:.2f}")
mcap = PRICE * SH
ig = cv.implied_growth(mcap - excess_cap, nc_norm, R, roiic)
print(f"  implied ten-year growth of normalised common earnings at {PRICE}: {ig:.2%} a year (ROIIC {roiic:.1%})")
print(f"  P/E on normalised EPS {PRICE / (nc_norm / SH):.1f}; on TTM GAAP EPS "
      f"{PRICE / ((dur('EarningsPerShareDiluted', *Q, 'USD/shares') + T['eps_dil'][2025] - dur('EarningsPerShareDiluted', *QP, 'USD/shares'))):.1f}")
print(f"  share count: diluted weighted {T['dil_shares'][2020]/M:.1f}m (FY2020) -> cover {SH/M:.1f}m; "
      f"change {SH / T['dil_shares'][2020] - 1:.1%}")
