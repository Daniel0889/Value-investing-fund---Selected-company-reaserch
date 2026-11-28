"""Red-team recomputation: Airport City Ltd (TASE security 1095835), scan of 28.11.2026.

Independent of the first reader's il_1095835.py (written before reading it).
Price: ILS 59.63, Bizportal last price, 27.11.2026 (batch file).
Hurdle: ILS r = 10% = max(10%, 4.19% + 3) - 10-year government bond 0537 gross yield 4.19%
on 27.11.2026 (Bizportal, a single bond).
Sources, each marked beside the figure:
  [Q3]   Q3/2026 interim report (approved 17.11.2026), English machine translation and Hebrew
         text read on financialreports.eu (Maya not reachable). ILS thousands unless noted.
  [AR25] Annual report 2025 (Hebrew text, financialreports.eu), regulation 24A share table.
  [SA]   Vendor annual table (S&P Global via stockanalysis.com), ILS millions.
  [BP]   Bizportal general view, 27.11.2026: market value ILS thousands.
Charter references: framework.md d2, d3, d7, d11, (h) h2-h3; charter lanes (charter_rev4_draft.md).
Run: python3 il_1095835_challenge.py > il_1095835_challenge.txt
"""
import statistics as st

ID, NAME = "1095835", "Airport City Ltd (ארפורט סיטי)"
PRICE, PRICE_DATE = 59.63, "2026-11-27"
R = max(0.10, 0.0419 + 0.03)
TAX = 0.23                      # Israeli corporate tax rate (statutory)

# ---------------- balance sheet 30.09.2026, ILS thousands [Q3, consolidated statement of financial position]
cash = 1_502_420
mkt_securities = 620_528
st_investments = 5_129
bank_credit_current = 1_161_633  # credit from banks and others incl. current maturities of bonds
loans_lt = 124_399
bonds_lt = 5_366_931
deferred_tax = 1_994_529
other_lt_liab = 220_105         # up from 106,876 at 31.12.2025: nature not read
equity_owners = 10_380_260
nci = 248_480
equity_total = 10_628_740
investment_property = 14_884_028
ppe = 675_362                   # up from 255,279 at 31.12.2025 (hotels entering operation, cost model)
inventory_buildings = 518_734 + 1_101_273
# [Q3 s.3.2] yield table, ILS millions
ip_abroad, ip_nonyield_land, ip_building_rights = 764, 3_057, 1_642
noi_ttm_total, israel_yield = 838, 0.0703

# ---------------- shares [AR25 reg. 24A; Q3 note 5C]
shares_31dec25_ex_dormant = 114_622_813
bought_9m26 = 9_532_166
bought_after_period, paid_after_period_k = 1_098_021, 59_000
shares_30sep = shares_31dec25_ex_dormant - bought_9m26
shares_now = shares_30sep - bought_after_period
mcap_bp_k = 6_202_870           # [BP] 27.11.2026
shares_implied_bp = mcap_bp_k * 1000 / PRICE

# ---------------- earnings [SA] ILS millions, operating income excludes fair-value changes
rev = {"FY2021": 816.17, "FY2022": 903.33, "FY2023": 1021.0, "FY2024": 1096.0, "FY2025": 1149.0, "TTM": 1136.0}
oi = {"FY2021": 642.61, "FY2022": 631.37, "FY2023": 718.2, "FY2024": 767.81, "FY2025": 815.21, "TTM": 776.04}
other_opex = {"FY2021": -69.43, "FY2022": -1.16, "FY2023": 13.7, "FY2024": 1.78, "FY2025": -38.03, "TTM": 29.61}
reval = {"FY2021": 1314.0, "FY2022": 493.06, "FY2023": -148.57, "FY2024": -40.5, "FY2025": 293.36, "TTM": 484.29}
da_ttm = 2.46
re_acq_ttm = 74.12              # [SA] acquisition of real estate assets, TTM (development + improvements, not split)
# FFO, ISA method, to owners, ILS m [AR25 s.2.4 FY2025 495.6; Q3 s.3 9M26 334, 9M25 320]
ffo_fy25, ffo_9m26, ffo_9m25 = 495.6, 334.0, 320.0
indexation_9m26 = 113.0         # [Q3 s.3] CPI indexation inside ISA FFO, 9M 2026

def p(label, v, fmt="{:,.2f}"):
    print(f"  {label:<62} {fmt.format(v)}")

print(f"{NAME}  TASE {ID}   price ILS {PRICE} ({PRICE_DATE})   r = {R:.0%}")
print("Red-team recomputation, scan of 28.11.2026\n")

print("1. Share count")
p("shares ex dormant 31.12.2025 [AR25]", shares_31dec25_ex_dormant, "{:,.0f}")
p("bought back 9M 2026 [Q3 note 5C]", bought_9m26, "{:,.0f}")
p("shares 30.09.2026 (derived)", shares_30sep, "{:,.0f}")
p("bought after the period [Q3 note 5C]", bought_after_period, "{:,.0f}")
p("shares now (derived)", shares_now, "{:,.0f}")
p("shares implied by Bizportal market value / price", shares_implied_bp, "{:,.0f}")
p("difference, derived vs Bizportal-implied (%)", (shares_now / shares_implied_bp - 1) * 100)
p("vendor [SA] TTM count, millions (weighted or stale)", 104.66)
mcap_m = PRICE * shares_now / 1e6
p("market value at derived count, ILS m", mcap_m)

