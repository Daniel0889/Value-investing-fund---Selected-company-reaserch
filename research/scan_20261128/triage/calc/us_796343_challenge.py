"""Red-team recompute (full form): ADOBE INC., CIK 796343, symbol ADBE.
Date of work: 28.11.2026. Price 234.79 USD, Nasdaq last sale 27.11.2026 (batch file).
Hurdle r = max(10%, 4.94% + 3) = 10% (US 10y Treasury par yield 4.94%, 27.11.2026, Treasury daily curve CSV).
Source record: SEC XBRL companyfacts CIK0000796343 (data.sec.gov), the scan's cached copy. Every figure
below is read from that record by tag, except the one input marked [10-K text].
Written before the first reader's script (us_796343.py) was opened; the comparison block at the end
was added afterwards and only prints the first reader's published figures beside mine.
Departures from screen_spec.md: single-name recompute, no universe screen; acquired-intangible
amortisation taken from the XBRL tag AmortizationOfIntangibleAssets (includes all intangibles).
Run: python3 -I us_796343_challenge.py <path to CIK0000796343.json.gz>
"""
import gzip, json, statistics, sys, datetime as dt
sys.path.insert(0, "/home/user/value-investing-fund---selected-company-reaserch/lib")
import charter_valuation as cv

CIK = "796343"; NAME = "ADOBE INC."; SYM = "ADBE"; PRICE = 234.79; PRICE_DATE = "2026-11-27"
R = cv.hurdle(0.0494)
# [10-K text] FY2024 10-K: termination fee paid to Figma, 1,000m, in operating expenses (Q1 FY2024).
FIGMA_FEE_FY2024 = 1000.0
d = json.load(gzip.open(sys.argv[1]))
g = d["facts"]["us-gaap"]


def _d(s):
    return dt.date.fromisoformat(s)


def dur(tag, lo, hi):
    """Duration facts with length lo..hi days, keyed by end date; last filed wins."""
    out = {}
    if tag not in g:
        return out
    u = list(g[tag]["units"].values())[0]
    for x in sorted(u, key=lambda x: x["filed"]):
        if "start" in x and lo <= (_d(x["end"]) - _d(x["start"])).days <= hi:
            out[x["end"]] = x["val"] / 1e6
    return out


def annual(tag):
    return dur(tag, 350, 380)


def ytd9(tag):
    return dur(tag, 260, 285)


def inst(tag, end):
    if tag not in g:
        return None
    u = list(g[tag]["units"].values())[0]
    v = [x["val"] / 1e6 for x in sorted(u, key=lambda x: x["filed"]) if x["end"] == end and "start" not in x]
    return v[-1] if v else None


A = {k: annual(k) for k in ["Revenues", "OperatingIncomeLoss", "NetIncomeLoss", "IncomeTaxExpenseBenefit",
     "IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
     "DepreciationDepletionAndAmortization", "AmortizationOfIntangibleAssets", "ShareBasedCompensation",
     "NetCashProvidedByUsedInOperatingActivities", "PaymentsToAcquirePropertyPlantAndEquipment",
     "WeightedAverageNumberOfDilutedSharesOutstanding", "PaymentsForRepurchaseOfCommonStock",
     "PaymentsToAcquireBusinessesNetOfCashAcquired", "GoodwillImpairmentLoss"]}
ends = sorted(e for e in A["Revenues"] if e >= "2015-11-01")
ends = [e for e in ends if e in A["OperatingIncomeLoss"]]
fy_ends = ends[-10:]          # ten fiscal years, FY2016-FY2025
print(f"{NAME} ({SYM}) CIK {CIK}; price {PRICE} USD ({PRICE_DATE}); r = {R:.2%}")
print("Ten fiscal years used (end dates):", fy_ends[0], "to", fy_ends[-1])


def ppe_dep(e):
    return A["DepreciationDepletionAndAmortization"][e] - A["AmortizationOfIntangibleAssets"].get(e, 0.0)


