"""Triage read, scan of 28.11.2026: Palram Industries (1990) Ltd, TASE security 644013.

Thirty-minute read and two-hour record (framework.md section (c) stage 3; valuation per (d) d1-d11;
Israeli setting per (h)). Run from the repository root:
    python3 -I research/scan_20261128/triage/calc/il_644013.py > research/scan_20261128/triage/calc/il_644013.txt

Price: ILS 36.00 on 27.11.2026 (Bizportal last price, from the scan's batch file). Hurdle r = 10% for ILS
(10-year government bond 0537 gross yield 4.19% on 27.11.2026, Bizportal; r = max(10%, y + 3 points)).

Sources of the DATA block (all copied by code from saved downloads, none typed by hand):
  * id, name, price, date, market value: scan batch file read_batches_il.json (screen row, Bizportal 27.11.2026)
  * shares registered for trading, equity: Bizportal generalview 644013 (28.11.2026)
  * vendor_annual_ils_m: stockanalysis.com TLV:PLRM income statement, balance sheet, cash flow pages
    (vendor, ILS millions, FY2021-FY2025 and trailing twelve months to 30.09.2026), read 28.11.2026
  * filing_ebit_ils_m: Palram periodic report 2025 (board report, operating profit row, ILS millions),
    read as the digital text of the filing on financialreports.eu (filed 26.03.2026)
  * filing_bs_q3_2026_k: Palram interim report at 30.09.2026 (consolidated balance sheet, ILS thousands),
    digital text on financialreports.eu (filed 26.11.2026)
  * vendor_5q_k: Bizportal reports tab, five quarters (scan file il_reports_5q.csv)
Units: ILS millions in the arithmetic unless a name ends in _k (thousands).
"""
from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
from lib import charter_valuation as cv  # noqa: E402

