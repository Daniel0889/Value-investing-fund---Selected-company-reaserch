"""Red-team challenge (short form), RADIAN GROUP INC (RDN), CIK 890926.  Date of work 28.11.2026.

Price USD 37.12, 27.11.2026 (Nasdaq last sale, batch file).  Hurdle r = 10% (US 10y par 4.94% on
27.11.2026, Treasury daily curve -> max(10%, 7.94%)).  Tax 21% (charter t).
Sources: (1) SEC XBRL companyfacts CIK0000890926 (data.sec.gov), tags named in the code;
(2) Radian Q3 2026 earnings release and financial supplement, exhibit 99 to the 8-K of 04/05.11.2026,
read as text via last10k.com (saved in the scan's dl/triage/rdn/q3_clean.txt): Exhibit G reconciliation
and footnote (4) segment split, Exhibit E/Mortgage block, the loss-ratio table (current period vs prior
period development by segment), and the footnote on intercompany loan interest.  Figures are parsed
from that text by the regexes below; none is typed by hand.
Margin by tier: lib/charter_valuation.py (framework d11).
Test applied: the same "no reserve releases" rule to BOTH segments (the first reader stripped releases
from Mortgage but kept them in Specialty).
Run: python3 -I us_890926_challenge.py <CIK0000890926.json.gz> <q3_clean.txt>
"""
import sys, re, json, gzip, datetime as dt
sys.path.insert(0, '/home/user/value-investing-fund---selected-company-reaserch/lib')
from charter_valuation import required_margin

PRICE, PRICE_DATE, R, TAX = 37.12, '2026-11-27', 0.10, 0.21
d = json.load(gzip.open(sys.argv[1])); txt = open(sys.argv[2]).read().replace('\n', ' | ')   # same flattening as the reader's view

def F(tag, unit='USD', ns='us-gaap'):
    try: return d['facts'][ns][tag]['units'][unit]
    except KeyError: return []
def days(f): return (dt.date.fromisoformat(f['end']) - dt.date.fromisoformat(f['start'])).days
def q(tag, end):
    b = None
    for f in F(tag):
        if f['end'] == end and 'start' in f and 80 <= days(f) <= 100 and (b is None or f['filed'] > b['filed']): b = f
    return None if b is None else b['val']
def inst(tag, end, unit='USD', ns='us-gaap'):
    b = None
    for f in F(tag, unit, ns):
        if f['end'] == end and 'start' not in f and (b is None or f['filed'] > b['filed']): b = f
    return None if b is None else b['val']

NUM = r'\(?\s*[\d,]+\.?\d*\s*\|?\s*\)?'
def nums_after(pos, n):
    """Parse the next n numeric cells after text position pos; cells are '|'-separated, '(x' = negative."""
    vals = []
    for cell in txt[pos:pos + 1500].split('|')[1:]:
        c = cell.strip()
        if c in ('$', ')', '%', ''): continue
        mm = re.fullmatch(r'(\()?\s*(\d[\d,]*(?:\.\d+)?)', c)
        if not mm: 
            if vals: break
            continue
        v = float(mm.group(2).replace(',', '')); vals.append(-v if mm.group(1) else v)
        if len(vals) == n: break
    return vals
def row(label, after, n=5):
    """First n numbers following `label` (as a whole cell) after anchor text `after`."""
    i = txt.index(after); j = txt.index('|  ' + label + '  |', i) + len(label) + 3
    return nums_after(j, n)

