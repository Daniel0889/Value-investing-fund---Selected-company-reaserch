"""Red-team check of the DROP: InMode Ltd. (INMD), CIK 1742692.

Price 12.90 USD on 2026-11-27 (Nasdaq last sale, triage batch file). Run date 28.11.2026.
Hurdle r = 10% (US 10y 4.94% on 27.11.2026; max(10%, y+3)).
The DROP rests on one fact: price / base value (0.75) is far above the share the tier table allows.
This script tests whether that holds under every tier the record could support (d11, tier table).
Inputs:
  base value 17.28/share  - first reader's EPV (us_1742692.txt: TTM GAAP EBIT 65.8m, tax 15.6%,
                            excess cash 461.4m from the Q3 2026 release 11.11.2026, leases 6.8m, 58.248m shares)
  high value 26.88/share  - first reader's EPV on the d2 median margin 35.3% (boom-year margins)
  liquid assets at 31.12.2025 from companyfacts (20-F): cash 302.5m + marketable securities 83.6m
  (bank deposits untagged), cover shares 63,358,750 - read from the local companyfacts copy.
Usage: python3 -I us_1742692_challenge.py <companyfacts.json.gz> <repo_root>
"""
import gzip
import json
import sys

sys.path.insert(0, sys.argv[2] + "/lib")
import charter_valuation as cv  # noqa: E402

PRICE, PRICE_DATE = 12.90, "2026-11-27"
BASE, HIGH = 17.28, 26.88      # first reader's printout us_1742692.txt
cf = json.load(gzip.open(sys.argv[1]))
g = cf["facts"]["us-gaap"]


def inst20f(tag, end):
    v = [x for x in list(g[tag]["units"].values())[0] if x["end"] == end and x["form"].startswith("20-F")]
    return v[-1]["val"] / 1e6 if v else None


cash = inst20f("CashAndCashEquivalentsAtCarryingValue", "2025-12-31")
ms = inst20f("MarketableSecuritiesCurrent", "2025-12-31")
cover = cf["facts"]["dei"]["EntityCommonStockSharesOutstanding"]["units"]["shares"][-1]
print(f"InMode Ltd. (INMD) CIK 1742692 | price {PRICE} USD on {PRICE_DATE} | r = {cv.hurdle(0.0494):.0%}")
print(f"20-F 31.12.2025: cash {cash:,.1f} + marketable securities {ms:,.1f} = {cash+ms:,.1f}m (deposits untagged);"
      f" cover shares {cover['val']:,} @ {cover['end']}")
print(f"Price / base {PRICE/BASE:.2f}; price / high {PRICE/HIGH:.2f}")
print("\nTier test (line = base x (1 - required margin)); data flag history_7_to_9_years (nine years):")
cases = [
    ("A, nine years", cv.required_margin("A", ["history_7_to_9_years"]), BASE),
    ("B, nine years", cv.required_margin("B", ["history_7_to_9_years"]), BASE),
    ("B, nine years + derived share count", cv.required_margin("B", ["history_7_to_9_years", "derived_tier2_field"]), BASE),
    ("D on B, nine years + derived share count (first reader)",
     cv.required_margin("D", ["history_7_to_9_years", "derived_tier2_field"], underlying_tier="B"), BASE),
    ("D on B on the d2 'post-cure' high value 26.88",
     cv.required_margin("D", ["history_7_to_9_years", "derived_tier2_field"], underlying_tier="B"), HIGH),
    ("C private-owner, nine years", cv.required_margin("C", ["history_7_to_9_years"]), BASE),
]
for label, mr, v in cases:
    line = v * mr.buy_fraction
    print(f"  {label:58s} margin {mr.total_margin:.0%} line {line:6.2f}  price/line {PRICE/line:4.2f}")
