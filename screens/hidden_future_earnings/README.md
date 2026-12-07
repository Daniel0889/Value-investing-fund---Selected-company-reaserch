# Hidden Future Earnings – institutional equity screen

Search for listed companies whose future earning power is materially above what the
share price reflects, because of material investments that are already made, in
advanced execution or contractually committed (maturity 2027–2031, priority 2027–2029).

**Status: in progress.** Stages 1–2 are complete, Stage 3 (verification of 40 companies)
is running, Stages 4–6 (models, ranking, final report) follow. The final report will be
`output/report_he.md`.

## Universe (assumption)

The request left the universe open. This run covers **US-listed companies** (NYSE, Nasdaq,
NYSE American, including foreign registrants), market cap USD 100M–5B with documented
exceptions. It is the only universe for which the full set of structured financial
statements (SEC XBRL) was reachable from the research environment.

## Pipeline

| Step | Script | What it does | Output |
|---|---|---|---|
| 1a | `src/s1_fetch.py` | Listings with price and market cap (Nasdaq screener), SEC XBRL "frames" for 5 fiscal years and the latest balance sheets, SEC company records | raw files (not committed) |
| 1b | `src/s1_build.py` | One row per listed company: income, cash flow, capex, D&A, R&D, PP&E, construction in progress, intangibles, acquisitions, backlog, returns, leverage, multiples | `panel.csv` (not committed) |
| 1c | `src/s1_screen.py` | Cap band, exclusion of banks/insurers/SPACs, six investment indicators, quality gate | `data/stage1_scored_universe.csv`, `data/stage1_shortlist.csv`, `data/stage1_funnel.json` |
| 1d | `src/s1_refine.py` | Trailing-12-month refresh and quarterly capex path from SEC company facts | merged into Stage 2 |
| 2 | `src/s2_merge.py` | Merges the quantitative track with the event track (`data/events/`, keyword search of filings, presentations and press releases), removes duplicates | `data/stage2_candidates.csv`, `data/stage2_stats.json` |
| 3 | `src/s3_datasheets.py`, `src/s3_evidence.py`, `src/s3_digest.py` | Reported-data sheet and primary-source evidence pack per company; verification files with verdict advance / reject | `data/stage3/` |
| 4–5 | `src/model.py`, `src/s4_rank.py` | Short-form model 2026–2031 (existing business vs. incremental projects), reverse DCF, score out of 100 | `output/ranking.csv` |
| 6 | `src/s6_scenarios.py`, `src/s7_tables.py` | Bear / base / bull for the top five, report tables | `output/scenarios.csv`, `output/final_table.*` |

Valuation follows the fund's Revision 4 constitution (`lib/rev4_value.py`): 10% hurdle,
growth capped, terminal multiple capped at 15x.

## Coverage so far

- Stage 1: 7,332 listings → 2,216 companies in the USD 100M–5B band with structured
  statements (about 85% of the common-stock listings in the band; most of the rest are
  foreign registrants reporting under IFRS, which the SEC frames service does not serve)
  → 2,055 non-financial companies with reported financials → 646 with at least two
  investment indicators → 158 that are also profitable, cash generative and soundly financed.
- Stage 2: event track looked at about 275 companies and kept 105; union with the
  quantitative track after de-duplication: 433 candidates, 37 found by both tracks.
- Stage 3: 40 companies selected for verification.

## Known limits

- IFRS filers enter only through the event track.
- `www.sec.gov` full-text search and filing documents were not reachable; verification
  uses company press releases (wire copies), SEC XBRL data and third-party consensus tables.
- Every figure is tagged as reported, management guidance, consensus or own estimate.