# BEGIN DATA (generated from saved downloads by tools/triage/gen_il_644013.py; do not edit by hand)
DATA = json.loads(r'''{
 "id": "644013",
 "name": "פלרם",
 "price_ils": 36.0,
 "price_date": "2026-11-27",
 "mcap_k_bizportal": 926118.0,
 "shares_bizportal": 25725487.0,
 "equity_k_bizportal": 1256279.0,
 "vendor_annual_ils_m": {
  "rev": {
   "TTM": 1583.0,
   "FY 2025": 1726.0,
   "FY 2024": 1868.0,
   "FY 2023": 1718.0,
   "FY 2022": 1812.0,
   "FY 2021": 1817.0
  },
  "ebit": {
   "TTM": 167.55,
   "FY 2025": 226.68,
   "FY 2024": 304.04,
   "FY 2023": 203.19,
   "FY 2022": 154.84,
   "FY 2021": 304.82
  },
  "other_opex_ttm": {
   "TTM": -14.18,
   "FY 2025": null,
   "FY 2024": null,
   "FY 2023": null,
   "FY 2022": null,
   "FY 2021": null
  },
  "pretax": {
   "TTM": 155.5,
   "FY 2025": 225.05,
   "FY 2024": 303.83,
   "FY 2023": 211.64,
   "FY 2022": 193.56,
   "FY 2021": 257.53
  },
  "tax": {
   "TTM": 30.08,
   "FY 2025": 39.37,
   "FY 2024": 54.19,
   "FY 2023": 35.94,
   "FY 2022": 34.08,
   "FY 2021": 48.48
  },
  "minority_ni": {
   "TTM": -11.57,
   "FY 2025": -9.4,
   "FY 2024": -17.96,
   "FY 2023": -11.36,
   "FY 2022": -5.05,
   "FY 2021": -20.69
  },
  "ni": {
   "TTM": 113.86,
   "FY 2025": 176.28,
   "FY 2024": 231.69,
   "FY 2023": 164.34,
   "FY 2022": 154.43,
   "FY 2021": 188.36
  },
  "eps": {
   "TTM": 4.42,
   "FY 2025": 6.85,
   "FY 2024": 9.01,
   "FY 2023": 6.39,
   "FY 2022": 6.0,
   "FY 2021": 7.32
  },
  "dep_ex_rou": {
   "TTM": 39.6,
   "FY 2025": 43.15,
   "FY 2024": 36.08,
   "FY 2023": 32.54,
   "FY 2022": 34.42,
   "FY 2021": 28.63
  },
  "da_total_cf": {
   "TTM": 70.77,
   "FY 2025": 74.33,
   "FY 2024": 64.69,
   "FY 2023": 59.75,
   "FY 2022": 60.59,
   "FY 2021": 52.17
  },
  "ocf": {
   "TTM": 179.55,
   "FY 2025": 273.2,
   "FY 2024": 220.06,
   "FY 2023": 313.42,
   "FY 2022": 31.92,
   "FY 2021": 168.91
  },
  "capex": {
   "TTM": -44.23,
   "FY 2025": -45.5,
   "FY 2024": -31.76,
   "FY 2023": -26.47,
   "FY 2022": -41.73,
   "FY 2021": -52.96
  },
  "lease_paid": {
   "TTM": -27.13,
   "FY 2025": -26.4,
   "FY 2024": -26.2,
   "FY 2023": -26.06,
   "FY 2022": -24.39,
   "FY 2021": -21.46
  },
  "acquisitions": {
   "TTM": -12.91,
   "FY 2025": -54.19,
   "FY 2024": -87.28,
   "FY 2023": -24.16,
   "FY 2022": -35.36,
   "FY 2021": null
  },
  "dividends_paid": {
   "TTM": -90.0,
   "FY 2025": -100.0,
   "FY 2024": -90.0,
   "FY 2023": -40.0,
   "FY 2022": -70.0,
   "FY 2021": -60.0
  },
  "receivables": {
   "TTM": 354.14,
   "FY 2025": 294.83,
   "FY 2024": 354.45,
   "FY 2023": 289.65,
   "FY 2022": 308.06,
   "FY 2021": 327.84
  },
  "inventory": {
   "TTM": 489.68,
   "FY 2025": 514.29,
   "FY 2024": 563.52,
   "FY 2023": 498.92,
   "FY 2022": 547.53,
   "FY 2021": 506.3
  },
  "payables": {
   "TTM": 152.97,
   "FY 2025": 142.8,
   "FY 2024": 195.89,
   "FY 2023": 174.61,
   "FY 2022": 124.71,
   "FY 2021": 257.38
  },
  "accrued": {
   "TTM": null,
   "FY 2025": 60.82,
   "FY 2024": 56.76,
   "FY 2023": 53.12,
   "FY 2022": 47.56,
   "FY 2021": 50.5
  },
  "ppe_incl_rou": {
   "TTM": 487.64,
   "FY 2025": 499.29,
   "FY 2024": 499.81,
   "FY 2023": 406.55,
   "FY 2022": 415.94,
   "FY 2021": 421.59
  },
  "goodwill": {
   "TTM": 160.75,
   "FY 2025": 136.65,
   "FY 2024": 81.02,
   "FY 2023": 54.92,
   "FY 2022": 46.04,
   "FY 2021": 24.58
  },
  "intang": {
   "TTM": 47.91,
   "FY 2025": 56.17,
   "FY 2024": 59.65,
   "FY 2023": 36.74,
   "FY 2022": 28.21,
   "FY 2021": 1.26
  },
  "cash_sti": {
   "TTM": 370.86,
   "FY 2025": 409.69,
   "FY 2024": 360.2,
   "FY 2023": 370.32,
   "FY 2022": 237.15,
   "FY 2021": 317.12
  },
  "leases_cur": {
   "TTM": 25.22,
   "FY 2025": 25.32,
   "FY 2024": 23.15,
   "FY 2023": 23.05,
   "FY 2022": 23.25,
   "FY 2021": 22.18
  },
  "leases_lt": {
   "TTM": 208.77,
   "FY 2025": 217.4,
   "FY 2024": 218.37,
   "FY 2023": 127.39,
   "FY 2022": 133.61,
   "FY 2021": 138.99
  },
  "equity_common": {
   "TTM": 1256.0,
   "FY 2025": 1287.0,
   "FY 2024": 1268.0,
   "FY 2023": 1131.0,
   "FY 2022": 983.34,
   "FY 2021": 874.26
  },
  "nci_book": {
   "TTM": 134.27,
   "FY 2025": 131.6,
   "FY 2024": 138.85,
   "FY 2023": 126.13,
   "FY 2022": 114.5,
   "FY 2021": 115.68
  }
 },
 "filing_ebit_ils_m": {
  "FY 2023": 212.0,
  "FY 2024": 305.0,
  "FY 2025": 227.0
 },
 "filing_bs_q3_2026_k": {
  "מזומנים ושווי מזומנים": 272171.0,
  "השקעות לזמן קצר": 98688.0,
  "לקוחות, נטו": 289825.0,
  "מלאי": 489677.0,
  "סה\"כ נכסים שוטפים": 1217900.0,
  "רכוש קבוע, נטו": 268615.0,
  "נכסי זכות שימוש, נטו": 219023.0,
  "מוניטין": 160748.0,
  "נכסים בלתי מוחשיים, נטו": 47910.0,
  "סה\"כ נכסים": 1941801.0,
  "אשראי מתאגידים בנקאיים": 198.0,
  "התחייבויות לספקים ולנותני שירותים": 152970.0,
  "זכאים ויתרות זכות": 84944.0,
  "התחייבות בגין תמורה מותנית": 206.0,
  "חלות שוטפת על התחייבות בגין חכירה": 25215.0,
  "סה\"כ התחייבויות שוטפות": 281521.0,
  "התחייבויות בשל הטבות לעובדים ודמי הסתגלות": 4362.0,
  "התחייבות לרכישת מניות של חברת בת": 27250.0,
  "התחייבות בגין חכירה": 208774.0,
  "סה\"כ התחייבויות לא שוטפות": 269727.0,
  "התחייבות בגין תמורה מותנית (לא שוטפת)": 774.0
 },
 "vendor_5q_k": [
  {
   "period": "Q3/2026",
   "rev": "392939.0",
   "oi": "27899.0",
   "ni_owners": "14538.0",
   "ni_minority": "3509.0",
   "cfo": "34372.0",
   "equity": "1256279.0",
   "minority_eq": "134274.0",
   "cash": ""
  },
  {
   "period": "Q2/2026",
   "rev": "408177.0",
   "oi": "49875.0",
   "ni_owners": "32359.0",
   "ni_minority": "3594.0",
   "cfo": "55447.0",
   "equity": "1225925.0",
   "minority_eq": "129341.0",
   "cash": "243979.0"
  },
  {
   "period": "Q1/2026",
   "rev": "402235.0",
   "oi": "49471.0",
   "ni_owners": "37737.0",
   "ni_minority": "2396.0",
   "cfo": "23681.0",
   "equity": "1227063.0",
   "minority_eq": "128710.0",
   "cash": "305256.0"
  },
  {
   "period": "Q4/2025",
   "rev": "379509.0",
   "oi": "40750.0",
   "ni_owners": "29224.0",
   "ni_minority": "2071.0",
   "cfo": "58148.0",
   "equity": "1287334.0",
   "minority_eq": "131595.0",
   "cash": "301501.0"
  },
  {
   "period": "Q3/2025",
   "rev": "433778.0",
   "oi": "53726.0",
   "ni_owners": "41851.0",
   "ni_minority": "2747.0",
   "cfo": "66065.0",
   "equity": "1275706.0",
   "minority_eq": "133546.0",
   "cash": "258478.0"
  }
 ]
}''')
# END DATA

