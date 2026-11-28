"""Red-team challenge calculation: Palram Industries (1990) Ltd (פלרם), TASE security 644013.

Scan of 28.11.2026. Triage challenge only; not a recommendation.
Price ILS 36.00 on 27.11.2026 (Bizportal generalview, as given in the batch file).
Hurdle r = 10% for ILS: 10-year government bond 0537 gross yield 4.19% on 27.11.2026 (Bizportal),
so r = max(10%, 4.19% + 3) = 10%.

Every input below carries its source. Units: ILS millions unless stated.
  [AR25]  annual report 2025 (financialreports.eu copy of the Maya filing), income statement and
          segment note 25.
  [Q3-26] Q3/2026 interim report (financialreports.eu copy), balance sheet at 30.09.2026 and
          segment note 4 (nine months 2026; Q3/2025).
  [BP5Q]  Bizportal five-quarter vendor table (il_reports_5q.csv), Q4/2025-Q3/2026.
  [SA]    stockanalysis.com vendor table (FY2021-22 operating income and revenue only).
Method: framework.md (d) d2, d3, d11; arithmetic from lib/charter_valuation.py.

The challenge: the first reader applied the group median FY2021-25 operating margin (13.15%) to
trailing revenue. The segment note shows that the point-of-sale displays segment (Palram 4U) made
77.5m of the 227.1m FY2025 operating profit at a 30% margin, with more than 40% of its sales in
Russia [AR25, board report s.1.4.3]; that Russian business has since been cut by a regulatory
change (Russia ended the small-business VAT exemption; segment revenue -29% in 9M/2026, Russia's
share about 20% from about 40%, Bizportal article of 27.11.2026 on the Q3 report). This script
values the group by segment instead.
"""
import statistics
import sys

sys.path.insert(0, "/home/user/value-investing-fund---selected-company-reaserch/lib")
import charter_valuation as cv  # noqa: E402

ID = "644013"
NAME = "Palram Industries (1990) Ltd (פלרם)"
PRICE = 36.00
PRICE_DATE = "2026-11-27"
SHARES_M = 25.725487          # [AR25] regulation 24/26: issued shares less dormant shares
R = cv.hurdle(0.0419)         # ILS, 0537 gross yield 4.19% on 27.11.2026

# ---------------------------------------------------------------- group record
# revenue, operating profit by fiscal year
GROUP = {
    2021: (1817.0, 304.82),            # [SA]
    2022: (1812.0, 154.84),            # [SA]
    2023: (1717.746, 212.455),         # [AR25] income statement
    2024: (1868.407, 304.937),         # [AR25]
    2025: (1725.552, 227.126),         # [AR25]
}
# trailing four quarters [BP5Q]: Q4/2025, Q1/2026, Q2/2026, Q3/2026
REV_Q = [379.509, 402.235, 408.177, 392.939]
OI_Q = [40.750, 49.471, 49.875, 27.899]
REV_TTM = sum(REV_Q)
OI_TTM = sum(OI_Q)
UNALLOC_OTHER_INCOME_9M26 = 9.284   # [Q3-26] note 4: unallocated income (revaluation of
                                    # acquisition liabilities), in group OI, a one-off

# ---------------------------------------------------------------- segment record
# (external revenue, segment operating profit)
SEG = {
    "PVC":        {2023: (398.952, 44.116), 2024: (435.409, 64.499), 2025: (397.874, 40.594),
                   "9M26": (301.614, 28.201)},
    "PC":         {2023: (901.945, 92.443), 2024: (969.488, 134.851), 2025: (848.854, 88.274),
                   "9M26": (624.549, 79.012)},
    "Canopia":    {2023: (274.296, 24.465), 2024: (261.413, 31.967), 2025: (217.100, 19.466),
                   "9M26": (143.991, -11.417)},
    "4U":         {2023: (138.359, 43.579), 2024: (197.960, 71.206), 2025: (258.304, 77.540),
                   "9M26": (133.163, 22.812)},
}
# [AR25] note 25 (FY2023-25), [Q3-26] note 4 (9M/2026)
Q3_25_4U_OI = 21.244          # [Q3-26] note 4, three months to 30.09.2025
SHEET_REV_9M25 = 662 + 313    # [Q3-26] board report s.3.2.3, rounded ILS m (PC + PVC, 9M/2025)