print("\n2. Net debt (no IFRS 16 lease line on the balance sheet read; leases not separately disclosed in text read)")
gross_debt = bank_credit_current + loans_lt + bonds_lt
liquid = cash + mkt_securities + st_investments
net_debt_k = gross_debt - liquid + paid_after_period_k
p("gross financial debt, ILS m", gross_debt / 1e3)
p("cash + securities + short-term investments, ILS m", liquid / 1e3)
p("net debt after post-period buybacks, ILS m", net_debt_k / 1e3)

print("\n3. Normalised operating profit (d2), ex fair-value changes")
margins = {k: oi[k] / rev[k] for k in rev if k != "TTM"}
for k in margins:
    print(f"  {k}: margin {margins[k]:.2%}  other opex {other_opex[k]:+.2f}  revaluation {reval[k]:+.2f}")
m_med = st.median(margins.values())
ebit_med = m_med * rev["TTM"]
oi_ex_other = {k: oi[k] + other_opex[k] for k in oi}  # remove other operating items (gains negative)
m_clean = st.median(oi_ex_other[k] / rev[k] for k in margins)
ebit_clean = m_clean * rev["TTM"]
p("median margin FY21-25", m_med * 100)
p("EBIT_norm = median margin x TTM revenue, ILS m", ebit_med)
p("median margin with other operating items removed", m_clean * 100)
p("EBIT_norm, other items removed, ILS m", ebit_clean)
ebit_norm = min(ebit_med, ebit_clean, oi["TTM"])
p("EBIT_norm used (lowest of the three, TTM 776.04 included), ILS m", ebit_norm)
p("revaluation gains as share of TTM pre-tax income (%)", reval["TTM"] / 1099.0 * 100)

print("\n4. Owner earnings")
ffo_ttm = ffo_fy25 + ffo_9m26 - ffo_9m25
p("FFO (ISA) to owners TTM, ILS m", ffo_ttm)
p("FFO/share, ILS", ffo_ttm * 1e6 / shares_now)
p("FFO yield on market value (%)", ffo_ttm / mcap_m * 100)
p("maintenance capex at the D&A floor, ILS m (IAS 40: almost no D&A)", da_ttm)
p("owner earnings, capex = all TTM real-estate spend (stress), ILS m", ffo_ttm - re_acq_ttm)
p("  its yield on market value (%)", (ffo_ttm - re_acq_ttm) / mcap_m * 100)

print("\n5. Base value (d7 income property: book + deferred tax, EPRA NTA style, flagged)")
owner_share = equity_owners / equity_total
book_now = (equity_owners - paid_after_period_k) / 1e3
nta = book_now + deferred_tax / 1e3 * owner_share
p("owners' equity after post-period buybacks, ILS m", book_now)
p("owners' share of deferred tax, ILS m", deferred_tax / 1e3 * owner_share)
p("book per share, ILS", book_now * 1e6 / shares_now)
p("NTA per share (base), ILS", nta * 1e6 / shares_now)
nta_ps = nta * 1e6 / shares_now
book_ps = book_now * 1e6 / shares_now
# stress: land and building rights (no income) haircut 30% after 23% tax
land = ip_nonyield_land + ip_building_rights
for hc in (0.2, 0.3, 0.5):
    v = (nta - land * hc * (1 - TAX)) * 1e6 / shares_now
    p(f"NTA/share with land+rights cut {hc:.0%} (after tax)", v)
# stress: Israeli income property at a 8% yield instead of 7.03%
ip_israel = investment_property / 1e3 - ip_abroad - land
cut = ip_israel * (1 - israel_yield / 0.08)
p("Israeli income property implied by the yield table, ILS m", ip_israel)
p("NTA/share if Israeli income property were valued at an 8% yield", (nta - cut * (1 - TAX)) * 1e6 / shares_now)

print("\n6. EPV floor (d3), r = 10%")
epv_ops = ebit_norm * (1 - TAX) / R
nci_m = nci / 1e3
epv_eq_noland = epv_ops - net_debt_k / 1e3 - nci_m
epv_eq_land = epv_eq_noland + land
epv_eq_land_taxed = epv_eq_noland + land * (1 - TAX)
p("EPV of operations, ILS m", epv_ops)
p("EPV equity/share, land and rights at zero", epv_eq_noland * 1e6 / shares_now)
p("EPV equity/share, land and rights at book", epv_eq_land * 1e6 / shares_now)
p("EPV equity/share, land and rights at book less 23%", epv_eq_land_taxed * 1e6 / shares_now)
p("note: residential inventory at cost (ILS m) not added (its profit sits in EBIT)", inventory_buildings / 1e3)

print("\n7. Tier, margin, line (d11)")
base_margin, data_add = 0.50, 0.05  # Tier C asset case; +5 derived deferred-tax add-back
req = base_margin + data_add
line_nta = nta_ps * (1 - req)
line_book = book_ps * (1 - base_margin)  # book needs no derived add-back
p("required margin, Tier C on NTA (%)", req * 100)
p("line on NTA, ILS", line_nta)
p("price / line", PRICE / line_nta)
p("price / NTA", PRICE / nta_ps)
p("price / book", PRICE / book_ps)
p("line on book alone (50%), ILS", line_book)
p("WATCH test: price <= 1.25 x line (near-line)", PRICE <= 1.25 * line_nta, "{}")

print("\n8. Leverage and lane checks")
p("net debt / NOI TTM (covenant at most 15)", net_debt_k / 1e3 / noi_ttm_total)
p("net debt / EBIT_norm", net_debt_k / 1e3 / ebit_norm)
p("pre-tax return on equity+net debt, EBIT_norm (%)", ebit_norm / (book_now + nci_m + net_debt_k / 1e3) * 100)
p("land+rights share of investment property (%)", land / (investment_property / 1e3) * 100)
p("buybacks 9M26 + after, ILS m, as % of market value", (519 + 59) / mcap_m * 100)
