# US screen, 28.11.2026: notes

Date of the run: Saturday 28.11.2026. Prices: the last US session, Friday 27.11.2026 (a half day), from the Nasdaq quote API per symbol; rows the API could not date keep the Nasdaq list price of 25.11.2026, and every row carries its own `price_date`. Fundamentals: SEC XBRL frames (stage 1) and each company's companyfacts record (stage 2), both fetched from data.sec.gov on 28.11.2026. Price histories (stage 2): api.nasdaq.com daily closes, 10 years, split-adjusted.

**Everything here is a screen estimate that only ranks names for reading. No row is a buy.** The charter allows a purchase only after a full study and its gate (framework (c) steps 3-8).

## Rates (X13)

| rate | value | date | source |
|---|---|---|---|
| US 10-year Treasury par yield (y10) | 4.94% | 2026-11-27 | home.treasury.gov daily yield-curve CSV |
| hurdle r = max(10%, y10 + 3 points) | 10.00% | 2026-11-27 | lib/charter_valuation.hurdle |
| USD/ILS (X5 floor conversion) | 3.293 | 2026-11-27 | Bank of Israel representative rate |
| Moody's Aaa (y_AAA, L3b only) | 6.12% | 2026-10 monthly average | web-search summary of the FRED AAA series; UNVERIFIED and older than ten sessions |

## Output files (this folder)

| file | rows | content |
|---|---|---|
| us_funnel.csv | 5879 | every universe CIK with one final status and its reason; no price, market-value or turnover column (the full funnel stays in the scratchpad, scan/us/screen/us_funnel_full.csv) |
| us_candidates.csv | 167 | every lens or route pass and the watchlist, with metrics, flags and a mechanical value range |
| us_reading_list.csv | 36 | 24 names to read first plus a reserve of 12, why each was chosen, what to check first; `first_run` says whether the name was on the first run's list |
| us_reading_list_changes.csv | 22 | names that left or entered the reading list since the first run, with the cause |
| us_stage_changes.csv | 113 | names whose status changed between stage 1 and stage 2, and why |
| us_anchors.csv | 5 | five sanity anchors |
| us_gate_stats.csv | 54 | pass / fail / missing per gate (spec 10.4) |

Also `us_screen_summary.json` (the counts quoted below), `screen_us.py`, `screen_us_notes.py` (writes this file) and `test_screen_us.py`. Bulk inputs, caches and the per-name state stay in the scratchpad (`scan/us/screen/`, `scan/dl/us_companyfacts/`, `scan/dl/us_price_hist/`, `scan/dl/us_frames_extra/`).

## Funnel: one status per CIK

| status | CIKs |
|---|---|
| no_lens | 1477 |
| excluded:chronic_dilution | 850 |
| excluded:history_gate | 681 |
| quarantined:ifrs_not_loaded | 535 |
| excluded:out_of_mandate | 347 |
| excluded:fund | 310 |
| excluded:spac | 303 |
| dropped_by_design:persistent_losses | 278 |
| no_facts | 172 |
| excluded:neg_equity_debt | 165 |
| dropped_by_design:pre_profit_biotech | 156 |
| quarantined:routing_undetermined | 144 |
| lens:* | 93 |
| quarantined:holdco_nav_not_built | 69 |
| watchlist | 61 |
| excluded:ptp_withholding_nonUS | 33 |
| excluded:trust | 33 |
| quarantined:annual_facts_not_loaded | 31 |
| quarantined:identity_fail | 31 |
| quarantined:late_filer | 31 |
| excluded:debt | 18 |
| excluded:preferred | 14 |
| route:* | 13 |
| quarantined:interest_without_debt_fact | 10 |
| quarantined:ebit_proxy_pbt_plus_intexp | 5 |
| quarantined:life_insurer_ni_op_not_built | 4 |
| liquidity_unmeasured | 3 |
| quarantined:history_break | 3 |
| quarantined:x15_mcap_mismatch | 2 |
| below_floor | 1 |
| excluded:unit | 1 |
| quarantined:corporate_action_after_bs | 1 |
| quarantined:fresh_start_or_bankruptcy | 1 |
| quarantined:no_share_count | 1 |
| quarantined:price_undated | 1 |
| quarantined:successor_issuer | 1 |

Total: 5879 CIKs, the whole universe of `us_universe.csv`. `lens:*` and `route:*` break down as:

| status | CIKs |
|---|---|
| lens:L6 | 20 |
| lens:L1-growth | 17 |
| lens:L1 | 14 |
| lens:L4 | 14 |
| lens:L1;L4 | 7 |
| lens:L5 | 6 |
| route:INS | 6 |
| lens:L4;L5 | 5 |
| route:F | 5 |
| lens:L1-growth;L4 | 2 |
| lens:L2;L6 | 2 |
| route:ASSET | 2 |
| lens:L1;L4;L5 | 1 |
| lens:L2-cyc | 1 |
| lens:L2-cyc;L6 | 1 |
| lens:L2;L2-cyc;L3c | 1 |
| lens:L2;L4 | 1 |
| lens:L5;L6 | 1 |

Survivors per lens and route after stage 2 (a name can pass several), with the spec's reading quota:

| lens | survivors | spec quota |
|---|---|---|
| L1 | 22 | 25 |
| L1-growth | 19 | 5 |
| L2 | 4 | 20 |
| L2-cyc | 3 | 10 |
| L3a | 0 | 30 |
| L3b | 0 | 15 |
| L3c | 1 | 10 |
| L4 | 30 | 30 |
| L5 | 13 | 15 |
| L6 | 24 | 10 |
| F | 5 | 5 |
| INS | 6 | 5 |
| ASSET | 2 | 10 |