# ---------------------------------------------------------------- balance sheet 30.09.2026 [Q3-26]
CASH = 272.171
STI = 98.688
BANK_CREDIT = 0.198
LEASES = 25.215 + 208.774
CONTINGENT = 0.206 + 0.774
SUB_SHARE_LIAB = 27.250       # liability to buy subsidiary shares (puts)
EMP_BENEFITS = 4.362
NCI_BOOK = 134.274
NET_PPE = 487.64              # [SA] TTM column, cross-check only
NWC_OPER = 289.825 + 36.491 + 489.677 - 152.970 - 84.944   # receivables+other+inventory-payables-other payables [Q3-26]
# tax [AR25]: tax / pretax FY2023-25
TAX = (35.942 + 54.185 + 39.372) / (211.640 + 303.834 + 225.046)
# NCI share of net profit [AR25]: NCI profit / total net profit FY2023-25
NCI_SHARE = (11.363 + 17.956 + 9.395) / (175.698 + 249.649 + 185.674)


def line(t):
    print(t)


def per_share(x):
    return x / SHARES_M


def equity_from_ebit(ebit):
    oe = cv.unlevered_owner_earnings(ebit, 0.0, TAX, 0.0, 0.0)   # Dep = MaintCapEx (floor), cancels
    ops = cv.epv_operations(oe, R)
    nci = max(NCI_BOOK, NCI_SHARE * ops)
    exc = cv.excess_cash(CASH + STI, REV_TTM - OI_TTM)
    eq = cv.equity_bridge(ops, excess_c=exc, debt=BANK_CREDIT, lease_liabilities=LEASES,
                          pension_deficit=EMP_BENEFITS, nci=nci + CONTINGENT + SUB_SHARE_LIAB)
    return oe, ops, nci, exc, eq


line(f"{NAME}, TASE {ID}; price ILS {PRICE:.2f} on {PRICE_DATE}; r = {R:.0%} (0537 4.19% on 27.11.2026)")
line(f"Shares {SHARES_M:.6f}m; market value {PRICE * SHARES_M:.1f}m")
line("")
line("1. Group margins (d2)")
margins = []
for y, (rv, oi) in GROUP.items():
    margins.append(oi / rv)
    line(f"   FY{y}: revenue {rv:8.1f}  OI {oi:6.1f}  margin {oi / rv:6.2%}")
ne = cv.normalised_ebit(REV_TTM, [v[1] for v in GROUP.values()], [v[0] for v in GROUP.values()])
line(f"   median margin {ne.m_norm:.2%}; cyclical by d2 test: {ne.cyclical}")
line(f"   TTM revenue {REV_TTM:.1f}; TTM OI {OI_TTM:.1f}; margin {OI_TTM / REV_TTM:.2%}")
line(f"   Group-rule EBIT_norm = TTM revenue x median margin = {ne.ebit_norm:.1f}  (first reader 208.2)")
line("")
line("2. Segment record (external revenue, segment OI, margin)")
for s, d in SEG.items():
    row = "   " + s.ljust(8)
    for k, (rv, oi) in d.items():
        row += f" {k}: {rv:6.1f}/{oi:6.1f} ({oi / rv:6.1%})"
    line(row)
fy25_total = GROUP[2025][1]
line(f"   4U share of FY2025 group OI: {SEG['4U'][2025][1] / fy25_total:.1%}; "
     f"of FY2024: {SEG['4U'][2024][1] / GROUP[2024][1]:.1%}; of FY2023: {SEG['4U'][2023][1] / GROUP[2023][1]:.1%}")
line("")
line("3. Segment-based normal EBIT")
sheet_m = []
for y in (2023, 2024, 2025):
    rv = SEG["PVC"][y][0] + SEG["PC"][y][0]
    oi = SEG["PVC"][y][1] + SEG["PC"][y][1]
    sheet_m.append(oi / rv)
    line(f"   sheet (PC+PVC) FY{y}: revenue {rv:7.1f} OI {oi:6.1f} margin {oi / rv:6.2%}")