R = cv.hurdle(0.0419)            # ILS 10-year 4.19% on 27.11.2026 -> r = 10%
Y = ['FY 2021', 'FY 2022', 'FY 2023', 'FY 2024', 'FY 2025']
V = DATA['vendor_annual_ils_m']
F = DATA['filing_ebit_ils_m']
BS = DATA['filing_bs_q3_2026_k']
P = DATA['price_ils']
SH_M = DATA['shares_bizportal'] / 1e6


def v(k, y):
    return V[k][y]


def p(label, x, fmt='{:,.2f}'):
    print(f'  {label:<66} ' + (fmt.format(x) if isinstance(x, (int, float)) and not isinstance(x, bool) else str(x)))


print(f"== {DATA['name']} (TASE {DATA['id']}), price ILS {P:.2f} on {DATA['price_date']}; r = {R:.0%} (ILS)")
print('\n-- 1. Consistency checks')
mcap = P * SH_M
p('market value from price x shares (ILS m)', mcap)
p('market value on Bizportal (ILS m)', DATA['mcap_k_bizportal'] / 1e3)
p('difference', mcap / (DATA['mcap_k_bizportal'] / 1e3) - 1, '{:+.3%}')
for y in ('FY 2023', 'FY 2024', 'FY 2025'):
    p(f'EBIT {y}: filing vs vendor (ILS m)', f"{F[y]:.0f} vs {v('ebit', y):.2f}  ({v('ebit', y) / F[y] - 1:+.1%})")
