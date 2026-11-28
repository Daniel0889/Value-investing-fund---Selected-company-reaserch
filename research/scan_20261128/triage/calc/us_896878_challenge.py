"""Red-team recompute (full form, near-line WATCH): INTUIT INC., CIK 896878, symbol INTU.
Date of work: 28.11.2026. Price 271.94 USD, Nasdaq last sale 27.11.2026 (batch file).
Hurdle r = max(10%, 4.94% + 3) = 10% (US 10y Treasury par yield 4.94%, 27.11.2026, Treasury daily curve CSV).
Source record: SEC XBRL companyfacts CIK0000896878 (data.sec.gov), the scan's cached copy; every figure is
read by tag, except the inputs marked [8-K/press].
Core figures were computed before the first reader's script (us_896878.py) was read in full; the
comparison block only prints the first reader's published figures beside mine.
Departures from screen_spec.md: single-name recompute; funds held for customers (restricted cash) are
excluded from cash; the secured line funding the loan book is counted as debt and the loan book is not
counted as an asset (fail closed).
Run: python3 -I us_896878_challenge.py <path to CIK0000896878.json.gz>
"""
import gzip, json, statistics, sys, datetime as dt
sys.path.insert(0, "/home/user/value-investing-fund---selected-company-reaserch/lib")
import charter_valuation as cv

CIK = "896878"; NAME = "INTUIT INC."; SYM = "INTU"; PRICE = 271.94; PRICE_DATE = "2026-11-27"
R = cv.hurdle(0.0494)
# [8-K/press] Mailchimp sale to Bending Spoons agreed 19.11.2026: about 3.31bn cash + 368m shares (first reader, 10-Q
# subsequent-event note and press); pending, closing expected early 2027.
MAILCHIMP_CASH = 3310.0; MAILCHIMP_SHARES_CONSID = 368.0
# [10-Q via first reader] Mailchimp Q1 FY27 revenue 313m (segment note, 8-K earnings release 19.11.2026).
MAILCHIMP_Q1_REV = 313.0
d = json.load(gzip.open(sys.argv[1]))
g = d["facts"]["us-gaap"]


def _d(s):
    return dt.date.fromisoformat(s)


def dur(tag, lo, hi):
    out = {}
    if tag not in g:
        return out
    u = list(g[tag]["units"].values())[0]
    for x in sorted(u, key=lambda x: x["filed"]):
        if "start" in x and lo <= (_d(x["end"]) - _d(x["start"])).days <= hi:
            out[x["end"]] = x["val"] / 1e6
    return out


def inst(tag, end):
    if tag not in g:
        return None
    u = list(g[tag]["units"].values())[0]
    v = [x["val"] / 1e6 for x in sorted(u, key=lambda x: x["filed"]) if x["end"] == end and "start" not in x]
    return v[-1] if v else None


TAGS = ["Revenues", "OperatingIncomeLoss", "NetIncomeLoss", "IncomeTaxExpenseBenefit", "Depreciation",
        "AmortizationOfIntangibleAssets", "ShareBasedCompensation", "NetCashProvidedByUsedInOperatingActivities",
        "PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToDevelopSoftware",
        "WeightedAverageNumberOfDilutedSharesOutstanding", "PaymentsForRepurchaseOfCommonStock",
        "PaymentsToAcquireBusinessesNetOfCashAcquired", "RestructuringCharges", "StockIssuedDuringPeriodValueAcquisitions",
        "CostOfGoodsAndServicesSoldAmortization", "AdjustmentForAmortization"]
A = {k: dur(k, 350, 380) for k in TAGS}
alt = dur("RevenueFromContractWithCustomerExcludingAssessedTax", 350, 380)
for e, v in alt.items():
    A["Revenues"].setdefault(e, v)
Q = {k: dur(k, 80, 100) for k in TAGS}
qalt = dur("RevenueFromContractWithCustomerExcludingAssessedTax", 80, 100)
for e, v in qalt.items():
    Q["Revenues"].setdefault(e, v)
fy_ends = sorted(e for e in A["OperatingIncomeLoss"] if e in A["Revenues"])[-10:]
print(f"{NAME} ({SYM}) CIK {CIK}; price {PRICE} USD ({PRICE_DATE}); r = {R:.2%}")
print("Ten fiscal years:", fy_ends[0], "to", fy_ends[-1])


def capex(src, e):
    return src["PaymentsToAcquirePropertyPlantAndEquipment"].get(e, 0.0) + src["PaymentsToDevelopSoftware"].get(e, 0.0)


