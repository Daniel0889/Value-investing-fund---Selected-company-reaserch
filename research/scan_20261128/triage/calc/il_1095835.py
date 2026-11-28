"""Triage read, scan of 28.11.2026: Airport City Ltd, TASE security 1095835.

Thirty-minute read and two-hour record (framework.md section (c) stage 3; valuation per (d) d1-d11, income property
per d7 and screen_spec.md section 4.9; Israeli setting per (h)). Run from the repository root:
    python3 -I research/scan_20261128/triage/calc/il_1095835.py > research/scan_20261128/triage/calc/il_1095835.txt

Price: from the scan's batch file (Bizportal last price, 27.11.2026). Hurdle r = 10% for ILS (10-year government bond
0537 gross yield 4.19% on 27.11.2026, Bizportal; r = max(10%, y + 3 points)).

Sources of the DATA block (all copied by code from saved downloads by tools/triage/gen_il_1095835.py; none typed):
  * id, name, price, date, market value: scan batch file read_batches_il.json (screen row, Bizportal 27.11.2026)
  * bp_listed_shares: scan screen panel il_screen_panel_20261127.csv (Bizportal shares registered for trading)
  * vendor_5q_k: Bizportal reports tab, five quarters Q3/2025-Q3/2026 (scan file il_reports_5q.csv), ILS thousands
  * vendor_annual_ils_m: stockanalysis.com TLV:ARPT income statement, balance sheet, cash flow (S&P Global Market
    Intelligence, FY2021-FY2025 and TTM to 30.09.2026), read 28.11.2026, ILS millions
  * filing_bs_k: Airport City interim report at 30.09.2026 (consolidated statement of financial position, ILS
    thousands), digital text of the filing on financialreports.eu (filed 18.11.2026)
  * filing_ffo_9m_ils_m, filing_yield_table_ils_m, filing_text: the same interim report (board report sections 2, 3,
    10 and note 5), ILS millions
  * filing_ffo_annual_k and the controller / related-party figures: Airport City periodic report 2025 (board report
    section 2.4; regulations 21A and 22), digital text on financialreports.eu (filed 25.03.2026), ILS thousands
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

# BEGIN DATA (generated from saved downloads by tools/triage/gen_il_1095835.py; do not edit by hand)
DATA = json.loads(r'''{
 "id": "1095835",
 "name": "ארפורט סיטי",
 "price_ils": 59.63,
 "price_date": "2026-11-27",
 "mcap_k_bizportal": 6202870.0,
 "hurdle_note": "ILS r = 10%: 10-year government bond 0537 gross yield 4.19% on 27.11.2026 (Bizportal)",
 "panel_share_cols": {
  "bp_listed_shares": "104097663.0",
  "oi_q_share_max": "0.3002748724087959",
  "ni_q_share_max": "0.3133141842782064",
  "nci_share": "0.023378123841584234"
 },
 "vendor_5q_k": {
  "Q3/2026": {
   "rev": 283635.0,
   "gp": 210646.0,
   "oi": 364894.0,
   "fin_exp": 27390.0,
   "pbt": 337504.0,
   "ni_owners": 268989.0,
   "ni_minority": 12737.0,
   "ni_total": 281726.0,
   "cash": 1502420.0,
   "ca": 3102915.0,
   "bank_credit": 1161633.0,
   "cl": 1632167.0,
   "ltl": 7743988.0,
   "equity": 10380260.0,
   "minority_eq": 248480.0,
   "total_assets": 20004895.0,
   "cfo": 222064.0,
   "cfi": 204935.0,
   "cff": -412371.0
  },
  "Q2/2026": {
   "rev": 276392.0,
   "gp": 221000.0,
   "oi": 381253.0,
   "fin_exp": 114354.0,
   "pbt": 266899.0,
   "ni_owners": 213308.0,
   "ni_minority": 12009.0,
   "ni_total": 225317.0,
   "cash": 1484137.0,
   "ca": 3288273.0,
   "bank_credit": 1213688.0,
   "cl": 1658295.0,
   "ltl": 7789597.0,
   "equity": 10195522.0,
   "minority_eq": 235327.0,
   "total_assets": 19878741.0,
   "cfo": 169454.0,
   "cfi": 10039.0,
   "cff": 65270.0
  },
  "Q1/2026": {
   "rev": 278418.0,
   "gp": 223097.0,
   "oi": 192146.0,
   "fin_exp": 28525.0,
   "pbt": 163621.0,
   "ni_owners": 125409.0,
   "ni_minority": 3996.0,
   "ni_total": 129405.0,
   "cash": 1247517.0,
   "ca": 2970609.0,
   "bank_credit": 1024233.0,
   "cl": 1463605.0,
   "ltl": 7522050.0,
   "equity": 10272088.0,
   "minority_eq": 224502.0,
   "total_assets": 19482245.0,
   "cfo": 153357.0,
   "cfi": -31959.0,
   "cff": -764589.0
  },
  "Q4/2025": {
   "rev": 297151.0,
   "gp": 213338.0,
   "oi": 331387.0,
   "fin_exp": -42.0,
   "pbt": 331429.0,
   "ni_owners": 250822.0,
   "ni_minority": 7427.0,
   "ni_total": 258249.0,
   "cash": 1893352.0,
   "ca": 3590518.0,
   "bank_credit": 1118786.0,
   "cl": 1592367.0,
   "ltl": 7973869.0,
   "equity": 10323799.0,
   "minority_eq": 221022.0,
   "total_assets": 20111057.0,
   "cfo": 177283.0,
   "cfi": -100032.0,
   "cff": 455450.0
  },
  "Q3/2025": {
   "rev": 289605.0,
   "gp": 202541.0,
   "oi": 289948.0,
   "fin_exp": 94370.0,
   "pbt": 195578.0,
   "ni_owners": 146704.0,
   "ni_minority": 5811.0,
   "ni_total": 152515.0,
   "cash": 1364527.0,
   "ca": 3000511.0,
   "bank_credit": 1106057.0,
   "cl": 1638751.0,
   "ltl": 7342871.0,
   "equity": 10208422.0,
   "minority_eq": 214267.0,
   "total_assets": 19404311.0,
   "cfo": 202433.0,
   "cfi": -319439.0,
   "cff": 102991.0
  }
 },
 "vendor_annual_ils_m": {
  "income": {
   "Rental Revenue": {
    "TTM": 1028.0,
    "FY 2025": 1002.0,
    "FY 2024": 968.26,
    "FY 2023": 936.06,
    "FY 2022": 860.4,
    "FY 2021": 771.71
   },
   "Other Revenue": {
    "TTM": 107.61,
    "FY 2025": 146.77,
    "FY 2024": 127.79,
    "FY 2023": 84.86,
    "FY 2022": 42.93,
    "FY 2021": 44.46
   },
   "Total Revenue": {
    "TTM": 1136.0,
    "FY 2025": 1149.0,
    "FY 2024": 1096.0,
    "FY 2023": 1021.0,
    "FY 2022": 903.33,
    "FY 2021": 816.17
   },
   "Property Expenses": {
    "TTM": 267.52,
    "FY 2025": 314.98,
    "FY 2024": 264.42,
    "FY 2023": 230.46,
    "FY 2022": 215.55,
    "FY 2021": 205.16
   },
   "Selling, General & Administrative": {
    "TTM": 62.44,
    "FY 2025": 56.46,
    "FY 2024": 62.05,
    "FY 2023": 58.56,
    "FY 2022": 57.57,
    "FY 2021": 37.83
   },
   "Other Operating Expenses": {
    "TTM": 29.61,
    "FY 2025": -38.03,
    "FY 2024": 1.78,
    "FY 2023": 13.7,
    "FY 2022": -1.16,
    "FY 2021": -69.43
   },
   "Operating Income": {
    "TTM": 776.04,
    "FY 2025": 815.21,
    "FY 2024": 767.81,
    "FY 2023": 718.2,
    "FY 2022": 631.37,
    "FY 2021": 642.61
   },
   "Interest Expense": {
    "TTM": -260.38,
    "FY 2025": -265.29,
    "FY 2024": -305.36,
    "FY 2023": -306.03,
    "FY 2022": -341.69,
    "FY 2021": -178.58
   },
   "Interest & Investment Income": {
    "TTM": 58.69,
    "FY 2025": 91.35,
    "FY 2024": 83.15,
    "FY 2023": 81.93,
    "FY 2022": 36.26,
    "FY 2021": 28.74
   },
   "EBT Excluding Unusual Items": {
    "TTM": 545.78,
    "FY 2025": 612.7,
    "FY 2024": 515.33,
    "FY 2023": 524.88,
    "FY 2022": 345.37,
    "FY 2021": 442.29
   },
   "Asset Writedown": {
    "TTM": 484.29,
    "FY 2025": 293.36,
    "FY 2024": -40.5,
    "FY 2023": -148.57,
    "FY 2022": 493.06,
    "FY 2021": 1314.0
   },
   "Pretax Income": {
    "TTM": 1099.0,
    "FY 2025": 975.44,
    "FY 2024": 531.64,
    "FY 2023": 356.23,
    "FY 2022": 760.45,
    "FY 2021": 1860.0
   },
   "Income Tax Expense": {
    "TTM": 204.76,
    "FY 2025": 187.62,
    "FY 2024": 103.89,
    "FY 2023": 100.32,
    "FY 2022": 128.29,
    "FY 2021": 434.02
   },
   "Minority Interest in Earnings": {
    "TTM": -36.17,
    "FY 2025": -30.05,
    "FY 2024": -14.71,
    "FY 2023": -2.51,
    "FY 2022": -15.82,
    "FY 2021": -21.3
   },
   "Net Income": {
    "TTM": 858.53,
    "FY 2025": 757.77,
    "FY 2024": 413.03,
    "FY 2023": 253.4,
    "FY 2022": 616.34,
    "FY 2021": 1405.0
   },
   "Basic Shares Outstanding": {
    "TTM": 111.0,
    "FY 2025": 116.0,
    "FY 2024": 119.0,
    "FY 2023": 124.0,
    "FY 2022": 124.0,
    "FY 2021": 124.0
   }
  },
  "balance": {
   "Cash & Equivalents": {
    "TTM": 1502.0,
    "FY 2025": 1893.0,
    "FY 2024": 1480.0,
    "FY 2023": 1256.0,
    "FY 2022": 1146.0,
    "FY 2021": 536.89
   },
   "Trading Asset Securities": {
    "TTM": 620.53,
    "FY 2025": 588.27,
    "FY 2024": 299.97,
    "FY 2023": 280.11,
    "FY 2022": 347.29,
    "FY 2021": 485.74
   },
   "Total Assets": {
    "TTM": 20005.0,
    "FY 2025": 20111.0,
    "FY 2024": 18788.0,
    "FY 2023": 18571.0,
    "FY 2022": 18501.0,
    "FY 2021": 16947.0
   },
   "Current Portion of Long-Term Debt": {
    "TTM": 1162.0,
    "FY 2025": 976.61,
    "FY 2024": 818.7,
    "FY 2023": 719.23,
    "FY 2022": 695.96,
    "FY 2021": 629.09
   },
   "Long-Term Debt": {
    "TTM": 5491.0,
    "FY 2025": 5899.0,
    "FY 2024": 5514.0,
    "FY 2023": 5493.0,
    "FY 2022": 5349.0,
    "FY 2021": 4450.0
   },
   "Long-Term Deferred Tax Liabilities": {
    "TTM": 1995.0,
    "FY 2025": 1930.0,
    "FY 2024": 1810.0,
    "FY 2023": 1802.0,
    "FY 2022": 1792.0,
    "FY 2021": 1694.0
   },
   "Total Liabilities": {
    "TTM": 9376.0,
    "FY 2025": 9566.0,
    "FY 2024": 8909.0,
    "FY 2023": 8701.0,
    "FY 2022": 8903.0,
    "FY 2021": 8001.0
   },
   "Treasury Stock": {
    "TTM": -1399.0,
    "FY 2025": -879.85,
    "FY 2024": -760.91,
    "FY 2023": -358.66,
    "FY 2022": -333.69,
    "FY 2021": -319.37
   },
   "Total Common Equity": {
    "TTM": 10380.0,
    "FY 2025": 10324.0,
    "FY 2024": 9688.0,
    "FY 2023": 9728.0,
    "FY 2022": 9459.0,
    "FY 2021": 8823.0
   },
   "Minority Interest": {
    "TTM": 248.48,
    "FY 2025": 221.02,
    "FY 2024": 191.21,
    "FY 2023": 142.07,
    "FY 2022": 139.17,
    "FY 2021": 122.77
   },
   "Total Debt": {
    "TTM": 6653.0,
    "FY 2025": 7018.0,
    "FY 2024": 6385.0,
    "FY 2023": 6224.0,
    "FY 2022": 6494.0,
    "FY 2021": 5694.0
   },
   "Total Common Shares Outstanding": {
    "TTM": 104.66,
    "FY 2025": 114.62,
    "FY 2024": 116.57,
    "FY 2023": 123.76,
    "FY 2022": 124.23,
    "FY 2021": 124.49
   }
  },
  "cashflow": {
   "Operating Cash Flow": {
    "TTM": 722.16,
    "FY 2025": 578.55,
    "FY 2024": 725.46,
    "FY 2023": 637.75,
    "FY 2022": 372.47,
    "FY 2021": 571.44
   },
   "Depreciation & Amortization": {
    "TTM": 2.46,
    "FY 2025": 3.58,
    "FY 2024": 2.79,
    "FY 2023": 2.08,
    "FY 2022": 2.99,
    "FY 2021": 3.28
   },
   "Stock-Based Compensation": {
    "TTM": 3.15,
    "FY 2025": 3.57,
    "FY 2024": 2.04,
    "FY 2023": 1.07,
    "FY 2022": 0.09,
    "FY 2021": null
   },
   "Acquisition of Real Estate Assets": {
    "TTM": -74.12,
    "FY 2025": -249.36,
    "FY 2024": -64.4,
    "FY 2023": -113.46,
    "FY 2022": -234.35,
    "FY 2021": -647.77
   },
   "Repurchase of Common Stock": {
    "TTM": -638.08,
    "FY 2025": -118.94,
    "FY 2024": -402.25,
    "FY 2023": -24.97,
    "FY 2022": -14.32,
    "FY 2021": null
   },
   "Other Financing Activities": {
    "TTM": -148.29,
    "FY 2025": -154.73,
    "FY 2024": -113.05,
    "FY 2023": -130.18,
    "FY 2022": -125.24,
    "FY 2021": -160.05
   }
  },
  "source": "stockanalysis.com TLV:ARPT (S&P Global Market Intelligence, last updated 18.11.2026), read 28.11.2026"
 },
 "filing_bs_k": {
  "bank_credit_current": {
   "2026-09-30": 1161633.0,
   "2025-09-30": 1106057.0,
   "2025-12-31": 1118786.0
  },
  "bank_loans_noncurrent": {
   "2026-09-30": 124399.0,
   "2025-09-30": 237672.0,
   "2025-12-31": 236624.0
  },
  "bonds_noncurrent": {
   "2026-09-30": 5366931.0,
   "2025-09-30": 5097707.0,
   "2025-12-31": 5662409.0
  },
  "deferred_tax": {
   "2026-09-30": 1994529.0,
   "2025-09-30": 1861808.0,
   "2025-12-31": 1929936.0
  },
  "other_lt_liabilities": {
   "2026-09-30": 220105.0,
   "2025-09-30": 107567.0,
   "2025-12-31": 106876.0
  },
  "total_current_liabilities": {
   "2026-09-30": 1632167.0,
   "2025-09-30": 1638751.0,
   "2025-12-31": 1592367.0
  },
  "total_liabilities": {
   "2026-09-30": 9376155.0,
   "2025-09-30": 8981622.0,
   "2025-12-31": 9566236.0
  },
  "treasury_shares": {
   "2026-09-30": -1398989.0,
   "2025-09-30": -760909.0,
   "2025-12-31": -879846.0
  },
  "equity_owners": {
   "2026-09-30": 10380260.0,
   "2025-09-30": 10208422.0,
   "2025-12-31": 10323799.0
  },
  "nci": {
   "2026-09-30": 248480.0,
   "2025-09-30": 214267.0,
   "2025-12-31": 221022.0
  },
  "total_equity": {
   "2026-09-30": 10628740.0,
   "2025-09-30": 10422689.0,
   "2025-12-31": 10544821.0
  },
  "nci_purchase_liability": {
   "2026-09-30": 8211.0,
   "2025-09-30": 7293.0,
   "2025-12-31": 7949.0
  },
  "investment_property": {
   "2026-09-30": 14884028.0,
   "2025-09-30": 14704335.0,
   "2025-12-31": 14866470.0
  },
  "ppe": {
   "2026-09-30": 675362.0,
   "2025-09-30": 306645.0,
   "2025-12-31": 255279.0
  }
 },
 "filing_ffo_9m_ils_m": {
  "columns": [
   "1-9/2026",
   "1-9/2025"
  ],
  "profit": [
   636.0,
   530.0
  ],
  "fv_change_ip": [
   -386.0,
   -195.0
  ],
  "ffo_isa_total": [
   340.0,
   326.0
  ],
  "ffo_isa_owners": [
   334.0,
   320.0
  ],
  "cpi_linkage_addback": [
   113.0,
   166.0
  ],
  "affo_mgmt_owners": [
   446.0,
   440.0
  ]
 },
 "filing_ffo_annual_k": {
  "profit": {
   "FY2023": 255907.0,
   "FY2024": 427748.0,
   "FY2025": 787820.0
  },
  "fv_change_ip": {
   "FY2023": 148568.0,
   "FY2024": 40503.0,
   "FY2025": -342684.0
  },
  "ffo_isa_owners": {
   "FY2023": 397990.0,
   "FY2024": 388101.0,
   "FY2025": 495633.0
  },
  "cpi_linkage_addback": {
   "FY2023": 185062.0,
   "FY2024": 182888.0,
   "FY2025": 133767.0
  },
  "affo_mgmt_owners": {
   "FY2023": 515258.0,
   "FY2024": 547674.0,
   "FY2025": 605275.0
  }
 },
 "filing_yield_table_ils_m": {
  "raw_numbers_in_order": [
   2026.0,
   14884.0,
   -764.0,
   -3057.0,
   -1642.0,
   9421.0,
   838.0,
   -28.0,
   -98.0,
   -49.0,
   663.0
  ],
  "weighted_yield_israel_pct": 7.03,
  "order_note": "value of all properties 30.09.2026, less abroad, less non-income properties, less building rights in income properties, = Israeli income property; NOI 4Q, less abroad, less cost-basis, less not DCF-valued, = adjusted Israeli NOI (labels garbled by the text layer; order as printed)"
 },
 "filing_text": {
  "buyback_9m_shares_and_ils_m": [
   9532166.0,
   519.0
  ],
  "buyback_after_period_shares_and_ils_m": [
   1098021.0,
   59.0
  ],
  "new_buyback_program_17_11_2026_ils_m": [
   120.0
  ],
  "cpi_1pct_finance_cost_ils_m": [
   56.0
  ],
  "cpi_effect_9m_finance_cost_ils_m": [
   127.0
  ],
  "bond_eff_rate_linked_and_nominal_pct": [
   1.96,
   4.77
  ],
  "noi_income_props_9m_ils_m_2026_2025": [
   633.0,
   598.0
  ],
  "occupancy_israel_pct_abroad_pct": [
   92.0,
   36.0
  ],
  "controller_joel_stake_pct_at_ar2025": [
   52.47
  ],
  "noi_income_props_fy_ils_m_2025_2024": [
   803.0,
   808.0
  ],
  "chairman_mgmt_fee_monthly_ils": [
   104000.0
  ],
  "services_from_hanal_monthly_cap_ils": [
   96000.0
  ]
 }
}''')
# END DATA


def p(label, x, fmt="{:,.2f}"):
    print(f"{label:<74} {fmt.format(x) if isinstance(x, (int, float)) else x}")


def hdr(t):
    print()
    print("=" * 100)
    print(t)
    print("=" * 100)


R = 0.10            # ILS hurdle, 27.11.2026 (bond 0537 gross yield 4.19% + 3 points < 10%)
TAX = 0.23          # Israeli corporate tax rate 2026 (statutory), applied to normalised EBIT
K = 1000.0          # thousands -> millions

d = DATA
price = d["price_ils"]
shares = float(d["panel_share_cols"]["bp_listed_shares"]) / 1e6          # millions, Bizportal 28.11.2026
mcap = d["mcap_k_bizportal"] / K                                          # ILS m, Bizportal 27.11.2026
va = d["vendor_annual_ils_m"]
inc, bal, cfs = va["income"], va["balance"], va["cashflow"]
bs = {k: v["2026-09-30"] / K for k, v in d["filing_bs_k"].items()}       # ILS m, filing 30.09.2026
ft = d["filing_text"]
FY = ["FY 2021", "FY 2022", "FY 2023", "FY 2024", "FY 2025"]

hdr(f"Airport City Ltd (TASE {d['id']}, {d['name']}) - triage calculation, scan of 28.11.2026")
p("Price (ILS), Bizportal last price", price)
p("Price date", d["price_date"])
p("Hurdle r (ILS)", R, "{:.2%}")
print("  " + d["hurdle_note"])

hdr("1. Consistency checks: shares, market value, vendor vs filing")
p("Shares registered for trading, Bizportal (m)", shares, "{:,.3f}")
p("Market value, Bizportal (ILS m)", mcap)
p("Price x shares (ILS m)", price * shares)
p("  difference vs Bizportal market value", price * shares / mcap - 1, "{:.3%}")
p("Vendor (S&P) shares outstanding at filing date (m)", bal["Total Common Shares Outstanding"]["TTM"], "{:,.2f}")
bb9_sh, bb9_ils = ft["buyback_9m_shares_and_ils_m"]
bbp_sh, bbp_ils = ft["buyback_after_period_shares_and_ils_m"]
p("Buyback 1-9/2026 (filing note 5c): shares (m)", bb9_sh / 1e6, "{:,.3f}")
p("Buyback 1-9/2026: ILS m", bb9_ils)
p("  average price paid 1-9/2026 (ILS)", bb9_ils / (bb9_sh / 1e6))
p("  buyback 1-9/2026 as a share of today's market value", bb9_ils / mcap, "{:.2%}")
p("Buyback after 30.09.2026 to report date: shares (m)", bbp_sh / 1e6, "{:,.3f}")
p("Buyback after 30.09.2026: ILS m", bbp_ils)
p("New buyback programme approved 17.11.2026 (ILS m, to 31.03.2027)", ft["new_buyback_program_17_11_2026_ils_m"][0])
q = d["vendor_5q_k"]["Q3/2026"]
for key, fk in (("equity", "equity_owners"), ("minority_eq", "nci"), ("total_assets", None), ("bank_credit", "bank_credit_current")):
    if fk:
        p(f"Vendor Q3/2026 {key} vs filing (ratio)", q[key] / d["filing_bs_k"][fk]["2026-09-30"], "{:.4f}")
p("Vendor (S&P) total common equity Q3/2026 vs filing (ratio)", bal["Total Common Equity"]["TTM"] / bs["equity_owners"], "{:.4f}")
fin_debt = bs["bank_credit_current"] + bs["bank_loans_noncurrent"] + bs["bonds_noncurrent"]
p("Financial debt, filing: bank credit (current) + LT loans + bonds (ILS m)", fin_debt)
p("  vendor (S&P) total debt (ILS m)", bal["Total Debt"]["TTM"])
cash_c = bal["Cash & Equivalents"]["TTM"] + bal["Trading Asset Securities"]["TTM"]
p("Cash + trading securities, vendor (ILS m)", cash_c)
p("  cash, Bizportal Q3/2026 (ILS m)", q["cash"] / K)
net_debt = fin_debt - cash_c
p("Net financial debt (ILS m)", net_debt)

hdr("2. The record (ILS m). Vendor annual FY2021-25 + TTM to 30.09.2026; FFO from the filings FY2023-TTM")
cols = FY + ["TTM"]
rows = [("Revenue", inc["Total Revenue"]), ("  of which rental", inc["Rental Revenue"]),
        ("  of which apartment sales/other", inc["Other Revenue"]),
        ("Operating income ex revaluations (S&P)", inc["Operating Income"]),
        ("Interest expense", inc["Interest Expense"]), ("EBT ex unusual items", inc["EBT Excluding Unusual Items"]),
        ("Revaluation gain(+)/loss(-) (S&P asset writedown)", inc["Asset Writedown"]),
        ("Net income to owners (reported)", inc["Net Income"]), ("Operating cash flow", cfs["Operating Cash Flow"]),
        ("Acquisition of real estate (capex)", cfs["Acquisition of Real Estate Assets"]),
        ("Buybacks", cfs["Repurchase of Common Stock"]), ("Depreciation", cfs["Depreciation & Amortization"]),
        ("Stock-based compensation", cfs["Stock-Based Compensation"]), ("Total debt", bal["Total Debt"]),
        ("Cash", bal["Cash & Equivalents"]), ("Deferred tax liability", bal["Long-Term Deferred Tax Liabilities"]),
        ("Equity to owners", bal["Total Common Equity"]), ("Shares outstanding (m)", bal["Total Common Shares Outstanding"])]
print(f"{'':<50}" + "".join(f"{c:>10}" for c in cols))
for lab, ser in rows:
    print(f"{lab:<50}" + "".join(f"{(ser.get(c) if ser.get(c) is not None else float('nan')):>10,.1f}" for c in cols))
print("Years obtained: 5 fiscal years (FY2021-FY2025) from the vendor + TTM; FFO by the ISA method for FY2023-FY2025 and")
print("1-9/2025, 1-9/2026 from the company's own reports. Shorter than a cycle: cycle_window_short.")

fa = d["filing_ffo_annual_k"]
f9 = d["filing_ffo_9m_ils_m"]
ffo = {y: fa["ffo_isa_owners"][y] / K for y in ("FY2023", "FY2024", "FY2025")}
ffo["TTM"] = ffo["FY2025"] + f9["ffo_isa_owners"][0] - f9["ffo_isa_owners"][1]
affo = {y: fa["affo_mgmt_owners"][y] / K for y in ("FY2023", "FY2024", "FY2025")}
affo["TTM"] = affo["FY2025"] + f9["affo_mgmt_owners"][0] - f9["affo_mgmt_owners"][1]
sh_avg = {"FY2023": inc["Basic Shares Outstanding"]["FY 2023"], "FY2024": inc["Basic Shares Outstanding"]["FY 2024"],
          "FY2025": inc["Basic Shares Outstanding"]["FY 2025"], "TTM": inc["Basic Shares Outstanding"]["TTM"]}
print()
print(f"{'':<50}" + "".join(f"{c:>10}" for c in ("FY2023", "FY2024", "FY2025", "TTM")))
print(f"{'FFO, ISA method, to owners (filing)':<50}" + "".join(f"{ffo[c]:>10,.1f}" for c in ffo))
print(f"{'AFFO, management (real, ex CPI linkage) (filing)':<50}" + "".join(f"{affo[c]:>10,.1f}" for c in affo))
print(f"{'Average shares, vendor (m)':<50}" + "".join(f"{sh_avg[c]:>10,.1f}" for c in sh_avg))
ffo_ps = {c: ffo[c] / sh_avg[c] for c in ffo}
print(f"{'FFO per share (ILS)':<50}" + "".join(f"{ffo_ps[c]:>10,.2f}" for c in ffo_ps))
g_ffo_ps = (ffo_ps["TTM"] / ffo_ps["FY2023"]) ** (1 / 2.75) - 1
p("FFO per share growth FY2023 -> TTM 09/2026 (2.75 years, per year)", g_ffo_ps, "{:.2%}")
bvps = {c: bal["Total Common Equity"][c] / bal["Total Common Shares Outstanding"][c] for c in ("FY 2021", "TTM")}
g_bv = (bvps["TTM"] / bvps["FY 2021"]) ** (1 / 4.75) - 1
p("Book value per share FY2021 -> 09/2026 (per year, includes revaluations)", g_bv, "{:.2%}")
sh_chg = bal["Total Common Shares Outstanding"]["TTM"] / bal["Total Common Shares Outstanding"]["FY 2021"] - 1
p("Change in shares outstanding FY2021 -> 09/2026", sh_chg, "{:.2%}")
p("NOI income properties FY2025 / FY2024 (filing, ILS m)", f"{ft['noi_income_props_fy_ils_m_2025_2024'][0]:,.0f} / {ft['noi_income_props_fy_ils_m_2025_2024'][1]:,.0f}")
p("NOI income properties 1-9/2026 / 1-9/2025 (filing, ILS m)", f"{ft['noi_income_props_9m_ils_m_2026_2025'][0]:,.0f} / {ft['noi_income_props_9m_ils_m_2026_2025'][1]:,.0f}")
p("Occupancy Israel / abroad (filing, %)", f"{ft['occupancy_israel_pct_abroad_pct'][0]:.0f} / {ft['occupancy_israel_pct_abroad_pct'][1]:.0f}")
p("Revaluation share of TTM pre-tax income (S&P)", inc["Asset Writedown"]["TTM"] / inc["Pretax Income"]["TTM"], "{:.1%}")

hdr("3. Owner earnings (d1), cash conversion, return on tangible capital")
dep = cfs["Depreciation & Amortization"]["TTM"]
sbc = cfs["Stock-Based Compensation"]["TTM"]
maint = dep  # d1 floor: maintenance capex at least depreciation; property maintenance capex not disclosed in what was read
oe_lev = ffo["TTM"] - maint   # ISA FFO already deducts share-based payment (AFFO adds it back)
p("FFO ISA to owners TTM (ILS m)", ffo["TTM"])
p("  less maintenance capex at the d1 floor (= depreciation) (ILS m)", maint)
p("  stock-based compensation, already a cost inside ISA FFO (ILS m)", sbc)
p("Owner earnings, levered, to owners TTM (ILS m)", oe_lev)
p("Owner earnings yield on market value", oe_lev / mcap, "{:.2%}")
p("AFFO (real) yield on market value [CPI linkage added back; not the charter's basis]", affo["TTM"] / mcap, "{:.2%}")
p("Operating cash flow TTM / FFO TTM", cfs["Operating Cash Flow"]["TTM"] / ffo["TTM"], "{:.2f}")
p("Mean OCF FY2021-25 / mean EBT ex unusual FY2021-25", statistics.mean(cfs["Operating Cash Flow"][y] for y in FY) /
  statistics.mean(inc["EBT Excluding Unusual Items"][y] for y in FY), "{:.2f}")
margins = [inc["Operating Income"][y] / inc["Total Revenue"][y] for y in FY]
tang_cap = bs["total_equity"] + net_debt
p("Pre-tax return on tangible capital, TTM EBIT ex reval / (equity + net debt)", inc["Operating Income"]["TTM"] / tang_cap, "{:.2%}")
rotc = [inc["Operating Income"][y] / (bal["Total Common Equity"][y] + bal["Minority Interest"][y] + bal["Total Debt"][y] - bal["Cash & Equivalents"][y]) for y in FY]
p("  FY2021-25 median", statistics.median(rotc), "{:.2%}")
p("  FY2021-25 min", min(rotc), "{:.2%}")
p("FFO to owners / owners' equity (TTM), the ROE without revaluations", ffo["TTM"] / bs["equity_owners"], "{:.2%}")
p("Peak/trough test: TTM FFO / mean FFO FY2023-25", ffo["TTM"] / statistics.mean([ffo["FY2023"], ffo["FY2024"], ffo["FY2025"]]), "{:.2f}")

hdr("4. Value range")
# 4a. EPRA-style NTA (d7, flag epra_nta)
own_share = bs["equity_owners"] / bs["total_equity"]
nta_low = bs["equity_owners"] - bbp_ils
nta_base = bs["equity_owners"] + bs["deferred_tax"] * own_share - bbp_ils
nta_high = bs["equity_owners"] + bs["deferred_tax"] - bbp_ils
p("Owners' equity 30.09.2026 (filing, ILS m)", bs["equity_owners"])
p("Deferred tax liability 30.09.2026 (filing, ILS m)", bs["deferred_tax"])
p("  owners' share of equity (used to apportion DTL; derived)", own_share, "{:.4f}")
p("  less buybacks after 30.09.2026 (cash out, ILS m)", bbp_ils)
p("Book per share, low (DTL kept as a liability)", nta_low / shares)
p("EPRA-style NTA per share, base (DTL on owners' share added back) [epra_nta]", nta_base / shares)
p("NTA per share, high (all DTL added back)", nta_high / shares)
p("Price / book", price / (nta_low / shares), "{:.3f}")
p("Price / NTA base", price / (nta_base / shares), "{:.3f}")

# 4b. EPV (d2, d3) on EBIT ex revaluations
ne = cv.normalised_ebit(inc["Total Revenue"]["TTM"], [inc["Operating Income"][y] for y in FY], [inc["Total Revenue"][y] for y in FY])
p("Operating margins FY2021-25 (ex revaluations)", ", ".join(f"{m:.1%}" for m in margins))
p("Cyclical by d2?", str(ne.cyclical))
p("m_norm (median)", ne.m_norm, "{:.2%}")
p("EBIT_norm (ILS m)", ne.ebit_norm)
oe_u = cv.unlevered_owner_earnings(ne.ebit_norm, 0.0, TAX, dep, maint)
p("Unlevered owner earnings (ILS m)", oe_u)
epv_ops = cv.epv_operations(oe_u, R)
p("EPV of operations at r = 10% (ILS m)", epv_ops)
yt = d["filing_yield_table_ils_m"]["raw_numbers_in_order"]
nonincome, rights = -yt[3], -yt[4]
p("Non-income real estate at fair value (filing yield table, ILS m)", nonincome)
p("Building rights inside income properties (filing yield table, ILS m)", rights)
p("  land and rights together (ILS m); share of investment property + PP&E", f"{nonincome + rights:,.0f}; {(nonincome + rights) / (bs['investment_property'] + bs['ppe']):.1%}")
opcost = inc["Property Expenses"]["TTM"] + inc["Selling, General & Administrative"]["TTM"]
xc = cv.excess_cash(cash_c, opcost)
p("Excess cash (cash + securities less two months of operating costs, ILS m)", xc)
common = dict(excess_c=xc, debt=fin_debt, nci=bs["nci"] + bs["nci_purchase_liability"])
eq_epv_noland = cv.equity_bridge(epv_ops, **common) - bbp_ils
eq_epv_land = cv.equity_bridge(epv_ops, non_operating_assets=nonincome + rights, **common) - bbp_ils
eq_epv_land_net = cv.equity_bridge(epv_ops, non_operating_assets=(nonincome + rights) * (1 - TAX), **common) - bbp_ils
p("EPV equity, land at zero (ILS m) / per share", f"{eq_epv_noland:,.0f} / {eq_epv_noland / shares:,.2f}")
p("EPV equity, land and rights at book (ILS m) / per share", f"{eq_epv_land:,.0f} / {eq_epv_land / shares:,.2f}")
p("EPV equity, land and rights at book less 23% tax (ILS m) / per share", f"{eq_epv_land_net:,.0f} / {eq_epv_land_net / shares:,.2f}")
print("  Leases: no separate lease liability line in the balance sheet read; other long-term liabilities of")
print(f"  ILS {bs['other_lt_liabilities']:,.0f}m are not treated as debt (content not read). No preferred shares.")

# 4c. DCF (d4): growth capped; reinvestment charged at the appraisal yield as the incremental return
roiic = d["filing_yield_table_ils_m"]["weighted_yield_israel_pct"] / 100
reinv = statistics.mean(-cfs["Acquisition of Real Estate Assets"][y] for y in FY) / oe_u
g1 = cv.growth_cap(g_ffo_ps, reinv, roiic)
dcf = cv.dcf_operations(oe_u, R, g1, roiic)
p("Reinvestment rate: mean FY2021-25 real-estate acquisitions / unlevered OE [derived]", reinv, "{:.2%}")
print("  FFO/share growth is inflated by buybacks (-16% shares) and CPI-linked rents; the cap uses reinvestment x ROIIC")
eq_dcf_land = cv.equity_bridge(dcf.operations_value, non_operating_assets=nonincome + rights, **common) - bbp_ils
p("DCF g1 = min(FFO/share growth, reinvestment x ROIIC, 10%)", g1, "{:.2%}")
p("Incremental return = weighted appraisal yield, Israel (filing) [derived]", roiic, "{:.2%}")
p("DCF operations (ILS m); terminal share", f"{dcf.operations_value:,.0f}; {dcf.terminal_share:.1%}")
p("DCF equity, land at book, per share", eq_dcf_land / shares)
dcf0 = cv.dcf_operations(oe_u, R, 0.0, None)
p("DCF at zero growth, land at book, per share", (cv.equity_bridge(dcf0.operations_value, non_operating_assets=nonincome + rights, **common) - bbp_ils) / shares)

# 4d. Implied yield and implied growth (d8)
ev = cv.enterprise_value(mcap, fin_debt, cash_c, nci=bs["nci"] + bs["nci_purchase_liability"])
p("Enterprise value (ILS m)", ev)
p("EV / EBIT_norm (pre-tax multiple)", ev / ne.ebit_norm, "{:.2f}")
p("EBIT_norm / EV (pre-tax yield)", ne.ebit_norm / ev, "{:.2%}")
ev_ops = ev - nonincome - rights
p("EV less land and rights at book (ILS m)", ev_ops)
ig = cv.implied_growth(ev_ops, oe_u, R, None)
p("Implied ten-year OE growth, land at book (growth free of reinvestment, d8 generous)", ig, "{:.2%}")
ig_all = cv.implied_growth(ev, oe_u, R, None)
p("Implied ten-year OE growth if the land is worth nothing (same basis)", ig_all, "{:.2%}")
print("  With reinvestment charged at ROIIC 7.03% < r, growth lowers value, so no charged growth rate reaches EV;")
print("  the generous variant is the only well-defined reading here.")
props_book = bs["investment_property"] + bs["ppe"]
p("Investment property + PP&E at book (ILS m)", props_book)
p("Market-implied value of all property, EV (ILS m) / book", f"{ev:,.0f} / {ev / props_book:.3f}")

hdr("5. Low / base / high, tier, margin, line")
low = min(eq_epv_land_net, nta_low) / shares
base = nta_base / shares
high = nta_high / shares
p("Low (EPV at 10% with land at book less tax)", low)
p("Base (EPRA-style NTA, appraisal values)", base)
p("High (book plus all deferred tax)", high)
p("Method spread: NTA base vs EPV (land at book) per share", f"{base:,.2f} vs {eq_epv_land / shares:,.2f} ({base / (eq_epv_land / shares) - 1:.1%})")
m = cv.required_margin("C", ["derived_tier2_field"])
p("Tier C (asset case, private-owner value) required margin", m.total_margin, "{:.0%}")
for n in m.notes:
    print("  note:", n)
print("  data addition: derived_tier2_field (+5): the DTL add-back is apportioned by code (EPRA-style, flag epra_nta).")
print("  cycle_window_short is not added: d11 applies a data addition to a Tier C asset case only where the asset")
print("  figures are derived or unreconciled; equity, DTL and debt are read from the 30.09.2026 filing and reconcile")
print("  with the vendor to the thousand. The appraisals themselves are NOT verified (see the memo).")
line = base * m.buy_fraction
p("Highest price that leaves the margin on the base (ILS)", line)
p("Price / base", price / base, "{:.3f}")
p("Price / line", price / line, "{:.3f}")
p("Covenant check: net financial debt / TTM NOI (covenant <= 15)", net_debt / yt[6], "{:.2f}")
p("CPI: +1% CPI adds to finance cost (filing, ILS m)", ft["cpi_1pct_finance_cost_ils_m"][0])
p("Bond effective rates, CPI-linked / nominal (filing, %)", f"{ft['bond_eff_rate_linked_and_nominal_pct'][0]} / {ft['bond_eff_rate_linked_and_nominal_pct'][1]}")
p("Controller JOEL (100% Equital) stake at the 2025 report (%)", ft["controller_joel_stake_pct_at_ar2025"][0])
p("Chairman (controller) management fee, monthly ILS (2025 report)", ft["chairman_mgmt_fee_monthly_ils"][0], "{:,.0f}")
p("Services from Israel Oil Co. (controller group), monthly cap ILS", ft["services_from_hanal_monthly_cap_ils"][0], "{:,.0f}")