L4 is a ranking, not a gate set. Since the verification (spec:US-3) it ranks only names that section 3 and the data-defect checks leave clear, then takes the quota of 30; a name kept out by a data defect that would have ranked inside the quota among all eligible names is quarantined for that defect, and the rest say `L4: eligible but not ranked` or `L4: rank n outside quota` in their no_lens reason. L3b passed no name at a 6.12% Aaa yield (required earnings yield twice that, P/E cap from the library's `graham_pe_cap`).

## Price to base value of the lens and route survivors

| n_survivors | n_with_base | q25 | median | q75 | min | max | below_0.5 | below_0.67 | below_0.75 | below_1.0 |
|---|---|---|---|---|---|---|---|---|---|---|
| 106.0 | 102.0 | 0.898 | 1.299 | 1.94 | 0.21 | 9.917 | 8.0 | 11.0 | 16.0 | 33.0 |

Reading: of 102 survivors with a base value, 33 trade below the screen's base value, 16 below 0.75x (the Tier A buy line), 11 below 0.67x and 8 below 0.5x; the median is 1.299x. The fall of mid-November has produced some names priced below a mechanical base, mostly among smaller and troubled businesses (L2-cyc, L6, routes), and few wide-moat ones. Names far below 0.5x carry `value_outlier` when below 0.2x and are first a data question. The base value is the screen's DCF (Tiers A, B, D) or EPV (Tier C), not a study's value.

## Reading list

| order | list | symbol | name | chosen_for | lens_ranks | price | price_date | mcap_usd_m | suggested_tier | base_value_ps | price_to_base | method_spread | first_run |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | read_first | ADBE | ADOBE INC. | wonderful business at a fair price (L1) | L1=1;L4=9 | 234.79 | 2026-11-27 | 91,380 | A | 294.04 | 0.80 | 87% | yes |
| 2 | read_first | WINA | WINMARK CORP | high-return reinvestor, growth sub-quota (L1-growth) | L1-growth=1 | 262.07 | 2026-11-27 | 933 | A | 209.1 | 1.25 | 77% | yes |
| 3 | read_first | SGA | SAGA COMMUNICATIONS INC | durable business, depressed price, strong balance sheet (L2) | L2=2;L2-cyc=2;L3c=1 | 5.46 | 2026-11-27 | 35 | C | 14.91 | 0.37 | 112% | yes |
| 4 | read_first | MED | MEDIFAST INC | trough cyclical below tangible book (L2-cyc) | L2-cyc=5;L6=8 | 11.665 | 2026-11-27 | 130 | D:A | 55.6 | 0.21 | 12% | yes |
| 5 | read_first | HNNA | HENNESSY ADVISORS INC | Greenblatt return on capital plus earnings yield (L4) | L2=4;L4=1 | 9.89 | 2026-11-27 | 78 | B | 9.05 | 1.09 | 59% | yes |
| 6 | read_first | DXC | DXC Technology Co | cannibal: large share shrinkage funded by free cash (L5) | L5=1 | 15.235 | 2026-11-27 | 2,369 | C | 66.03 | 0.23 | 477% | yes |
| 7 | read_first | HGBL | Heritage Global Inc. | franchise with a recent problem (L6) | L6=3 | 1.05 | 2026-11-27 | 36 | D:A | 0.35 | 2.98 | 8% | yes |
| 8 | read_first | BFH | BREAD FINANCIAL HOLDINGS, INC. | bank route (4.7) | F=1 | 94.15 | 2026-11-27 | 3,574 | C | 136.45 | 0.69 |  | yes |
| 9 | read_first | RDN | RADIAN GROUP INC | insurer route (4.7) | INS=1 | 37.12 | 2026-11-27 | 4,693 | C | 46.31 | 0.80 |  | yes |
| 10 | read_first | BXP | BXP, Inc. | REIT route (4.9) | ASSET=4 | 64.28 | 2026-11-27 | 10,263 | C | 62.02 | 1.04 |  | no |
| 11 | read_first | LULU | lululemon athletica inc. | wonderful business at a fair price (L1) | L1=2;L4=18 | 108.01 | 2026-11-27 | 11,405 | A | 266.19 | 0.41 | 89% | yes |
| 12 | read_first | HLI | HOULIHAN LOKEY, INC. | high-return reinvestor, growth sub-quota (L1-growth) | L1-growth=2;L4=30 | 136.99 | 2026-11-27 | 9,124 | A | 90.36 | 1.52 | 54% | yes |
| 13 | read_first | MNDO | MIND CTI LTD | durable business, depressed price, strong balance sheet (L2) | L2=3;L6=6 | 1.25 | 2026-11-27 | 26 | D:A | 1.44 | 0.87 | 37% | yes |
| 14 | read_first | CPHC | Canterbury Park Holding Corp | trough cyclical below tangible book (L2-cyc) | L2-cyc=10 | 15.55 | 2026-11-27 | 81 | C | 9.98 | 1.56 | 1% | no |
| 15 | read_first | CI | Cigna Group | Greenblatt return on capital plus earnings yield (L4) | L4=2 | 272.07 | 2026-11-27 | 71,691 | B | 275.03 | 0.99 | 22% | yes |
| 16 | read_first | WU | Western Union CO | cannibal: large share shrinkage funded by free cash (L5) | L4=5;L5=2 | 6.435 | 2026-11-27 | 2,008 | B | 11.52 | 0.56 | 0% | no |
| 17 | read_first | SMPL | Simply Good Foods Co | franchise with a recent problem (L6) | L6=4 | 12.58 | 2026-11-27 | 1,093 | D:A | 11.44 | 1.10 | 20% | no |
| 18 | read_first | RM | Regional Management Corp. | bank route (4.7) | F=2 | 33.075 | 2026-11-27 | 296 | C | 49.64 | 0.67 |  | yes |
| 19 | read_first | AMSF | AMERISAFE INC | insurer route (4.7) | INS=2 | 18.23 | 2026-11-27 | 338 | C | 24.21 | 0.75 |  | yes |
| 20 | read_first | UE | Urban Edge Properties | REIT route (4.9) | ASSET=5 | 21.1 | 2026-11-27 | 2,656 | C | 19.63 | 1.07 |  | no |
| 21 | read_first | INTU | INTUIT INC. | wonderful business at a fair price (L1) | L1=4;L4=20 | 271.94 | 2026-11-27 | 71,796 | A | 197.67 | 1.38 | 30% | yes |
| 22 | read_first | TRAK | ReposiTrak, Inc. | high-return reinvestor, growth sub-quota (L1-growth) | L1-growth=3;L4=26 | 6.1 | 2026-11-27 | 111 | A | 4.91 | 1.24 | 59% | yes |
| 23 | read_first | INMD | InMode Ltd. | durable business, depressed price, strong balance sheet (L2) | L2=6;L6=5 | 12.9 | 2026-11-27 | 834 | D:A | 26.39 | 0.49 | 30% | yes |
| 24 | read_first | AMP | AMERIPRISE FINANCIAL INC | Greenblatt return on capital plus earnings yield (L4) | L4=3 | 507.27 | 2026-11-27 | 44,037 | A | 725.48 | 0.70 | 90% | yes |
| 25 | reserve | AMN | AMN HEALTHCARE SERVICES INC | cannibal: large share shrinkage funded by free cash (L5) | L4=10;L5=3 | 35.45 | 2026-11-27 | 1,367 | B | 35.55 | 1.00 | 55% | yes |
| 26 | reserve | CSGP | COSTAR GROUP, INC. | franchise with a recent problem (L6) | L6=7 | 34.92 | 2026-11-27 | 14,050 | D:A | -1.64 |  |  | yes |
| 27 | reserve | OPBK | OP Bancorp | bank route (4.7) | F=5 | 14.36 | 2026-11-27 | 214 | C | 17.17 | 0.84 |  | yes |
| 28 | reserve | EIG | Employers Holdings, Inc. | insurer route (4.7) | INS=7 | 46.56 | 2026-11-27 | 816 | C | 6.16 | 7.56 |  | no |
| 29 | reserve | ACN | Accenture plc | wonderful business at a fair price (L1) | L1=5;L4=15 | 242.05 | 2026-11-27 | 148,251 | A | 146.37 | 1.65 | 19% | no |
| 30 | reserve | QCOM | QUALCOMM INC/DE | high-return reinvestor, growth sub-quota (L1-growth) | L1-growth=4 | 179.27 | 2026-11-27 | 191,819 | A | 113.93 | 1.57 | 74% | yes |
| 31 | reserve | FHI | FEDERATED HERMES, INC. | Greenblatt return on capital plus earnings yield (L4) | L4=4;L5=18 | 60.95 | 2026-11-27 | 4,380 | A | 57.6 | 1.06 | 10% | yes |
| 32 | reserve | LKQ | LKQ CORP | cannibal: large share shrinkage funded by free cash (L5) | L5=5 | 19.86 | 2026-11-27 | 5,013 | B | 59.18 | 0.34 | 87% | yes |
| 33 | reserve | MOH | MOLINA HEALTHCARE, INC. | franchise with a recent problem (L6) | L6=10 | 202.76 | 2026-11-27 | 10,584 | D:A | 318.12 | 0.64 | 48% | no |
| 34 | reserve | PCB | PCB BANCORP | bank route (4.7) | F=6 | 28.74 | 2026-11-27 | 404 | C | 24.78 | 1.16 |  | no |
| 35 | reserve | UVE | UNIVERSAL INSURANCE HOLDINGS, INC. | insurer route (4.7) | INS=9 | 47.63 | 2026-11-27 | 1,318 | C | 66.11 | 0.72 |  | no |
| 36 | reserve | CTSH | COGNIZANT TECHNOLOGY SOLUTIONS CORP | wonderful business at a fair price (L1) | L1=6;L4=17 | 63.42 | 2026-11-27 | 28,351 | A | 52.95 | 1.20 | 6% | no |

Chosen by a round robin over the lenses and routes that have survivors, best rank first, so each is represented; no name twice; names already studied (Alphabet) left out. A lens rank (`lens_ranks`) is the name's place among all names that passed that lens's gates, before the status rules; a better-ranked name that ended quarantined (X7, X15, holdco, EBIT proxy) or below the X5 floor is not on the list, so ranks can start above 1. `check_first` in the CSV lists what a reader must check first. Every name needs the X1 going-concern read and the post-period filings, which the screen did not do. `method_spread` is the gap between the highest and lowest valuation method; above 30% the row carries `methods_disagree` and the reconciliation is the first check (framework d). Bank, insurer and REIT route passes carry Tier C mechanically (spec:US-6); their tier is assigned in reading.

### Names that left or entered the list since the first run

11 names left and 11 entered (the triage's ten-minute verdicts cover the first-run list only; the names that entered have no verdict yet). Causes come from `us_reading_list_changes.csv`, which compares the two runs' gate results and metrics as the screen computed them.

| change | symbol | name | first_run_order | first_run_status | new_order | new_status | traced_to | gates_changed |
|---|---|---|---|---|---|---|---|---|
| left | CTRM | Castor Maritime Inc. | 4.0 | lens:L2-cyc;L3a |  | quarantined:interest_without_debt_fact | spec:US-1/data:US-1 (debt read as zero) | L3a.2 pass->fail |
| left | FF | FutureFuel Corp. | 5.0 | lens:L2-cyc;L3c;L6 |  | quarantined:history_break | data:US-3 (history break) |  |
| left | SITC | SITE Centers Corp. | 11.0 | route:ASSET |  | quarantined:history_break | spec:US-1/data:US-1 (debt read as zero); data:US-3 (history break); data:US-2 (corporate action after the balance sheet) |  |
| left | VISN | Vistance Networks, Inc. | 15.0 | lens:L2-cyc |  | quarantined:history_break | data:US-3 (history break) |  |
| left | SIRI | SIRIUS XM HOLDINGS INC. | 17.0 | lens:L5 |  | no_lens | data:US-7 (split normalisation) | L5.1 pass->fail; L6.4 fail->missing |
| left | ESRT | Empire State Realty Trust, Inc. | 21.0 | route:ASSET |  | no_lens | spec:US-1/data:US-1 (debt read as zero) | A.1 pass->fail; A.2 pass->fail |
| left | CRBG | Corebridge Financial, Inc. | 30.0 | route:INS |  | quarantined:life_insurer_ni_op_not_built | data:US-10 (life insurer) |  |
| left | DOUG | Douglas Elliman Inc. | 31.0 | route:ASSET |  | quarantined:routing_undetermined | data:US-14 (property route) | A.1 pass->-; A.2 pass->- |
| left | BGSF | BGSF, INC. | 34.0 | lens:L2-cyc |  | quarantined:interest_without_debt_fact | spec:US-1/data:US-1 (debt read as zero); data:US-2 (corporate action after the balance sheet) |  |
| left | UPBD | UPBOUND GROUP, INC. | 35.0 | lens:L4 |  | quarantined:interest_without_debt_fact | spec:US-1/data:US-1 (debt read as zero) | L1.5 pass->missing; L1.8 pass->missing; L3c.3 fail->missing; L6.4 fail->missing |
| left | GM | General Motors Co | 36.0 | lens:L5 |  | quarantined:interest_without_debt_fact | spec:US-1/data:US-1 (debt read as zero); data:US-2 (corporate action after the balance sheet) |  |
| entered | BXP | BXP, Inc. |  | route:ASSET | 10.0 | route:ASSET | rebuilt in stage 2 this run (the stage-2 set follows the corrected stage-1 survivors); same status as in the first run: moved up the round robin after names ahead of it left |  |
| entered | CPHC | Canterbury Park Holding Corp |  | lens:L2-cyc | 14.0 | lens:L2-cyc | same status as in the first run: moved up the round robin after names ahead of it left |  |
| entered | WU | Western Union CO |  | lens:L4 | 16.0 | lens:L4;L5 | spec:US-1/data:US-1 (debt read as zero); gate results changed with the corrected inputs | L5.2 fail->pass |
| entered | SMPL | Simply Good Foods Co |  | no_lens | 17.0 | lens:L6 | rebuilt in stage 2 this run (the stage-2 set follows the corrected stage-1 survivors); gate results changed with the corrected inputs | L1.1 pass->fail; L1.8 missing->pass; L2.3 fail->pass; L2c.2 fail->pass; L3c.3 missing->fail; L6.2 fail->pass |
| entered | UE | Urban Edge Properties |  | route:ASSET | 20.0 | route:ASSET | rebuilt in stage 2 this run (the stage-2 set follows the corrected stage-1 survivors); same status as in the first run: moved up the round robin after names ahead of it left |  |
| entered | EIG | Employers Holdings, Inc. |  | route:INS | 28.0 | route:INS | same status as in the first run: moved up the round robin after names ahead of it left |  |
| entered | ACN | Accenture plc |  | lens:L1 | 29.0 | lens:L1;L4 | spec:US-3 (L4 now ranked among clear names only) |  |
| entered | MOH | MOLINA HEALTHCARE, INC. |  | lens:L6 | 33.0 | lens:L6 | same status as in the first run: moved up the round robin after names ahead of it left | L1.4 pass->fail |
| entered | PCB | PCB BANCORP |  | route:F | 34.0 | route:F | same status as in the first run: moved up the round robin after names ahead of it left |  |
| entered | UVE | UNIVERSAL INSURANCE HOLDINGS, INC. |  | route:INS | 35.0 | route:INS | same status as in the first run: moved up the round robin after names ahead of it left |  |
| entered | CTSH | COGNIZANT TECHNOLOGY SOLUTIONS CORP |  | lens:L1 | 36.0 | lens:L1;L4 | spec:US-3 (L4 now ranked among clear names only) |  |

## Second stage

Stage 2 took 300 CIKs: every stage-1 lens and route survivor (pass or pending), the watchlist, names quarantined only for a defect stage 2 can clear, the anchors and the studied names, then the next names by rank. For each, companyfacts and 10 years of daily prices were fetched (one connection; SEC at most 2 a second, Nasdaq about 1 a second), and the row was rebuilt: fiscal years from the 10-K family facts, latest-filed values (never a proxy statement), true TTM = FY + year-to-date of the latest 10-Q - the prior year-to-date for every duration field including the one-offs, the latest balance sheet, the latest cover-page share count, X8 split normalisation, the X15 rebuild, operating income from Revenues - CostsAndExpenses or GrossProfit - OperatingExpenses where OperatingIncomeLoss is absent, and the X7 identities. Rebuilt: 300; companyfacts missing: 0. Status changed for 113 names:

| stage1_status | stage2_status | names |
|---|---|---|
| pending_stage2 | no_lens | 20 |
| pending_stage2 | lens:L1 | 14 |
| pending_stage2 | watchlist | 11 |
| quarantined:interest_without_debt_fact | no_lens | 10 |
| pending_stage2 | lens:L6 | 8 |
| lens:L4 | lens:L1;L4 | 6 |
| quarantined:ebit_proxy_pbt_plus_intexp | no_lens | 6 |
| quarantined:identity_fail | no_lens | 5 |
| lens:L6 | no_lens | 2 |
| lens:L4 | no_lens | 2 |
| lens:L6 | lens:L2;L6 | 2 |
| lens:L1-growth | lens:L1-growth;L4 | 1 |
| lens:L3a | below_floor | 1 |
| lens:L2-cyc;L3b | lens:L2;L2-cyc;L3c | 1 |
| lens:L4 | lens:L4;L5 | 1 |
| lens:L3b;L6 | lens:L6 | 1 |
| lens:L6 | quarantined:corporate_action_after_bs | 1 |
| lens:L4;L5 | no_lens | 1 |
| lens:L6 | quarantined:fresh_start_or_bankruptcy | 1 |
| lens:L5 | no_lens | 1 |
| lens:L4;L5 | lens:L1;L4;L5 | 1 |
| lens:L4 | lens:L6 | 1 |
| quarantined:ebit_proxy_pbt_plus_intexp | dropped_by_design:persistent_losses | 1 |
| pending_stage2 | quarantined:interest_without_debt_fact | 1 |
| no_lens | watchlist | 1 |
| quarantined:ebit_proxy_pbt_plus_intexp | quarantined:interest_without_debt_fact | 1 |
| quarantined:ebit_proxy_pbt_plus_intexp | watchlist | 1 |
| quarantined:int_exp_missing | lens:L6 | 1 |
| quarantined:interest_without_debt_fact | dropped_by_design:persistent_losses | 1 |
| quarantined:ebit_proxy_pbt_plus_intexp | lens:L4 | 1 |
| quarantined:interest_without_debt_fact | lens:L1-growth | 1 |
| quarantined:interest_without_debt_fact | lens:L2;L4 | 1 |
| quarantined:interest_without_debt_fact | lens:L4;L5 | 1 |
| quarantined:interest_without_debt_fact | lens:L6 | 1 |
| quarantined:interest_without_debt_fact | watchlist | 1 |
| quarantined:x15_mcap_mismatch | no_lens | 1 |
| route:ASSET | no_lens | 1 |
| route:F | no_lens | 1 |

`pending_stage2` means a name passed every gate stage 1 could measure and waited for the price-history legs (own_pctile, px_vs_3y_high, px_vs_10y_low). The full list with the measured cause of each change is `us_stage_changes.csv`.

**Unusual-year test.** Each stage-2 pass was re-gated with every year's EBIT_adj and NI_norm (and the TTM) capped at 1.5x the window median of its positive years. 3 names lose a lens that way and carry `passes_on_unusual_year`; the lens they lose is named:

| symbol | name | status | unusual_year_dependence |
|---|---|---|---|
| CPHC | Canterbury Park Holding Corp | lens:L2-cyc | L2-cyc |
| WGO | WINNEBAGO INDUSTRIES INC | lens:L5;L6 | L5 |
| PCB | PCB BANCORP | route:F | F |

Disposal gains, litigation receipts and tax releases that are tagged are removed before this (EBIT_adj, NI_norm with `tax_oneoff`); untagged ones are what this test is for.

## Sanity anchors

| symbol | name | status | ev_ebit_norm | roic_tang_med | own_pctile | px_vs_3y_high | base_value_ps | price_to_base | implied_growth |
|---|---|---|---|---|---|---|---|---|---|
| GOOGL | Alphabet Inc. | watchlist | 26.3 | 0.45 | 51 | 0.68 | 94.75 | 2.90 | 28.0% |
| JPM | JPMORGAN CHASE & CO | no_lens | 5.5 | inf | 93 | 0.89 | 183.9 | 1.76 |  |
| MU | MICRON TECHNOLOGY INC | no_lens | 101.4 | 0.18 | 20 | 0.53 | -12.91 |  |  |
| RIVN | Rivian Automotive, Inc. / DE | dropped_by_design:persistent_losses |  | -1.12 | 0 | 0.50 |  |  |  |
| MNST | Monster Beverage Corp | watchlist | 25.3 | 1.21 | 76 | 0.85 | 17.12 | 2.49 | 23.2% |

- **GOOGL** (Alphabet Inc.): `watchlist`. L1.1-L1.7 pass; L1.8 failed: EV/EBIT_norm 26.3, own_pctile 51. Gates: L1:hist=pass,L1.1=pass,L1.2=pass,L1.3=pass,L1.4=pass,L1.5=pass,L1.6=pass,L1.7=pass,L1.8=fail; L1-growth:growth=fail; L2:hist=pass,L2.1=pass,L2.2=pass,L2.3=fail,L2.4=fail,L2.5=pass; L2-cyc:L2c.1=pass,L2c.2=fail,L2c.3=pass,L2c.4=fail; L3a:L3a.1=fail,L3a.2=fail,L3a.3=pass,L3a.4=pass; L3b:L3b.1=fail,L3b.2=pass,L3b.3=pass,L3b.4=pass,L3b.5=pass,L3b.6=fail,L3b.7=pass; L3c:L3c.1=fail,L3c.2=pass,L3c.3=fail,L3c.4=pass,L3c.5=pass; L5:L5.1=fail,L5.2=fail,L5.3=pass,L5.4=fail; L6:L6.1=pass,L6.2=fail,L6.3=pass,L6.4=fail. Flags: 8k_2.01_or_8.01_after_bs;growth_capex_charged;multi_class;own_pctile_simplified;pref_zero_assumed;roc_fallback;shares_implied_from_eps;split_normalised;tax_oneoff.
- **JPM** (JPMORGAN CHASE & CO): `no_lens`. F:F.3=fail. Gates: F:F.1=pass,F.2=pass,F.3=fail,F.4=fail. Flags: 8k_2.01_or_8.01_after_bs;acquired_returns;capital_negative;ebit_proxy;own_pctile_simplified.
- **MU** (MICRON TECHNOLOGY INC): `no_lens`. L1:L1.1=fail; L1-growth:growth=fail; L2:L2.4=fail; L2-cyc:L2c.2=fail; L3a:L3a.1=fail; L3b:L3b.1=fail; L3c:L3c.1=fail; L4: rank 121 outside quota 30; L5:L5.1=fail; L6:L6.1=fail. Gates: L1:hist=pass,L1.1=fail,L1.2=fail,L1.3=fail,L1.4=fail,L1.5=pass,L1.6=pass,L1.7=pass,L1.8=fail; L1-growth:growth=fail; L2:hist=pass,L2.1=pass,L2.2=pass,L2.3=pass,L2.4=fail,L2.5=fail; L2-cyc:L2c.1=pass,L2c.2=fail,L2c.3=pass,L2c.4=fail; L3a:L3a.1=fail,L3a.2=fail,L3a.3=pass,L3a.4=pass; L3b:L3b.1=fail,L3b.2=fail,L3b.3=pass,L3b.4=pass,L3b.5=pass,L3b.6=fail,L3b.7=fail; L3c:L3c.1=fail,L3c.2=pass,L3c.3=fail,L3c.4=pass,L3c.5=pass; L5:L5.1=fail,L5.2=pass,L5.3=fail,L5.4=fail; L6:L6.1=fail,L6.2=fail,L6.3=pass,L6.4=pass. Flags: growth_capex_charged;own_pctile_simplified;pref_zero_assumed;roc_fallback;ttm_above_norm.
- **RIVN** (Rivian Automotive, Inc. / DE): `dropped_by_design:persistent_losses`. X10: EBIT_adj TTM <= 0 and <= 0 in two of the last three FYs; failed L3a, L2-cyc and L6. Gates: L1:hist=pass,L1.1=fail,L1.2=fail,L1.3=fail,L1.4=fail,L1.5=fail,L1.6=fail,L1.7=fail,L1.8=missing; L1-growth:growth=fail; L2-cyc:L2c.1=fail,L2c.2=pass,L2c.3=pass,L2c.4=missing; L3a:L3a.1=fail,L3a.2=fail,L3a.3=fail,L3a.4=fail; L6:L6.1=fail,L6.2=pass,L6.3=fail,L6.4=pass. Flags: 8k_2.01_or_8.01_after_bs;growth_capex_charged;own_pctile_simplified;split_normalised;tax_oneoff;x3_latest_fy_jump.
- **MNST** (Monster Beverage Corp): `watchlist`. L1.1-L1.7 pass; L1.8 failed: EV/EBIT_norm 25.3, own_pctile 76. Gates: L1:hist=pass,L1.1=pass,L1.2=pass,L1.3=pass,L1.4=pass,L1.5=pass,L1.6=pass,L1.7=pass,L1.8=fail; L1-growth:growth=fail; L2:hist=pass,L2.1=pass,L2.2=pass,L2.3=fail,L2.4=fail,L2.5=pass; L2-cyc:L2c.1=pass,L2c.2=fail,L2c.3=pass,L2c.4=fail; L3a:L3a.1=fail,L3a.2=fail,L3a.3=pass,L3a.4=pass; L3b:L3b.1=fail,L3b.2=pass,L3b.3=pass,L3b.4=pass,L3b.5=pass,L3b.6=fail,L3b.7=pass; L3c:L3c.1=fail,L3c.2=pass,L3c.3=fail,L3c.4=pass,L3c.5=pass; L5:L5.1=fail,L5.2=pass,L5.3=pass,L5.4=fail; L6:L6.1=pass,L6.2=fail,L6.3=pass,L6.4=fail. Flags: acquired_returns;own_pctile_simplified;pref_zero_assumed;split_after_latest_fy;split_normalised.

What the anchors show:
- Alphabet (studied in October as a wide-moat compounder) passes every L1 quality gate and fails only the price gate L1.8 on EV/EBIT_norm, so it lands on the watchlist, as a wonderful business should at a full price. Its screen base value is far below the study's because EBIT_norm takes the ten-year median margin times TTM revenue and the DCF growth is capped by the measured reinvestment rate times the incremental return; the implied growth column says what the price assumes. Its TTM net income includes a large non-operating gain in 2026 (`tax_oneoff`: NI above EBIT), which the normalisation removes.
- JPMorgan routes to the bank lens (4.7) and fails F.3 (equity to assets on reported and HTM-adjusted equity) and the price gate F.4, so `no_lens`: the general lenses never see it, as the spec requires. Its EV/EBIT and ROIC columns are meaningless for a bank (the PBT + interest proxy) and are not used.
- Micron, the deep cyclical, is cyclical by the spec's rule (loss years in W); its EBIT_norm is the cyclical minimum, the TTM is far above it (`ttm_above_norm`), EV/EBIT_norm is above 100 and the EPV is negative after maintenance capex, so no lens takes it at a peak. L2-cyc would take it only at a trough below tangible book.
- Rivian, the loss-maker, is `dropped_by_design:persistent_losses` (X10) and fails L3a, L2-cyc and L6, which do not apply X10.
- Monster Beverage, a net-cash compounder, passes the L1 quality gates and is on the watchlist on price. Its share count doubled after the latest 10-K (a split on the latest cover page); the own-history percentile is computed on the new basis (`split_after_latest_fy`).
- Exxon Mobil was meant as a second cyclical anchor: its listed symbol maps to a new holding-company CIK, and its status is now `quarantined:successor_issuer` (new holding company of CIK 34088 (EXXON MOBIL CORP); the history is filed under the predecessor (successor registration (8-K12B/8-K12G3) 2026-07-01; predecessor delisting or deregistration 2026-07-02; name stem match); X4 history_predecessor not built). Reading must join the two CIKs (data:US-6).

## Gates where missing data dominate (spec 10.4)

| lens | gate | pass | fail | missing | missing_share |
|---|---|---|---|---|---|
| L6 | L6.4 | 197 | 122 | 1416 | 92% |
| L3c | L3c.3 | 13 | 214 | 1259 | 85% |
| INS | INS.2 | 38 | 8 | 26 | 76% |
| L3a | L3a.4 | 1206 | 253 | 499 | 66% |
| L1 | L1.6 | 1111 | 373 | 470 | 56% |
| L1 | L1.5 | 803 | 541 | 610 | 53% |
| L1 | L1.8 | 71 | 913 | 970 | 52% |

These are data problems, not findings: the price-history legs exist only for the stage-2 names, so for every other name they are missing and fail closed (L1.8 own_pctile, L3c.3, L6.4 px_vs_3y_high). A stage-1 name that would pass on them was in stage 2 by construction.

## Flags on the survivors (warning discipline, spec 10.5)

| flag | survivors | share |
|---|---|---|
| own_pctile_simplified | 106 | 100% |
| tierA_candidate | 66 | 62% |
| endogenous_addback | 64 | 60% |
| pref_zero_assumed | 62 | 58% |
| methods_disagree | 56 | 53% |
| acquired_returns | 39 | 37% |
| 8k_2.01_or_8.01_after_bs | 38 | 36% |
| ttm_below_norm | 29 | 27% |
| tax_oneoff | 24 | 23% |
| capital_negative | 19 | 18% |
| oneoff_ttm | 16 | 15% |
| growth_capex_charged | 14 | 13% |
| acquirer | 13 | 12% |
| roc_fallback | 12 | 11% |
| sbc_zero_assumed_some_years | 12 | 11% |
| ebit_proxy | 11 | 10% |
| split_normalised | 8 | 8% |
| ni_common_above_ni_not_used | 8 | 8% |
| ttm_above_norm | 6 | 6% |
| ttm_oneoffs_unadjusted | 6 | 6% |
| temp_equity_debt_like | 5 | 5% |
| debt_fallback_lower_bound | 5 | 5% |
| pending_deal_filings | 5 | 5% |
| value_outlier | 5 | 5% |
| bs_older_than_9_months | 4 | 4% |
| history_lt10 | 4 | 4% |
| shares_implied_from_eps | 4 | 4% |
| interest_without_debt_fact | 4 | 4% |
| ev_negative | 3 | 3% |
| ebit_from_components | 3 | 3% |
| fin_subsidiary_cash_not_credited | 3 | 3% |
| passes_on_unusual_year | 3 | 3% |
| multi_lens | 2 | 2% |
| ni_from_profitloss_no_nci | 2 | 2% |
| aoci_gap | 2 | 2% |
| neg_equity_distributions | 2 | 2% |
| form25_after_bs | 1 | 1% |
| split_after_latest_fy | 1 | 1% |
| adr | 1 | 1% |
| margin_expansion | 1 | 1% |
| as_converted_shares | 1 | 1% |
| x8_split_suspect | 1 | 1% |
| annual_basis | 1 | 1% |

`own_pctile_simplified` fires on almost every survivor by construction (it labels the method, below). `pref_zero_assumed` labels absent preferred stock. No gate leg was tightened or removed in this run; the flags above half are labels, not tests.

## Departures from screen_spec.md, why, and the likely effect

| item | what this run does and why | likely effect |
|---|---|---|
| Universe (spec 1) | SEC company_tickers_exchange is on www.sec.gov, which refuses this container. The frame is the us-gaap Assets-frame filers plus an EDGAR entity-index ticker lookup, joined to the Nasdaq stock list (notes/us_universe.md). | IFRS filers enter only through the ticker lookup; some foreign names are missing. |
| Basis (spec 0.2) | Stage 1 uses the latest FY with the frames TTM where one exists (rev, EBIT, NI, OCF only); stage 2 builds a true TTM from year-to-date facts. A TTM equal to the latest FY because no interim has been filed since is treated as a true TTM; only a TTM that could not be built carries `annual_basis`. | Stage-1 rows outside stage 2 rest more on the annual figure. |
| Operating income untagged (2.1) | Stage 1 uses the labelled PBT + interest proxy only to choose names for stage 2. A final pass that still rests on it is `quarantined:ebit_proxy_pbt_plus_intexp`. Stage 2 builds EBIT from filed components where they exist (`ebit_from_components`). Bank, insurer and REIT routes do not use EBIT. | Filers that tag neither (some industrials and energy firms) cannot pass a general lens. |
| Net income from proxy statements | Panel rows marked suspect_other_filing_unrepaired count as missing NI. Stage 2 reads only 10-K and 10-Q facts. | Removes the DEF 14A error; a few stage-1 rows lose a year. |
| One-offs (2.3) | EBIT_adj uses the tagged impairment, restructuring, disposal and litigation items. The impairment add-back is max(goodwill + intangible impairment, AssetImpairmentCharges), not their sum, because the latter often includes the former. `endogenous_addback` fires when an impairment add-back exceeds 5% of that year's EBIT, or restructuring appears in three or more years [I]. Items are adjusted even where the filer reports them below operating income, which tags cannot show. Stage 1 cannot adjust the quarters of a TTM (`ttm_oneoffs_unadjusted`); stage 2 can. | Some disposal gains booked below EBIT are subtracted from EBIT (understates EBIT_adj: conservative). |
| Debt D (2.1) | Debt is the sum of the primary tags (current debt, long-term debt, commercial paper, finance leases). Where none is filed at the balance-sheet date the largest of the fallback tags (secured, unsecured, notes, convertible notes, lines of credit, DebtInstrumentCarryingAmount and others) is used as a lower bound, flagged `debt_fallback_lower_bound`. No debt tag at all while interest is paid is a quarantine (spec:US-1, data:US-1); no tag and no interest is read as zero and the reading list says so. | A lower bound makes EV and the bridge kinder than the truth; the flag sends the name to the debt note first. |
| Tax rate | t = 25% (21% federal plus 4 points of state) for NI_norm, EPV and the tax-one-off rule; the filing's own rate reconciliation is not read. | Small. |
| SBC untagged | Read as zero in that year and flagged `sbc_zero_assumed_some_years`. | Owner earnings overstated where SBC exists but is untagged; the flag sends it to reading. |
| Maintenance capex (d1) | Floored at Depreciation (framework d1 notation Dep) where tagged, else D&A less amortisation of acquired intangibles, else D&A. The first year of W uses the FY before W for dRev. Full capex is charged where NetPPE or depreciation is missing (`growth_capex_charged`). Since the verification (spec:US-4) an L1.4 failure under that flag is rescued only when the counterfactual that charges just the depreciation floor in those years passes L1.4, and the acquirer leg (FCF after acquisitions > 0) is never rescued. | Conservative owner earnings for reinvesting firms; 51 measured names carry the rescue. |
| Cyclical rule (2.3 vs the library) | The spec's rule (population sd over the median above 0.5, or any EBIT_adj <= 0) is passed to `charter_valuation.normalised_ebit` as `force_cyclical`. The library's own `is_cyclical` uses the sample sd and a strict < 0, so a zero year is not cyclical there; `test_cyclical_rule` records the difference. | None on results; the library function should be aligned. |
| own_pctile (2.3) | Rebuilt only for the stage-2 names, simplified: month-end closes over ten years (Nasdaq, split-adjusted), EV from the split-normalised share count and the balance sheet of the latest FY whose 10-K was filed by that month (filed date from companyfacts), over that FY's EBIT_adj; years with EBIT <= 0 rank above every positive multiple. Values are latest-filed, not as originally filed. At least 36 monthly points are required. Flag `own_pctile_simplified`. | Approximate percentile; restatements and intra-year earnings are not point-in-time. |
| px_vs_3y_high, px_vs_10y_low | From the Nasdaq history (stage 2 only). Elsewhere missing, so the legs fail closed. | L3c and the price leg of L6 can only be passed by stage-2 names. |
| L2.3 in stage 1 | With the history legs pending, stage 1 kept a name only if leg (c) EV/EBIT_norm <= 7 held. In stage 2 all three legs are measured and two of three are required; where (a) and (b) are both missing, (c) at <= 6 with `l23_single_leg`. | Names cheap on (a)+(b) but above 7x were not sent to stage 2 for L2 unless another lens sent them. |
| X1 going concern | Not checked: no auditor or 8-K text in this data. Every row says `x1_going_concern = not_checked` and every reading-list row lists it first. | A going-concern name can be on the list; reading must remove it. |
| X5 turnover | Measured only for stage-2 names: median of close x volume over the last 60 sessions, against ILS 50,000 at the dated Bank of Israel rate. A pass or watchlist name without a measurement is `liquidity_unmeasured` (spec:US-7). | 3 names wait for a turnover measurement. |
| X6 | Only the 550-day test; a missing TTM is `annual_basis`, not a failure. A filer whose loaded facts look stale but whose annual report was filed within 550 days is a load gap, not stale: `quarantined:ifrs_not_loaded` for 20-F and 40-F filers (ifrs-full facts are not loaded), `quarantined:annual_facts_not_loaded` for 10-K filers (data:US-5). | 535 foreign filers are not screened today. |
| X6b | NT forms only; a missed deadline without an NT is not detected. | Small. |
| X7 | Run on the latest FY. Stage-1 failures are carried and retested on companyfacts; a pass outside stage 2 carrying one is quarantined. | Frames artefacts (untagged FX effect) no longer remove names that stage 2 can test. |
| X8 | Implemented: a year-on-year jump outside [0.55, 1.8] within 12% of a simple ratio (2, 3, 4, 5, 10, 20 ...; 1000 for a thousands-scale tag error) is a split and earlier years are rescaled; any other jump sets `x8_split_suspect` and the per-share legs fail as missing. Where weighted shares are missing, NI / basic EPS fills the year (`shares_implied_from_eps`). | IPO-year conversions can read as splits; X3 counts dilution on the normalised series. |
| X3 | On basic weighted shares over W after X8 split normalisation of every CIK, a missing year no longer hiding a split (data:US-7), with no exception for shares issued in acquisitions (the spec has none for the W test). Where diluted shares exceed basic by more than 10%, market value uses as-converted shares; redeemable preferred is carried as debt-like (data:US-4). | 850 CIKs excluded, many of them stock-funded acquirers and young companies whose IPO-year share counts jump. |
| X11 | Address and incorporation (universe build) plus CNY or HKD reporting currency from the non-USD reporter list; the VIE test is not run. | A VIE structure without a China address passes; reading checks it. |
| X13 / y_AAA | The Aaa yield is a monthly average of October 2026 from a search summary of FRED (FRED itself did not answer this container), older than ten sessions. The spec says the run stops; this run computes L3b anyway and labels it. y10 and FX are dated 27.11.2026. | L3b passed no name; a fresher, higher Aaa would only make it stricter. |
| X15 / MCap (2.1) | MCap = shares x the dated primary price. Shares: the latest cover-page count for single-class filers (stage 2: identical duplicates counted once), else CommonStockSharesOutstanding of the latest balance sheet, else weighted basic. For multi-class filers one price is applied to all classes only when the listed classes trade within 5% of each other. A rebuilt cap more than 25% away from Nasdaq's 25.11 cap (scaled to the 27.11 price) is a mismatch: the larger cap is used and a pass carrying it is quarantined. | ADRs without a ratio and dual-class names with different class prices (for example Berkshire) are quarantined, not measured. |
| Routing (3.1) | SIC 6798 is split by capex / revenue with the REIT capex tags (PaymentsToAcquireRealEstate and others, fetched as extra frames); missing data leave it `routing_undetermined`. The holdco test (NCI > 25% of E_nci, EqInv > 30% of TA, equity income > 30% of PBT) runs; H.1 look-through NAV is not built, so holdcos are `quarantined:holdco_nav_not_built`. | 69 holdcos and 144 unrouted names are not measured; Up-C companies with a large NCI fall here. |
| Banks (F.3) | Reported equity already carries AFS losses in AOCI; the economic test deducts the after-tax unrealised HTM loss (HTM cost - fair value). A bank with no HTM tags is taken as having no HTM loss. | An HTM bank with untagged HTM fair value is favoured. |
| Insurers (INS.1, INS.2) | NI_op deducts equity-security FV gains and RealizedInvestmentGainsLosses after tax. The combined ratio uses claims + DAC amortisation + OtherUnderwritingExpense over net premiums; filers that tag neither expense line are missing. SIC 6311-6312 is treated as life (`life`), INS.2 skipped. | Many P&C insurers fail INS.2 as missing. |
| REITs (4.9) | FFO_proxy = NI + RealEstateDepreciationAndAmortization (else D&A) - gains on real-estate sales (else gains on asset disposals), on the TTM for stage-2 rows (spec:US-2; `ffo_basis` in the candidates); the latest FY only where no TTM exists, flagged `annual_basis`. SIC 6500-6553 takes the property route only when income property is more than half of total assets (data:US-14). | Crude; AFFO and maturities are reading items. |
| L6.2, L6.3 | The 8-K item tests (2.06, 4.02, regulatory action) are not available; L6.2 is the earnings test only. L6.3's 24-month maturity test is reduced to current debt <= cash. | L6 misses problems that have not yet hit earnings. |
| L4 | ROC = latest-FY ROTC on EBIT_rank (EBIT_rank / (NWC_op + NetPPE)); ROIC_tang with `roc_fallback` where NetPPE is missing. EY = EBIT_rank / EV. | As specified. |
| Valuation (d1-d11) | Screen estimates per share from the library: EBIT_norm (d2), OE_unlevered with the last-three-FY mean of depreciation and maintenance capex (d3), EPV with the equity bridge (excess cash; debt, operating leases, pension deficit, NCI, preferred deducted), the ten-year DCF with g1 = growth_cap(per-share NI_norm growth on three-year averages, reinvestment rate dIC / sum of NOPAT x ROIIC) and ROIIC = dEBIT_adj x (1 - t) / dIC capped at 100%, NCAV and Dempster (PP&E at zero). Suggested tier: A (median ROIC_tang >= 20%, min >= 10%, net debt <= 1x EBIT_norm, ten years), B (>= 12%, <= 2x), C for asset or depressed-price lenses, D for L6. Base = DCF for A, B and D; EPV for C; NCAV for net-nets. Banks, insurers and REITs get a crude EPV on NI_norm, NI_op or FFO. The tier and margin come from `required_margin`; buy price = base x (1 - margin). | These rank names; a study replaces every input. |
| Stage 2 size | Capped at 300 CIKs as instructed. | Names outside it keep stage-1 rows; their pending legs fail closed. |
| Validation (spec 10.1, 10.6) | The golden fixtures and category-coverage fixtures of lib/test_golden.py are on the investor's machine and were not run. test_screen_us.py checks the metric code on hand-computable cases and against the library. | Reality-mapping errors remain possible; reading is the final defence. |

## Verification (28.11.2026)

Two verifiers checked the first run: one against the data (data:US-n), one against screen_spec.md (spec:US-n); they number their findings separately. Each finding was confirmed or refuted against the data and the specification, every confirmed defect that changes a status, a ranking or the reading list was fixed in `screen_us.py`, and each fixed code defect has a test in `test_screen_us.py` (37 tests, all passing at the time of this run). The last column shows each cited name's status in this run, read from `us_funnel.csv`.

| finding | severity | what | disposition | how | cited names now |
|---|---|---|---|---|---|
| spec:US-1 | high | debt read as zero when the filer uses tags outside the short list | fixed | the fallback debt tags (FALLBACK_DEBT_SINGLE and FALLBACK_DEBT_PAIRS in screen_us.py) as a flagged lower bound (`debt_fallback_lower_bound`); a balance sheet with no debt fact while interest is paid is `quarantined:interest_without_debt_fact`; explicit zeros kept; reading check where debt is read as zero | AKAM: no_lens; MGRC: no_lens; AMN: lens:L4;L5; UPBD: quarantined:interest_without_debt_fact; ESRT: no_lens; HST: no_lens; STWD: dropped_by_design:persistent_losses; KRC: no_lens; HIW: no_lens; AAT: no_lens; SVC: no_lens; CAT: quarantined:interest_without_debt_fact; GM: quarantined:interest_without_debt_fact; LAD: no_lens; SGA: lens:L2;L2-cyc;L3c; LULU: lens:L1;L4; HNNA: lens:L2;L4 |
| data:US-1 | high | stage-2 debt 0 for names with debt; subsidiary cash counted as free | fixed | as spec:US-1; an operating company with equity under 10% of assets gets no cash credit (`fin_subsidiary_cash_not_credited`). PCB's hit was FHLB collateral (the verifier's own false positive): bank route, debt not used | ESRT: no_lens; SVC: no_lens; TRN: no_lens; AAT: no_lens; HIW: no_lens; STWD: dropped_by_design:persistent_losses; TOL: no_lens; MGRC: no_lens; CHKP: no_lens; AKAM: no_lens; HST: no_lens; PRI: quarantined:life_insurer_ni_op_not_built; GM: quarantined:interest_without_debt_fact; AMP: lens:L4; PCB: route:F |
| spec:US-2 | medium | REIT FFO on the latest FY, not the TTM | fixed | FFO_proxy from TTM NI, D&A and gains; latest FY only where no TTM, flagged; `ffo_basis` column | SITC: quarantined:history_break; VNO: no_lens; STWD: dropped_by_design:persistent_losses; ESRT: no_lens; AAT: no_lens; SVC: no_lens |
| data:US-2 | high | SITC winding down and delisting; book and price on different dates | fixed | corporate-action check on the submissions index: deregistration or 8-K items 3.01 and 1.03 after the balance sheet quarantine; 8-K 2.01 or 8.01 after it is a flag; an 8-K/A for the same report date replaces the original's items (RM's mistagged 1.03); revenue-fall history break | SITC: quarantined:history_break; RM: route:F |
| spec:US-3 | medium | L4 top-30 cut before the section-3 exclusions; silent drop | fixed | L4 ranked among clear names only, then the quota; reasons say `rank n outside quota` or `eligible but not ranked (cause)`; a blocked name inside the quota among all eligible names is quarantined for its defect. SCHW (EBIT proxy) and CNH (X7 identity) carry their own defects, so the claim that every displaced name was valid is partly refuted | WT: lens:L4; SCHW: no_lens; OTEX: lens:L4; CNH: no_lens; VRTS: lens:L4; IMXI: lens:L4; UPBD: quarantined:interest_without_debt_fact |
| data:US-3 | high | VISN: balance sheet before a distribution; history mixes the divested business | fixed (distribution deduction deferred) | a revenue fall of more than half that no later year undoes breaks the history (`quarantined:history_break`); a fall that recovers is a cycle (BKNG 2020 stays in); the distribution deduction is not built, moot while VISN is quarantined | VISN: quarantined:history_break; BKNG: lens:L1; FF: quarantined:history_break; BGSF: quarantined:interest_without_debt_fact |
| spec:US-4 | medium | L1.4 growth-capex rescue passes any failure | fixed | rescue only when the depreciation-floor counterfactual passes; the acquirer leg is never rescued; notes corrected | JBL: no_lens; TROW: no_lens; LAD: no_lens; GOOGL: watchlist; META: lens:L1-growth |
| data:US-4 | high | CTRM measured on basic shares; diluted shares are several times higher | fixed | as-converted shares where diluted exceeds basic by more than 10%; else redeemable equity debt-like; balance sheet older than nine months flagged | CTRM: quarantined:interest_without_debt_fact |
| spec:US-5 | medium | Tier C base is the EPV whatever the method spread | fixed | `method_spread` on the reading list; above 30% the row is flagged `methods_disagree` and the reconciliation is check_first (a flag, not a gate: the spread does not change a status) | DXC: lens:L5 |
| data:US-5 | high | every excluded:stale row is false (IFRS filers with recent annual reports) | fixed (ifrs-full loader deferred) | a filer with an annual report in the last 550 days is `quarantined:ifrs_not_loaded` (20-F, 40-F) or `quarantined:annual_facts_not_loaded` (10-K); no excluded:stale row remains | ICL: quarantined:ifrs_not_loaded; PAAS: quarantined:ifrs_not_loaded; BP: quarantined:ifrs_not_loaded; AZN: quarantined:ifrs_not_loaded; BHP: quarantined:ifrs_not_loaded; SKYD: quarantined:annual_facts_not_loaded |
| spec:US-6 | low | tiers from ROIC_tang on the EBIT proxy for route passes | fixed | bank, insurer and REIT passes are Tier C mechanically, tier assigned in reading | BFH: route:F; OPBK: route:F; PCB: route:F; AMSF: route:INS; PRI: quarantined:life_insurer_ni_op_not_built; SITC: quarantined:history_break; HIW: no_lens |
| data:US-6 | medium | IFRS filers and XOM marked no_facts | fixed (predecessor join deferred) | IFRS filers as data:US-5; a new holding company linked to its predecessor is `quarantined:successor_issuer` | NVO: quarantined:ifrs_not_loaded; XOM: quarantined:successor_issuer |
| spec:US-7 | low | unmeasured X5, X7 failures and missing interest kept as passes or watchlist | fixed | `liquidity_unmeasured` for a pass or watchlist name without turnover; X7 and int_exp_missing quarantine watchlist names too. BXP, ALB and UE were rebuilt in stage 2 this run and have a measured turnover | BXP: route:ASSET; ALB: lens:L6; UE: route:ASSET; LGIH: no_lens; CVCO: liquidity_unmeasured; JBHT: liquidity_unmeasured; PSMT: liquidity_unmeasured |
| data:US-7 | medium | X3 without split normalisation outside stage 2 | fixed | X8 runs on every CIK before X3 and a missing year no longer hides a split; U-Haul is now screened. The thousand-scale names the finding lists are normalised and still exceed 5% a year: their X3 exclusions stand | UHAL.B: no_lens; AEHR: excluded:chronic_dilution; SSYS: excluded:chronic_dilution; KRUS: excluded:chronic_dilution; FRHC: excluded:chronic_dilution; SIRI: no_lens |
| spec:US-8 | low | tax one-off rule required NI > 0 | fixed | applied whatever the sign of NI |  |
| data:US-8 | medium | pending deals and post-bankruptcy equity not flagged | fixed | deal filings in the last year flag `pending_deal_filings` (check_first); an 8-K item 1.03 inside the window is `quarantined:fresh_start_or_bankruptcy`. VCTR is the acquirer, so a flag, not a quarantine | CRBG: quarantined:life_insurer_ni_op_not_built; VCTR: lens:L4; QVCG: quarantined:fresh_start_or_bankruptcy; GTE: no_lens; G: lens:L1 |
| spec:US-9 | low | ratios computed on an undated price | fixed | price date checked in the ratio code; no ratio on an undated or stale price |  |
| data:US-9 | medium | INMD has no net income (ProfitLoss only) | fixed | ProfitLoss used when NCI is nil; otherwise NI missing | INMD: lens:L2;L6 |
| spec:US-10 | low | L1.3 gross-margin exception broader than the spec | fixed | skipped only where GP is never reported; `no_gp` counted in the summary |  |
| data:US-10 | medium | CRBG ranked on the insurer route with a life insurer's EBIT | fixed | life insurers (SIC 6311-6312) on the insurer route are `quarantined:life_insurer_ni_op_not_built` | CRBG: quarantined:life_insurer_ni_op_not_built; PRI: quarantined:life_insurer_ni_op_not_built |
| data:US-11 | low | NI to common inflated by a one-off; stage-1 NI from proxy tables | fixed | NetIncomeLoss primary, NI to common only where lower; a proxy-table NI that EPS x shares contradicts counts as missing | GM: quarantined:interest_without_debt_fact; SNOA: dropped_by_design:persistent_losses; PRCT: dropped_by_design:persistent_losses |
| data:US-12 | low | SAM revenue gross of excise tax | fixed | revenue net of excise; the gross tag only when nothing else exists | SAM: lens:L6 |
| data:US-13 | low | rebuilt market caps far above Nasdaq's on two excluded names; one class price unverified | no status change | the X15 ratio is computed for every measured row and kept in the full funnel; BANL and AERT stay excluded on X4, which does not rest on the price; UHAL.B is kept out of L4 by its X15 mismatch until its class price is verified (deferred) | BANL: excluded:history_gate; AERT: excluded:history_gate; UHAL.B: no_lens |
| data:US-14 | low | DOUG (a brokerage) on the property route | fixed | SIC 6500-6553 takes the property route only when income property exceeds half of total assets; no property tag leaves it `routing_undetermined` | DOUG: quarantined:routing_undetermined |