q = DATA['vendor_5q_k']
ttm = [r for r in q if r['period'] in ('Q4/2025', 'Q1/2026', 'Q2/2026', 'Q3/2026')]
assert len(ttm) == 4
rev_ttm_q = sum(float(r['rev']) for r in ttm) / 1e3
oi_ttm_q = sum(float(r['oi']) for r in ttm) / 1e3
p('TTM revenue: Bizportal quarters vs stockanalysis TTM', f"{rev_ttm_q:,.1f} vs {v('rev', 'TTM'):,.1f}")
p('TTM operating profit: Bizportal quarters vs stockanalysis', f"{oi_ttm_q:,.1f} vs {v('ebit', 'TTM'):,.1f}")
p('equity to owners 30.09.2026: Bizportal vs vendor (ILS m)', f"{DATA['equity_k_bizportal'] / 1e3:,.1f} vs {v('equity_common', 'TTM'):,.1f}")

print('\n-- 2. The record, FY2021-FY2025 (EBIT: filing for 2023-25, vendor for 2021-22) and TTM to 30.09.2026')
ebit = {y: (F[y] if y in F else v('ebit', y)) for y in Y}
rev = {y: v('rev', y) for y in Y}
tc = {y: v('receivables', y) + v('inventory', y) - v('payables', y) - (v('accrued', y) or 0.0) + v('ppe_incl_rou', y) for y in Y}
rotc = {y: ebit[y] / tc[y] for y in Y}
avg_ppe_to_rev = statistics.mean(v('ppe_incl_rou', y) / rev[y] for y in Y)
print(f"  {'year':<9}{'rev':>8}{'EBIT':>8}{'margin':>8}{'NI':>8}{'OCF':>8}{'capex':>7}{'lease':>7}{'D&A':>7}{'OE d1':>8}{'OCF/NI':>7}{'ROTC':>7}{'EPS':>6}")
oe = {}
for i, y in enumerate(Y):
    drev = rev[y] - rev[Y[i - 1]] if i else 0.0
    capex_eq = -v('capex', y) - v('lease_paid', y)          # capex plus lease principal (IFRS 16 rent)
    dep_all = v('da_total_cf', y)                            # depreciation incl. right-of-use (lib convention)
    maint = cv.maintenance_capex(capex_eq, dep_all, avg_ppe_to_rev, drev)
    oe[y] = cv.owner_earnings(v('ni', y), dep_all, 0.0, 0.0, maint)   # no share-based payment line found
    print(f"  {y:<9}{rev[y]:>8,.0f}{ebit[y]:>8,.1f}{ebit[y] / rev[y]:>8.1%}{v('ni', y):>8,.1f}{v('ocf', y):>8,.1f}"
          f"{-v('capex', y):>7,.1f}{-v('lease_paid', y):>7,.1f}{dep_all:>7,.1f}{oe[y]:>8,.1f}{v('ocf', y) / v('ni', y):>7.2f}"
          f"{rotc[y]:>7.1%}{v('eps', y):>6.2f}")
ebit_ttm_adj = v('ebit', 'TTM') + v('other_opex_ttm', 'TTM')   # remove the 14.2m one-off income (revaluation of
                                                                  # liabilities to buy subsidiary shares / contingent consideration)
p('TTM revenue / EBIT reported / EBIT less one-off income', f"{v('rev', 'TTM'):,.0f} / {v('ebit', 'TTM'):,.1f} / {ebit_ttm_adj:,.1f}")
p('TTM margin after removing the one-off', ebit_ttm_adj / v('rev', 'TTM'), '{:.1%}')
ocf_c = sum(v('ocf', y) for y in Y) / sum(v('ni', y) for y in Y)
fcf_c = sum(v('ocf', y) + v('capex', y) + v('lease_paid', y) for y in Y) / sum(v('ni', y) for y in Y)
p('cash conversion FY21-25: sum OCF / sum NI', ocf_c, '{:.2f}')
p('cash conversion FY21-25: sum (OCF - capex - lease principal) / sum NI', fcf_c, '{:.2f}')
p('acquisitions paid FY21-25 (ILS m)', -sum(v('acquisitions', y) or 0.0 for y in Y))
p('dividends paid FY21-25 (ILS m) / sum NI', f"{-sum(v('dividends_paid', y) for y in Y):,.0f} / {sum(v('ni', y) for y in Y):,.0f}")
eps_cagr = (v('eps', 'FY 2025') / v('eps', 'FY 2021')) ** (1 / 4) - 1
rev_cagr = (rev['FY 2025'] / rev['FY 2021']) ** (1 / 4) - 1
p('EPS growth a year FY2021-25 (shares unchanged)', eps_cagr, '{:+.1%}')
p('revenue growth a year FY2021-25', rev_cagr, '{:+.1%}')
p('median ROTC (pre-tax EBIT / NWC + PP&E incl. right-of-use)', statistics.median(rotc.values()), '{:.1%}')
p('lowest ROTC in window', min(rotc.values()), '{:.1%}')
tb = cv.tangible_book(BS['סה"כ נכסים'] - BS['סה"כ התחייבויות שוטפות'] - BS['סה"כ התחייבויות לא שוטפות'] - v('nci_book', 'TTM') * 1e3,
                      BS['מוניטין'], BS['נכסים בלתי מוחשיים, נטו']) / 1e3