print(f"{'FYend':10} {'rev':>7} {'EBIT':>7} {'EBITadj':>7} {'marg':>6} {'SBC':>6} {'OCF':>7} {'capex':>6} {'dep':>5} {'amort':>5} {'dilsh':>6} {'buyb':>6} {'acq':>6}")
ebit_adj = {}
for e in fy_ends:
    oi = A["OperatingIncomeLoss"][e]
    adj = oi + (FIGMA_FEE_FY2024 if e.startswith("2024") else 0.0) + A["GoodwillImpairmentLoss"].get(e, 0.0)
    ebit_adj[e] = adj
    print(f"{e:10} {A['Revenues'][e]:7.0f} {oi:7.0f} {adj:7.0f} {adj/A['Revenues'][e]:6.1%} "
          f"{A['ShareBasedCompensation'][e]:6.0f} {A['NetCashProvidedByUsedInOperatingActivities'][e]:7.0f} "
          f"{A['PaymentsToAcquirePropertyPlantAndEquipment'][e]:6.0f} {ppe_dep(e):5.0f} "
          f"{A['AmortizationOfIntangibleAssets'].get(e, float('nan')):5.0f} "
          f"{A['WeightedAverageNumberOfDilutedSharesOutstanding'][e]:6.1f} "
          f"{A['PaymentsForRepurchaseOfCommonStock'][e]:6.0f} {A['PaymentsToAcquireBusinessesNetOfCashAcquired'].get(e, 0):6.0f}")

# ---- TTM to the last 10-Q
Y = {k: ytd9(k) for k in ["Revenues", "OperatingIncomeLoss", "ShareBasedCompensation",
     "NetCashProvidedByUsedInOperatingActivities", "PaymentsToAcquirePropertyPlantAndEquipment",
     "DepreciationDepletionAndAmortization", "AmortizationOfIntangibleAssets", "GoodwillImpairmentLoss",
     "PaymentsToAcquireBusinessesNetOfCashAcquired", "PaymentsForRepurchaseOfCommonStock", "NetIncomeLoss"]}
y_ends = sorted(Y["Revenues"]); cur, prv = y_ends[-1], y_ends[-2]
fy = fy_ends[-1]


def ttm(k):
    return A[k].get(fy, 0.0) + Y[k].get(cur, 0.0) - Y[k].get(prv, 0.0)


rev_ttm = ttm("Revenues"); ebit_ttm = ttm("OperatingIncomeLoss")
gw_ttm = ttm("GoodwillImpairmentLoss"); ebit_adj_ttm = ebit_ttm + gw_ttm
print(f"\nTTM to {cur}: revenue {rev_ttm:.0f}m; EBIT {ebit_ttm:.0f}m ({ebit_ttm/rev_ttm:.1%}); "
      f"goodwill impairment {gw_ttm:.0f}m; EBIT_adj {ebit_adj_ttm:.0f}m ({ebit_adj_ttm/rev_ttm:.1%})")
print(f"9M growth y/y: revenue {Y['Revenues'][cur]/Y['Revenues'][prv]-1:+.1%}; EBIT {Y['OperatingIncomeLoss'][cur]/Y['OperatingIncomeLoss'][prv]-1:+.1%}")
q = dur("Revenues", 80, 100); qe = sorted(q)
qo = dur("OperatingIncomeLoss", 80, 100)
for e in qe[-3:]:
    prior = [p for p in qe if 355 <= (_d(e) - _d(p)).days <= 371]
    if prior:
        p = prior[0]
        print(f"Quarter to {e}: revenue {q[e]:.0f} vs {q[p]:.0f} ({q[e]/q[p]-1:+.1%}); EBIT {qo[e]:.0f} vs {qo[p]:.0f} ({qo[e]/qo[p]-1:+.1%})")
sbc_ttm = ttm("ShareBasedCompensation"); ocf_ttm = ttm("NetCashProvidedByUsedInOperatingActivities")
capex_ttm = ttm("PaymentsToAcquirePropertyPlantAndEquipment")
dep_ttm = ttm("DepreciationDepletionAndAmortization") - ttm("AmortizationOfIntangibleAssets")
amort_ttm = ttm("AmortizationOfIntangibleAssets")
print(f"TTM SBC {sbc_ttm:.0f}m ({sbc_ttm/rev_ttm:.1%} of revenue); OCF {ocf_ttm:.0f}m; capex {capex_ttm:.0f}m; "
      f"PP&E dep {dep_ttm:.0f}m; intangible amortisation {amort_ttm:.0f}m; acquisitions {ttm('PaymentsToAcquireBusinessesNetOfCashAcquired'):.0f}m; "
      f"buybacks {ttm('PaymentsForRepurchaseOfCommonStock'):.0f}m")

# ---- d2 normalised EBIT
rev_w = [A["Revenues"][e] for e in fy_ends]; adj_w = [ebit_adj[e] for e in fy_ends]
ne = cv.normalised_ebit(rev_ttm, adj_w, rev_w)
rep_w = [A["OperatingIncomeLoss"][e] for e in fy_ends]
ne_rep = cv.normalised_ebit(rev_ttm, rep_w, rev_w)
print(f"\nd2: median EBIT_adj margin FY{fy_ends[0][:4]}-{fy_ends[-1][:4]} {ne.m_norm:.2%} (reported, no adjustment: {ne_rep.m_norm:.2%}); "
      f"cyclical={ne.cyclical}; EBIT_norm {ne.ebit_norm:.0f}m (reported-margin variant {ne_rep.ebit_norm:.0f}m)")