Deferred items need data or builds the container does not have today: the ifrs-full loader (535 foreign filers are quarantined, not screened), the predecessor join for successor issuers, the H.1 holdco NAV, the life-insurer metric and a deduction of distributions paid after the balance-sheet date. Each such name carries a quarantine status with its reason; none is dropped or excluded for it.

## How to re-run

```
# inputs built by the universe and panel steps (scratchpad/scan/us/*), the extra route frames and the rate files:
python3 -I scan/tools/us_extra_frames.py                     # resumable; dl/us_frames_extra/
cd research/scan_20261128
python3 -I screen_us.py --scan-dir <scratchpad>/scan --out-dir . --fetch   # resumable fetch of companyfacts and price histories
python3 -I <scratchpad>/scan/tools/final_edit/rl_changes.py <scratchpad>/scan .   # us_reading_list_changes.csv (needs the first-run state)
python3 -I screen_us_notes.py                                 # writes this file from the CSVs and the summary
python3 -I test_screen_us.py                                  # 37 checks
```

Options: `--max-stage2` (default 300), `--y-aaa` and `--y-aaa-date` (replace the October Aaa average with a dated, verified figure), and explicit input paths (`--universe`, `--prices`, `--panel`, `--latest`, `--extra-frames`, `--treasury-csv`, `--fx-csv`). A run without `--fetch` uses what is on disk. The script stops if y10 is older than ten sessions (X13).