p('tangible book to owners 30.09.2026 (ILS m) / per share', f'{tb:,.1f} / {tb / SH_M:,.2f}')

print('\n-- 3. Normalised EBIT (d2), window FY2021-FY2025 (five years: cycle_window_short)')
ne = cv.normalised_ebit(v('rev', 'TTM'), [ebit[y] for y in Y], [rev[y] for y in Y])
p('margins', ', '.join(f'{m:.1%}' for m in ne.detail['margins']))
p('m_norm (median)', ne.m_norm, '{:.2%}')
p('cyclical by the d2 test', ne.cyclical)
p('EBIT_norm (ILS m)', ne.ebit_norm)
p('latest year vs norm: TTM adj. EBIT / EBIT_norm', ebit_ttm_adj / ne.ebit_norm, '{:.2f}')
tax_eff = sum(v('tax', y) for y in Y) / sum(v('pretax', y) for y in Y)
p('effective tax FY21-25 (vendor)', tax_eff, '{:.1%}')

print('\n-- 4. Equity bridge at 30.09.2026 (d3; filing balance sheet, ILS m)')
cash = (BS['מזומנים ושווי מזומנים'] + BS['השקעות לזמן קצר']) / 1e3
opcost = (v('rev', 'TTM') - v('ebit', 'TTM'))
exc = cv.excess_cash(cash, opcost)
debt = BS['אשראי מתאגידים בנקאיים'] / 1e3
leases = (BS['חלות שוטפת על התחייבות בגין חכירה'] + BS['התחייבות בגין חכירה']) / 1e3
acq_liab = (BS['התחייבות לרכישת מניות של חברת בת'] + BS['התחייבות בגין תמורה מותנית'] + BS['התחייבות בגין תמורה מותנית (לא שוטפת)']) / 1e3
pension = BS['התחייבויות בשל הטבות לעובדים ודמי הסתגלות'] / 1e3
nci_share = sum(-v('minority_ni', y) for y in Y) / sum(v('ni', y) - v('minority_ni', y) for y in Y)
p('cash + short-term investments', cash)
p('excess cash (above two months of operating costs)', exc)
p('bank credit', debt)
p('lease liabilities (ILS 108m of them to the controlling kibbutz at 31.12.2025)', leases)
p('liabilities to buy subsidiary shares + contingent consideration', acq_liab)
p('employee benefit liabilities', pension)
p('minorities share of group net profit FY21-25 (Covestro 20% of Palram-Platov etc.)', nci_share, '{:.1%}')
p('NCI at book (vendor)', v('nci_book', 'TTM'))


def equity_value(ebit_n, tax, g=None, roiic=None):
    dep_all = v('da_total_cf', 'FY 2025')
    oe_u = cv.unlevered_owner_earnings(ebit_n, 0.0, tax, dep_all, dep_all)   # maintenance = depreciation (no growth)
    ops = cv.epv_operations(oe_u, R) if g is None else cv.dcf_operations(oe_u, R, g, roiic).operations_value
    nci = max(v('nci_book', 'TTM'), nci_share * ops)
    eq = cv.equity_bridge(ops, exc, 0.0, debt + acq_liab, leases, pension, nci)
    return oe_u, ops, nci, eq