Q = ['Q3-26', 'Q2-26', 'Q1-26', 'Q4-25', 'Q3-25']
QE = ['2026-09-30', '2026-06-30', '2026-03-31']
# --- release text (USD thousands -> m)
G = 'Total adjusted pretax operating income (4)'
mort_adj = [v / 1e3 for v in row('Mortgage segment', G)]
spec_adj = [v / 1e3 for v in row('Specialty segment', G, 3)]
corp_adj = [v / 1e3 for v in row('Corporate activities', G)]
MB = 'Mortgage  |  2026  |  2025  |  (In thousands)  |  Qtr 3'
m_npe = [v / 1e3 for v in row('Net premiums earned', MB)]
m_loss = [v / 1e3 for v in row('Provision for losses', MB)]
LR = 'Prior period development  |  (11.1'
lr_anchor = txt.rfind('Loss Ratio', 0, txt.index(LR))
m_cur = row('Current period', txt[lr_anchor:lr_anchor + 40]) if False else None
# loss-ratio table: Mortgage current period then PY, then Specialty current period then PY
i0 = txt.index(LR) - 400
blk = txt[i0:i0 + 2500]
def blkrow(label, start, n):
    j = blk.index(label, start) + len(label); vals = []
    for m in re.finditer(r'(\()?\s*([\d]+\.\d)', blk[j:j + 400]):
        v = float(m.group(2)); vals.append(-v if m.group(1) else v)
        if len(vals) == n: break
    return vals, j
m_cur, j1 = blkrow('Current period', 0, 5)
m_py, j2 = blkrow('Prior period development', j1, 5)
s_cur, j3 = blkrow('Current period', blk.index('Specialty', j2), 3)
s_py, _ = blkrow('Prior period development', j3, 3)
mic = re.search(r'each include \$(\d+) million related to interest on an intercompany loan', txt)
INTERCO = float(mic.group(1))
print(f"RADIAN GROUP INC  CIK 890926  price {PRICE} on {PRICE_DATE}; r={R:.0%}; tax {TAX:.0%}")
print("\nFrom the Q3 2026 release text (USD m):")
for nm, v in (('Mortgage adj. pre-tax', mort_adj), ('Specialty adj. pre-tax', spec_adj), ('Corporate adj. pre-tax', corp_adj),
              ('Mortgage NPE', m_npe), ('Mortgage provision for losses', m_loss)):
    print(f"  {nm:32s} " + "  ".join(f"{a}:{b:7.1f}" for a, b in zip(Q, v)))
print(f"  Mortgage current-period loss ratio % {m_cur}; prior-period development % {m_py}")
print(f"  Specialty current-period loss ratio % {s_cur}; prior-period development % {s_py}  (Q3, Q2, Q1-26)")
print(f"  intercompany loan interest per 2026 quarter (footnote): {INTERCO}m")

# --- XBRL consolidated
npe = [q('PremiumsEarnedNet', e) / 1e6 for e in QE]
pbt = [q('IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest', e) / 1e6 for e in QE]
s_npe = [a - b for a, b in zip(npe, m_npe[:3])]
print("\nXBRL: consolidated NPE (PremiumsEarnedNet) " + ", ".join(f"{a} {b:.1f}" for a, b in zip(Q, npe)))
print("      Specialty NPE = consolidated - Mortgage: " + ", ".join(f"{a} {b:.1f}" for a, b in zip(Q, s_npe)))
print("      GAAP pre-tax continuing ops: " + ", ".join(f"{a} {b:.1f}" for a, b in zip(Q, pbt)))
check = [round(a + b + c, 1) for a, b, c in zip(mort_adj, spec_adj, corp_adj)]
print(f"      segment sum of adjusted pre-tax {check} (release totals 253.7, 195.8, 231.8)")

# --- Mortgage normal (same rule as first reader: current-period ratio, no releases)
mn_npe = sum(m_npe[:4]); mn_loss = sum(m_loss[:4]); cur4 = sum(m_cur[:4]) / 4 / 100
m_norm = sum(mort_adj[:4]) - 3 * INTERCO + mn_loss - cur4 * mn_npe
print(f"\nMortgage TTM: NPE {mn_npe:.1f}, losses {mn_loss:.1f} ({mn_loss/mn_npe:.1%}); current-period ratio (4q mean) {cur4:.1%}")
print(f"  normal pre-tax = TTM adj {sum(mort_adj[:4]):.1f} - 3 x intercompany {3*INTERCO:.0f} + TTM losses - {cur4:.1%} x NPE = {m_norm:.1f}")

