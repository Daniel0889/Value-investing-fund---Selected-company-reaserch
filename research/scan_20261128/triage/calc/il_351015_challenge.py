"""Red-team check of the DROP: Hod-Assaf Industries (חד), TASE security 351015. Scan of 28.11.2026.
Not a recommendation. Price ILS 34.23 on 27.11.2026 (Bizportal, batch file). r = 10% (ILS, 0537 4.19% on 27.11.2026).
Checks the one fact the DROP rests on: the price is above EPV value on normal (cyclical) EBIT, even on the
most generous of the d2 candidates. Inputs (ILS m):
  revenue and operating income FY2021-25: stockanalysis.com vendor table (sa_parsed.json); FY2023-25 agree with
    the periodic report 2025 per the first reader (s.4.1);
  bank credit 202.8 at 30.06.2026: Bizportal five-quarter table; leases 25.5 and NCI 5.4: first reader's printout
    il_351015.txt (vendor total debt 228.3 = 202.8 + 25.5);
  shares 12.2905m: Bizportal; tax 22.6%: first reader (vendor FY21-25 effective rate).
"""
import statistics, sys
sys.path.insert(0, "/home/user/value-investing-fund---selected-company-reaserch/lib")
import charter_valuation as cv

PRICE, SH = 34.23, 12.2905
R = cv.hurdle(0.0419)
REV = [1741.0, 1956.0, 1754.0, 2060.0, 1855.0]   # FY2021-25 [vendor]
OI = [147.6, 68.42, 58.75, 117.82, 58.38]         # FY2021-25 [vendor]
DEBT, LEASES, NCI, CASH, TAX = 202.8, 25.5, 5.4, 10.1, 0.226
ne = cv.normalised_ebit(1775.0, OI, REV)
print(f"Hod-Assaf 351015, price {PRICE} on 2026-11-27, r {R:.0%}")
print("margins", [f"{o / r:.2%}" for o, r in zip(OI, REV)], "cyclical:", ne.cyclical)
print(f"d2 candidates: mean {statistics.mean(OI):.1f}, median {statistics.median(OI):.1f}, "
      f"mean rev x median margin {statistics.mean(REV) * ne.m_norm:.1f}; EBIT_norm {ne.ebit_norm:.1f} (first reader 65.5)")
for lab, e in (("EBIT_norm", ne.ebit_norm), ("median EBIT", statistics.median(OI)), ("mean EBIT incl. 2021 windfall", statistics.mean(OI))):
    ops = cv.epv_operations(cv.unlevered_owner_earnings(e, 0, TAX, 0, 0), R)
    eq = cv.equity_bridge(ops, 0.0, 0.0, DEBT - CASH, LEASES, 0.0, NCI)  # all cash netted against debt (generous)
    print(f"  {lab:30s} EBIT {e:6.1f} -> equity {eq:6.1f} = ILS {eq / SH:5.2f}/share; price/value {PRICE / (eq / SH):.2f}; "
          f"Tier B line (40%) {0.6 * eq / SH:5.2f}")