print('\n-- 5. Values (ILS per share; shares from Bizportal)')
cases = {}
oe_b, ops_b, nci_b, eq_b = equity_value(ne.ebit_norm, tax_eff)
cases['EPV base: EBIT_norm, effective tax'] = eq_b / SH_M
oe_l, ops_l, _, eq_l = equity_value(ebit_ttm_adj, 0.23)
cases['EPV low: TTM EBIT less one-off, 23% tax'] = eq_l / SH_M
mean_ebit = statistics.mean(ebit.values())
_, _, _, eq_h = equity_value(mean_ebit, tax_eff)
cases['EPV high: mean EBIT FY21-25, effective tax'] = eq_h / SH_M
g1 = cv.growth_cap(eps_cagr, None, None)
roiic = statistics.median(rotc.values()) * (1 - tax_eff)
_, ops_d, _, eq_d = equity_value(ne.ebit_norm, tax_eff, g1, roiic if g1 > 0 else None)
cases[f'DCF (d4): g1 = {g1:+.1%} (EPS record), gT 2.5%'] = eq_d / SH_M
for k, x in cases.items():
    p(k, f'{x:,.2f}   price/value {P / x:.2f}')
p('unlevered owner earnings at EBIT_norm (ILS m)', oe_b)
p('EPV operations (ILS m) / NCI deducted', f'{ops_b:,.1f} / {nci_b:,.1f}')
spread = max(cases.values()) / min(cases.values()) - 1
p('spread between highest and lowest case', spread, '{:.0%}')
p('EPV base vs DCF', cases['EPV base: EBIT_norm, effective tax'] / cases[f'DCF (d4): g1 = {g1:+.1%} (EPS record), gT 2.5%'] - 1, '{:+.0%}')
ncav = cv.ncav(BS['סה"כ נכסים שוטפים'], BS['סה"כ התחייבויות שוטפות'] + BS['סה"כ התחייבויות לא שוטפות']) / 1e3
p('NCAV 30.09.2026 (ILS m) / per share (before NCI)', f'{ncav:,.1f} / {ncav / SH_M:,.2f}')

base = cases['EPV base: EBIT_norm, effective tax']
low = cases['EPV low: TTM EBIT less one-off, 23% tax']
high = cases['EPV high: mean EBIT FY21-25, effective tax']
print('\n-- 6. Tier, margin, the line (d11) and implied growth (d8)')
med = statistics.median(rotc.values())
net_debt_x = (debt + leases + acq_liab - cash) / ne.ebit_norm
p('median ROTC / lowest / net debt incl. leases to EBIT_norm', f'{med:.1%} / {min(rotc.values()):.1%} / {net_debt_x:.2f}x')
tier = 'B'   # A needs ten years and a shown moat; window is five years, median ROTC in the 12-20% band
mr = cv.required_margin(tier, ['cycle_window_short'])
line = base * mr.buy_fraction
p(f'tier {tier}: margin {mr.base_margin:.0%} + data {mr.data_addition:.0%} = {mr.total_margin:.0%}; buy fraction', mr.buy_fraction, '{:.0%}')
p('highest price that leaves the margin on base (ILS)', line)
p('price / that line', P / line, '{:.2f}')
mrD = cv.required_margin('D', ['cycle_window_short'], underlying_tier='B')
p('if Tier D (B franchise, cure of Canopia/4U): margin / line', f'{mrD.total_margin:.0%} / {base * mrD.buy_fraction:,.2f}')
ev_ops = mcap + debt + acq_liab + leases + pension + nci_b - exc
ig = cv.implied_growth(ev_ops, oe_b, R, roiic)
p('EV of operations at the price (ILS m)', ev_ops)
p('implied ten-year growth of owner earnings at EBIT_norm (d8)', ig, '{:+.1%}')
ig_ttm = cv.implied_growth(ev_ops, oe_l, R, roiic)
p('implied growth from TTM-adjusted owner earnings', ig_ttm, '{:+.1%}')
pt = cv.pretax_multiple(ev_ops, ne.ebit_norm)
p('EV / EBIT_norm (d5)', pt['ev_to_ebit_norm'], '{:.1f}x')
p('P/E on TTM NI to owners / on mean FY21-25 NI', f"{mcap / v('ni', 'TTM'):.1f} / {mcap / statistics.mean(v('ni', y) for y in Y):.1f}")
print('\n-- 7. Summary')
print(json.dumps({'low': round(low, 2), 'base': round(base, 2), 'high': round(high, 2), 'tier': tier,
                  'required_margin': mr.total_margin, 'line': round(line, 2), 'price_to_base': round(P / base, 3),
                  'implied_growth': round(ig, 4)}))
