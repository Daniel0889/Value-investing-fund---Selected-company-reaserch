# Israeli screen at current prices: notes

Run date 2026-11-28. Prices of the last TASE session, 2026-11-27. Written by `screen_il.py`; every number below is computed by it.

**This is a reading list, not a buy list.** A pass is a reason to read. The charter allows a purchase only after a full study and its gate (framework (c) steps 3-8). Every Israeli figure here is a data vendor's table (Bizportal), unverified against the filing; Maya and the TASE site are not reachable from this container.

## Sources

| Source | What | Date |
|---|---|---|
| Bizportal general-view page per security | price, market value, 90-day average turnover, sector, 52-week range | 27.11.2026 close |
| Bizportal reports tab per security (`/quote/reports/<n>`, rendered in the page) | last five quarters: income statement, balance sheet, cash flow, ratios (ILS thousands) | fetched 28.11.2026 |
| Bizportal general share index composition (index id 2) | enumeration of TASE shares | 27.11.2026 |
| Investor's Ace export | identifiers; trailing figures used only for semi-annual filers and for the 3.11 comparison (no Ace field is quoted in the public files) | 3.11.2026 |
| Saved Bizportal general-view pages, arbitrage field (`tools/il_dual_parse.py`) | dual listings and the foreign ticker | 27.11.2026 pages |
| `us_funnel.csv` of this scan | the US screen's status of each dual-listed ticker | run 28.11.2026 |
| `studied_reprice_calc.json` (scratchpad) | the studied names' buy lines | 28.11.2026 |
| il_rates.json | 10-year shekel yield 4.19% (2026-11-27, ממשלתי שקלי 0537 (TASE 1166180), fixed-rate nominal shekel government bond maturing 05/2037, about 10.5 years to maturity on 27.11.2026; the listed shekel fixed-rate government bond closest to ten years); USD/ILS 3.293 (2026-11-27) | 27.11.2026 |

Hurdle r = max(10%, y10 + 3 points) = 10.0% (lib/charter_valuation.hurdle). Data in this scan: five quarters and **no multi-year window**; the yearly view and price history on Bizportal load by script and return an empty body to a plain request, and were not worked around.

## Enumeration of TASE shares

- The general share index lists 550 shares; il_universe.csv holds 551 of the 552 enumerated. Missing and added here: 1249796.
- The papers list (`/tradedata/paperslist`) renders only the letter alef in the page; the other letters load from `ajax/biz_papers_helper.ashx`, which returned an empty body. On the alef page, 2 share(s) sit outside the general index (all already in il_universe); 15 derivative-aggregate and implied-inflation rows were dropped as not shares.
- 9 priced universe shares are outside the general index (suffix names, maintenance-list style). Shares outside the index under letters other than alef cannot be counted from here.
- The 113 masked Ace rows: only 1 share in the general index is absent from the identified rows, so the masked rows hold at most that many index shares; most are probably not shares. A re-export on the investor's machine would settle it.

## Funnel

673 rows (672 Ace rows plus 1 found by the enumeration). Every row has exactly one final status (`il_funnel.csv`).

| final_status | count |
|---|---|
| no_identifier:ace_row_masked | 113 |
| below_floor | 106 |
| no_lens | 82 |
| excluded:price_undated | 52 |
| quarantined:dual_listed_screen_on_us_filing | 41 |
| routed_no_mechanical_list:developer | 41 |
| quarantined:holdco_nav_not_built | 37 |
| route_no_pass:income_property | 37 |
| watchlist:temporary_problem | 25 |
| watchlist:price | 23 |
| dropped_by_design:operating_loss_ttm | 21 |
| quarantined:ttm_incomplete | 13 |
| excluded:shell | 13 |
| routed_no_mechanical_list:exploration | 11 |
| lens:EP | 9 |
| route_no_pass:bank | 7 |
| route:INS | 6 |
| quarantined:dual_listed_foreign_filing_unidentified | 5 |
| route_no_pass:nonbank_credit | 5 |
| route:ASSET | 5 |
| route:NBFC | 4 |
| lens:PB | 4 |
| route_no_pass:insurer | 3 |
| quarantined:price_unit_check | 3 |
| liquidity_unmeasured | 2 |
| routed_no_mechanical_list:biotech | 1 |
| bizportal_page_missing | 1 |
| lens:EP+PB | 1 |
| excluded:security_type | 1 |
| excluded:nonpositive_equity | 1 |

Lens passes: EP 10, PB 5, NCAV 0. Route lists: banks 0, non-bank credit 4, insurers 6, income property 5; holdcos are all quarantined for a NAV build (37). Temporary-problem list: 32. Candidates file rows: 54.

Trailing basis of rows with data:

| ttm_basis | count |
|---|---|
| quarterly | 375 |
| semi_annual | 150 |
| irregular | 17 |
| stale | 13 |
| none | 5 |

Gate statistics for general-route names that reached the lenses (screen_spec 10.4: failed and missing reported apart):

| lens | gate | pass | failed | missing | design_exception |
|---|---|---|---|---|---|
| EP | EP1_oi_positive_every_period | 116 | 47 | 2 | 0 |
| EP | EP2_oi_ttm_positive | 143 | 21 | 1 | 0 |
| EP | EP3_ni_ttm_positive | 135 | 30 | 0 | 0 |
| EP | EP4_ev_to_oi_le_10 | 28 | 136 | 1 | 0 |
| EP | EP5_pe_le_15 | 57 | 108 | 0 | 0 |
| EP | EP6_cash_confirms_profit | 102 | 63 | 0 | 0 |
| EP | EP7_balance_sheet | 87 | 78 | 0 | 0 |
| EP | EP8_no_single_quarter_dominates | 92 | 72 | 1 | 0 |
| PB | PB1_pb_le_0.8 | 20 | 145 | 0 | 0 |
| PB | PB2_liab_to_equity_le_1 | 63 | 102 | 0 | 0 |
| PB | PB3_ni_ttm_positive | 135 | 30 | 0 | 0 |
| PB | PB4_cfo_ttm_positive | 130 | 35 | 0 | 0 |
| PB | PB5_within_15pct_of_52w_low | 62 | 103 | 0 | 0 |
| NCAV | N1_ncav_positive | 78 | 87 | 0 | 0 |
| NCAV | N2_mcap_le_two_thirds_ncav | 1 | 164 | 0 | 0 |
| NCAV | N3_not_burning_the_floor | 62 | 103 | 0 | 0 |

Flags on candidates:

| flag | count |
|---|---|
| bank_credit_never_reported_treated_zero | 18 |
| cash_missing_latest_q_treated_zero | 14 |
| foreign_currency_translated_by_vendor | 12 |
| rough_base_on_min_of_ttm_and_annualised_latest_period | 11 |
| ni_far_above_cfo_reval_suspect | 10 |
| single_quarter_dominates_ni | 10 |
| q3_2026_not_yet_reported | 10 |
| price_reliability_required | 9 |
| bank_credit_blank_latest_carried_from_Q2_2026 | 8 |
| semi_annual_ttm_from_ace_export | 7 |
| single_quarter_dominates_oi | 7 |
| ace_vs_vendor_ttm_disagree_beyond_new_quarter | 6 |
| ebit_includes_other_income | 6 |
| single_half_dominates_ni | 5 |
| single_half_dominates_oi | 4 |
| latest_q_oi_down_more_than_half_yoy | 3 |
| bank_credit_blank_latest_carried_from_Q4_2025 | 2 |
| bank_credit_blank_latest_carried_from_Q3_2025 | 2 |
| oi_capped_at_gross_profit | 2 |
| fewer_than_five_quarters | 1 |
| bank_credit_blank_latest_carried_from_Q1_2025 | 1 |
| two_or_more_loss_quarters_in_ttm | 1 |

## Lenses as implemented