print(f"{'FYend':10} {'rev':>7} {'EBIT':>6} {'marg':>6} {'restr':>5} {'SBC':>5} {'OCF':>6} {'capex':>5} {'dep':>4} {'amort':>5} {'dilsh':>6} {'buyb':>5} {'acq$':>5} {'acqStk':>6}")
for e in fy_ends:
    print(f"{e:10} {A['Revenues'][e]:7.0f} {A['OperatingIncomeLoss'][e]:6.0f} {A['OperatingIncomeLoss'][e]/A['Revenues'][e]:6.1%} "
          f"{A['RestructuringCharges'].get(e, 0):5.0f} {A['ShareBasedCompensation'][e]:5.0f} {A['NetCashProvidedByUsedInOperatingActivities'][e]:6.0f} "
          f"{capex(A, e):5.0f} {A['Depreciation'].get(e, float('nan')):4.0f} {A['AmortizationOfIntangibleAssets'].get(e, float('nan')):5.0f} "
          f"{A['WeightedAverageNumberOfDilutedSharesOutstanding'][e]:6.1f} {A['PaymentsForRepurchaseOfCommonStock'][e]:5.0f} "
          f"{A['PaymentsToAcquireBusinessesNetOfCashAcquired'].get(e, 0):5.0f} {A['StockIssuedDuringPeriodValueAcquisitions'].get(e, 0):6.0f}")

# ---- TTM = FY + latest Q1 - prior Q1
fy = fy_ends[-1]
q_ends = sorted(Q["Revenues"]); cur = q_ends[-1]
prv = [p for p in q_ends if 355 <= (_d(cur) - _d(p)).days <= 371][0]
assert _d(cur) > _d(fy) and (_d(cur) - _d(fy)).days < 100, "latest quarter must be Q1 after the FY"


def ttm(k):
    # PaymentsToDevelopSoftware is not tagged quarterly: annual value used as TTM (flagged)
    if k == "PaymentsToDevelopSoftware" and cur not in Q[k]:
        return A[k].get(fy, 0.0)
    return A[k].get(fy, 0.0) + Q[k].get(cur, 0.0) - Q[k].get(prv, 0.0)


rev_ttm, ebit_ttm = ttm("Revenues"), ttm("OperatingIncomeLoss")
print(f"\nTTM to {cur}: revenue {rev_ttm:.0f}m; EBIT {ebit_ttm:.0f}m ({ebit_ttm/rev_ttm:.1%}); restructuring in TTM {ttm('RestructuringCharges'):.0f}m")
print(f"Q1 {cur} vs {prv}: revenue {Q['Revenues'][cur]:.0f} vs {Q['Revenues'][prv]:.0f} ({Q['Revenues'][cur]/Q['Revenues'][prv]-1:+.1%}); "
      f"EBIT {Q['OperatingIncomeLoss'][cur]:.0f} vs {Q['OperatingIncomeLoss'][prv]:.0f}")
sbc, ocf = ttm("ShareBasedCompensation"), ttm("NetCashProvidedByUsedInOperatingActivities")
cpx = ttm("PaymentsToAcquirePropertyPlantAndEquipment") + ttm("PaymentsToDevelopSoftware")
dep = ttm("Depreciation")
# Acquired-intangible amortisation: AmortizationOfIntangibleAssets is the operating-expense line only; acquired
# technology sits in cost of revenue (CostOfGoodsAndServicesSoldAmortization). Their sum equals the cash-flow
# AdjustmentForAmortization, so the total is used (checked below).
amort_opex, amort_cogs = ttm("AmortizationOfIntangibleAssets"), ttm("CostOfGoodsAndServicesSoldAmortization")
amort = amort_opex + amort_cogs
print(f"Amortisation TTM: opex {amort_opex:.0f} + cost of revenue {amort_cogs:.0f} = {amort:.0f}m; cash-flow AdjustmentForAmortization TTM {ttm('AdjustmentForAmortization'):.0f}m")
print(f"TTM SBC {sbc:.0f}m ({sbc/rev_ttm:.1%}); OCF {ocf:.0f}m; capex incl. capitalised software {cpx:.0f}m (software at FY value); "
      f"depreciation {dep:.0f}m; acquired-intangible amortisation {amort:.0f}m; buybacks {ttm('PaymentsForRepurchaseOfCommonStock'):.0f}m")