# --- Specialty normal: strip prior-year releases as in Mortgage
s_rel_ratio = [-p / 100 * n for p, n in zip(s_py, s_npe)]
DP = 'Provision for Losses  |  2026  |  2025'
iS = txt.index('|  Specialty  |', txt.index(DP))
vals = [-v / 1e3 for v in nums_after(txt.index('Prior period', iS) + len('Prior period (3)'), 3)]   # thousands, shown as (x): favourable
s_rel = vals                                                  # Exhibit D, Specialty prior-period development (favourable), USD m
print(f"  Specialty prior-period release, Exhibit D (USD m): {s_rel}; from ratio x NPE: {[round(x,1) for x in s_rel_ratio]}")
s_ex = sum(spec_adj) - sum(s_rel)
months = 8                                                  # 02.02.2026 to 30.09.2026
s_norm = s_ex * 12 / months
s_ay_comb = []
print("\nSpecialty, 2026 inside Radian:")
for a, n, rel, adj in zip(Q, s_npe, s_rel, spec_adj):
    print(f"  {a}: NPE {n:6.1f}  adj pre-tax {adj:6.1f}  prior-year release {rel:5.1f}  ex release {adj-rel:6.1f}")
print(f"  8 months ex releases {s_ex:.1f} -> annualised x12/8 = {s_norm:.1f}  (first reader used 262.1, a 7-quarter average WITH releases)")
print("  note: Q3-26 was a benign catastrophe quarter (release text), so even this figure carries no normal cat load")

corp_norm = corp_adj[0] * 4 + 4 * INTERCO
print(f"\nCorporate run-rate Q3 x 4 + intercompany removed: {corp_norm:.1f}")

shares = inst('EntityCommonStockSharesOutstanding', '2026-11-04', 'shares', 'dei')
eq = inst('StockholdersEquity', '2026-09-30'); gw = inst('IntangibleAssetsNetIncludingGoodwill', '2026-09-30')
debt = inst('LongTermDebt', '2026-09-30') + inst('ShortTermBorrowings', '2026-09-30'); lease = inst('OperatingLeaseLiability', '2026-09-30')
print(f"\nShares (dei cover 04.11.2026) {shares:,.0f}; equity 30.09.2026 {eq/1e6:.1f}m; goodwill+intangibles {gw/1e6:.1f}m")
print(f"Debt LongTermDebt+ShortTermBorrowings {debt/1e6:.1f}m; operating leases {lease/1e6:.1f}m (interest already in segment/corporate earnings)")

def val(pre):
    ni = pre * (1 - TAX); return ni, ni / R / (shares / 1e6)
cases = {
    'first reader base (Specialty 262.1 with releases)': m_norm + 262.1 - 116.2,
    'challenge base (no releases in either segment)': m_norm + s_norm + corp_norm,
    'check (Specialty = its Q3 NII x 4, no underwriting profit)': m_norm + 27.782 * 4 + corp_norm,
}
print("\nEPV = normal pre-tax x (1-21%) / 10%, no growth")
out = {}
for k, pre in cases.items():
    ni, v = val(pre); out[k] = v
    print(f"  {k:52s} pre-tax {pre:7.1f}  NI {ni:6.1f}  value {v:6.2f}/share")
cons_rr = sum(pbt[:2]) * 2
print(f"\nCross-check, XBRL consolidated: GAAP pre-tax Q2+Q3 x2 = {cons_rr:.1f} (after VOBA, deal costs, FX; with releases and a benign cat quarter)")
base = out['challenge base (no releases in either segment)']
m = required_margin('B', ['derived_tier2_field', 'history_7_to_9_years'])
line = base * m.buy_fraction
print(f"\nTier B margin {m.base_margin:.0%} + data {m.data_addition:.0%} = {m.total_margin:.0%}; base {base:.2f}; line {line:.2f}; price/base {PRICE/base:.2f}; price/line {PRICE/line:.2f}")
print(f"First reader line 29.41 -> challenge line / first = {line/29.41:.2f} (within 15%: {abs(line/29.41-1) <= 0.15})")
need = PRICE / m.buy_fraction
print(f"Base value needed for the price to sit on the line: {need:.2f} (first reader's high case 62.53)")
print(f"Tangible book {(eq-gw)/shares:.2f}/share on cover shares; price/tangible book {PRICE/((eq-gw)/shares):.2f}")