| Lens | Approximates | Gates (all must pass; missing fails) |
|---|---|---|
| EP | L2-IL / L1-IL / L4-IL | operating profit > 0 in each of the five quarters; trailing OI > 0 and NI to owners > 0; EV / OI <= 10 (EV = market value of 27.11 + bank credit + all long-term liabilities - cash + NCI); P/E <= 15; CFO > 0 and CFO / NI >= 0.80; current ratio >= 1.2 (or >= 0.8 under the negative-working-capital rule) and liabilities / equity <= 1.5; no single quarter above half the trailing OI or NI (semi-annual filers: neither half-year above two thirds); where OI exceeds gross profit (X7), OI is capped at gross profit |
| PB | L3c-IL (Schloss) | P/B <= 0.8; liabilities / equity <= 1.0; trailing NI > 0; trailing CFO > 0; price within 15% of the 52-week low (L3c.3) |
| NCAV | L3a-IL (Graham net-net) | NCAV = current assets - all liabilities - NCI > 0; MCap <= 2/3 NCAV; trailing CFO >= 0 or burn <= 10% of NCAV |
| TEMP | L6 (list only) | market value down > 20% since 3.11.2026 or > 35% below the 52-week high; trailing OI > 0; EP balance-sheet gate passes |
| F / NBFC | F.2-F.4, section 8.1 | ROE >= 10%; P/B <= 1.2; equity / assets >= 8%; P/E <= 10; banks also ROA >= 1% |
| INS | INS.3-INS.4, section 8.1 | ROE >= 10%; P/B <= 1.5 or P/E <= 12 |
| ASSET | 4.9 Israel income-producing | equity / assets >= 0.35; P/B <= 0.75 on plain book; trailing CFO > 0; OI / finance expenses >= 2 |
| H | 4.8 | no mechanical pass: every holdco is `quarantined:holdco_nav_not_built` and enters the manual queue (H.1 look-through NAV, H.2 MCap / NAV <= 0.7, H.3 parent debt) |

Thresholds and their sources:

| threshold | value | source |
|---|---|---|
| ev_ebit_max | 10.000 | framework d5: about 10x pre-tax is fair while r = 10% (EV/EBIT on trailing, unnormalised) |
| pe_max | 15.000 | screen_spec L1.8-IL: pe_norm_IL <= 15 (applied to trailing reported profit: stated departure) |
| ocf_conv_min | 0.800 | screen_spec L2.4-IL: ocf_conversion >= 0.80 (one trailing year, not the window) |
| cr_min | 1.200 | screen_spec L1.7-IL: wc_pass at 1.2 |
| cr_negwc_min | 0.800 | screen_spec 2.3 wc_pass Israel alternative (negative_wc_model) |
| liab_to_equity_max | 1.500 | screen_spec L1.7-IL: liab_to_equity <= 1.5 |
| single_q_share_max | 0.500 | [I] no single quarter supplies more than half the trailing profit |
| single_h_share_max | 0.667 | [I] semi-annual filers: neither half-year supplies more than two thirds of the trailing profit (neither half more than twice the other) |
| pb_52w_low_max | 1.150 | screen_spec L3c.3 Israel: price within 15% of the 52-week low |
| pb_max | 0.800 | screen_spec L3c.1 Israel: pb <= 0.8 |
| pb_liab_to_equity_max | 1.000 | screen_spec L3c.2 Israel: liab_to_equity <= 1.0 |
| ncav_to_mcap_min | 1.500 | screen_spec L3a.1 / framework d6: MCap <= 2/3 NCAV |
| ncav_burn_max | 0.100 | screen_spec L3a.3: annual burn at most 10% of NCAV (on one trailing year) |
| temp_mcap_fall | -20.000 | task rule for this scan: market value down more than 20% since 3.11.2026 |
| temp_52w | 0.650 | task rule for this scan: more than 35% below the 52-week high |
| fin_pb_max | 1.200 | screen_spec 8.1: Israeli banks and insurers enter on pb_magma <= 1.2 |
| fin_roe_min | 0.100 | screen_spec 8.1 and F.2: roe >= 10% |
| bank_eq_assets_min | 0.080 | screen_spec F.3: eq_to_assets >= 8% (reported equity only; AOCI gap not available) |
| bank_roa_min | 0.010 | screen_spec F.2: ROA >= 1.0% |
| bank_pe_max | 10.000 | screen_spec F.4: pe_norm <= 10 (trailing reported here) |
| ins_pb_max | 1.500 | screen_spec INS.4: ptbv <= 1.5 or MCap / NI_op <= 12 |
| ins_pe_max | 12.000 | screen_spec INS.4 |
| prop_eq_assets_min | 0.350 | screen_spec 4.9 Israel income-producing: eq_to_assets >= 0.35 |
| prop_pb_max | 0.750 | screen_spec 4.9: pb <= 0.75 (on plain book here, which is stricter than EPRA NTA) |
| prop_cover_min | 2.000 | [I] operating profit at least twice finance expenses |
| holdco_pb_max | 0.800 | [I] pb <= 0.8: an ordering hint for the holdco manual queue only (H.1-H.2 need a look-through NAV; every holdco is quarantined) |
| nci_holdco_share | 0.250 | screen_spec 3.1 holdco test: NCI > 25% of E_nci |

Rough value (lens passes): EPV equity = trailing OI x (1 - 23%) / r (d3, with D&A assumed equal to maintenance capex), plus excess cash above two months of operating costs, less bank credit, all long-term liabilities and NCI; NCAV for net-nets. Buy-line fraction shown for orientation only: Tier B with `cycle_window_short` gives 0.60 of base (d11), net-nets 2/3 of NCAV. **One-year, unnormalised screen estimate**: no normalisation, no window, no maintenance capex. Where one quarter (or, for semi-annual filers, one half-year) supplies most of the trailing operating profit, the base uses the smaller of the trailing figure and the annualised latest period (rule 0.4, conservative minimum); a negative annualised figure leaves no base.

## Price to the rough base (lens survivors)

lens survivors 14, with a rough base 13; buckets <0.50: 2, 0.50-0.67: 0, 0.67-1.00: 4, 1.00-1.50: 4, >1.50: 3; quantiles p10 0.54, p25 0.76, median 1.04, p75 1.46, p90 3.11.

## Reading list

Capped at 12. First the best name of every lens or list with survivors (EP, NCAV, PB, banks, insurers, non-bank credit, income property, temporary-problem; holdcos are in the manual queue, not on the list), so each is represented; studied names are skipped unless at their buy line; then the general lenses (EP, NCAV, PB, TEMP) round-robin, because the financial and asset routes are hypotheses only (screen_spec 8.1); no name twice; then a reserve of 12. Ranks: EP by OI/EV, PB by P/B, NCAV by NCAV/MCap, TEMP by the larger of the fall since 3.11 and the fall from the 52-week high, banks/insurers/non-bank credit by ROE/P/B, property by P/B. `il_reading_list.csv` carries why each was chosen and what to check first.

