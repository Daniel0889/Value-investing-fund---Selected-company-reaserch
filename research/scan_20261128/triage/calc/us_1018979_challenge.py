"""Red-team challenge (short form), AMERISAFE INC (AMSF), CIK 1018979.  Date of work 28.11.2026.

Price USD 18.23, 27.11.2026 (Nasdaq last sale, batch file).  Hurdle r = 10% (US 10y par 4.94% on
27.11.2026, Treasury daily curve -> max(10%, 7.94%)).
Source of every figure: SEC XBRL companyfacts CIK0001018979 (data.sec.gov), saved under the
scan's dl/us_companyfacts/.  Tags are named beside each figure.  Margin by tier: lib/charter_valuation.py
(framework d11).  Departure from screen_spec: no Schedule P or accident-year triangle is in XBRL
companyfacts; this script uses calendar-year current-accident-year and prior-year-development tags.
Run: python3 -I us_1018979_challenge.py <path to CIK0001018979.json.gz>
"""
import sys, json, gzip, statistics, datetime as dt
sys.path.insert(0, '/home/user/value-investing-fund---selected-company-reaserch/lib')
from charter_valuation import required_margin

PRICE, PRICE_DATE, R, TAX = 18.23, '2026-11-27', 0.10, 0.21
d = json.load(gzip.open(sys.argv[1]))
def F(tag, unit='USD', ns='us-gaap'):
    try: return d['facts'][ns][tag]['units'][unit]
    except KeyError: return []
def days(f): return (dt.date.fromisoformat(f['end']) - dt.date.fromisoformat(f['start'])).days
def annual(tag):
    o = {}
    for f in F(tag):
        if 'start' in f and 350 <= days(f) <= 380 and f.get('form', '').startswith('10-K'):
            y = int(f['end'][:4])
            if y not in o or f['filed'] > o[y][1]: o[y] = (f['val'], f['filed'])
    return {y: v[0] for y, v in sorted(o.items())}
def ytd(tag, end):
    b = None
    for f in F(tag):
        if f['end'] == end and 'start' in f and (b is None or days(f) > days(b) or (days(f) == days(b) and f['filed'] > b['filed'])): b = f
    return None if b is None else b['val']
def ttm(tag, end='2026-09-30', fy=2025):
    a, c, p = annual(tag).get(fy), ytd(tag, end), ytd(tag, str(int(end[:4]) - 1) + end[4:])
    return None if None in (a, c, p) else a + c - p
def inst(tag, end, unit='USD', ns='us-gaap'):
    b = None
    for f in F(tag, unit, ns):
        if f['end'] == end and 'start' not in f and (b is None or f['filed'] > b['filed']): b = f
    return None if b is None else b['val']

T = dict(prem='PremiumsEarnedNet', loss='PolicyholderBenefitsAndClaimsIncurredNet',
         cy='SupplementalInformationForPropertyCasualtyInsuranceUnderwritersCurrentYearClaimsAndClaimsAdjustmentExpense',
         py='SupplementalInformationForPropertyCasualtyInsuranceUnderwritersPriorYearClaimsAndClaimsAdjustmentExpense',
         nii='NetInvestmentIncome', rev='Revenues', exp='BenefitsLossesAndExpenses', pbt='IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest',
         rg='RealizedInvestmentGainsLosses', ni='NetIncomeLoss', pdiv='PolicyholderDividends')
A = {k: annual(t) for k, t in T.items()}
print(f"AMERISAFE INC  CIK 1018979  price {PRICE} on {PRICE_DATE}; r={R:.0%}; tax {TAX:.0%}")
print("\nAnnual record (USD m; XBRL tags: " + ", ".join(f"{k}={t}" for k, t in T.items()) + ")")
print(" year  prem   loss  CY_AY   PYdev  NII   UW_exp  combined AY_comb  PYdev/prem")
rows = []
for y in sorted(A['prem']):
    if y < 2016: continue
    p = A['prem'][y]; L = A['loss'].get(y); cy = A['cy'].get(y); py = A['py'].get(y); nii = A['nii'].get(y)
    exp, rv, rg = A['exp'].get(y), A['rev'].get(y), A['rg'].get(y, 0)
    if None in (L, cy, py, exp): print(f" {y} missing field(s)"); continue
    uw_other = exp - L                     # underwriting+other expenses incl. policyholder dividends (BenefitsLossesAndExpenses - losses)
    comb = exp / p; ay = (exp - py) / p     # py is negative for favourable development
    rows.append((y, p, comb, ay, py / p))
    print(f" {y} {p/1e6:6.1f} {L/1e6:6.1f} {cy/1e6:6.1f} {py/1e6:6.1f} {(nii or 0)/1e6:5.1f} {uw_other/1e6:6.1f}  {comb:6.1%}  {ay:6.1%}  {py/p:6.1%}")