print(f"TTM EBIT_adj margin / median = {ebit_adj_ttm/rev_ttm/ne.m_norm:.2f}")

# ---- capital, maintenance capex, owner earnings
ppe = {e: inst("PropertyPlantAndEquipmentNet", e) for e in fy_ends}
last5 = fy_ends[-5:]
ppe_rev = statistics.mean(ppe[e] / A["Revenues"][e] for e in last5)
d_rev = A["Revenues"][fy] - A["Revenues"][fy_ends[-2]]
maint = cv.maintenance_capex(capex_ttm, dep_ttm, ppe_rev, d_rev)
TAX = 0.21
etr = [A["IncomeTaxExpenseBenefit"][e] / A["IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest"][e] for e in last5]
print(f"\nNet PP&E/revenue (5y mean) {ppe_rev:.2%}; maintenance capex {maint:.0f}m (capex {capex_ttm:.0f}, dep {dep_ttm:.0f}); "
      f"tax 21% used (median ETR FY{last5[0][:4]}-{last5[-1][:4]} {statistics.median(etr):.1%})")
oe_u = cv.unlevered_owner_earnings(ne.ebit_norm, amort_ttm, TAX, dep_ttm, maint)
oe_u_noam = cv.unlevered_owner_earnings(ne.ebit_norm, 0.0, TAX, dep_ttm, maint)
oe_cash = cv.owner_earnings_cash(ocf_ttm, sbc_ttm, maint)
print(f"OE_unlevered_norm (d3, amortisation added back) {oe_u:.0f}m; without the amortisation add-back {oe_u_noam:.0f}m; "
      f"cash proxy OCF-SBC-maint {oe_cash:.0f}m")

# ---- balance sheet and shares
bs = cur
cash = inst("CashCashEquivalentsAndShortTermInvestments", bs)
if cash is None:
    cash = inst("CashAndCashEquivalentsAtCarryingValue", bs) + (inst("ShortTermInvestments", bs) or 0.0)
debt = (inst("DebtCurrent", bs) or 0.0) + (inst("LongTermDebt", bs) or 0.0)
debt_c = inst("DebtCurrent", bs); debt_l = inst("LongTermDebt", bs)
lease = (inst("OperatingLeaseLiabilityCurrent", bs) or 0.0) + (inst("OperatingLeaseLiabilityNoncurrent", bs) or 0.0)
cov = d["facts"]["dei"]["EntityCommonStockSharesOutstanding"]["units"]["shares"][-1]
sh = cov["val"] / 1e6
print(f"\nBalance sheet {bs}: cash+STI {cash:.0f}m; DebtCurrent {debt_c}; LongTermDebt {debt_l}")
print("  NOTE: LongTermDebt is the total-debt tag in some filers (it includes the current part). Both variants shown.")
debt_hi = debt; debt_lo = max(debt_c or 0, debt_l or 0)
print(f"  debt if tags are additive {debt_hi:.0f}m; if LongTermDebt already includes current {debt_lo:.0f}m; leases {lease:.0f}m")
print(f"Shares: dei cover {sh:.1f}m at {cov['end']} (filed {cov['filed']})")
opcost = rev_ttm - ebit_ttm
xc = cv.excess_cash(cash, opcost)
nd = debt_hi + lease - cash
print(f"Excess cash (above 2 months' costs {opcost/6:.0f}m) {xc:.0f}m; net debt with leases (additive debt) {nd:.0f}m = {nd/ne.ebit_norm:.2f}x EBIT_norm")

# ---- per-share growth record (3-year averages at both ends)
oeps = {}
for e in fy_ends:
    o = (A["NetCashProvidedByUsedInOperatingActivities"][e] - A["ShareBasedCompensation"][e]
         - max(A["PaymentsToAcquirePropertyPlantAndEquipment"][e], ppe_dep(e)))
    oeps[e] = o / A["WeightedAverageNumberOfDilutedSharesOutstanding"][e]
a0 = statistics.mean(oeps[e] for e in fy_ends[:3]); a1 = statistics.mean(oeps[e] for e in fy_ends[-3:])
g_rec = (a1 / a0) ** (1 / 7) - 1
print(f"\nCash OE per diluted share (OCF-SBC-max(capex,dep)): " + ", ".join(f"{e[:4]} {oeps[e]:.2f}" for e in fy_ends))
print(f"Per-share record, 3y avg FY{fy_ends[0][:4]}-{fy_ends[2][:4]} -> FY{fy_ends[-3][:4]}-{fy_ends[-1][:4]} (7 yrs between midpoints): {g_rec:.1%} a year")