| list | order | chosen_for | security_no | name | price_ils | price_date | price_to_rough_base | why_chosen |
|---|---|---|---|---|---|---|---|---|
| read_first | 1 | EP | 1084482 | איביאי חיתום | 7.358 | 2026-11-27 | 0.451 | EP rank 1: OI/EV 0.336, P/E 5.1, CFO/NI 1.05 |
| read_first | 2 | PB | 351015 | חד | 34.230 | 2026-11-27 | 2.379 | PB rank 1: P/B 0.53, ROE 0.028 |
| read_first | 3 | INS | 1173228 | ווישור גלובלטק | 12.440 | 2026-11-27 |  | insurer list: ROE 0.173, P/B 1.28 |
| read_first | 4 | NBFC | 1170950 | מלרן | 9.570 | 2026-11-27 |  | non-bank credit list: ROE 0.144, P/B 0.86 |
| read_first | 5 | ASSET | 1095835 | ארפורט סיטי | 59.630 | 2026-11-27 | 2.889 | income-property list: P/B 0.60, E/A 0.53, OI/fin. exp. 7.5 |
| read_first | 6 | TEMP | 587014 | ארית תעשיות | 11.000 | 2026-11-27 | 1.172 | temporary-problem list: market value -4.2% since 3.11, price/52w high 0.19 |
| read_first | 7 | EP | 393017 | ראלקו | 39.930 | 2026-11-27 | 0.497 | EP rank 2: OI/EV 0.239, P/E 5.4, CFO/NI 1.64 |
| read_first | 8 | EP | 1175496 | פרימוטק | 12.110 | 2026-11-27 | 0.702 | EP rank 3: OI/EV 0.180, P/E 6.7, CFO/NI 1.37 |
| read_first | 9 | EP | 1203181 | מיטב טרייד | 16.900 | 2026-11-27 | 0.816 | EP rank 4: OI/EV 0.170, P/E 10.6, CFO/NI 2.28 |
| read_first | 10 | EP | 1092204 | עמיר שיווק | 36.390 | 2026-11-27 | 0.941 | EP rank 6: OI/EV 0.136, P/E 7.9, CFO/NI 1.36 |
| read_first | 11 | EP | 644013 | פלרם | 36.000 | 2026-11-27 | 1.041 | EP rank 7: OI/EV 0.126, P/E 8.1, CFO/NI 1.51 |
| read_first | 12 | EP | 1103571 | שנפ | 17.370 | 2026-11-27 | 1.060 | EP rank 8: OI/EV 0.123, P/E 6.2, CFO/NI 1.58 |
| reserve | 13 | EP | 1220755 | אורבניקה | 6.559 | 2026-11-27 | 1.358 | EP rank 9: OI/EV 0.119, P/E 13.4, CFO/NI 2.97 |
| reserve | 14 | EP | 1094283 | ברימאג | 18.700 | 2026-11-27 | 1.464 | EP rank 10: OI/EV 0.111, P/E 7.1, CFO/NI 2.43 |
| reserve | 15 | PB | 532010 | גן שמואל | 17.800 | 2026-11-27 |  | PB rank 2: P/B 0.56, ROE 0.027 |
| reserve | 16 | PB | 1183813 | אימאג'סט | 7.366 | 2026-11-27 | 68.956 | PB rank 3: P/B 0.72, ROE 0.250 |
| reserve | 17 | PB | 1080753 | אילקס מדיקל | 47.190 | 2026-11-27 | 3.296 | PB rank 5: P/B 0.79, ROE 0.043 |
| reserve | 18 | TEMP | 1177518 | סולרום החז | 4.475 | 2026-11-27 | 4.149 | temporary-problem list: market value 0.4% since 3.11, price/52w high 0.21 |
| reserve | 19 | TEMP | 1209477 | טיאסג'י | 240.600 | 2026-11-27 | 3.384 | temporary-problem list: market value -11.6% since 3.11, price/52w high 0.27 |
| reserve | 20 | TEMP | 299016 | אראסאל | 6.591 | 2026-11-27 |  | temporary-problem list: market value -17.8% since 3.11, price/52w high 0.31 |
| reserve | 21 | TEMP | 1083955 | קווליטאו | 299.000 | 2026-11-27 | 1.969 | temporary-problem list: market value 19.7% since 3.11, price/52w high 0.37 |
| reserve | 22 | TEMP | 550012 | אסטיגי | 31.210 | 2026-11-27 | 1.992 | temporary-problem list: market value 6.0% since 3.11, price/52w high 0.37 |
| reserve | 23 | TEMP | 312017 | עשות | 52.740 | 2026-11-27 | 2.555 | temporary-problem list: market value 14.6% since 3.11, price/52w high 0.40 |
| reserve | 24 | TEMP | 1170513 | בלייד ריינג'ר | 0.344 | 2026-11-27 |  | temporary-problem list: market value -14.0% since 3.11, price/52w high 0.45 |

Studied names (finding spec:IL-6): a name the fund has already studied takes no reading slot unless today's price is at or below the study's buy line (`studied_reprice_calc.json`). The same rule as the US list.

| security_no | study | price_ils | price_date | study_buy_line | status_now | reading_slot | rule |
|---|---|---|---|---|---|---|---|
| 1181643 | aluma | 0.722 | 2026-11-27 | 0.478 | quarantined:holdco_nav_not_built | no | studied (aluma): price 0.722 above the study buy line 0.478 |
| 1180876 | paymeant | 3.583 | 2026-11-27 |  | watchlist:temporary_problem | no | studied (paymeant): the study set no buy line, so price alone does not reopen it |
| 1080597 | gilat_telecom | 1.821 | 2026-11-27 |  | lens:EP | no | studied (gilat_telecom): the study set no buy line, so price alone does not reopen it |

Names that left or entered the reading list against the first run's list (the frozen copy the triage tested; `first_run` column in `il_reading_list.csv`):

| change | security_no | name | first_run_list | first_run_chosen_for | status_first_run | status_now | reason |
|---|---|---|---|---|---|---|---|
| left | 1080597 | גילת טלקום | read_first | EP | lens:EP | lens:EP | studied (gilat_telecom): the study set no buy line, so price alone does not reopen it |
| left | 1082510 | גילת | reserve | TEMP | watchlist:temporary_problem | quarantined:dual_listed_screen_on_us_filing | status now quarantined:dual_listed_screen_on_us_filing: X9 and 6.1: dual-listed (the Bizportal page links the arbitrage to GILT); screened once, on the US filing, not on vendor data; US screen status for GILT: no_lens |
| left | 1085265 | ארן | reserve | EP | lens:EP | no_lens | status now no_lens: EP failed: EP8_no_single_quarter_dominates |
| left | 1181643 | אלומה תשתיות | read_first | H | route:H | quarantined:holdco_nav_not_built | studied (aluma): price 0.722 above the study buy line 0.478; status now quarantined:holdco_nav_not_built |
| left | 654012 | אמנת | reserve | EP | lens:EP | watchlist:temporary_problem | still on TEMP (first run: EP+TEMP), status watchlist:temporary_problem, but outside the 24 slots after the re-ranking |
| left | 756015 | פטרוכימיים | reserve | PB | lens:PB | quarantined:holdco_nav_not_built | status now quarantined:holdco_nav_not_built: route holdco (trailing operating profit <= 0 with trailing net profit > 0: profit from holdings below the operating line (screen_spec 3.1 equity-method test, proxy)); H.1-H.2 need a look-through NAV from the interested-party holdings reports on Maya, not reachable here [BUILD]; manual queue (spec 8) |
| entered | 1209477 | טיאסג'י |  |  | watchlist:temporary_problem | watchlist:temporary_problem | reserve 19 for TEMP: same status as the first run (watchlist:temporary_problem); took a slot freed by the names that left |
| entered | 299016 | אראסאל |  |  | watchlist:temporary_problem | watchlist:temporary_problem | reserve 20 for TEMP: same status as the first run (watchlist:temporary_problem); took a slot freed by the names that left |
| entered | 1083955 | קווליטאו |  |  | watchlist:temporary_problem | watchlist:temporary_problem | reserve 21 for TEMP: same status as the first run (watchlist:temporary_problem); took a slot freed by the names that left |
| entered | 550012 | אסטיגי |  |  | watchlist:temporary_problem | watchlist:temporary_problem | reserve 22 for TEMP: same status as the first run (watchlist:temporary_problem); took a slot freed by the names that left |
| entered | 312017 | עשות |  |  | watchlist:temporary_problem | watchlist:temporary_problem | reserve 23 for TEMP: same status as the first run (watchlist:temporary_problem); took a slot freed by the names that left |
| entered | 1170513 | בלייד ריינג'ר |  |  | watchlist:temporary_problem | watchlist:temporary_problem | reserve 24 for TEMP: same status as the first run (watchlist:temporary_problem); took a slot freed by the names that left |

## Manual queue: holding companies (no NAV built)

