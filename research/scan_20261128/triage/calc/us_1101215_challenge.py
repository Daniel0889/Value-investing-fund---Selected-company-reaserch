"""Red-team check of the DROP: BREAD FINANCIAL HOLDINGS, INC., CIK 1101215, symbol BFH.
Date of work: 28.11.2026. Price 94.15 USD, Nasdaq last sale 27.11.2026 (batch file).
Fact checked: price to tangible book (screen_spec 4.7 gate F.4: ptbv <= 1.2 and pe_norm <= 10).
Source: SEC XBRL companyfacts CIK0001101215 (data.sec.gov, scan cache), 10-Q for 30.09.2026:
  StockholdersEquity, IntangibleAssetsNetIncludingGoodwill, PreferredStockValueOutstanding,
  PreferredStockLiquidationPreferenceValue; dei EntityCommonStockSharesOutstanding (cover).
Run: python3 -I us_1101215_challenge.py <path to CIK0001101215.json.gz>
"""
import gzip, json, sys
sys.path.insert(0, "/home/user/value-investing-fund---selected-company-reaserch/lib")
import charter_valuation as cv

PRICE, PRICE_DATE, END = 94.15, "2026-11-27", "2026-09-30"
d = json.load(gzip.open(sys.argv[1])); g = d["facts"]["us-gaap"]
def inst(tag):
    v = [x["val"] / 1e6 for u in g[tag]["units"].values() for x in u if x["end"] == END and "start" not in x]
    return v[-1]
E = inst("StockholdersEquity"); GWI = inst("IntangibleAssetsNetIncludingGoodwill")
PREF = inst("PreferredStockValueOutstanding"); PREF_LIQ = inst("PreferredStockLiquidationPreferenceValue")
cov = d["facts"]["dei"]["EntityCommonStockSharesOutstanding"]["units"]["shares"][-1]
sh = cov["val"] / 1e6
mcap = PRICE * sh
tbv_common = cv.tangible_book(E, GWI, 0.0) - PREF
tbv_liq = cv.tangible_book(E, GWI, 0.0) - PREF_LIQ
print(f"BFH CIK 1101215 price {PRICE} ({PRICE_DATE}); cover shares {sh:.3f}m at {cov['end']}; mcap {mcap:.0f}m")
print(f"30.09.2026: equity {E:.0f}m, goodwill+intangibles {GWI:.0f}m, preferred carrying {PREF:.0f}m (liquidation {PREF_LIQ:.0f}m)")
print(f"P/B on total equity {mcap/E:.2f} (the screen's 1.04)")
print(f"Tangible common equity {tbv_common:.0f}m = {tbv_common/sh:.2f}/share; P/TBV {mcap/tbv_common:.2f}")
print(f"On liquidation preference: TCE {tbv_liq:.0f}m; P/TBV {mcap/tbv_liq:.2f}")
print(f"F.4 ptbv <= 1.2 -> price at most {1.2*tbv_common/sh:.2f}; passes: {mcap/tbv_common <= 1.2}")
mr = cv.required_margin("B", ["history_7_to_9_years", "derived_tier2_field"])
print(f"Tier B margin {mr.total_margin:.0%}; on first reader base 108.00 line = {108.00*mr.buy_fraction:.2f}; price/base {PRICE/108.00:.2f}")