rv9 = SEG["PVC"]["9M26"][0] + SEG["PC"]["9M26"][0]
oi9 = SEG["PVC"]["9M26"][1] + SEG["PC"]["9M26"][1]
line(f"   sheet 9M/2026: revenue {rv9:.1f} OI {oi9:.1f} margin {oi9 / rv9:.2%}")
sheet_rev_fy25 = SEG["PVC"][2025][0] + SEG["PC"][2025][0]
sheet_rev_ttm = rv9 + (sheet_rev_fy25 - SHEET_REV_9M25)
line(f"   sheet TTM revenue = 9M/2026 + (FY2025 - 9M/2025 rounded) = {sheet_rev_ttm:.1f}")
sheet_med = statistics.median(sheet_m)
sheet_norm = sheet_rev_ttm * sheet_med
line(f"   sheet EBIT_norm = TTM sheet revenue x median FY23-25 sheet margin {sheet_med:.2%} = {sheet_norm:.1f}")
u4_run = SEG["4U"]["9M26"][1] * 12 / 9
line(f"   4U run-rate = 9M/2026 OI x 12/9 = {u4_run:.1f} (Q3/2026 alone 5.6 vs {Q3_25_4U_OI:.1f} a year earlier)")
can_base = 0.0
line("   Canopia: 0 in the base (restructuring; 9M/2026 loss of 11.4; FY23-25 median 24.5 in the high case)")
base_ebit = sheet_norm + u4_run + can_base
high_ebit = (statistics.mean(sheet_m) * sheet_rev_ttm + SEG["4U"][2023][1]
             + statistics.median([SEG["Canopia"][y][1] for y in (2023, 2024, 2025)]))
low_ebit = sheet_norm + u4_run + SEG["Canopia"]["9M26"][1] * 12 / 9
line(f"   BASE EBIT {base_ebit:.1f}  | HIGH {high_ebit:.1f} (sheet mean margin, 4U at FY2023, Canopia median)"
     f"  | LOW {low_ebit:.1f} (Canopia loss annualised)")
line(f"   TTM group OI less 9M one-off {OI_TTM - UNALLOC_OTHER_INCOME_9M26:.1f} (cross-check)")
line("")
line("4. EPV (d3) and equity bridge")
line(f"   tax {TAX:.2%}; maintenance capex = depreciation (capex 45.5 < D&A 74.3 in FY2025 [SA]); NCI share {NCI_SHARE:.2%}")
res = {}
for lab, e in (("LOW", low_ebit), ("BASE", base_ebit), ("HIGH", high_ebit), ("GROUP_RULE", ne.ebit_norm)):
    oe, ops, nci, exc, eq = equity_from_ebit(e)
    res[lab] = per_share(eq)
    line(f"   {lab:10s} EBIT {e:6.1f} OE {oe:6.1f} ops {ops:7.1f} excess cash {exc:6.1f} NCI {nci:6.1f}"
         f" equity {eq:7.1f} -> ILS {per_share(eq):6.2f}/share; price/value {PRICE / per_share(eq):.2f}")
line(f"   bridge items: leases {LEASES:.1f}, bank {BANK_CREDIT:.1f}, puts {SUB_SHARE_LIAB:.1f},"
     f" contingent {CONTINGENT:.1f}, employee {EMP_BENEFITS:.1f}")
line("")
line("5. Tier and margin (d11)")
tc = NET_PPE + NWC_OPER
line(f"   tangible operating capital (net PPE + operating NWC) {tc:.1f}; pre-tax return at BASE EBIT {base_ebit / tc:.1%}"
     f", at group rule {ne.ebit_norm / tc:.1%}")
m = cv.required_margin("B", ["cycle_window_short"])
line(f"   Tier B: margin {m.total_margin:.0%} -> line ILS {res['BASE'] * (1 - m.total_margin):.2f} (first reader 33.71)")
md = cv.required_margin("D", ["cycle_window_short"], underlying_tier="B")
line(f"   Tier D (B + cure risk): margin {md.total_margin:.0%} -> line on HIGH (post-cure) ILS {res['HIGH'] * (1 - md.total_margin):.2f}")
line(f"   price / BASE line {PRICE / (res['BASE'] * (1 - m.total_margin)):.2f}; first reader's line vs mine "
     f"{33.71 / (res['BASE'] * (1 - m.total_margin)) - 1:+.1%}")
ev = PRICE * SHARES_M + BANK_CREDIT + LEASES + SUB_SHARE_LIAB + CONTINGENT + NCI_BOOK - (CASH + STI)
line(f"   EV at price {ev:.1f}; EV / BASE EBIT {ev / base_ebit:.1f}x; EV / group-rule EBIT {ev / ne.ebit_norm:.1f}x")
