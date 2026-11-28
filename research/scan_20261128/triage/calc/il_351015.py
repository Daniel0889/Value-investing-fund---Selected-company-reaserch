"""Triage read, scan of 28.11.2026: Hod-Assaf Industries Ltd, TASE security 351015.

Thirty-minute read and two-hour record (framework.md section (c) stage 3; valuation per (d) d1-d11;
Israeli setting and control per (h) h2). Run from the repository root:
    python3 -I research/scan_20261128/triage/calc/il_351015.py > research/scan_20261128/triage/calc/il_351015.txt

Price: ILS 34.23 on 27.11.2026 (Bizportal last price, from the scan's batch file). Hurdle r = 10% for ILS
(10-year government bond 0537 gross yield 4.19% on 27.11.2026, Bizportal; r = max(10%, y + 3 points)).

Sources of the DATA block (copied by code from saved downloads by gen_il_351015.py, none typed by hand):
  * id, name, price, date, market value: scan batch file read_batches_il.json (screen row, Bizportal 27.11.2026)
  * shares registered for trading, market value, equity, 90-day turnover: Bizportal generalview 351015 (28.11.2026)
  * vendor_annual_ils_m: stockanalysis.com TLV income statement, balance sheet and cash flow pages for the
    company (vendor, ILS millions, FY2021-FY2025 and trailing twelve months to 30.06.2026), read 28.11.2026
  * filing_oi_k / filing_rev_k: Hod-Assaf periodic report for 2025, part A section 4.1 three-year table
    (operating profit and revenue, ILS thousands), digital text of the filing on financialfilings.com (filed 29.03.2026)
  * rent_*: the same report, note 17(a)(1) (leases from companies of the controlling holder)
  * controller_pct_before_after, offexchange_*: immediate reports of 25.11.2026 (financialfilings.com digital text)
  * gan_yavne_*: Bizportal news 18.11.2026 summarising the immediate report of the same day
  * insurance_indemnity_2026_m: interim report at 30.06.2026, note on events (financialfilings.com, filed 23.08.2026)
  * vendor_5q_k: Bizportal reports tab, five quarters to Q2/2026 (scan file il_reports_5q.csv)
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

# BEGIN DATA (generated from saved downloads by tools/triage/b1il/gen_il_351015.py; do not edit by hand)
DATA = json.loads(r'''{
 "id": "351015",
 "name": "חד",
 "price_ils": 34.23,
 "price_date": "2026-11-27",
 "mcap_k_batch": 420704.0,
 "shares_bizportal": 12290500.0,
 "mcap_k_bizportal": 420704.0,
 "equity_k_bizportal": 793600.0,
 "turnover_avg90_ils": 52348.0,
 "vendor_annual_ils_m": {
  "rev": {
   "TTM": 1775.0,
   "FY 2025": 1855.0,
   "FY 2024": 2060.0,
   "FY 2023": 1754.0,
   "FY 2022": 1956.0,
   "FY 2021": 1741.0
  },
  "ebit": {
   "TTM": 51.43,
   "FY 2025": 58.38,
   "FY 2024": 117.82,
   "FY 2023": 58.75,
   "FY 2022": 68.42,
   "FY 2021": 147.6
  },
  "other_opex": {
   "TTM": -12.97,
   "FY 2025": -0.28,
   "FY 2024": 0.8,
   "FY 2023": 1.03,
   "FY 2022": 1.07,
   "FY 2021": 0.14
  },
  "pretax": {
   "TTM": 28.09,
   "FY 2025": 38.71,
   "FY 2024": 95.34,
   "FY 2023": 38.5,
   "FY 2022": 58.42,
   "FY 2021": 156.24
  },
  "tax": {
   "TTM": 5.28,
   "FY 2025": 7.88,
   "FY 2024": 25.11,
   "FY 2023": 10.42,
   "FY 2022": 13.09,
   "FY 2021": 30.99
  },
  "ni": {
   "TTM": 21.97,
   "FY 2025": 29.98,
   "FY 2024": 69.07,
   "FY 2023": 26.99,
   "FY 2022": 43.85,
   "FY 2021": 122.63
  },
  "minority_ni": {
   "TTM": -0.84,
   "FY 2025": -0.85,
   "FY 2024": -1.16,
   "FY 2023": -1.09,
   "FY 2022": -1.49,
   "FY 2021": -2.63
  },
  "eps": {
   "TTM": 1.79,
   "FY 2025": 2.44,
   "FY 2024": 5.62,
   "FY 2023": 2.2,
   "FY 2022": 3.57,
   "FY 2021": 9.98
  },
  "gain_sale_assets": {
   "TTM": -1.45,
   "FY 2025": -1.45,
   "FY 2024": -1.12,
   "FY 2023": -0.2,
   "FY 2022": 0.04,
   "FY 2021": 22.95
  },
  "writedown": {
   "TTM": null,
   "FY 2025": null,
   "FY 2024": -7.7,
   "FY 2023": null,
   "FY 2022": null,
   "FY 2021": null
  },
  "legal": {
   "TTM": null,
   "FY 2025": null,
   "FY 2024": -3.2,
   "FY 2023": null,
   "FY 2022": null,
   "FY 2021": null
  },
  "da_cf": {
   "TTM": 53.35,
   "FY 2025": 51.09,
   "FY 2024": 52.91,
   "FY 2023": 40.21,
   "FY 2022": 38.49,
   "FY 2021": 41.6
  },
  "ocf": {
   "TTM": 145.66,
   "FY 2025": 7.08,
   "FY 2024": 120.32,
   "FY 2023": 29.75,
   "FY 2022": -66.77,
   "FY 2021": 84.15
  },
  "capex": {
   "TTM": -78.66,
   "FY 2025": -70.15,
   "FY 2024": -55.06,
   "FY 2023": -37.65,
   "FY 2022": -36.85,
   "FY 2021": -24.84
  },
  "lease_paid": {
   "TTM": -12.59,
   "FY 2025": -11.7,
   "FY 2024": -10.85,
   "FY 2023": -8.99,
   "FY 2022": -8.6,
   "FY 2021": -9.06
  },
  "dividends_paid": {
   "TTM": null,
   "FY 2025": null,
   "FY 2024": null,
   "FY 2023": null,
   "FY 2022": -12.5,
   "FY 2021": null
  },
  "dwc": {
   "TTM": 60.32,
   "FY 2025": -72.65,
   "FY 2024": -12.12,
   "FY 2023": -40.89,
   "FY 2022": -142.07,
   "FY 2021": -70.73
  },
  "cash": {
   "TTM": 10.09,
   "FY 2025": 8.31,
   "FY 2024": 23.57,
   "FY 2023": 13.62,
   "FY 2022": 12.73,
   "FY 2021": 9.02
  },
  "receivables": {
   "TTM": 400.3,
   "FY 2025": 450.91,
   "FY 2024": 422.09,
   "FY 2023": 382.57,
   "FY 2022": 460.18,
   "FY 2021": 320.08
  },
  "inventory": {
   "TTM": 470.91,
   "FY 2025": 470.21,
   "FY 2024": 423.65,
   "FY 2023": 464.61,
   "FY 2022": 399.57,
   "FY 2021": 442.97
  },
  "prepaid": {
   "TTM": null,
   "FY 2025": 6.01,
   "FY 2024": 4.95,
   "FY 2023": 3.58,
   "FY 2022": 3.03,
   "FY 2021": 7.2
  },
  "ca": {
   "TTM": 881.3,
   "FY 2025": 942.73,
   "FY 2024": 878.06,
   "FY 2023": 866.24,
   "FY 2022": 879.48,
   "FY 2021": 786.64
  },
  "ppe": {
   "TTM": 382.8,
   "FY 2025": 399.93,
   "FY 2024": 382.67,
   "FY 2023": 359.45,
   "FY 2022": 353.33,
   "FY 2021": 336.86
  },
  "total_liab": {
   "TTM": 506.61,
   "FY 2025": 593.79,
   "FY 2024": 524.39,
   "FY 2023": 553.88,
   "FY 2022": 590.21,
   "FY 2021": 509.82
  },
  "payables": {
   "TTM": 160.95,
   "FY 2025": 91.1,
   "FY 2024": 98.24,
   "FY 2023": 106.19,
   "FY 2022": 97.39,
   "FY 2021": 91.92
  },
  "accrued": {
   "TTM": null,
   "FY 2025": 59.89,
   "FY 2024": 59.53,
   "FY 2023": 50.0,
   "FY 2022": 54.39,
   "FY 2021": 62.94
  },
  "other_cl": {
   "TTM": 100.93,
   "FY 2025": 55.89,
   "FY 2024": 32.18,
   "FY 2023": 44.91,
   "FY 2022": 94.38,
   "FY 2021": 148.95
  },
  "st_debt": {
   "TTM": 202.83,
   "FY 2025": 341.77,
   "FY 2024": 284.6,
   "FY 2023": 322.98,
   "FY 2022": 299.7,
   "FY 2021": 154.45
  },
  "total_debt": {
   "TTM": 228.3,
   "FY 2025": 373.82,
   "FY 2024": 320.47,
   "FY 2023": 340.72,
   "FY 2022": 328.82,
   "FY 2021": 184.48
  },
  "leases_cur": {
   "TTM": 13.36,
   "FY 2025": 14.33,
   "FY 2024": 13.44,
   "FY 2023": 6.75,
   "FY 2022": 9.32,
   "FY 2021": 6.71
  },
  "leases_lt": {
   "TTM": 12.12,
   "FY 2025": 17.72,
   "FY 2024": 22.44,
   "FY 2023": 9.5,
   "FY 2022": 12.3,
   "FY 2021": 3.82
  },
  "pension": {
   "TTM": 2.45,
   "FY 2025": 2.46,
   "FY 2024": 2.13,
   "FY 2023": 1.86,
   "FY 2022": 2.28,
   "FY 2021": 1.99
  },
  "equity_common": {
   "TTM": 793.6,
   "FY 2025": 771.53,
   "FY 2024": 743.39,
   "FY 2023": 675.75,
   "FY 2022": 645.57,
   "FY 2021": 611.12
  },
  "nci_book": {
   "TTM": 5.44,
   "FY 2025": 6.32,
   "FY 2024": 6.27,
   "FY 2023": 5.11,
   "FY 2022": 7.22,
   "FY 2021": 8.14
  },
  "land": {
   "TTM": null,
   "FY 2025": 67.88,
   "FY 2024": 69.52,
   "FY 2023": 70.8,
   "FY 2022": 69.88,
   "FY 2021": null
  },
  "shares_out": {
   "TTM": 12.29,
   "FY 2025": 12.29,
   "FY 2024": 12.29,
   "FY 2023": 12.29,
   "FY 2022": 12.29,
   "FY 2021": 12.29
  }
 },
 "vendor_5q_k": [
  {
   "period": "Q2/2026",
   "rev": "421027.0",
   "gp": "53835.0",
   "oi": "28354.0",
   "fin_exp": "6735.0",
   "pbt": "21619.0",
   "ni_owners": "16189.0",
   "ni_total": "16363.0",
   "cash": "10092.0",
   "receivables": "380343.0",
   "ca": "881300.0",
   "bank_credit": "202826.0",
   "payables": "160946.0",
   "cl": "482190.0",
   "ltl": "24419.0",
   "equity": "793600.0",
   "minority_eq": "5440.0",
   "total_assets": "1305649.0",
   "cfo": "46638.0",
   "cfi": "-17039.0",
   "cff": "-33172.0"
  },
  {
   "period": "Q1/2026",
   "rev": "406715.0",
   "gp": "41097.0",
   "oi": "18717.0",
   "fin_exp": "5322.0",
   "pbt": "13395.0",
   "ni_owners": "10061.0",
   "ni_total": "10208.0",
   "cash": "14757.0",
   "receivables": "405706.0",
   "ca": "935598.0",
   "bank_credit": "231066.0",
   "payables": "205848.0",
   "cl": "546534.0",
   "ltl": "26866.0",
   "equity": "780559.0",
   "minority_eq": "5266.0",
   "total_assets": "1359225.0",
   "cfo": "127915.0",
   "cfi": "-17367.0",
   "cff": "-103909.0"
  },
  {
   "period": "Q4/2025",
   "rev": "467451.0",
   "gp": "32524.0",
   "oi": "-119.0",
   "fin_exp": "8294.0",
   "pbt": "-8130.0",
   "ni_owners": "-5055.0",
   "ni_total": "-4738.0",
   "cash": "8305.0",
   "receivables": "438284.0",
   "ca": "942727.0",
   "bank_credit": "332030.0",
   "payables": "163490.0",
   "cl": "563272.0",
   "ltl": "30517.0",
   "equity": "771527.0",
   "minority_eq": "6319.0",
   "total_assets": "1371635.0",
   "cfo": "-66958.0",
   "cfi": "-23903.0",
   "cff": "75501.0"
  },
  {
   "period": "Q3/2025",
   "rev": "480259.0",
   "gp": "33073.0",
   "oi": "6232.0",
   "fin_exp": "4758.0",
   "pbt": "1209.0",
   "ni_owners": "775.0",
   "ni_total": "978.0",
   "cash": "24964.0",
   "receivables": "420385.0",
   "ca": "1018226.0",
   "bank_credit": "254373.0",
   "payables": "309880.0",
   "cl": "620221.0",
   "ltl": "26891.0",
   "equity": "778603.0",
   "minority_eq": "6002.0",
   "total_assets": "1431717.0",
   "cfo": "38066.0",
   "cfi": "-14451.0",
   "cff": "-49571.0"
  },
  {
   "period": "Q2/2025",
   "rev": "398636.0",
   "gp": "48861.0",
   "oi": "25636.0",
   "fin_exp": "8435.0",
   "pbt": "17265.0",
   "ni_owners": "12646.0",
   "ni_total": "12790.0",
   "cash": "51966.0",
   "receivables": "364754.0",
   "ca": "947062.0",
   "bank_credit": "299425.0",
   "payables": "188601.0",
   "cl": "543031.0",
   "ltl": "26077.0",
   "equity": "778603.0",
   "minority_eq": "6599.0",
   "total_assets": "1354310.0",
   "cfo": "10313.0",
   "cfi": "-24693.0",
   "cff": "57319.0"
  }
 ],
 "filing_oi_k_raw_matches": [
  "60,129",
  "113,600",
  "58,551"
 ],
 "filing_rev_k_raw_matches": [
  "1,854,831",
  "1,794,701",
  "2,059,650",
  "1,946,050",
  "1,754,200",
  "1,695,649"
 ],
 "filing_oi_k": {
  "FY 2025": 60129.0,
  "FY 2024": 113600.0,
  "FY 2023": 58551.0
 },
 "filing_rev_k": {
  "FY 2025": 1854831.0,
  "FY 2024": 2059650.0,
  "FY 2023": 1754200.0
 },
 "controller_pct_before_after": [
  82.7,
  87.58
 ],
 "offexchange_qty": 600000.0,
 "offexchange_price_agorot": 3250.0,
 "offexchange_date": "24/11/2026",
 "rent_kiryat_gat_k_month": 518.0,
 "rent_acre_k_month": 140.0,
 "gan_yavne_price_m": 42.0,
 "gan_yavne_gain_m": 26.0,
 "gan_yavne_gain_attrib_m": 15.6,
 "insurance_indemnity_2026_m": 8.8
}''')
# END DATA

R = cv.hurdle(0.0419)            # ILS 10-year 4.19% on 27.11.2026 -> r = 10%
Y = ['FY 2021', 'FY 2022', 'FY 2023', 'FY 2024', 'FY 2025']
V = DATA['vendor_annual_ils_m']
P = DATA['price_ils']
SH_M = DATA['shares_bizportal'] / 1e6
Q = {r['period']: {k: (float(x) if x not in ('', None) and k != 'period' else x) for k, x in r.items()} for r in DATA['vendor_5q_k']}
BSQ = Q['Q2/2026']


def v(k, y):
    x = V[k][y]
    return 0.0 if x is None else x


def p(label, x, fmt='{:,.2f}'):
    print(f'  {label:<70} ' + (fmt.format(x) if isinstance(x, (int, float)) and not isinstance(x, bool) else str(x)))


print(f"== {DATA['name']} (TASE {DATA['id']}), price ILS {P:.2f} on {DATA['price_date']}; r = {R:.0%} (ILS)")
print('\n-- 1. Consistency checks')
mcap = P * SH_M
p('market value from price x shares (ILS m)', mcap)
p('market value on Bizportal (ILS m)', DATA['mcap_k_bizportal'] / 1e3)
p('difference', mcap / (DATA['mcap_k_bizportal'] / 1e3) - 1, '{:+.3%}')
p('vendor shares outstanding (m) vs Bizportal', f"{v('shares_out', 'TTM'):.2f} vs {SH_M:.4f}")
for y in ('FY 2023', 'FY 2024', 'FY 2025'):
    fo, fr = DATA['filing_oi_k'][y] / 1e3, DATA['filing_rev_k'][y] / 1e3
    p(f'{y}: revenue filing vs vendor', f"{fr:,.1f} vs {v('rev', y):,.1f}")
    p(f'{y}: operating profit filing vs vendor', f"{fo:,.1f} vs {v('ebit', y):,.2f}  ({v('ebit', y) / fo - 1:+.1%})")
ttmq = ['Q3/2025', 'Q4/2025', 'Q1/2026', 'Q2/2026']
rev_q = sum(Q[k]['rev'] for k in ttmq) / 1e3
oi_q = sum(Q[k]['oi'] for k in ttmq) / 1e3
ni_q = sum(Q[k]['ni_owners'] for k in ttmq) / 1e3
cfo_q = sum(Q[k]['cfo'] for k in ttmq) / 1e3
p('TTM to Q2/2026 revenue: Bizportal quarters vs stockanalysis TTM', f"{rev_q:,.1f} vs {v('rev', 'TTM'):,.1f}")
p('TTM operating profit: Bizportal quarters vs stockanalysis', f"{oi_q:,.1f} vs {v('ebit', 'TTM'):,.2f}")
p('TTM net profit to owners: Bizportal quarters vs stockanalysis', f"{ni_q:,.1f} vs {v('ni', 'TTM'):,.2f}")
p('equity to owners 30.06.2026: Bizportal vs vendor (ILS m)', f"{DATA['equity_k_bizportal'] / 1e3:,.1f} vs {v('equity_common', 'TTM'):,.1f}")
print('  quarterly operating profit (ILS m): ' + ', '.join(f"{k} {Q[k]['oi'] / 1e3:.1f}" for k in ['Q2/2025'] + ttmq))
p('largest quarter share of TTM operating profit', max(Q[k]['oi'] for k in ttmq) / (oi_q * 1e3), '{:.0%}')
p('bank credit by quarter Q2/25..Q2/26 (ILS m)', ', '.join(f"{Q[k]['bank_credit'] / 1e3:.0f}" for k in ['Q2/2025'] + ttmq))

print('\n-- 2. The record, FY2021-FY2025 (operating profit and revenue: filing for 2023-25, vendor for 2021-22)')
oi = {y: (DATA['filing_oi_k'][y] / 1e3 if y in DATA['filing_oi_k'] else v('ebit', y)) for y in Y}
rev = {y: (DATA['filing_rev_k'][y] / 1e3 if y in DATA['filing_rev_k'] else v('rev', y)) for y in Y}
eq = {y: v('equity_common', y) for y in Y}
tc = {y: v('receivables', y) + v('inventory', y) + v('prepaid', y) - v('payables', y) - v('accrued', y) + v('ppe', y) for y in Y}
avg_ppe_to_rev = statistics.mean(v('ppe', y) / rev[y] for y in Y)
print(f"  {'year':<9}{'rev':>8}{'OI':>8}{'margin':>8}{'NI':>7}{'OCF':>8}{'capex':>7}{'D&A':>6}{'OE d1':>7}{'ROTC':>7}{'ROE':>7}{'EPS':>6}{'BVPS':>7}{'debt':>6}")
oe = {}
for i, y in enumerate(Y):
    drev = rev[y] - rev[Y[i - 1]] if i else 0.0
    capex_eq = -v('capex', y) - v('lease_paid', y)          # capex plus lease principal (IFRS 16 rent)
    dep_all = v('da_cf', y)                                  # depreciation incl. right-of-use
    maint = cv.maintenance_capex(capex_eq, dep_all, avg_ppe_to_rev, drev)
    oe[y] = cv.owner_earnings(v('ni', y), dep_all, 0.0, 0.0, maint)   # no share-based payment (report reg. 21: none)
    roe = v('ni', y) / ((eq[y] + eq[Y[i - 1]]) / 2 if i else eq[y])
    print(f"  {y:<9}{rev[y]:>8,.0f}{oi[y]:>8,.1f}{oi[y] / rev[y]:>8.1%}{v('ni', y):>7,.1f}{v('ocf', y):>8,.1f}"
          f"{-v('capex', y):>7,.1f}{dep_all:>6,.1f}{oe[y]:>7,.1f}{oi[y] / tc[y]:>7.1%}{roe:>7.1%}{v('eps', y):>6.2f}"
          f"{eq[y] / v('shares_out', y):>7.2f}{v('total_debt', y):>6.0f}")
ni_sum = sum(v('ni', y) for y in Y)
p('cash conversion FY21-25: sum OCF / sum NI', sum(v('ocf', y) for y in Y) / ni_sum, '{:.2f}')
p('sum (OCF - capex - lease principal) FY21-25 (ILS m)', sum(v('ocf', y) + v('capex', y) + v('lease_paid', y) for y in Y))
p('sum OE (d1) FY21-25 / sum NI', sum(oe.values()) / ni_sum, '{:.2f}')
p('dividends paid FY21-25 (ILS m)', -sum(v('dividends_paid', y) for y in Y))
p('EPS growth a year FY2021-25 (shares unchanged)', (v('eps', 'FY 2025') / v('eps', 'FY 2021')) ** 0.25 - 1, '{:+.1%}')
p('book value per share growth a year FY2021-25', (eq['FY 2025'] / eq['FY 2021']) ** 0.25 - 1, '{:+.1%}')
p('mean ROE FY21-25 / mean ROE FY22-25 (2021: steel-price windfall)',
  f"{statistics.mean(v('ni', y) / eq[y] for y in Y):.1%} / {statistics.mean(v('ni', y) / eq[y] for y in Y[1:]):.1%}")
p('median ROTC (pre-tax OI / NWC + PP&E)', statistics.median(oi[y] / tc[y] for y in Y), '{:.1%}')
ttm_oneoff = -v('other_opex', 'TTM')
p('TTM other operating income (vendor line; Q2 report names an 8.8m insurance indemnity in 2026)', ttm_oneoff)
oi_ttm_adj = v('ebit', 'TTM') - ttm_oneoff
p('TTM operating profit reported / less that income (ILS m)', f"{v('ebit', 'TTM'):,.1f} / {oi_ttm_adj:,.1f}")

print('\n-- 3. Normalised EBIT (d2), window FY2021-FY2025 (five years: cycle_window_short)')
ne = cv.normalised_ebit(v('rev', 'TTM'), [oi[y] for y in Y], [rev[y] for y in Y])
p('margins', ', '.join(f'{m:.1%}' for m in ne.detail['margins']))
p('m_norm (median)', ne.m_norm, '{:.2%}')
p('cyclical by the d2 test', ne.cyclical)
for k in ('mean_ebit_adj', 'median_ebit_adj', 'mean_rev_x_m_norm'):
    if k in ne.detail:
        p(f'  candidate {k}', ne.detail[k])
p('EBIT_norm (ILS m)', ne.ebit_norm)
p('latest year vs norm: TTM adj. OI / EBIT_norm', oi_ttm_adj / ne.ebit_norm, '{:.2f}')
tax_eff = sum(v('tax', y) for y in Y) / sum(v('pretax', y) for y in Y)
p('effective tax FY21-25 (vendor)', tax_eff, '{:.1%}')

print('\n-- 4. Equity bridge at 30.06.2026 (d3; Bizportal quarter for cash and bank credit, vendor for leases/pension)')
cash = BSQ['cash'] / 1e3
opcost = v('rev', 'TTM') - v('ebit', 'TTM')
exc = cv.excess_cash(cash, opcost)
debt = BSQ['bank_credit'] / 1e3
debt_avg = statistics.mean(Q[k]['bank_credit'] for k in ['Q2/2025'] + ttmq) / 1e3
leases = v('leases_cur', 'TTM') + v('leases_lt', 'TTM')
pension = v('pension', 'TTM')
nci = BSQ['minority_eq'] / 1e3
p('cash / excess cash (above two months of operating costs)', f'{cash:,.1f} / {exc:,.1f}')
p('bank credit 30.06.2026 / mean of five quarter-ends', f'{debt:,.1f} / {debt_avg:,.1f}')
p('lease liabilities (include rent to the controller) / employee benefits / NCI book', f'{leases:,.1f} / {pension:,.1f} / {nci:,.1f}')
rent_ctrl = (DATA['rent_kiryat_gat_k_month'] + DATA['rent_acre_k_month']) * 12 / 1e3
p('annual rent to companies of the controller (Kiryat Gat + Acre leases, ILS m)', rent_ctrl)
p('  as share of EBIT_norm', rent_ctrl / ne.ebit_norm, '{:.0%}')


def equity_value(ebit_n, tax, d=debt, g=None, roiic=None):
    dep_all = v('da_cf', 'FY 2025')
    oe_u = cv.unlevered_owner_earnings(ebit_n, 0.0, tax, dep_all, dep_all)   # maintenance = depreciation
    ops = cv.epv_operations(oe_u, R) if g is None else cv.dcf_operations(oe_u, R, g, roiic).operations_value
    e = cv.equity_bridge(ops, exc, 0.0, d, leases, pension, nci)
    return oe_u, ops, e


print('\n-- 5. Earnings values (ILS per share)')
cases = {}
oe_b, ops_b, eq_b = equity_value(ne.ebit_norm, tax_eff)
cases['EPV base: EBIT_norm (cyclical rule), effective tax'] = eq_b / SH_M
_, _, eq_bd = equity_value(ne.ebit_norm, tax_eff, d=debt_avg)
cases['EPV base with mean quarter-end bank credit'] = eq_bd / SH_M
oe_l, _, eq_l = equity_value(oi_ttm_adj, 0.23)
cases['EPV low: TTM OI less other operating income, 23% tax'] = eq_l / SH_M
oe_h, _, eq_h = equity_value(statistics.mean(oi.values()), tax_eff)
cases['EPV high: mean OI FY21-25 incl. 2021 windfall, effective tax'] = eq_h / SH_M
g1 = cv.growth_cap((v('eps', 'FY 2025') / v('eps', 'FY 2021')) ** 0.25 - 1, None, None)
_, _, eq_d = equity_value(ne.ebit_norm, tax_eff, g=g1)
cases[f'DCF (d4): g1 = {g1:+.1%} (EPS record FY21-25, from the 2021 peak), gT 2.5%'] = eq_d / SH_M
g1b = cv.growth_cap((v('eps', 'FY 2025') / v('eps', 'FY 2022')) ** (1 / 3) - 1, None, None)
_, _, eq_d2 = equity_value(ne.ebit_norm, tax_eff, g=g1b)
cases[f'DCF (d4): g1 = {g1b:+.1%} (EPS record FY22-25), gT 2.5%'] = eq_d2 / SH_M
for k, x in cases.items():
    p(k, f'{x:,.2f}   price/value {P / x:.2f}' if x > 0 else f'{x:,.2f}')
p('unlevered owner earnings at EBIT_norm (ILS m) / EPV operations', f'{oe_b:,.1f} / {ops_b:,.1f}')

print('\n-- 6. Asset values at 30.06.2026 (d6/d7)')
ca, tl = BSQ['ca'] / 1e3, (BSQ['cl'] + BSQ['ltl']) / 1e3
nc = cv.ncav(ca, tl)
p('current assets / total liabilities (Bizportal Q2/2026)', f'{ca:,.1f} / {tl:,.1f}')
p('NCAV (ILS m) / per share / price to NCAV', f'{nc:,.1f} / {nc / SH_M:,.2f} / {P / (nc / SH_M):.2f}')
p('two-thirds of NCAV per share (net-net line)', 2 / 3 * nc / SH_M)
dem = cv.dempster_value(cash, BSQ['receivables'] / 1e3, v('inventory', 'TTM'), v('prepaid', 'FY 2025'), 0.0, tl)
p('Dempster value with PP&E at zero (auction value unknown) / per share', f'{dem:,.1f} / {dem / SH_M:,.2f}')
tb = cv.tangible_book(BSQ['equity'] / 1e3, 0.0, 0.0)
p('tangible book to owners (no goodwill in vendor sheet) / per share / P/B', f'{tb:,.1f} / {tb / SH_M:,.2f} / {P / (tb / SH_M):.2f}')
p('Gan Yavne gain attributable (ILS m) / per share', f"{DATA['gan_yavne_gain_attrib_m']:.1f} / {DATA['gan_yavne_gain_attrib_m'] / SH_M:.2f}")
roe_norm = ne.ebit_norm * (1 - tax_eff) / tb
p('ROE implied by EBIT_norm after tax (before interest) on book', roe_norm, '{:.1%}')
nn = cv.netnet_buy_test(mcap, nc, dem)
p('Tier C net-net test (price <= 2/3 NCAV and <= Dempster)', nn)

print('\n-- 7. Tier, margin, the line (d11), implied growth (d8)')
base = cases['EPV base: EBIT_norm (cyclical rule), effective tax']
low = cases['EPV low: TTM OI less other operating income, 23% tax']
high = cases['EPV high: mean OI FY21-25 incl. 2021 windfall, effective tax']
p('EPV base vs tangible book per share (d5: >30% apart)', base / (tb / SH_M) - 1, '{:+.0%}')
tier = 'B'   # earnings case on a cyclical record; no moat shown (ROTC near or below r); Tier C asset test fails above
mr = cv.required_margin(tier, ['cycle_window_short'])
line = base * mr.buy_fraction
p(f'tier {tier}: margin {mr.base_margin:.0%} + data {mr.data_addition:.0%} = {mr.total_margin:.0%}; buy fraction', mr.buy_fraction, '{:.0%}')
p('highest price that leaves the margin on base (ILS)', line)
p('price / that line', P / line, '{:.2f}')
p('price / base value', P / base, '{:.2f}')
ev_ops = mcap + debt + leases + pension + nci - exc
p('EV of operations at the price (ILS m)', ev_ops)
ig = cv.implied_growth(ev_ops, oe_b, R, None)
p('implied ten-year growth of owner earnings at EBIT_norm (d8, growth free of reinvestment)', ig, '{:+.1%}')
pt = cv.pretax_multiple(ev_ops, ne.ebit_norm)
p('EV / EBIT_norm (d5)', pt['ev_to_ebit_norm'], '{:.1f}x')
p('P/E on TTM NI / on mean FY21-25 NI / on mean FY22-25 NI',
  f"{mcap / v('ni', 'TTM'):.1f} / {mcap / statistics.mean(v('ni', y) for y in Y):.1f} / {mcap / statistics.mean(v('ni', y) for y in Y[1:]):.1f}")

print('\n-- 8. Control and liquidity (h2)')
b, a = DATA['controller_pct_before_after']
p('controller stake before / after the 24.11.2026 purchase', f'{b:.2f}% / {a:.2f}%')
p('off-exchange purchase: shares / price (ILS) / date', f"{DATA['offexchange_qty']:,.0f} / {DATA['offexchange_price_agorot'] / 100:.2f} / {DATA['offexchange_date']}")
p('purchase price vs 27.11.2026 price', DATA['offexchange_price_agorot'] / 100 / P - 1, '{:+.1%}')
p('free float outside the controller (ILS m at the price)', mcap * (1 - a / 100))
p('90-day average daily turnover (ILS) / days to trade ILS 1m', f"{DATA['turnover_avg90_ils']:,.0f} / {1e6 / DATA['turnover_avg90_ils']:.0f}")
print('\n-- 9. Summary')
print(json.dumps({'low': round(low, 2), 'base': round(base, 2), 'high': round(high, 2), 'tier': tier,
                  'required_margin': mr.total_margin, 'line': round(line, 2), 'price_to_base': round(P / base, 3),
                  'implied_growth': round(ig, 4), 'ncav_ps': round(nc / SH_M, 2), 'tbv_ps': round(tb / SH_M, 2)}))
