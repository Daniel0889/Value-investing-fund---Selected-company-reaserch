"""Red-team recompute (short form): lululemon athletica inc. (LULU), CIK 1397187.

Price 108.01 USD on 2026-11-27 (Nasdaq last sale, triage batch file). Run date 28.11.2026.
Hurdle r = 10% (US 10-year Treasury par yield 4.94% on 27.11.2026, Treasury daily curve; max(10%, y+3)).
Source record: SEC XBRL companyfacts CIK0001397187 (10-K / 10-Q facts), read from the local copy
named on the command line. Charter arithmetic from lib/charter_valuation.py (framework d2, d3, d11).
Departures from screen_spec.md: no Maya/universe caches here; one-offs judged from tags only.

Usage: python3 -I us_1397187_challenge.py <companyfacts.json.gz> <repo_root>
"""
import gzip
import json
import statistics
import sys

sys.path.insert(0, sys.argv[2] + "/lib")
import charter_valuation as cv  # noqa: E402

PRICE, PRICE_DATE = 108.01, "2026-11-27"   # batch file, Nasdaq last sale
R = cv.hurdle(0.0494)                       # 4.94% US 10y on 27.11.2026
TAX = 0.30                                  # FY2025 effective rate is computed below and printed for check
# Exchangeable shares (Lulu Canadian Holding), 10-K cover dated 11.03.2026 (no XBRL tag for this class);
# figure as carried by the first reader's source note; tested below against diluted weighted shares.
EXCHANGEABLE = 5_115_961
# FY2026 outlook (Q2 release 03.09.2026): revenue 10.35-10.50bn -> midpoint used as forward revenue variant.
FY26_REV_LO, FY26_REV_HI = 10_350.0, 10_500.0
# Tariff/de minimis gross-profit cost in FY2025 per 10-K (about 275m) - used as a sensitivity only.
TARIFF_COST_FY25 = 275.0

cf = json.load(gzip.open(sys.argv[1]))
g = cf["facts"]["us-gaap"]


def facts(tag):
    if tag not in g:
        return []
    return list(g[tag]["units"].values())[0]


def annual(tag):
    """10-K duration facts of ~1 year, latest filing wins, keyed by period end."""
    out = {}
    for x in facts(tag):
        if x["form"] != "10-K" or "start" not in x:
            continue
        from datetime import date
        s, e = date.fromisoformat(x["start"]), date.fromisoformat(x["end"])
        if not 350 <= (e - s).days <= 380:
            continue
        if x["end"] not in out or x["filed"] > out[x["end"]][1]:
            out[x["end"]] = (x["val"] / 1e6, x["filed"])
    return {k: v[0] for k, v in out.items()}


def dur(tag, start, end):
    c = [x for x in facts(tag) if x.get("start") == start and x["end"] == end]
    c.sort(key=lambda x: x["filed"])
    return c[-1]["val"] / 1e6 if c else None


def inst(tag, end):
    c = [x for x in facts(tag) if "start" not in x and x["end"] == end]
    c.sort(key=lambda x: x["filed"])
    return c[-1]["val"] / 1e6 if c else None


REV = "RevenueFromContractWithCustomerExcludingAssessedTax"
rev = annual(REV)
rev.update({k: v for k, v in annual("Revenues").items() if k not in rev})
rev.update({k: v for k, v in annual("SalesRevenueNet").items() if k not in rev})
ebit = annual("OperatingIncomeLoss")
imp_gw = annual("GoodwillImpairmentLoss")
imp_int = annual("ImpairmentOfIntangibleAssetsExcludingGoodwill")
ends = sorted(e for e in rev if e in ebit)[-10:]
print(f"lululemon athletica inc. (LULU) CIK 1397187 | price {PRICE} USD on {PRICE_DATE} | r = {R:.2%}")
print(f"Record rows: {len(ends)} fiscal years, {ends[0]} .. {ends[-1]} (source: companyfacts 10-K facts)")
print("FY end     |     Rev |    EBIT | margin | GW+intang impairment tagged")
margins, margins_adj = [], []
for e in ends:
    one = (imp_gw.get(e) or 0.0) + (imp_int.get(e) or 0.0)
    m = ebit[e] / rev[e]
    margins.append(m)
    margins_adj.append((ebit[e] + one) / rev[e])
    print(f"{e} | {rev[e]:7,.1f} | {ebit[e]:7,.1f} | {m:6.1%} | {one:,.1f}")
print(f"cyclical test (d2) reported margins: {cv.is_cyclical(margins)}; stdev {statistics.stdev(margins):.3f}"
      f" vs half median {0.5*statistics.median(margins):.3f}")

# TTM to 2026-08-02 = FY(2025-02-03..2026-02-01) + YTD 2026 - YTD 2025
FY = ("2025-02-03", "2026-02-01")
Y26 = ("2026-02-02", "2026-08-02")
Y25 = ("2025-02-03", "2025-08-03")


def ttm(tag):
    a, b, c = dur(tag, *FY), dur(tag, *Y26), dur(tag, *Y25)
    return None if None in (a, b, c) else a + b - c