37 holdcos are `quarantined:holdco_nav_not_built` (spec 4.8 H.1-H.2 need a look-through NAV from Maya's interested-party holdings reports; spec 8 manual queue). Ordered by consolidated P/B, which is not the H.2 test; P/B <= 0.8 is marked only to order the hand work.

| security_no | name | bp_sector | pb | pb_le_0.8 | holdco_basis |
|---|---|---|---|---|---|
| 1181643 | אלומה תשתיות | השקעה ואחזקות | 0.510 | True | Bizportal sector השקעה ואחזקות |
| 755017 | אקויטל | השקעה ואחזקות | 0.571 | True | Bizportal sector השקעה ואחזקות |
| 576017 | חברה לישראל | כימיה, גומי ופלסטיק | 0.581 | True | NCI above 25% of equity incl. NCI (screen_spec 3.1) |
| 756015 | פטרוכימיים | אנרגיה | 0.625 | True | trailing operating profit <= 0 with trailing net profit > 0: profit fr |
| 749077 | אלרון | השקעות בהייטק | 0.667 | True | Bizportal sector השקעות בהייטק |
| 730010 | צור | השקעה ואחזקות | 0.982 | False | Bizportal sector השקעה ואחזקות |
| 1156926 | ג'נריישן קפיטל | השקעה ואחזקות | 1.048 | False | Bizportal sector השקעה ואחזקות |
| 536011 | קונקסה | מתכת ומוצרי בניה | 1.055 | False | NCI above 25% of equity incl. NCI (screen_spec 3.1) |
| 686014 | מהדרין | מזון | 1.150 | False | trailing operating profit <= 0 with trailing net profit > 0: profit fr |
| 621011 | קרור | מזון | 1.183 | False | NCI above 25% of equity incl. NCI (screen_spec 3.1) |
| 168013 | נטו אחזקות | מזון | 1.201 | False | NCI above 25% of equity incl. NCI (screen_spec 3.1) |
| 829010 | דלק רכב | מסחר | 1.320 | False | NCI above 25% of equity incl. NCI (screen_spec 3.1) |
| 1175934 | קיסטון אינפרא | השקעה ואחזקות | 1.355 | False | Bizportal sector השקעה ואחזקות |
| 694034 | אלקו | השקעה ואחזקות | 1.474 | False | Bizportal sector השקעה ואחזקות |
| 1104744 | גאון אחזקות | מתכת ומוצרי בניה | 1.485 | False | NCI above 25% of equity incl. NCI (screen_spec 3.1) |
| 371013 | וילי פוד | מסחר | 1.566 | False | NCI above 25% of equity incl. NCI (screen_spec 3.1) |
| 666016 | לוזון אשראי | תוכנה ואינטרנט | 1.591 | False | trailing operating profit <= 0 with trailing net profit > 0: profit fr |
| 412015 | פייטון | אלקטרוניקה ואופטיקה | 1.603 | False | NCI above 25% of equity incl. NCI (screen_spec 3.1) |
| 642017 | לפידות קפיטל | השקעה ואחזקות | 1.691 | False | Bizportal sector השקעה ואחזקות |
| 127019 | מבטח שמיר | השקעה ואחזקות | 1.878 | False | Bizportal sector השקעה ואחזקות |
| 136010 | להב | השקעה ואחזקות | 2.092 | False | Bizportal sector השקעה ואחזקות |
| 5010129 | אלקטרה צריכה | רשתות שיווק | 2.162 | False | NCI above 25% of equity incl. NCI (screen_spec 3.1) |
| 770016 | אקסל | שרותי מידע | 2.182 | False | NCI above 25% of equity incl. NCI (screen_spec 3.1) |
| 1082346 | ביו דבש | פודטק | 2.192 | False | trailing operating profit <= 0 with trailing net profit > 0: profit fr |
| 769026 | רפק | השקעה ואחזקות | 2.245 | False | Bizportal sector השקעה ואחזקות |
| 1087022 | פוקס | רשתות שיווק | 2.436 | False | NCI above 25% of equity incl. NCI (screen_spec 3.1) |
| 507012 | מיחשוב ישר קב | שרותי מידע | 2.646 | False | NCI above 25% of equity incl. NCI (screen_spec 3.1) |
| 675017 | אברבוך | מסחר | 2.860 | False | trailing operating profit <= 0 with trailing net profit > 0: profit fr |
| 1096106 | אטראו שוקי הון | שרותים פיננסיים | 2.926 | False | trailing operating profit <= 0 with trailing net profit > 0: profit fr |
| 1168533 | מספנות ישראל | השקעה ואחזקות | 2.971 | False | Bizportal sector השקעה ואחזקות |
| 328013 | פריורטק | מוליכים למחצה | 3.048 | False | trailing operating profit <= 0 with trailing net profit > 0: profit fr |
| 1104496 | אורד | השקעה ואחזקות | 3.301 | False | Bizportal sector השקעה ואחזקות |
| 1178334 | אקונרג'י | אנרגיה מתחדשת | 3.473 | False | NCI above 25% of equity incl. NCI (screen_spec 3.1) |
| 1169895 | סטארק פאוור | אנרגיה | 3.695 | False | trailing operating profit <= 0 with trailing net profit > 0: profit fr |
| 578013 | אפקון החזקות | השקעה ואחזקות | 4.326 | False | Bizportal sector השקעה ואחזקות |
| 739037 | אלקטרה | השקעה ואחזקות | 4.685 | False | Bizportal sector השקעה ואחזקות |
| 1165307 | טכנ גילוי אש גז | אלקטרוניקה ואופטיקה | 8.144 | False | trailing operating profit <= 0 with trailing net profit > 0: profit fr |

## Dual-listed shares (screened on the US filing)

46 shares carry the `dual` flag (spec X9 and 6.1: screened once, on the foreign filing). The foreign ticker is read from the page's arbitrage link; the US status is the US screen's own, read from `us_funnel.csv`.

| security_no | name | foreign_ticker | status | other_exclusions |
|---|---|---|---|---|
| 1081124 | אלביט מערכות | ESLT | quarantined:dual_listed_screen_on_us_filing |  |
| 1082379 | טאואר | TSEM | quarantined:dual_listed_screen_on_us_filing |  |
| 1082510 | גילת | GILT | quarantined:dual_listed_screen_on_us_filing |  |
| 1082635 | אלומיי | ELLO | quarantined:dual_listed_screen_on_us_filing | quarantined:holdco_nav_not_built |
| 1082726 | תאת טכנו | TATT | quarantined:dual_listed_screen_on_us_filing |  |
| 1082965 | אודיוקודס | AUDC | quarantined:dual_listed_screen_on_us_filing |  |
| 1083856 | אלארום | ALAR | quarantined:dual_listed_screen_on_us_filing | quarantined:stale_or_late_reports |
| 1084557 | נובה | NVMI | quarantined:dual_listed_screen_on_us_filing |  |
| 1085208 | קומפיוגן | CGEN | quarantined:dual_listed_screen_on_us_filing |  |
| 1085497 | אקס טי אל | XTLB | quarantined:dual_listed_screen_on_us_filing | below_floor | quarantined:stale_or_late_reports |
| 1092725 | שרין טכנו |  | quarantined:dual_listed_foreign_filing_unidentified | below_floor |
| 1094119 | קמהדע | KMDA | quarantined:dual_listed_screen_on_us_filing |  |
| 1094473 | כן פייט ביופרמה | CANF | quarantined:dual_listed_screen_on_us_filing |  |
| 1095264 | קמטק | CAMT | quarantined:dual_listed_screen_on_us_filing |  |
| 1095819 | פריון נטוורק | PERI | quarantined:dual_listed_screen_on_us_filing |  |
| 1099654 | אלוט | ALLT | quarantined:dual_listed_screen_on_us_filing |  |
| 1100718 | בריינסוויי | BWAY | quarantined:dual_listed_screen_on_us_filing |  |
| 1101518 | ביוליין | BLRX | quarantined:dual_listed_screen_on_us_filing | excluded:price_undated | below_floor |
| 1105055 | אבוג'ן | EVGN | quarantined:dual_listed_screen_on_us_filing |  |
| 1106376 | אינטרקיור | INCR | quarantined:dual_listed_screen_on_us_filing | quarantined:stale_or_late_reports |
| 1121730 | פלורי | PLUR | quarantined:dual_listed_screen_on_us_filing | below_floor | excluded:nonpositive_equity |
| 1129543 | אופקו הלת' | OPK | quarantined:dual_listed_screen_on_us_filing | quarantined:holdco_nav_not_built |
| 1134139 | קנון | KEN | quarantined:dual_listed_screen_on_us_filing | quarantined:holdco_nav_not_built |
| 1134402 | אורמת טכנו | ORA | quarantined:dual_listed_screen_on_us_filing |  |
| 1136365 | ליניאג תרפיוטיק | LCTX | quarantined:dual_listed_screen_on_us_filing | below_floor |
| 1141324 | אורמד פארמ | ORMP | quarantined:dual_listed_screen_on_us_filing |  |
| 1155290 | אנרג'יאן |  | quarantined:dual_listed_foreign_filing_unidentified | quarantined:ttm_incomplete |
| 1158823 | באטמ |  | quarantined:dual_listed_foreign_filing_unidentified | quarantined:holdco_nav_not_built |
| 1174184 | זוז אסטרטגיה | ZOOZ | quarantined:dual_listed_screen_on_us_filing | quarantined:holdco_nav_not_built |
| 1175116 | נאייקס | NYAX | quarantined:dual_listed_screen_on_us_filing |  |
| 1176700 | פלסאנמור | PLSM | quarantined:dual_listed_screen_on_us_filing |  |
| 1179662 | ארבה רובוטיקס | ARBE | quarantined:dual_listed_screen_on_us_filing |  |
| 1181742 | טורבוג'ן |  | quarantined:dual_listed_foreign_filing_unidentified | quarantined:stale_or_late_reports |
| 1183938 | אלפא תאו | DRTS | quarantined:dual_listed_screen_on_us_filing |  |
| 1194000 | סיאון | CION | quarantined:dual_listed_screen_on_us_filing | excluded:price_undated | liquidity_unmeasured |
| 1205913 | סטרוברי אינק | STRW | quarantined:dual_listed_screen_on_us_filing | below_floor |
| 1236207 | אינפליי |  | quarantined:dual_listed_foreign_filing_unidentified | excluded:price_undated | below_floor |
| 1236736 | פאלו אלטו | PANW | quarantined:dual_listed_screen_on_us_filing |  |
| 1239185 | אודיסייט | ODYS | quarantined:dual_listed_screen_on_us_filing |  |
| 1247105 | ביוהרווסט | BHST | quarantined:dual_listed_screen_on_us_filing | excluded:price_undated | liquidity_unmeasured |
| 199018 | פורסייט | FRSX | quarantined:dual_listed_screen_on_us_filing | quarantined:ttm_incomplete |
| 256016 | פורמולה מערכות | FORTY | quarantined:dual_listed_screen_on_us_filing | quarantined:holdco_nav_not_built |
| 273011 | נייס | NICE | quarantined:dual_listed_screen_on_us_filing |  |
| 281014 | איי.סי.אל | ICL | quarantined:dual_listed_screen_on_us_filing |  |
| 629014 | טבע | TEVA | quarantined:dual_listed_screen_on_us_filing |  |
| 720011 | אנלייט אנרגיה | ENLT | quarantined:dual_listed_screen_on_us_filing |  |

## Sanity anchors

| security_no | anchor | name | route | price_ils | mcap_today_k | ttm_basis | pe_ttm | pb | oi_to_ev | final_status | explanation |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1181643 | studied (aluma) | אלומה תשתיות | holdco | 0.722 | 232,467.000 | quarterly | 7.838 | 0.510 | 2.800 | quarantined:holdco_nav_not_built | route holdco (Bizportal sector השקעה ואחזקות); H.1-H.2 need a look-through NAV from the interested-party holdings reports on Maya, not reachable here [BUILD]; manual queue (spec 8) |
| 1180876 | studied (paymeant) | פיימנט | general | 3.583 | 140,388.000 | quarterly | 7.544 | 1.555 | 0.126 | watchlist:temporary_problem | TEMP~L6: fallen price with operating profit intact (a list to read, not a lens pass); gates failed: EP6_cash_confirms_profit |
| 1080597 | studied (gilat_telecom) | גילת טלקום | general | 1.821 | 217,292.000 | quarterly | 6.098 | 1.483 | 0.167 | lens:EP | passes: EP~L2-IL/L1-IL: earnings power at a low trailing multiple with a conservative balance sheet |
| 604611 | large company: Bank Leumi | לאומי | bank | 72.770 | 106,763,509.000 | quarterly | 9.966 | 1.494 |  | route_no_pass:bank | failed: FIN2_pb_le_1.2, F3_eq_to_assets_ge_8pct; gates failed: FIN2_pb_le_1.2,F3_eq_to_assets_ge_8pct |
| 777037 | large company: Shufersal | שופרסל | general | 30.110 | 8,033,458.000 | quarterly | 12.533 | 2.024 | 0.070 | no_lens | EP failed: EP4_ev_to_oi_le_10,EP7_balance_sheet; gates failed: EP4_ev_to_oi_le_10,EP7_balance_sheet |

## Against the screen of 3.11.2026

Method: the 3.11 rules (il_screen_20261103.py) are re-run at today's market value on the 3.11 figures, and on today's vendor figures. A name that left fails at today's price (price), or on the new figures (new quarter), or passes both but fails today's stricter rules. A name that entered fails today's rules at the 3.11 market value (price), or passes the 3.11 rules only on the new figures (new quarter), or comes from a lens or route the 3.11 screen did not have.

| change | count |
|---|---|
| left | 37 |
| stayed | 17 |
| entered | 12 |

Left, by reason: stricter rules 27, new quarter 7, price 3. Entered, by reason: different rules 10, price 2.

| security_no | name | prev_lane_20261103 | vs_20261103 | final_status | vs_20261103_reason |
|---|---|---|---|---|---|
| 1080753 | אילקס מדיקל |  | entered | lens:PB | price: today's rules would fail at the 3.11 market value |
| 1081165 | מגדל ביטוח |  | entered | route:INS | different rules: today's lens or route has no equivalent in the 3.11 screen, or the 3.11 screen missed it on its own gates |
| 1082007 | שוהם ביזנס |  | entered | route:NBFC | different rules: today's lens or route has no equivalent in the 3.11 screen, or the 3.11 screen missed it on its own gates |
| 1129501 | איידיאיי ביטוח |  | entered | route:INS | different rules: today's lens or route has no equivalent in the 3.11 screen, or the 3.11 screen missed it on its own gates |
| 1168186 | מימון ישיר |  | entered | route:NBFC | different rules: today's lens or route has no equivalent in the 3.11 screen, or the 3.11 screen missed it on its own gates |
| 1170950 | מלרן |  | entered | route:NBFC | different rules: today's lens or route has no equivalent in the 3.11 screen, or the 3.11 screen missed it on its own gates |
| 1173228 | ווישור גלובלטק |  | entered | route:INS | different rules: today's lens or route has no equivalent in the 3.11 screen, or the 3.11 screen missed it on its own gates |
| 1203181 | מיטב טרייד |  | entered | lens:EP | different rules: today's lens or route has no equivalent in the 3.11 screen, or the 3.11 screen missed it on its own gates |
| 1220755 | אורבניקה |  | entered | lens:EP | price: today's rules would fail at the 3.11 market value |
| 209015 | איילון |  | entered | route:INS | different rules: today's lens or route has no equivalent in the 3.11 screen, or the 3.11 screen missed it on its own gates |
| 224014 | כלל עסקי ביטוח |  | entered | route:INS | different rules: today's lens or route has no equivalent in the 3.11 screen, or the 3.11 screen missed it on its own gates |
| 585018 | הראל השקעות |  | entered | route:INS | different rules: today's lens or route has no equivalent in the 3.11 screen, or the 3.11 screen missed it on its own gates |
| 1080456 | רימוני | 1 | left | below_floor | stricter rules: below_floor (X5 stand-in: 90-day average turnover below ILS 50,000 (measured value in the full table)) |
| 1081603 | פלסאון תעשיות | 1 | left | watchlist:price | stricter rules: watchlist:price (passes every EP quality gate, fails only the price gates (EP4/EP5): screen_spec L1.8 watchlist analogue) |
| 1082353 | סאני תקשורת | 1 | left | no_lens | new quarter: the 3.11 rules fail on today's vendor trailing figures |
| 1085208 | קומפיוגן | 1 | left | quarantined:dual_listed_screen_on_us_filing | new quarter: the 3.11 rules fail on today's vendor trailing figures |
| 1090117 | ספאנטק | 2 | left | no_lens | stricter rules: no_lens (EP failed: EP1_oi_positive_every_period,EP4_ev_to_oi_le_10,EP7_balance_sheet,EP8_no_single_quarter_dominates) |
| 1090141 | טי.ג'י.איי | 1 | left | below_floor | stricter rules: below_floor (X5 stand-in: 90-day average turnover below ILS 50,000 (measured value in the full table)) |
| 1091933 | גולן תעשיות | 2 | left | below_floor | stricter rules: below_floor (X5 stand-in: 90-day average turnover below ILS 50,000 (measured value in the full table)) |
| 1092345 | חלל תקשורת | 2 | left | no_lens | stricter rules: no_lens (EP failed: EP7_balance_sheet,EP8_no_single_quarter_dominates) |
| 1095892 | גניגר | 2 | left | below_floor | stricter rules: below_floor (X5 stand-in: 90-day average turnover below ILS 50,000 (measured value in the full table)) |
| 1098755 | סאנפלאואר | 1 | left | no_lens | new quarter: the 3.11 rules fail on today's vendor trailing figures |
| 1102219 | פרידנזון | 2 | left | below_floor | stricter rules: below_floor (X5 stand-in: 90-day average turnover below ILS 50,000 (measured value in the full table)) |
| 1102532 | צילו-בלו | 2 | left | quarantined:ttm_incomplete | new quarter: the 3.11 rules fail on today's vendor trailing figures |
| 1103878 | רבל | 1+2 | left | below_floor | stricter rules: below_floor (X5 stand-in: 90-day average turnover below ILS 50,000 (measured value in the full table)) |
| 1104785 | חממה סחר | 2 | left | below_floor | stricter rules: below_floor (X5 stand-in: 90-day average turnover below ILS 50,000 (measured value in the full table)) |
| 1140573 | מניבים ריט | 1+2 | left | route_no_pass:income_property | stricter rules: route_no_pass:income_property (failed: P2_pb_le_0.75) |
| 1162775 | ריט אזורים ליוי | 2 | left | route_no_pass:income_property | stricter rules: route_no_pass:income_property (failed: P1_eq_to_assets_ge_0.35) |
| 1180876 | פיימנט | 1 | left | watchlist:temporary_problem | new quarter: the 3.11 rules fail on today's vendor trailing figures |
| 1186527 | פאי סיאם | 2 | left | no_lens | stricter rules: no_lens (EP failed: EP1_oi_positive_every_period,EP4_ev_to_oi_le_10,EP6_cash_confirms_profit,EP7_balance_sheet,EP8_no_single_quarter_dominates) |
| 1226877 | סונול נדלן | 2 | left | below_floor | stricter rules: below_floor (X5 stand-in: 90-day average turnover below ILS 50,000 (measured value in the full table)) |
| 1247253 | פסטרנק שהם | 1 | left | liquidity_unmeasured | stricter rules: liquidity_unmeasured (X5: no 90-day average turnover on the page; not analysed until measured) |
| 235010 | בית הזהב | 2 | left | below_floor | stricter rules: below_floor (X5 stand-in: 90-day average turnover below ILS 50,000 (measured value in the full table)) |
| 2590248 | בזן | 1 | left | no_lens | stricter rules: no_lens (EP failed: EP6_cash_confirms_profit,EP8_no_single_quarter_dominates) |
| 386011 | קווינקו | 1 | left | below_floor | price: the 3.11 rules fail at today's price on the 3.11 figures |
| 416016 | וילאר | 2 | left | route_no_pass:income_property | price: the 3.11 rules fail at today's price on the 3.11 figures |
| 444018 | אביב בניה | 2 | left | below_floor | new quarter: the 3.11 rules fail on today's vendor trailing figures |
| 576017 | חברה לישראל | 2 | left | quarantined:holdco_nav_not_built | stricter rules: quarantined:holdco_nav_not_built (route holdco (NCI above 25% of equity incl. NCI (screen_spec 3.1)); H.1-H.2 need a look-through NAV from the interested-party holdings reports on Maya, not reac) |
| 589010 | אמיליה פיתוח | 2 | left | below_floor | stricter rules: below_floor (X5 stand-in: 90-day average turnover below ILS 50,000 (measured value in the full table)) |
| 613034 | ישרס | 2 | left | route_no_pass:income_property | stricter rules: route_no_pass:income_property (failed: P2_pb_le_0.75) |
| 621011 | קרור | 1 | left | quarantined:holdco_nav_not_built | stricter rules: quarantined:holdco_nav_not_built (route holdco (NCI above 25% of equity incl. NCI (screen_spec 3.1)); H.1-H.2 need a look-through NAV from the interested-party holdings reports on Maya, not reac) |
| 634030 | שמן נדלן | 2 | left | below_floor | stricter rules: below_floor (X5 stand-in: 90-day average turnover below ILS 50,000 (measured value in the full table)) |
| 660019 | ניסן | 2 | left | below_floor | stricter rules: below_floor (X5 stand-in: 90-day average turnover below ILS 50,000 (measured value in the full table)) |
| 699017 | נכסים ובנין | 2 | left | route_no_pass:income_property | new quarter: the 3.11 rules fail on today's vendor trailing figures |
| 753012 | לודזיה | 2 | left | excluded:price_undated | stricter rules: excluded:price_undated (X12: no trade on 27.11.2026 and the page gives no date of the last trade) |
| 755017 | אקויטל | 1+2 | left | quarantined:holdco_nav_not_built | stricter rules: quarantined:holdco_nav_not_built (route holdco (Bizportal sector השקעה ואחזקות); H.1-H.2 need a look-through NAV from the interested-party holdings reports on Maya, not reachable here [BUILD]; m) |
| 756015 | פטרוכימיים | 2 | left | quarantined:holdco_nav_not_built | price: the 3.11 rules fail at today's price on the 3.11 figures |
| 796011 | תיא השקעות | 2 | left | below_floor | stricter rules: below_floor (X5 stand-in: 90-day average turnover below ILS 50,000 (measured value in the full table)) |
| 826016 | לכיש | 1 | left | excluded:price_undated | stricter rules: excluded:price_undated (X12: no trade on 27.11.2026 and the page gives no date of the last trade) |
| 1080597 | גילת טלקום | 1 | stayed | lens:EP |  |
| 1081686 | סאמיט | 2 | stayed | route:ASSET |  |
| 1084482 | איביאי חיתום | 1 | stayed | lens:EP |  |
| 1092204 | עמיר שיווק | 1 | stayed | lens:EP |  |
| 1094283 | ברימאג | 2 | stayed | lens:EP |  |
| 1094986 | אופל בלאנס | 1 | stayed | route:NBFC |  |
| 1095835 | ארפורט סיטי | 1+2 | stayed | route:ASSET |  |
| 1103571 | שנפ | 1 | stayed | lens:EP |  |
| 1109644 | סלע נדלן | 2 | stayed | route:ASSET |  |
| 1175496 | פרימוטק | 1 | stayed | lens:EP |  |
| 1183813 | אימאג'סט | 1 | stayed | lens:PB |  |
| 1190628 | דורסל | 2 | stayed | route:ASSET |  |
| 1202977 | ישרס אחזקות | 2 | stayed | route:ASSET |  |
| 351015 | חד | 2 | stayed | lens:PB |  |
| 393017 | ראלקו | 1 | stayed | lens:EP |  |
| 532010 | גן שמואל | 2 | stayed | lens:PB |  |
| 644013 | פלרם | 1+2 | stayed | lens:EP+PB |  |

## Departures from screen_spec.md, with reason and likely effect

| spec item | here | likely effect |
|---|---|---|
| Frame (section 1) | Ace export plus the general share index, not Magma's stock map; 113 Ace rows masked | 1 share added; shares outside every index under letters other than alef not countable |
| Fundamentals (2.1) | Bizportal's five-quarter tables instead of Maya XBRL Tier 1 | vendor data, unverified; no EBIT_adj, one-offs, D&A, capex, leases, share counts |
| Window W (2.2), X4, X10, L1.1-L1.5 | five quarters, no years | no history gate, no cyclical normalisation, no medians: nothing rankable (rule 4); cyclical peaks pass as cheap |
| NI_norm_IL / pe_norm_IL (2.3) | trailing reported profit to owners | one-offs and revaluations move the multiple; flagged where profit far exceeds cash flow or one quarter dominates |
| EV (2.3) | debt = bank credit + all long-term liabilities (not D_lease); cash = cash line of the latest quarter, zero where missing; a blank latest bank-credit line carries the latest reported figure (flagged); a line never reported in five columns is zero (flagged) | EV overstated for names with deferred tax or other non-debt long-term liabilities: conservative; 116 rows carry an older bank-credit figure, 145 rows have none reported |
| Semi-annual filers | trailing OI, NI, CFO from Ace of 3.11.2026 (flag `semi_annual_ttm_from_ace_export`); positivity on the half-year columns; the dominance test runs on half-years (H2/2025 = trailing - H1/2026, assuming the Ace trailing year includes H1/2026) | 150 rows rest on 3.11 figures that cannot be named by quarter |
| X7 (EBIT > GP, IFRS) | flag `ebit_includes_other_income`; on the general route OI is capped at gross profit (an upper bound on OI without other operating income); the property and financial routes are flagged only | 68 rows flagged |
| L3c.3 | 52-week low from the Bizportal page (Magma vs_52w_low not available) | price history beyond 52 weeks not available |
| X5 liquidity | 90-day average for the 60-session median | lenient where a few large trades occur |
| X12 | price_date only when the security traded on 27.11.2026 | 62 rows fail X12 (some also fail earlier gates) although many may have traded days earlier |
| X1, X3, X6b, X7, X8, X11 | not applied (no text search, no share counts, no Maya); X7 only as a balance-sheet footing flag | going concern, dilution and late filing must be checked in reading |
| X14 | flag only: our P/E and P/B against the vendor's own ratios outside [0.7, 1.4] | 1 rows flagged; both sides are vendor data, so this is a units check, not an independent one |
| X9 dual listings | identified from the arbitrage field of the Bizportal page (and the TA dual-listed index); quarantined, not screened on vendor data | 46 rows; their verdict belongs to the US screen (some of whose statuses are themselves under review, finding data:US-5) |
| Identifiers (0.7) | security number and name; no Maya company ID (Maya not reachable, and the Ace export carries none) | the ID must be added on the investor's machine |
| Routing (3.1) | Bizportal sector, bank and insurer layouts, NCI > 25% test | no sub-branch: producing gas partnerships sit in the exploration route; developers have no list |
| Currency (2.3) | ratios on vendor ILS translation at each report date | foreign-currency reporters off by the shekel move since the report (USD/ILS +4.3% since 3.11, Bank of Israel) |
| L2.3-IL price leg | EV/OI <= 10 and P/E <= 15 in place of pe_norm_IL <= 8 or 52-week fall | different selection; the TEMP list carries the price-fall leg |
| L3a.2, L3a.4 | Dempster and dilution tests not available | net-nets need Dempster in reading |
| 4.7 banks and insurers | trailing ROE, P/B, P/E, equity / assets from the vendor table; F.1 stress years, AOCI gap, combined ratio not available | a hypothesis list only, as section 8.1 already says |
| 4.8 holdcos | no NAV: every holdco quarantined, manual queue ordered by P/B for convenience | no holdco reaches the reading list mechanically |
| 4.9 income property | plain book for EPRA NTA; vendor operating profit may include revaluations | P/B gate stricter, cover gate looser |

## Verification (28.11.2026)

Two verifiers checked the first run (`verify_findings.json`: scan:verify-spec against screen_spec.md, scan:verify-data against the sources). Each Israeli finding was re-checked here against the saved pages, the panel and the specification before any change. Dispositions:

| finding | severity | confirmed | disposition | what was done | test |
|---|---|---|---|---|---|
| spec:IL-1 | medium | yes | fixed | every holdco route name is quarantined:holdco_nav_not_built with the flag manual_queue_holdco_nav, as in the US screen; the P/B stand-in no longer passes anyone; a manual-queue table orders the hand work | test_holdco_is_quarantined_not_passed |
| spec:IL-2 | medium | yes | fixed | public tables keep identifiers, statuses, reasons, flags and derived ratios; vendor quarter values, statement lines, turnover and Ace fields moved to the scratchpad full tables; the below-floor reason no longer quotes the turnover; the notes' anchor table no longer quotes trailing profit | test_public_columns_carry_no_vendor_values |
| spec:IL-3 | medium | yes | fixed | a blank latest bank-credit line carries the latest reported figure into EV, flagged bank_credit_blank_latest_carried_from_<period>; a line never reported in five columns stays zero, flagged | test_blank_bank_credit_is_carried_not_zero |
| spec:IL-4 | medium | yes | fixed | PB5 (L3c.3): price within 15% of the 52-week low, missing fails | test_pb_lens_needs_the_52_week_low_leg |
| spec:IL-5 | low | yes | fixed | each public CSV starts with a '#' line: what it is, run date, price date, sources, hurdle, rows | test_table_header_line |
| spec:IL-6 | low | yes | fixed | studied names take no reading slot unless the price is at or below the study's buy line; the rule and each studied name's result are in the reading-list section | test_studied_name_needs_its_buy_line |
| spec:IL-7 | low | yes | deferred | the Maya company ID cannot be added today: Maya is not reachable from the container and the Ace export carries no Maya ID; the gap is declared in every table header and in the departures table; to be added on the investor's machine |  |
| data:IL-1 | high | yes | fixed | semi-annual rows run the dominance test on half-years (H2/2025 = trailing - H1/2026; neither half above two thirds); a dominated row gets its rough base from the smaller of the trailing figure and the annualised latest period (rule 0.4), for quarterly rows too, so both filer types are treated alike | test_semi_annual_half_year_dominance |
| data:IL-2 | medium | yes | fixed | a general-sector name with trailing OI <= 0 and NI > 0 routes to holdco (equity-method proxy, then quarantined); OI above gross profit sets ebit_includes_other_income (X7) and, on the general route, caps the OI used at gross profit | test_operating_loss_with_profit_routes_to_holdco; test_oi_above_gross_profit_is_flagged_and_capped |
| data:IL-3 | medium | yes | fixed | dual-listed shares (arbitrage link on the Bizportal page, or the TA dual-listed index) are quarantined:dual_listed_screen_on_us_filing with the flag dual and the US screen's status in the reason; index members with no link are quarantined:dual_listed_foreign_filing_unidentified | test_dual_listed_share_is_quarantined |
| data:IL-4 | low | yes | fixed | route precedence stated (a sector route wins over the holdco tests; route_of docstring and departures table); equity to assets for owners alone (eq_owners_to_assets) added to the candidates table | test_route_precedence_sector_over_holdco |

Every finding was confirmed; none was refuted. Evidence by name, first run against this run (ratios computed by this script from the frozen first-run panel and today's panel):

| finding | security_no | name | status_first_run | status_now | ev_to_oi_first | ev_to_oi_now | price_to_base_first | price_to_base_now | px_vs_52w_low | oi_h_share_max | nci_share | eq_to_assets | eq_owners_to_assets | flags_added |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| spec:IL-1 | 1181643 | אלומה תשתיות | route:H | quarantined:holdco_nav_not_built | 0.357 | 0.357 | 0.410 |  | 1.143 |  | 0.000 | 0.695 | 0.695 | bank_credit_never_reported_treated_zero;manual_queue_holdco_nav;rough_base_on_min_of_ttm_and_annualised_latest_period |
| spec:IL-3 | 1092204 | עמיר שיווק | lens:EP | lens:EP | 6.159 | 7.344 | 0.787 | 0.941 | 1.196 |  | 0.000 | 0.462 | 0.462 | bank_credit_blank_latest_carried_from_Q2_2026 |
| spec:IL-4 | 756015 | פטרוכימיים | lens:PB | quarantined:holdco_nav_not_built |  |  |  |  | 2.986 |  | 0.000 | 0.685 | 0.685 | bank_credit_never_reported_treated_zero;manual_queue_holdco_nav |
| spec:IL-6 | 1080597 | גילת טלקום | lens:EP | lens:EP | 5.993 | 5.996 | 0.757 | 0.758 | 1.819 |  | 0.000 | 0.533 | 0.533 | bank_credit_blank_latest_carried_from_Q3_2025 |
| data:IL-1 | 587014 | ארית תעשיות | watchlist:temporary_problem | watchlist:temporary_problem | 3.529 | 3.529 | 0.499 | 1.172 | 1.061 | 0.772 | 0.103 | 0.934 | 0.838 | bank_credit_blank_latest_carried_from_Q1_2025;rough_base_on_min_of_ttm_and_annualised_latest_period;semi_annual_ttm_from_ace_export;single_half_dominates_ni;single_half_dominates_oi |
| data:IL-2 | 756015 | פטרוכימיים | lens:PB | quarantined:holdco_nav_not_built |  |  |  |  | 2.986 |  | 0.000 | 0.685 | 0.685 | bank_credit_never_reported_treated_zero;manual_queue_holdco_nav |
| data:IL-2 | 1183813 | אימאג'סט | lens:PB | lens:PB | 2.826 | 27.956 | 0.322 | 68.956 | 1.000 |  | 0.000 | 0.787 | 0.787 | bank_credit_blank_latest_carried_from_Q4_2025;ebit_includes_other_income;oi_capped_at_gross_profit |
| data:IL-3 | 1082510 | גילת | watchlist:temporary_problem | quarantined:dual_listed_screen_on_us_filing | 8.781 | 8.781 | 1.362 | 1.362 | 1.068 |  | 0.000 | 0.644 | 0.644 | dual |
| data:IL-3 | 1100718 | בריינסוויי | watchlist:temporary_problem | quarantined:dual_listed_screen_on_us_filing | 46.681 | 46.681 | 5.844 | 5.844 | 1.225 |  | 0.000 | 0.653 | 0.653 | bank_credit_never_reported_treated_zero;dual |
| data:IL-4 | 1173228 | ווישור גלובלטק | route:INS | route:INS |  |  |  |  | 1.132 |  | 0.328 | 0.087 | 0.059 | bank_credit_never_reported_treated_zero |

- Holdcos quarantined: 37, of which 9 by the operating-loss-with-profit test.
- Dual-listed shares quarantined: 46 (41 with a US ticker).
- Bank credit carried from an earlier column: 116 rows; never reported: 145 rows.
- Names that would pass PB on every other gate but fail the 52-week-low leg: 1 (שנפ).
- Semi-annual rows that reached the lenses: 11; with one half above two thirds of the trailing OI: 8.
- OI above gross profit (X7 flag): 68 rows; capped on the general route: 6.
- Rough base on the conservative minimum (one period dominates): 99 rows.
- Public tables checked as written: vendor or Ace columns found: il_funnel.csv none; il_candidates.csv none; il_reading_list.csv none.

Status changes against the first run (every row; first-run status, status now, count):

| final_status_first_run | final_status_now | count |
|---|---|---|
| below_floor | quarantined:dual_listed_foreign_filing_unidentified | 1 |
| below_floor | quarantined:dual_listed_screen_on_us_filing | 4 |
| dropped_by_design:operating_loss_ttm | quarantined:dual_listed_screen_on_us_filing | 5 |
| dropped_by_design:operating_loss_ttm | quarantined:holdco_nav_not_built | 8 |
| excluded:price_undated | quarantined:dual_listed_foreign_filing_unidentified | 1 |
| excluded:price_undated | quarantined:dual_listed_screen_on_us_filing | 3 |
| lens:EP | no_lens | 1 |
| lens:EP | watchlist:temporary_problem | 1 |
| lens:EP+PB | lens:EP | 1 |
| lens:PB | quarantined:holdco_nav_not_built | 1 |
| no_lens | quarantined:dual_listed_screen_on_us_filing | 7 |
| quarantined:stale_or_late_reports | quarantined:dual_listed_foreign_filing_unidentified | 1 |
| quarantined:stale_or_late_reports | quarantined:dual_listed_screen_on_us_filing | 2 |
| quarantined:ttm_incomplete | quarantined:dual_listed_foreign_filing_unidentified | 1 |
| quarantined:ttm_incomplete | quarantined:dual_listed_screen_on_us_filing | 1 |
| route:H | quarantined:dual_listed_screen_on_us_filing | 1 |
| route:H | quarantined:holdco_nav_not_built | 4 |
| route_no_pass:holdco | quarantined:dual_listed_foreign_filing_unidentified | 1 |
| route_no_pass:holdco | quarantined:dual_listed_screen_on_us_filing | 3 |
| route_no_pass:holdco | quarantined:holdco_nav_not_built | 24 |
| routed_no_mechanical_list:biotech | quarantined:dual_listed_screen_on_us_filing | 6 |
| watchlist:price | no_lens | 1 |
| watchlist:price | quarantined:dual_listed_screen_on_us_filing | 3 |
| watchlist:temporary_problem | quarantined:dual_listed_screen_on_us_filing | 6 |

Reading list: 18 of 24 names were on the first-run list; 6 left and 6 entered (table in the reading-list section). The names that entered have not had the ten-minute test (`triage/ten_minute.csv` covers the first-run list only).

## How to re-run

From the repository root, with the scan folder at `$SCAN`:

```
python3 -I $SCAN/tools/il_enumerate.py $SCAN/dl/il_paperslist $SCAN/il/il_universe.csv $SCAN/il/il_enumerated_shares.csv $SCAN/il/il_enumerated_stats.json
python3 -I $SCAN/tools/il_reports_fetch.py $SCAN/il/il_reports_symbols.txt $SCAN/dl/il_bizportal_reports 300   # resumable, 1 request/s
python3 -I $SCAN/tools/il_reports_fetch.py $SCAN/il/il_reports_symbols_sections.txt $SCAN/dl/il_bizportal_reports 300
python3 -I $SCAN/tools/il_reports_parse.py $SCAN/dl/il_bizportal_reports/raw $SCAN/dl/il_bizportal_reports/fetch_log.csv $SCAN/il/il_reports_long.csv $SCAN/il/il_reports_5q.csv
python3 -I $SCAN/tools/il_dual_parse.py $SCAN/il/il_dual_listed.csv $SCAN/dl/il_bizportal/raw $SCAN/dl/il_bizportal_missing/raw
python3 -I research/scan_20261128/screen_il.py --universe $SCAN/il/il_universe.csv --reports $SCAN/il/il_reports_5q.csv \
    --pages $SCAN/il/il_reports_5q_pages.csv --missing $SCAN/il/il_bizportal_missing_20261127.csv --enum-stats $SCAN/il/il_enumerated_stats.json \
    --rates $SCAN/il/il_rates.json --prev $SCAN/il/il_screen_20261103.csv --dual $SCAN/il/il_dual_listed.csv --us-funnel research/scan_20261128/us_funnel.csv \
    --studied $SCAN/studied/studied_reprice_calc.json --first-run-list $SCAN/triage_input/v1/il_reading_list.csv \
    --first-run-funnel $SCAN/final_edit_il/before/il_funnel.csv --first-run-panel $SCAN/final_edit_il/before/il_screen_panel_20261127.pkl \
    --findings $SCAN/verify_findings.json --panel-out $SCAN/il/il_screen_panel_20261127.csv --full-dir $SCAN/il --out-dir research/scan_20261128
python3 -m pytest -q research/scan_20261128/test_screen_il.py
```

Output rows: il_funnel.csv 673, il_candidates.csv 54, il_reading_list.csv 24.