# ---- ROIIC with acquisitions counted as reinvestment (goodwill is capital the owners paid)
nopat = {e: ebit_adj[e] * (1 - TAX) for e in fy_ends}
reinv = sum(A["PaymentsToAcquireBusinessesNetOfCashAcquired"].get(e, 0.0)
            + A["PaymentsToAcquirePropertyPlantAndEquipment"][e] - ppe_dep(e) for e in fy_ends[1:])
roiic_acq = (nopat[fy_ends[-1]] - nopat[fy_ends[0]]) / reinv
print(f"ROIIC with acquisitions as reinvestment FY{fy_ends[0][:4]}-{fy_ends[-1][:4]}: dNOPAT {nopat[fy_ends[-1]]-nopat[fy_ends[0]]:.0f}m / "
      f"reinvested {reinv:.0f}m (acquisitions + capex - dep) = {roiic_acq:.0%}")
g_cap = cv.growth_cap(g_rec, None, None)
print(f"d4 growth cap g1 = min(record {g_rec:.1%}, 10%) = {g_cap:.1%}")

# ---- values
def eq_ps(ops):
    return cv.equity_bridge(ops, xc, debt=debt_hi, lease_liabilities=lease) / sh


epv = eq_ps(cv.epv_operations(oe_u, R))
res = {}
for lab, oe0, g1, roi in [("base: OE_u, g 10%, ROIIC 50%", oe_u, g_cap, 0.50),
                          ("OE_u, g 10%, ROIIC measured with acquisitions", oe_u, g_cap, roiic_acq),
                          ("OE_u without amort add-back, g 10%, ROIIC 50%", oe_u_noam, g_cap, 0.50),
                          ("OE_u, g 8%, ROIIC 50%", oe_u, 0.08, 0.50),
                          ("OE_u, g 6%, ROIIC 50%", oe_u, 0.06, 0.50)]:
    dc = cv.dcf_operations(oe0, R, g1, roi)
    res[lab] = eq_ps(dc.operations_value)
    print(f"  DCF {lab}: {res[lab]:.2f}/share (terminal share {dc.terminal_share:.0%})")
print(f"  EPV equity: {epv:.2f}/share")
base = res["base: OE_u, g 10%, ROIIC 50%"]
mr = cv.required_margin("A")
line = base * mr.buy_fraction
print(f"\nTier A check: net debt/EBIT_norm {nd/ne.ebit_norm:.2f} (<=1); history {len(fy_ends)} FY; tangible capital negative (see first reader).")
print(f"Required margin {mr.total_margin:.0%}; my line {line:.2f}; price/base {PRICE/base:.3f}; price/line {PRICE/line:.3f}")
for lab, v in res.items():
    print(f"  line on '{lab}': {v*mr.buy_fraction:.2f} -> price/line {PRICE/(v*mr.buy_fraction):.3f}")
mcap = PRICE * sh
ev = cv.enterprise_value(mcap, debt_hi, cash, lease)
ig = cv.implied_growth(ev - (cash - xc) * 0 , oe_u, R, 0.50)
print(f"EV {ev:.0f}m; EV/EBIT_norm {ev/ne.ebit_norm:.1f}x; implied 10y OE growth (ROIIC 50%) {ig:.1%}")

def vfn(r, gg):
    return eq_ps(cv.dcf_operations(oe_u, r, gg, 0.50).operations_value)
sg = cv.sensitivity_grid(vfn, R, g_cap)
print("Sensitivity (r, g) -> value; line = 75%:")
for k, v in sg["grid"].items():
    print(f"  r {k[0]:.0%} g {k[1]:.0%}: {v:.2f} line {v*0.75:.2f} {'price below line' if PRICE <= v*0.75 else 'price ABOVE line'}")

# ---- comparison with the first reader (published figures from the batch file, printed beside mine)
FIRST = {"value_base": 316.80, "line": 237.60, "epv": 171.54, "ebit_norm": 8725.0}
print("\nFirst reader vs challenge:")
print(f"  EBIT_norm {FIRST['ebit_norm']:.0f} vs {ne.ebit_norm:.0f}; base {FIRST['value_base']:.2f} vs {base:.2f}; "
      f"line {FIRST['line']:.2f} vs {line:.2f} ({line/FIRST['line']-1:+.1%}); EPV {FIRST['epv']:.2f} vs {epv:.2f}")