# ---- d2
rev_w = [A["Revenues"][e] for e in fy_ends]; ebit_w = [A["OperatingIncomeLoss"][e] for e in fy_ends]
ne = cv.normalised_ebit(rev_ttm, ebit_w, rev_w)
ebit_w_x = [A["OperatingIncomeLoss"][e] + A["RestructuringCharges"].get(e, 0.0) for e in fy_ends]
ne_x = cv.normalised_ebit(rev_ttm, ebit_w_x, rev_w)
print(f"\nd2: median margin FY{fy_ends[0][:4]}-{fy_ends[-1][:4]} {ne.m_norm:.2%}; cyclical={ne.cyclical}; EBIT_norm {ne.ebit_norm:.0f}m "
      f"(restructuring added back: {ne_x.m_norm:.2%}, {ne_x.ebit_norm:.0f}m, not used: endogenous add-back)")
# ex-Mailchimp: Mailchimp revenue run-rate = 4 x Q1 (assumption, flagged); its margin unknown
mc_rev = 4 * MAILCHIMP_Q1_REV
print(f"Mailchimp run-rate revenue 4 x Q1 = {mc_rev:.0f}m ({mc_rev/rev_ttm:.1%} of TTM); its margin is not in XBRL (gap)")

# ---- maintenance capex and owner earnings
ppe = {e: inst("PropertyPlantAndEquipmentNet", e) for e in fy_ends[-5:]}
ppe_rev = statistics.mean(ppe[e] / A["Revenues"][e] for e in fy_ends[-5:] if ppe[e])
d_rev = A["Revenues"][fy] - A["Revenues"][fy_ends[-2]]
maint = cv.maintenance_capex(cpx, dep, ppe_rev, d_rev)
print(f"Growth capex = {ppe_rev:.2%} x FY revenue increase {d_rev:.0f} = {ppe_rev*d_rev:.0f}m; capex {cpx:.0f} - that < dep {dep:.0f}, so maint = dep")
TAX = 0.21
oe_u = cv.unlevered_owner_earnings(ne.ebit_norm, amort, TAX, dep, maint)
oe_u_noam = cv.unlevered_owner_earnings(ne.ebit_norm, 0.0, TAX, dep, maint)
print(f"Net PP&E/revenue {ppe_rev:.2%}; maintenance capex {maint:.0f}m; OE_unlevered_norm {oe_u:.0f}m (without amortisation add-back {oe_u_noam:.0f}m); "
      f"cash proxy OCF-SBC-maint {cv.owner_earnings_cash(ocf, sbc, maint):.0f}m")

# ---- balance sheet
bs = cur
cash = inst("CashAndCashEquivalentsAtCarryingValue", bs) + (inst("DebtSecuritiesAvailableForSaleExcludingAccruedInterestCurrent", bs) or 0.0)
restricted = inst("RestrictedCashAndCashEquivalents", bs)
notes = inst("LongTermDebt", bs); line = inst("LineOfCredit", bs)
lease = inst("OperatingLeaseLiability", bs)
loans = inst("FinancingReceivableExcludingAccruedInterestAfterAllowanceForCreditLossCurrent", bs)
debt = notes + (line or 0.0)
cov = d["facts"]["dei"]["EntityCommonStockSharesOutstanding"]["units"]["shares"][-1]
sh = cov["val"] / 1e6
opcost = rev_ttm - ebit_ttm
xc = cv.excess_cash(cash, opcost)
nd = debt + lease - cash
print(f"\nBalance sheet {bs}: cash {inst('CashAndCashEquivalentsAtCarryingValue', bs):.0f} + current AFS {inst('DebtSecuritiesAvailableForSaleExcludingAccruedInterestCurrent', bs):.0f} = {cash:.0f}m "
      f"(restricted funds held for customers {restricted:.0f}m excluded); notes (LongTermDebt, incl. current) {notes:.0f}m; "
      f"secured line {line}m; leases {lease:.0f}m; loan book (current financing receivables) {loans:.0f}m not counted")
print(f"Shares: cover {sh:.1f}m at {cov['end']}; excess cash {xc:.0f}m; net debt with leases {nd:.0f}m = {nd/ne.ebit_norm:.2f}x EBIT_norm")

# ---- per-share record and ROIIC
oeps = {e: (A["NetCashProvidedByUsedInOperatingActivities"][e] - A["ShareBasedCompensation"][e]
            - max(capex(A, e), A["Depreciation"].get(e, 0.0))) / A["WeightedAverageNumberOfDilutedSharesOutstanding"][e] for e in fy_ends}