prem = ttm(T['prem']); exp = ttm(T['exp']); py = ttm(T['py']); nii = ttm(T['nii']); ni = ttm(T['ni']); rg = ttm(T['rg']) or 0
pbt = ttm(T['pbt'])
print(f"\nTTM to 30.09.2026: premiums {prem/1e6:.1f}m, expenses {exp/1e6:.1f}m, PY development {py/1e6:.1f}m, NII {nii/1e6:.1f}m, realized/unrealized gains {rg/1e6:.1f}m, PBT {pbt/1e6:.1f}m, NI {ni/1e6:.1f}m")
comb_ttm = exp / prem; ay_ttm = (exp - py) / prem
print(f"TTM combined {comb_ttm:.1%}; accident-year combined (ex PY development) {ay_ttm:.1%}")

shares = inst('EntityCommonStockSharesOutstanding', '2026-10-16', 'shares', 'dei')
eq = inst('StockholdersEquity', '2026-09-30')
cash = inst('CashAndCashEquivalentsAtCarryingValue', '2026-09-30')
htm_bv, htm_fv = inst('HeldToMaturitySecurities', '2026-09-30'), inst('HeldToMaturitySecuritiesFairValue', '2026-09-30')
print(f"Shares (dei cover 16.10.2026) {shares:,.0f}; equity 30.09.2026 {eq/1e6:.1f}m = {eq/shares:.2f}/share; HTM fair-minus-book {(htm_fv-htm_bv)/1e6:.1f}m pre-tax")
print("Debt: no LongTermDebt / ShortTermBorrowings / OperatingLeaseLiability tag in the record at 30.09.2026 (checked below)")
for t in ('LongTermDebt', 'ShortTermBorrowings', 'OperatingLeaseLiability', 'FinanceLeaseLiability', 'SeniorNotes', 'NotesPayable'):
    print(f"  {t}: {inst(t, '2026-09-30')}")

# Normal combined ratio cases (calendar-year data only; no triangle):
recent = [r for r in rows if r[0] >= 2021]
ay_med_10 = statistics.median(r[3] for r in rows)
cases = {
  'low  (TTM accident-year combined, no future releases)': ay_ttm,
  'base (TTM AY combined less the TTM release rate halved: releases keep fading)': ay_ttm + 0.5 * py / prem,
  'mid  (TTM calendar combined: releases at TTM rate persist)': comb_ttm,
  'high (ten-year median calendar combined)': statistics.median(r[2] for r in rows),
}
print(f"\nTen-year median AY combined (initial picks) {ay_med_10:.1%}; 2021-25 median calendar combined {statistics.median(r[2] for r in recent):.1%}")
print("\nEPV = (TTM premiums x (1 - normal combined) + TTM NII) x (1 - tax) / r ; no growth (per-share record negative); gains excluded")
vals = {}
for k, c in cases.items():
    pre = prem * (1 - c) + nii; nin = pre * (1 - TAX); v = nin / R / shares; vals[k] = v
    print(f"  {k:78s} combined {c:6.1%}  pre-tax {pre/1e6:6.1f}m  NI {nin/1e6:5.1f}m  value {v:6.2f}/share")
base = vals['base (TTM AY combined less the TTM release rate halved: releases keep fading)']
m = required_margin('B', ['derived_tier2_field'])
print(f"\nTier B margin: {m.base_margin:.0%} + data {m.data_addition:.0%} = {m.total_margin:.0%}  (derived normal ratio)")
print(f"Base {base:.2f}; line = base x {m.buy_fraction:.2f} = {base*m.buy_fraction:.2f}; price/base {PRICE/base:.2f}")
first_line = 9.05
print(f"First reader's line 9.05: my line / theirs = {base*m.buy_fraction/first_line:.2f}  (within 15%: {abs(base*m.buy_fraction/first_line-1)<=0.15})")
print(f"Tangible book cross-check {eq/shares:.2f}/share; price/book {PRICE/(eq/shares):.2f}")
print(f"Market cap {PRICE*shares/1e6:.1f}m")
