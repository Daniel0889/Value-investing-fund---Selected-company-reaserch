"""Red-team check of two DROP verdicts, scan of 28.11.2026 (US batch 1).
Question tested: does the price stay above the highest price that leaves the margin
even under assumptions more generous than the first reader's?
Inputs read from SEC companyfacts (data.sec.gov) saved under scratchpad/scan/dl/us_companyfacts;
the first reader's derived inputs (median margin, maintenance capex, debt principal from the release)
are taken from its printouts and labelled. Hurdle r = 10% (US 10y 4.94% on 27.11.2026 + 3, floor 10%)."""
import gzip, json, sys
D = sys.argv[1]
def facts(cik): return json.load(gzip.open(f"{D}/CIK{cik:010d}.json.gz"))['facts']
def val(f, ns, tag, end, start=None, form=None):
    rows = f[ns][tag]['units']
    rows = rows.get('USD') or rows.get('shares')
    c = [r for r in rows if r['end'] == end and r.get('start') == start and (form is None or r['form'] == form)]
    return c[-1]['val'] / (1e6 if ns == 'us-gaap' else 1)
R = 0.10
def epv(ebita, tax, dep, maint, debt, cash, sh):
    oe = ebita*(1-tax) + dep - maint
    return (oe/R - debt + cash)/sh

print("== SMPL, CIK 1702744, price 12.58 USD (Nasdaq last sale 27.11.2026) ==")
f = facts(1702744)
rev26 = val(f,'us-gaap','RevenueFromContractWithCustomerExcludingAssessedTax','2026-08-29','2025-08-31')
rev25 = val(f,'us-gaap','RevenueFromContractWithCustomerExcludingAssessedTax','2025-08-30','2024-09-01')
sh = val(f,'dei','EntityCommonStockSharesOutstanding','2026-10-22')/1e6
cash = val(f,'us-gaap','CashAndCashEquivalentsAtCarryingValue','2026-08-29')
sbc = val(f,'us-gaap','ShareBasedCompensation','2026-08-29','2025-08-31')
print(f"  FY2026 revenue {rev26:,.1f} [XBRL 10-K 27.10.2026]; FY2025 {rev25:,.1f}; shares {sh:.3f}m [dei 22.10.2026]; cash {cash:.1f}; SBC {sbc:.1f}")
debt = 350.0; dep = 8.4; maint = 17.5   # first reader's printout: term loan principal [REL4Q], dep, FY27 capex guide mid
price = 12.58
cases = {
 "first reader base: FY26 rev x 16.65%, tax 25%, cash not counted": epv(rev26*0.1665,0.25,dep,maint,debt,0,sh),
 "generous: + all cash counted": epv(rev26*0.1665,0.25,dep,maint,debt,cash,sh),
 "more generous: FY25 rev x best margin 18.8%, tax 21%, all cash": epv(rev25*0.188,0.21,dep,maint,debt,cash,sh),
 "stricter: base less SBC": epv(rev26*0.1665,0.25,dep,maint+sbc,debt,0,sh),
}
for k,v in cases.items():
    for m in (0.60,0.50):
        print(f"  {k}: value {v:.2f}; max price at {m:.0%} margin {v*(1-m):.2f}; price/max {price/(v*(1-m)):.2f}")

print("== MOH, CIK 1179929, price 202.76 USD (Nasdaq last sale 27.11.2026) ==")
f = facts(1179929)
fy25 = val(f,'us-gaap','Revenues','2025-12-31','2025-01-01')
ytd26 = val(f,'us-gaap','Revenues','2026-09-30','2026-01-01')
sh = val(f,'dei','EntityCommonStockSharesOutstanding','2026-10-16')/1e6
ltd = val(f,'us-gaap','LongTermDebtNoncurrent','2026-09-30')
print(f"  FY2025 revenue {fy25:,.0f}; 9M2026 {ytd26:,.0f}; shares {sh:.1f}m [dei 16.10.2026]; LT debt {ltd:,.0f} [XBRL 10-Q 22.10.2026]")
rev_ttm = 44127.0  # first reader TTM (FY25 - 9M25 + 9M26); 9M25 not re-pulled
fl = 179.0; parent = 608.0; dep = 70.0; maint = 93.0   # first reader printout [REL3Q]
price = 202.76
cases = {
 "first reader base: TTM rev x 4.48%, tax 25.5%, parent cash only": epv(rev_ttm*0.0448,0.255,dep,maint,ltd+fl,parent,sh),
 "generous: margin 5.0%, tax 21%, + 2,000m of subsidiary capital treated as excess": epv(rev_ttm*0.05,0.21,dep,maint,ltd+fl,parent+2000,sh),
 "very generous: FY25 rev x 2018-20 best 6.31%, tax 21%, +2,000m": epv(fy25*0.0631,0.21,dep,maint,ltd+fl,parent+2000,sh),
}
for k,v in cases.items():
    for m in (0.55,0.45):
        print(f"  {k}: value {v:.2f}; max price at {m:.0%} margin {v*(1-m):.2f}; price/max {price/(v*(1-m)):.2f}")
