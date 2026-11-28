"""Triage read (30-minute and 2-hour steps), scan of 28.11.2026, batch 3: The Cigna Group.

Identifier, symbol, name, price and price date are loaded from the batch file (never retyped).
Hurdle: r = max(10%, US 10-year Treasury par yield 4.94% on 27.11.2026 + 3 points) = 10% (USD).
Route: managed care and PBM are fee-based financials, read through the general lenses
(framework f3, last paragraph).

Sources
  [XBRL]  SEC companyfacts CIK0001739940 (data.sec.gov), 10-K and 10-Q facts, from the scan's cache.
  [REL4Q] Q4/FY2025 earnings release, Exhibit 99.1 to the 8-K of 05.02.2026, read on the
          last10k.com mirror (page of the 10-K, accession 0001739940-26-000006).
  [REL3Q] Q3 2026 earnings release, Exhibit 99.1 to the 8-K of 05.11.2026 (accession
          0001140361-26-042030), read on the last10k.com mirror.
  [PX]    Nasdaq daily closes (us_price_hist/CI.json.gz).
  Not read: the 10-K and 10-Q text (www.sec.gov refuses this container; the mirror shows only
  the releases). Capex after FY2019 is not in the XBRL (company extension tag); the FY2026
  capex outlook from [REL4Q] is used.
Run from the repository root:  python3 -I research/scan_20261128/triage/calc/us_1739940.py
"""
import gzip
import json
import os
import statistics
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))
sys.path.insert(0, os.path.join(ROOT, "lib"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import charter_valuation as cv  # noqa: E402
from us_b2_record import Facts, fmt  # noqa: E402

SCAN = "/tmp/claude-0/-home-user-value-investing-fund---selected-company-reaserch/8e9bb9a6-b39f-5c24-a635-b21606f1c8ae/scratchpad/scan"
BATCH = os.path.join(SCAN, "triage_input/read_batches_us.json")
POS = 0
b = json.load(open(BATCH))["batches"]["3"][POS]
CIK, SYM, NAME = b["id"], b["symbol"], b["name"]
PRICE = float(b["candidates_row"]["price"]); PRICE_DATE = b["candidates_row"]["price_date"]
assert SYM == "CI"
f = Facts(os.path.join(SCAN, "dl/us_companyfacts/CIK%010d.json.gz" % int(CIK)))
Y10 = 0.0494
R = cv.hurdle(Y10)
M = 1e6

# ---- figures from the releases (USD m), with the source beside each
REL = {
    "adj_eps_2026_guide": (30.60, "[REL3Q] outlook, at least 30.60 per share"),
    "adj_eps_2025": (29.84, "[REL4Q]"),
    "adj_eps_2024": (27.33, "[REL4Q]"),
    "adj_ni_2025": (8014, "[REL4Q] adjusted income from operations"),
    "capex_2026_guide": (1300, "[REL4Q] 2026 outlook, capital expenditures"),
    "ocf_2026_guide": (9000, "[REL4Q] 2026 outlook, cash flow from operations"),
    "adj_tax_2026_guide": (0.19, "[REL4Q] 2026 outlook, adjusted effective tax rate"),
    "evn_pretax_2026_guide": (6900, "[REL3Q] Evernorth adjusted pre-tax, at least"),
    "ch_pretax_2026_guide": (4600, "[REL3Q] Cigna Healthcare adjusted pre-tax, at least"),
    "pbs_pretax_2025": (3506, "[REL4Q] Pharmacy Benefit Services adjusted pre-tax"),
    "pbs_pretax_2024": (3577, "[REL4Q]"),
    "scs_pretax_2025": (3715, "[REL4Q] Specialty and Care Services adjusted pre-tax"),
    "scs_pretax_2024": (3424, "[REL4Q]"),
    "evn_rev_2025": (234953, "[REL4Q] Evernorth adjusted revenues"),
    "evn_rev_2024": (202155, "[REL4Q]"),
    "ch_pretax_2025": (4153, "[REL4Q] Cigna Healthcare adjusted pre-tax"),
    "ch_pretax_2024": (4229, "[REL4Q]"),
    "corp_pretax_2025": (-1504, "[REL4Q] Corporate and other, adjusted pre-tax loss"),
    "debt_to_cap_q3": (0.418, "[REL3Q] debt-to-capitalization 30.09.2026"),
    "pharm_cust_q3_chg": (-0.05, "[REL3Q] pharmacy customers vs 31.12.2025"),
}
out = []


def p(*a):
    out.append(" ".join(str(x) for x in a))


p(f"Triage calculation: {NAME} ({SYM}), CIK {CIK}. Price {PRICE} USD on {PRICE_DATE} (Nasdaq last sale, batch file).")
p(f"Hurdle r = {R:.2%} (US 10y {Y10:.2%} on 27.11.2026 + 3 pts, floor 10%). Run date 28.11.2026.")
p("Sources: [XBRL] SEC companyfacts; [REL4Q] FY2025 release (8-K 05.02.2026); [REL3Q] Q3 2026 release (8-K 05.11.2026); [PX] Nasdaq.")
p("")

# check the copied release figures against the saved mirror text, when present
chk_files = [os.path.join(SCAN, "dl/triage/b3", n) for n in ("ci_10k.flat.txt", "ci_0001140361-26-042030.flat.txt")]
if all(os.path.exists(x) for x in chk_files):
    txt = " ".join(open(x).read() for x in chk_files)
    def shown(v):
        if isinstance(v, float) and v < 1:
            return f"{abs(v) * 100:.1f}%".replace(".0%", "%") in txt or f"{abs(v)*100:.1f}%" in txt
        s = f"{abs(v):,.2f}" if isinstance(v, float) else f"{abs(v):,}"
        return s in txt
    miss = [k for k, (v, _) in REL.items() if not shown(v)]
    p(f"[check] release figures found in the saved mirror text: {len(REL) - len(miss)} of {len(REL)}; not found: {miss}")

# ---- the record
ends = f.fy_ends()
keys = ["rev", "ebit", "pretax", "tax", "ni", "ocf", "capex", "da", "amort", "sbc", "dil_sh", "buyback", "dividends", "acq"]
rec = {}
for e in ends:
    row = {k: f.flow(k, end=e)[0] for k in keys}
    row["interest"] = f.flow("interest", end=e)[0] or f.instant(["__none__"], e)[0]
    for k in ["cash", "sti", "lti", "equity", "nci", "goodwill", "intang", "netppe", "assets", "tl"]:
        row[k] = f.instant(k, e)[0]
    row["debt"], row["debt_detail"] = f.debt(e)
    rec[e] = row
p(f"RECORD, {len(ends)} fiscal years (USD m) [XBRL]. Express Scripts was acquired 20.12.2018: FY2016-2018 are the old Cigna.")
p("FY | Rev | EBIT | Pretax | NI | OCF | CapEx | D&A | Amort | SBC | DilSh m | Buyback | Div | Acq | Cash | Equity | Goodwill | Intang | Debt | EBIT% ")
for e in ends:
    r = rec[e]
    p(" | ".join([e[:4]] + [fmt(r[k]) for k in ["rev", "ebit", "pretax", "ni", "ocf", "capex", "da", "amort", "sbc", "dil_sh", "buyback", "dividends", "acq", "cash", "equity", "goodwill", "intang", "debt"]] + [f"{r['ebit'] / r['rev']:.2%}"]))
p("Debt tags present: " + ", ".join(f.debt_tags_present()))
p("Capex: PaymentsToAcquirePropertyPlantAndEquipment stops after FY2019 (company extension tag thereafter): missing, counted.")
p("ACCOUNTING CHECKS (Assets - Liabilities - Equity = NCI plus redeemable NCI, if any)")
for e in ends:
    r = rec[e]
    if None not in (r["assets"], r["tl"], r["equity"]):
        p(f"  {e[:4]}: A-L-E = {fmt(r['assets'] - r['tl'] - r['equity'])}; NCI tag {fmt(r['nci'])}; Pretax-NI = {fmt(r['pretax'] - r['ni'])}; tax tag {fmt(r['tax'])}")

# ---- TTM to 30.09.2026
ytd = f.latest_ytd()
ttm = {}
for k in ["rev", "ebit", "pretax", "ni", "ocf", "da", "amort", "dil_sh", "buyback", "dividends"]:
    ttm[k], src = f.ttm(k)
    p(f"TTM {k}: {fmt(ttm[k])}  <- {src}")
# SBC and interest: built by hand from the year-to-date facts (same rule: FY + YTD - prior YTD)
def ytd_val(tag, start, end):
    rows = [x for x in f.g.get(tag, {}).get("units", {}).get("USD", []) if x.get("start") == start and x["end"] == end]
    return max(rows, key=lambda x: x["filed"])["val"] if rows else None
for k, tag in [("sbc", "AllocatedShareBasedCompensationExpense"), ("interest", "InterestExpenseDebt")]:
    fy_v = ytd_val(tag, "2025-01-01", "2025-12-31"); a = ytd_val(tag, "2026-01-01", "2026-09-30"); bq = ytd_val(tag, "2025-01-01", "2025-09-30")
    if None not in (fy_v, a, bq):
        ttm[k] = fy_v + a - bq
        p(f"TTM {k}: {fmt(ttm[k])}  <- {tag} FY2025 {fmt(fy_v)} + 9M2026 {fmt(a)} - 9M2025 {fmt(bq)}")
    elif k == "sbc":
        ttm[k] = fy_v
        p(f"TTM sbc: {fmt(fy_v)}  <- {tag} FY2025 only (no interim SBC facts tagged)")
    else:
        ttm[k] = a * 12 / 9
        p(f"TTM interest: {fmt(ttm[k])}  <- {tag} 9M2026 {fmt(a)} annualised (FY2025 and 9M2025 totals not tagged)")
ttm["dep"] = ttm["da"] - ttm["amort"]
p(f"TTM depreciation (D&A less amortization of intangibles): {fmt(ttm['dep'])}")

BS = "2026-09-30"
bs = {k: f.instant(k, BS)[0] for k in ["cash", "sti", "lti", "equity", "nci", "goodwill", "intang", "assets", "tl", "ca", "cl"]}
bs["debt"], bs["debt_detail"] = f.debt(BS)
for d in bs["debt_detail"]:
    p(f"  record builder debt {BS}: {d[0]} {fmt(d[1])} <- {d[2]}")
# The builder's short-term group takes CommercialPaper (a part) before DebtCurrent (the balance-sheet
# short-term debt line, which contains the commercial paper). Use the total line, never total + part.
ltd, ltd_src = f.instant(["LongTermDebtAndCapitalLeaseObligations"], BS)
std, std_src = f.instant(["DebtCurrent"], BS)
cp, _ = f.instant(["CommercialPaper"], BS)
assert cp <= std
bs["debt"] = ltd + std
p(f"  debt used {BS}: long-term {fmt(ltd)} <- {ltd_src}; short-term {fmt(std)} <- {std_src} (contains commercial paper {fmt(cp)}); total {fmt(bs['debt'])}")
op_lease, op_lease_src = None, None
for e in sorted([x["end"] for x in f.g.get("OperatingLeaseLiability", {}).get("units", {}).get("USD", [])])[-1:]:
    op_lease, op_lease_src = f.instant(["OperatingLeaseLiability"], e)
fin_lease = (f.instant(["FinanceLeaseLiabilityCurrent"], "2025-12-31")[0] or 0) + (f.instant(["FinanceLeaseLiabilityNoncurrent"], "2025-12-31")[0] or 0)
SH, sh_src, _ = f.cover_shares()
p(f"Balance sheet {BS} [XBRL 10-Q]: cash {fmt(bs['cash'])}, short-term inv {fmt(bs['sti'])}, long-term inv {fmt(bs['lti'])}, equity {fmt(bs['equity'])}, NCI {fmt(bs['nci'])}, goodwill {fmt(bs['goodwill'])}, intangibles {fmt(bs['intang'])}, total debt {fmt(bs['debt'])}")
p(f"  operating lease liability (latest tagged) {fmt(op_lease)} <- {op_lease_src}; finance leases 31.12.2025 {fmt(fin_lease)}")
p(f"  shares {SH:,} <- {sh_src}")
tbv = bs["equity"] - bs["goodwill"] - bs["intang"]
p(f"  tangible book {fmt(tbv)} (negative: goodwill and intangibles exceed equity) -> NCAV and tangible-book methods do not apply")
p(f"  pension funded status: not tagged in the XBRL -> missing (not deducted; counted as a gap)")

# ---- owner earnings (d1) and returns
p("")
p("OWNER EARNINGS (d1), USD m. Capex for FY2020-2025 missing in XBRL; maintenance capex taken as the FY2026 capex outlook "
  f"{REL['capex_2026_guide'][0]} {REL['capex_2026_guide'][1]} where depreciation is lower (floor = depreciation).")
capex_m = REL["capex_2026_guide"][0] * M
oe_rows = {}
for e in ends[3:]:
    r = rec[e]
    dep = r["da"] - r["amort"]
    capex = r["capex"] if r["capex"] is not None else capex_m
    maint = max(capex, dep)
    oe = cv.owner_earnings_cash(r["ocf"], r["sbc"], maint)
    oe_rows[e] = oe
    p(f"  {e[:4]}: OCF {fmt(r['ocf'])} - SBC {fmt(r['sbc'])} - maint capex {fmt(maint)}{'' if r['capex'] is not None else ' (outlook proxy)'} = OE {fmt(oe)}; NI {fmt(r['ni'])}; OE/NI {oe / r['ni']:.2f}")
oe_ttm = cv.owner_earnings_cash(ttm["ocf"], ttm["sbc"], max(capex_m, ttm["dep"]))
p(f"  TTM: OCF {fmt(ttm['ocf'])} - SBC {fmt(ttm['sbc'])} - {fmt(max(capex_m, ttm['dep']))} = OE {fmt(oe_ttm)}; NI {fmt(ttm['ni'])}; OE/NI {oe_ttm / ttm['ni']:.2f}")
conv = statistics.median([oe_rows[e] / rec[e]["ni"] for e in oe_rows])
p(f"  median cash conversion OE/NI FY2019-2025: {conv:.2f}")

# per-share growth FY2019 -> FY2025 (post-merger)
e0, e1 = "2019-12-31", ends[-1]
n = 6
for lab, a0, a1 in [("revenue", rec[e0]["rev"], rec[e1]["rev"]),
                    ("EBIT + amortization", rec[e0]["ebit"] + rec[e0]["amort"], rec[e1]["ebit"] + rec[e1]["amort"]),
                    ("diluted shares", rec[e0]["dil_sh"], rec[e1]["dil_sh"]),
                    ("(EBIT+amort) per diluted share", (rec[e0]["ebit"] + rec[e0]["amort"]) / rec[e0]["dil_sh"], (rec[e1]["ebit"] + rec[e1]["amort"]) / rec[e1]["dil_sh"]),
                    ("OE per diluted share", oe_rows[e0] / rec[e0]["dil_sh"], oe_rows[e1] / rec[e1]["dil_sh"])]:
    p(f"  CAGR FY2019-FY2025 {lab}: {(a1 / a0) ** (1 / n) - 1:.2%}")
p(f"  adjusted EPS [REL4Q]: 2024 {REL['adj_eps_2024'][0]}, 2025 {REL['adj_eps_2025'][0]}, 2026 guide {REL['adj_eps_2026_guide'][0]}")
# return on capital: tangible capital is negative; use total invested capital incl. goodwill
p("RETURN ON CAPITAL (tangible capital is negative, so the ratio on total capital incl. acquired goodwill is shown)")
for e in ends[3:]:
    r = rec[e]
    ic = r["equity"] + (r["nci"] or 0) + r["debt"] - r["cash"]
    p(f"  {e[:4]}: (EBIT+amort) x (1-21%) / (equity + NCI + debt - cash) = {(r['ebit'] + r['amort']) * 0.79 / ic:.1%}  [IC {fmt(ic)}]")

# ---- segment trend [REL4Q]
p("")
p("SEGMENTS (adjusted pre-tax, USD m) [REL4Q]/[REL3Q]:")
p(f"  Pharmacy Benefit Services 2024 {REL['pbs_pretax_2024'][0]:,} -> 2025 {REL['pbs_pretax_2025'][0]:,}; Q3 2026 -22% y/y [REL3Q]")
p(f"  Specialty and Care Services 2024 {REL['scs_pretax_2024'][0]:,} -> 2025 {REL['scs_pretax_2025'][0]:,}; Q3 2026 +15% y/y [REL3Q]")
p(f"  Evernorth margin 2024 {(REL['pbs_pretax_2024'][0] + REL['scs_pretax_2024'][0]) / REL['evn_rev_2024'][0]:.2%} -> 2025 {(REL['pbs_pretax_2025'][0] + REL['scs_pretax_2025'][0]) / REL['evn_rev_2025'][0]:.2%}; 2026 guide at least {REL['evn_pretax_2026_guide'][0]:,}")
p(f"  Cigna Healthcare 2024 {REL['ch_pretax_2024'][0]:,} -> 2025 {REL['ch_pretax_2025'][0]:,}; 2026 guide at least {REL['ch_pretax_2026_guide'][0]:,}")

# ---- d2 normalised earnings
p("")
p("NORMALISED EBIT (d2). Window: FY2019-FY2025 plus TTM (post-merger; the old Cigna years are a different business).")
W = [e for e in ends if e >= "2019-12-31"]
rev_w = [rec[e]["rev"] for e in W] + [ttm["rev"]]
ebita_w = [rec[e]["ebit"] + rec[e]["amort"] for e in W] + [ttm["ebit"] + ttm["amort"]]
ebit_w = [rec[e]["ebit"] for e in W] + [ttm["ebit"]]
p("  EBITA (reported EBIT + amortization of acquired intangibles; no special items added back): " + ", ".join(fmt(x) for x in ebita_w))
p("  EBITA margin: " + ", ".join(f"{a / r:.2%}" for a, r in zip(ebita_w, rev_w)))
stable = cv.normalised_ebit(ttm["rev"], ebita_w, rev_w)
p(f"  charter test: cyclical = {stable.cyclical}; m_norm {stable.m_norm:.2%}; stable rule Rev_ttm x m_norm = {fmt(stable.ebit_norm)}")
p("  REJECTED as base: revenue since 2019 grew mostly through pass-through drug cost (Evernorth revenue +16% in 2025 while its")
p("  pre-tax rose 3% [REL4Q]); the margin on revenue fell every year from 2019 and does not revert. Applying the median margin")
p("  to TTM revenue would credit profit that the pass-through revenue does not earn. Normalise the dollars instead.")
dollar = cv.normalised_ebit(ttm["rev"], ebita_w, rev_w, force_cyclical=True)
p(f"  dollar rule (charter cyclical formula): min(mean {fmt(dollar.detail['mean_ebit_adj'])}, median {fmt(dollar.detail['median_ebit_adj'])}, mean Rev x m_norm {fmt(dollar.detail['mean_rev_x_m_norm'])}) = {fmt(dollar.ebit_norm)}")
EBITA_N = dollar.ebit_norm
ttm_ebita = ttm["ebit"] + ttm["amort"]
p(f"  TTM EBITA {fmt(ttm_ebita)} = {ttm_ebita / EBITA_N:.2f} x normalised: latest year is normal, not a peak or trough")
# cross-check with the 2026 guide (segment pre-tax adjusted income is after its own costs, before corporate/interest)
guide_adj_pretax_parent = REL["evn_pretax_2026_guide"][0] + REL["ch_pretax_2026_guide"][0] + REL["corp_pretax_2025"][0]
p(f"  cross-check: 2026 segment guides {REL['evn_pretax_2026_guide'][0] + REL['ch_pretax_2026_guide'][0]:,} + corporate (FY2025 level) {REL['corp_pretax_2025'][0]:,} = {guide_adj_pretax_parent:,} adjusted pre-tax after interest; + TTM interest {fmt(ttm['interest'])} = {fmt(guide_adj_pretax_parent * M + ttm['interest'])} adjusted EBITA before special items")

# ---- d3 EPV
p("")
TAX = REL["adj_tax_2026_guide"][0]
TAX_HI = 0.21
dep = ttm["dep"]
maint = max(capex_m, dep)
op_costs = ttm["rev"] - ttm["ebit"]
exc = cv.excess_cash(bs["cash"] + bs["sti"], op_costs)
# US GAAP: operating lease cost sits inside EBIT, so operating lease liabilities are not deducted
# (charter_valuation.enterprise_value: leases go into D for IFRS filers only). Finance leases are
# inside LongTermDebtAndCapitalLeaseObligations already. Neither is added to debt again.
leases = 0.0
p(f"  leases in the bridge: 0 (US GAAP filer: operating lease cost of the {fmt(op_lease)} liability is inside EBIT; finance leases {fmt(fin_lease)} are inside the debt tag)")
debt = bs["debt"]
nci = bs["nci"] or 0


def epv_ps(ebita, tax):
    oe_u = cv.unlevered_owner_earnings(ebita, 0.0, tax, dep, maint)
    ops = cv.epv_operations(oe_u, R)
    eq = cv.equity_bridge(ops, excess_c=exc, debt=debt, lease_liabilities=leases, nci=nci)
    return oe_u, ops, eq, eq / SH


oe_u, ops, eq, epv_base = epv_ps(EBITA_N, TAX)
p(f"EPV (d3): OE_unlevered = EBITA_norm {fmt(EBITA_N)} x (1 - {TAX:.0%} {REL['adj_tax_2026_guide'][1]}) + dep {fmt(dep)} - maint capex {fmt(maint)} = {fmt(oe_u)}")
p(f"  EPV operations at r {R:.0%} = {fmt(ops)}; excess cash {fmt(exc)} (cash+STI {fmt(bs['cash'] + bs['sti'])} vs two months of costs {fmt(op_costs / 6)});")
p(f"  investments {fmt(bs['lti'])} back insurance liabilities and their income is inside EBIT: not added (no double count).")
p(f"  less debt {fmt(debt)}, leases {fmt(leases)}, NCI {fmt(nci)}, preferred 0 (none tagged), pension deficit missing -> equity {fmt(eq)} = {epv_base:.2f}/share")
_, _, _, epv_low = epv_ps(min(ebita_w), TAX_HI)
p(f"  low: EBITA at the window minimum {fmt(min(ebita_w))}, tax 21% -> {epv_low:.2f}/share")
# PBM stress: Pharmacy Benefit Services pre-tax falls a further 20% from 2025 (question 2 of the read)
stress = EBITA_N - 0.20 * REL["pbs_pretax_2025"][0] * M
_, _, _, epv_stress = epv_ps(stress, TAX)
p(f"  stress: normalised EBITA less 20% of 2025 PBS pre-tax ({fmt(0.2 * REL['pbs_pretax_2025'][0] * M)}) -> {epv_stress:.2f}/share")
lev = (EBITA_N - ttm["interest"]) * (1 - TAX) + dep - maint
p(f"  leverage: debt / normalised EBITA {debt / EBITA_N:.2f}x; EBITA / interest {EBITA_N / ttm['interest']:.1f}x; debt-to-cap {REL['debt_to_cap_q3'][0]:.1%} {REL['debt_to_cap_q3'][1]}")
p(f"  levered owner earnings at normal (after interest) {fmt(lev)} = {lev / SH:.2f}/share; price / that = {PRICE / (lev / SH):.1f}x")

# ---- d4 DCF
ic_now = bs["equity"] + nci + debt - bs["cash"]
roiic = EBITA_N * (1 - TAX) / ic_now
g_agg = (ebita_w[-1] / ebita_w[0]) ** (1 / (len(ebita_w) - 1.75)) - 1   # FY2019 to TTM(Sep 2026): 6.75 years
g_ps = ((ebita_w[-1] / ttm["dil_sh"]) / (ebita_w[0] / rec[e0]["dil_sh"])) ** (1 / 6.75) - 1
p("")
p(f"DCF (d4): firm-level EBITA growth FY2019-TTM {g_agg:.2%}/yr; per share {g_ps:.2%}/yr (the gap is buybacks, financed by")
p(f"  cash flow and debt, which a firm-level DCF must not count as operating growth). ROIIC proxy = normalised NOPAT / (equity + NCI + debt - cash) = {roiic:.1%}")
g1_base = cv.growth_cap(g_agg, None, None)
dcf_b = cv.dcf_operations(oe_u, R, g1_base, roiic)
dcf_base = cv.equity_bridge(dcf_b.operations_value, exc, 0, debt, leases, 0, nci) / SH
g1_hi = cv.growth_cap(g_ps, None, None)
dcf_h = cv.dcf_operations(oe_u, R, g1_hi, roiic)
dcf_hi = cv.equity_bridge(dcf_h.operations_value, exc, 0, debt, leases, 0, nci) / SH
p(f"  base g1 {g1_base:.2%} -> {dcf_base:.2f}/share (terminal share {dcf_b.terminal_share:.0%})")
p(f"  high g1 {g1_hi:.2%} (per-share record, capped at 10%) at ROIIC {roiic:.1%} -> {dcf_hi:.2f}/share (terminal share {dcf_h.terminal_share:.0%})")

# ---- value range, tier, margin, implied growth
low, base, high = epv_low, epv_base, dcf_hi
methods = {"EPV": epv_base, "DCF_base": dcf_base}
spread = max(methods.values()) / min(methods.values()) - 1
mr = cv.required_margin("B", ["history_7_to_9_years", "derived_tier2_field"])
buy = base * mr.buy_fraction
mcap = PRICE * SH
ev = cv.enterprise_value(mcap, debt, exc, leases, nci)
ig = cv.implied_growth(ev, oe_u, R, roiic)
p("")
p(f"VALUE RANGE per share: low {low:.2f} | base {base:.2f} (EPV) | high {high:.2f} (DCF at per-share growth). EPV vs DCF base spread {spread:.0%}.")
p(f"  price / base {PRICE / base:.2f}; market cap {fmt(mcap)}; EV {fmt(ev)}; EV / normalised EBITA {ev / EBITA_N:.1f}x; pretax yield {EBITA_N / ev:.1%}")
p(f"  P/E on 2026 adjusted EPS guide {PRICE / REL['adj_eps_2026_guide'][0]:.1f}x; on TTM GAAP NI {mcap / ttm['ni']:.1f}x")
p(f"  Tier B (PBM model under regulatory change, tangible capital negative, 7-year comparable record): base margin {mr.base_margin:.0%} + data {mr.data_addition:.0%}"
  f" (history_7_to_9_years; derived_tier2_field: capex from guidance) = {mr.total_margin:.0%}")
p(f"  highest price that leaves the margin: {buy:.2f} USD (on base {base:.2f}), dated {PRICE_DATE}")
p(f"  implied ten-year growth of unlevered owner earnings at {PRICE}: {ig:.2%}/yr (ROIIC {roiic:.1%}, r {R:.0%})")
# price context
px = json.load(gzip.open(os.path.join(SCAN, "dl/us_price_hist/CI.json.gz")))["data"]["tradesTable"]["rows"]
closes = [(r["date"][6:] + r["date"][:2] + r["date"][3:5], float(r["close"].replace("$", "").replace(",", ""))) for r in px]
last3 = [c for d, c in closes if d >= "20231127"]
p(f"  [PX] {len(closes)} closes; 3-year high {max(last3):.2f}, low {min(last3):.2f}; price / 3y high {PRICE / max(last3):.2f}")

RESULT = {"value_low": round(low, 2), "value_base": round(base, 2), "value_high": round(high, 2),
          "max_price": round(buy, 2), "price_to_base": round(PRICE / base, 3), "margin": mr.total_margin,
          "implied_growth": ig, "years": len(W) }
p("RESULT " + json.dumps(RESULT))
print("\n".join(out))