rev_ttm = ttm(REV)
ebit_ttm = ttm("OperatingIncomeLoss")
capex_ttm = ttm("PaymentsToAcquirePropertyPlantAndEquipment")
dep_ttm = ttm("DepreciationDepletionAndAmortization")
sbc_ttm = ttm("ShareBasedCompensation")
ocf_ttm = ttm("NetCashProvidedByUsedInOperatingActivities")
ni_ttm = ttm("NetIncomeLoss")
tax_fy = dur("IncomeTaxExpenseBenefit", *FY)
pti_fy = dur("IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest", *FY)
print(f"\nTTM to 2026-08-02: rev {rev_ttm:,.1f}; EBIT {ebit_ttm:,.1f} (margin {ebit_ttm/rev_ttm:.1%}); "
      f"capex {capex_ttm:,.1f}; D&A {dep_ttm:,.1f}; SBC {sbc_ttm:,.1f}; OCF {ocf_ttm:,.1f}; NI {ni_ttm:,.1f}")
print(f"FY2025 effective tax {tax_fy/pti_fy:.1%} (tax {tax_fy:,.1f} / pretax {pti_fy:,.1f}); used {TAX:.0%}")

BS = "2026-08-02"
cash = inst("CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents", BS)
debt = sum(v for v in (inst("ShortTermBorrowings", BS), inst("OtherBorrowings", BS)) if v is not None)
lease = inst("OperatingLeaseLiabilityCurrent", BS) + inst("OperatingLeaseLiabilityNoncurrent", BS)
opcost_ttm = rev_ttm - ebit_ttm
exc = cv.excess_cash(cash, opcost_ttm)
cover = [x for x in cf["facts"]["dei"]["EntityCommonStockSharesOutstanding"]["units"]["shares"]]
cover.sort(key=lambda x: x["end"])
common = cover[-1]["val"]
shares = (common + EXCHANGEABLE) / 1e6
dil_q2 = dur("WeightedAverageNumberOfDilutedSharesOutstanding", "2026-05-04", "2026-08-02")
print(f"\nBalance sheet {BS}: cash (incl. restricted) {cash:,.1f}; debt {debt:,.1f}; operating leases {lease:,.1f}")
print(f"Excess cash (d3, above 2 months of TTM operating costs {opcost_ttm:,.1f}): {exc:,.1f}")
print(f"Net debt with leases: {debt + lease - cash:,.1f}")
print(f"Shares: cover common {common:,} @ {cover[-1]['end']} + exchangeable {EXCHANGEABLE:,} = {shares:,.3f}m;"
      f" Q2 diluted weighted {dil_q2:,.3f}m")

# Owner earnings (cash proxy, d1): OCF - SBC - maintenance capex; revenue falling so growth capex 0
maint = cv.maintenance_capex(capex_ttm, dep_ttm, 0.0, 0.0)
oe_cash = cv.owner_earnings_cash(ocf_ttm, sbc_ttm, maint)
print(f"Maintenance capex = max(capex - 0, D&A) = {maint:,.1f}; owner earnings (cash proxy) {oe_cash:,.1f}"
      f" = {oe_cash/ni_ttm:.2f} x TTM NI")


def epv_ps(ebit_norm, label):
    oe = cv.unlevered_owner_earnings(ebit_norm, 0.0, TAX, dep_ttm, maint)
    ops = cv.epv_operations(oe, R)
    eq = cv.equity_bridge(ops, exc, 0.0, debt, lease)
    ps = eq / shares
    print(f"  {label:58s} EBIT {ebit_norm:8,.1f} -> OE {oe:8,.1f} -> EPV/share {ps:7.2f}  P/V {PRICE/ps:4.2f}")
    return ps


print("\nVALUE (EPV, d3; no growth; leases deducted per d3 bridge; excess cash added)")
m_med = statistics.median(margins)
m_med_adj = statistics.median(margins_adj)
rev_fwd = (FY26_REV_LO + FY26_REV_HI) / 2
base = epv_ps(rev_ttm * m_med, f"A d2 stable: TTM rev x median reported margin {m_med:.2%}")
epv_ps(rev_ttm * m_med_adj, f"B d2 with tagged impairments added back {m_med_adj:.2%}")
v_fwd = epv_ps(rev_fwd * m_med, "C FY2026 guided revenue midpoint x median margin")
v_tar = epv_ps(rev_fwd * m_med - TARIFF_COST_FY25, "D as C less FY2025 tariff GP cost (permanent tariffs)")
v_ttm = epv_ps(ebit_ttm, "E TTM reported EBIT (incl. one-off tariff refund)")

mr = cv.required_margin("D", underlying_tier="A")
mr_b = cv.required_margin("D", underlying_tier="B")
print(f"\nRequired margin Tier D on A: {mr.total_margin:.0%} -> line {base*mr.buy_fraction:.2f} on base A;"
      f" on post-cure variant D {v_tar*mr.buy_fraction:.2f}")
print(f"Required margin Tier D on B: {mr_b.total_margin:.0%} -> line {base*mr_b.buy_fraction:.2f} on base A")
print(f"Price / own base: {PRICE/base:.2f}; price / own line (D on A): {PRICE/(base*mr.buy_fraction):.2f}")
first_line = 76.10  # first reader's line, from the batch file (max_price_for_margin)
print(f"Own line vs first reader's 76.10: {base*mr.buy_fraction/first_line-1:+.1%}")
