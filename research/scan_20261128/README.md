# Value scan of 28.11.2026: United States and Israel at the prices of 27.11.2026

The question: after the fall of mid-November 2026, is any business in the two markets priced with the margin of safety that
the fund's Charter Revision 4 requires (10% hurdle, margin by tier)?

Nothing in this folder is a buy signal. A screen pass is a reason to read a company. A triage verdict says only whether a
name deserves the fund's full study. The charter allows a purchase only after that study and its gate.

## Where to start

- `scan_summary_he.md`: the summary in Hebrew (market moves, the six studied names re-priced, the funnels, the triage table).
- `value_scan_20261128.xlsx`: the same as a workbook, with ratios as live formulas and a checks sheet.
- `triage/triage_results.csv` and the memos in `triage/`: the reading results, name by name.

## How the scan ran

| Step | What it did | Files |
|---|---|---|
| 1. Data | Prices of 27.11.2026 (Nasdaq last sale; Bizportal for TASE), SEC XBRL facts, five quarters of vendor tables for Israel, dated rates | `scan_inputs.json` (the dated rates, index levels and the studied names re-priced) |
| 2. Screen | The mechanical lenses and routes of the fund's screen specification, rebuilt in the cloud from public data | `screen_us.py`, `screen_il.py`, tests, `us_funnel.csv`, `il_funnel.csv`, `us_candidates.csv`, `il_candidates.csv`, `us_reading_list.csv`, `il_reading_list.csv`, `SCREEN_NOTES_US.md`, `SCREEN_NOTES_IL.md` |
| 3. Checks | Two independent checks of the screens (data against the sources; code against the specification), then a repair and a re-run | the "Verification" section of each notes file; `us_reading_list_changes.csv` |
| 4. Ten-minute test | For every name on the reading lists: what the business is, whether it is understandable, any obvious disqualifier, what happened since the period end | `triage/ten_minute.csv` |
| 5. Read | For each name that passed: the long record in code, a value range with `lib/charter_valuation.py`, the tier and its margin, a verdict | `triage/<market>_<identifier>.md`, `triage/calc/` |
| 6. Challenge | An independent recomputation of each read and an attack on its thesis; the memo ends with it | the "Challenge" section of each memo; `triage/calc/*_challenge.*` |

`reading_list.csv` joins the two reading lists with the ten-minute verdict and the triage verdict of each name.

## Reading the tables

- **Funnel**: one row per security, one status, one reason. `lens:` and `route:` are passes. `watchlist` is quality at too
  high a price, or a sharp fall with operating profit intact. `quarantined:` means a missing or suspect input: neither
  passed nor rejected. The public funnels carry statuses only, no prices.
- **Triage verdicts**: ADVANCE (deserves the full study now), WATCH (a business worth owning, price above the line),
  DROP, TOO_HARD (outside the circle, or no filing could be read).
- **The line** (`max_price_for_margin`): the highest price that still leaves the required margin on the base value. Where
  the challenge corrected it, `final_max_price_for_margin` holds the corrected figure.

## Limits

- The fund's full screening system lives on the investor's machine. This scan rebuilt what it could from public data and
  says in each notes file where it departs from the specification.
- Israel: five quarters of vendor data, not checked against the filings; Maya and the TASE site were not reachable.
- United States: the filing documents on www.sec.gov were not reachable; figures are XBRL facts, and report text was read
  through company sites and mirrors.
- Not screened to the end, and marked so in the funnels: foreign filers reporting under IFRS, holding companies (no
  look-through NAV), dual-listed shares on the Israeli side, and sectors with no mechanical list (developers,
  exploration, biotech).
- Values are triage estimates on public data. They are not the result of a full study with the 60-item checklist and the
  CIO gate.

## Re-running

The screens and most triage calculations read downloaded data that is not in this repository (SEC frames and company
facts, price lists, vendor pages), so they do not re-run from the repository alone. Each calculation script names its
sources, and the printout beside it (`.txt`) records what it printed on 28.11.2026. These do run from the repository:

```
python3 -I research/scan_20261128/build_summary_he.py
python3 -I research/scan_20261128/build_scan_workbook.py   # then recalculate in LibreOffice or Excel
python3 -I -m pytest -q research/scan_20261128/test_screen_us.py research/scan_20261128/test_screen_il.py
```