a0 = statistics.mean(oeps[e] for e in fy_ends[:3]); a1 = statistics.mean(oeps[e] for e in fy_ends[-3:])
g_rec = (a1 / a0) ** (1 / 7) - 1
print(f"\nCash OE per diluted share: " + ", ".join(f"{e[:4]} {oeps[e]:.2f}" for e in fy_ends))
print(f"Per-share record (3y averages, 7 years apart): {g_rec:.1%}")
y5 = fy_ends[-6:]
nop = {e: A["OperatingIncomeLoss"][e] * (1 - TAX) for e in y5}
cash_re = sum(capex(A, e) - A["Depreciation"].get(e, 0.0) + A["PaymentsToAcquireBusinessesNetOfCashAcquired"].get(e, 0.0) for e in y5[1:])
stock_re = sum(A["StockIssuedDuringPeriodValueAcquisitions"].get(e, 0.0) for e in y5[1:])
dn = nop[y5[-1]] - nop[y5[0]]
roiic_cash = dn / cash_re; roiic_all = dn / (cash_re + stock_re)
roiic_net = dn / (cash_re + stock_re - MAILCHIMP_CASH - MAILCHIMP_SHARES_CONSID)
print(f"ROIIC FY{y5[1][:4]}-FY{y5[-1][:4]}: dNOPAT {dn:.0f}m; cash reinvestment {cash_re:.0f}m -> {roiic_cash:.0%}; "
      f"plus stock-paid acquisitions {stock_re:.0f}m -> {roiic_all:.0%}; net of the Mailchimp sale proceeds -> {roiic_net:.0%}")
rr_all = (cash_re + stock_re) / sum(nop[e] for e in y5[1:])
print(f"Reinvestment rate incl. stock-paid deals {rr_all:.0%}; rr x ROIIC {rr_all*roiic_all:.1%}")
g1 = cv.growth_cap(g_rec, rr_all, roiic_all)
print(f"g1 = min(record {g_rec:.1%}, rr x ROIIC {rr_all*roiic_all:.1%}, 10%) = {g1:.1%}")


def eq_ps(ops, extra=0.0):
    return (cv.equity_bridge(ops, xc, debt=debt, lease_liabilities=lease) + extra) / sh


res = {}
for lab, oe0, gg, roi in [("base: g 10%, ROIIC 43% (first reader's)", oe_u, 0.10, 0.43),
                          ("g 10%, ROIIC incl. stock-paid deals", oe_u, 0.10, roiic_all),
                          ("g1 by charter rule, ROIIC incl. stock-paid deals", oe_u, g1, roiic_all),
                          ("g 10%, ROIIC net of Mailchimp sale proceeds", oe_u, 0.10, roiic_net),
                          ("g 8%, ROIIC 43%", oe_u, 0.08, 0.43),
                          ("g 8%, ROIIC incl. stock-paid deals", oe_u, 0.08, roiic_all),
                          ("no amortisation add-back, g 10%, ROIIC 43%", oe_u_noam, 0.10, 0.43)]:
    dc = cv.dcf_operations(oe0, R, gg, roi)
    res[lab] = eq_ps(dc.operations_value)
    print(f"  DCF {lab}: {res[lab]:.2f}/share (terminal share {dc.terminal_share:.0%})")
print(f"  EPV equity {eq_ps(cv.epv_operations(oe_u, R)):.2f}/share")
mr = cv.required_margin("A")
base = res["base: g 10%, ROIIC 43% (first reader's)"]
print(f"\nTier A: net debt/EBIT_norm {nd/ne.ebit_norm:.2f}; margin {mr.total_margin:.0%}")
for lab, v in res.items():
    print(f"  line on '{lab}': {v*mr.buy_fraction:.2f}; price/line {PRICE/(v*mr.buy_fraction):.3f}; price/value {PRICE/v:.3f}")
ev = cv.enterprise_value(PRICE * sh, debt, cash, lease)
print(f"EV {ev:.0f}m; EV/EBIT_norm {ev/ne.ebit_norm:.1f}x; implied growth (ROIIC 43%) {cv.implied_growth(ev, oe_u, R, 0.43):.1%}; "
      f"(ROIIC incl. stock deals) {cv.implied_growth(ev, oe_u, R, roiic_all):.1%}")

FIRST = {"value_base": 311.57, "line": 233.68, "ebit_norm": 5709.0, "epv": 166.39}
print(f"\nFirst reader vs challenge: EBIT_norm {FIRST['ebit_norm']:.0f} vs {ne.ebit_norm:.0f}; base {FIRST['value_base']:.2f} vs {base:.2f}; "
      f"line {FIRST['line']:.2f} vs {base*0.75:.2f}; price/first line {PRICE/FIRST['line']:.3f} (<= 1.25: near-line, full form)")
