"""Triage read (30-minute and 2-hour steps), scan of 28.11.2026, batch 3: LKQ Corporation.

Identifier, symbol, name, price and price date are loaded from the batch file (never retyped).
Hurdle: r = max(10%, US 10-year Treasury par yield 4.94% on 27.11.2026 + 3 points) = 10% (USD).

Sources
  [XBRL]  SEC companyfacts CIK0001065696 (data.sec.gov), 10-K and 10-Q facts, from the scan's cache.
  [REL4Q] FY2025 release, Exhibit 99.1 to the 8-K of 19.02.2026 (copy on finviz.com news).
  [PRE3Q] Preliminary Q3 2026 release and leadership actions, 8-K of 23.10.2026 (last10k.com mirror).
  [REL3Q] Q3 2026 release, Exhibit 99.1 to the 8-K of 29.10.2026 (last10k.com mirror).
  [PX]    Nasdaq daily closes (us_price_hist/LKQ.json.gz).
  Not read: the 10-K and 10-Q text (www.sec.gov refuses; the investor site is Q4-hosted and refuses).
Run from the repository root:  python3 -I research/scan_20261128/triage/calc/us_1065696.py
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
POS = 1
b = json.load(open(BATCH))["batches"]["3"][POS]
CIK, SYM, NAME = b["id"], b["symbol"], b["name"]
PRICE = float(b["candidates_row"]["price"]); PRICE_DATE = b["candidates_row"]["price_date"]
assert SYM == "LKQ"
f = Facts(os.path.join(SCAN, "dl/us_companyfacts/CIK%010d.json.gz" % int(CIK)))
Y10 = 0.0494
R = cv.hurdle(Y10)
M = 1e6

# ---- figures from the releases (USD m), with the source beside each
REL = {
    # segment revenue and Segment EBITDA
    "na_rev_2024": (5763, "[REL4Q]"), "na_rev_2025": (5651, "[REL4Q]"),
    "eu_rev_2024": (6407, "[REL4Q]"), "eu_rev_2025": (6311, "[REL4Q]"),
    "sp_rev_2024": (1657, "[REL4Q]"), "sp_rev_2025": (1693, "[REL4Q]"),
    "na_ebitda_2024": (940, "[REL4Q]"), "na_ebitda_2025": (814, "[REL4Q]"),
    "eu_ebitda_2024": (634, "[REL4Q]"), "eu_ebitda_2025": (584, "[REL4Q]"),
    "sp_ebitda_2024": (113, "[REL4Q]"), "sp_ebitda_2025": (111, "[REL4Q]"),
    "na_rev_9m26": (4308, "[REL3Q]"), "na_rev_9m25": (4277, "[REL3Q]"),
    "eu_rev_9m26": (4529, "[REL3Q]"), "eu_rev_9m25": (4749, "[REL3Q]"),
    "sp_rev_9m26": (1362, "[REL3Q]"), "sp_rev_9m25": (1316, "[REL3Q]"),
    "na_ebitda_9m26": (613, "[REL3Q]"), "na_ebitda_9m25": (640, "[REL3Q]"),
    "eu_ebitda_9m26": (303, "[REL3Q]"), "eu_ebitda_9m25": (454, "[REL3Q]"),
    "sp_ebitda_9m26": (76, "[REL3Q]"), "sp_ebitda_9m25": (94, "[REL3Q]"),
    "eu_ebitda_q3_26": (68, "[REL3Q] Europe Q3 2026, 4.6% margin"),
    # amortisation of acquired intangibles
    "amort_9m26": (102, "[REL3Q]"), "amort_9m25": (108, "[REL3Q]"),
    # one-offs inside TTM EBIT (pre-tax)
    "gw_impair_9m26": (88, "[REL3Q] goodwill impairment, Specialty"),
    "hfs_impair_9m26": (23, "[REL3Q] net assets held for sale, Romania"),
    "restr_9m26": (71, "[REL3Q] restructuring and transaction"), "restr_9m25": (33, "[REL3Q]"),
    # balance sheet 30.09.2026
    "op_lease_cur": (256, "[REL3Q]"), "op_lease_nc": (1105, "[REL3Q]"),
    "lt_oblig": (3678, "[REL3Q] long-term obligations"), "cur_oblig": (39, "[REL3Q] current portion"),
    "equity_method": (126, "[REL3Q] equity method investments (Mekonomen)"),
    "nci": (23, "[REL3Q]"), "cash": (319, "[REL3Q]"),
    "leverage_cov": (2.8, "[REL3Q] total leverage as defined in the credit facility"),
    "guide_adj_eps_lo": (2.90, "[REL4Q] 2026 outlook, withdrawn 23.10.2026 [PRE3Q]"),
    "guide_adj_eps_hi": (3.20, "[REL4Q]"),
    "adj_eps_9m26": (1.84, "[REL3Q]"), "adj_eps_9m25": (2.43, "[REL3Q]"),
    "tax_2026": (0.268, "[REL4Q] outlook global effective tax rate"),
}
out = []


def p(*a):
    out.append(" ".join(str(x) for x in a))


p(f"Triage calculation: {NAME} ({SYM}), CIK {CIK}. Price {PRICE} USD on {PRICE_DATE} (Nasdaq last sale, batch file).")
p(f"Hurdle r = {R:.2%} (US 10y {Y10:.2%} on 27.11.2026 + 3 pts, floor 10%). Run date 28.11.2026.")
p("Sources: [XBRL] SEC companyfacts; [REL4Q] FY2025 release 19.02.2026; [PRE3Q] 8-K 23.10.2026; [REL3Q] Q3 2026 release 29.10.2026; [PX] Nasdaq.")
p("")
chk = [os.path.join(SCAN, "dl/triage/b3", n) for n in ("lkq_fy25_fv.flat.txt", "lkq_0001065696-26-000050.flat.txt")]
if all(os.path.exists(x) for x in chk):
    txt = " ".join(open(x).read() for x in chk)
    def shown(v):
        if isinstance(v, float) and v < 1:
            return f"{v * 100:.1f}%" in txt or f"{v * 100:.1f} %" in txt
        return (f"{v:,.2f}" if isinstance(v, float) and v != int(v) else f"{v:,}") in txt or f"{v}x" in txt or f"{v:.1f}x" in txt
    miss = [k for k, (v, _) in REL.items() if not shown(v)]
    p(f"[check] release figures found in the saved release text: {len(REL) - len(miss)} of {len(REL)}; not found: {miss}")

ends = f.fy_ends()[-10:]
keys = ["rev", "gp", "ebit", "pretax", "ni", "ocf", "capex", "da", "dep", "amort", "sbc", "dil_sh", "buyback", "dividends", "acq", "impair"]
rec = {}
for e in ends:
    row = {k: f.flow(k, end=e)[0] for k in keys}
    for k in ["cash", "equity", "nci", "goodwill", "intang", "netppe", "assets", "inventory", "recv"]:
        row[k] = f.instant(k, e)[0]
    row["debt"] = f.instant(["DebtAndCapitalLeaseObligations", "LongTermDebtAndCapitalLeaseObligations"], e)[0]
    rec[e] = row
p(f"RECORD, {len(ends)} fiscal years (USD m) [XBRL; latest-filed value per year, so FY2023-2025 exclude the Self Service segment sold in 2025]")
p("FY | Rev | GP | EBIT | Pretax | NI | OCF | CapEx | D&A | Amort | SBC | DilSh m | Buyback | Div | Acq | Equity | Goodwill | Intang | Debt | EBITA%")
for e in ends:
    r = rec[e]
    p(" | ".join([e[:4]] + [fmt(r[k]) for k in ["rev", "gp", "ebit", "pretax", "ni", "ocf", "capex", "da", "amort", "sbc", "dil_sh", "buyback", "dividends", "acq", "equity", "goodwill", "intang", "debt"]] + [f"{(r['ebit'] + r['amort']) / r['rev']:.2%}"]))
p("Debt tags present: " + ", ".join(f.debt_tags_present()) + " (DebtAndCapitalLeaseObligations is the total, used alone)")
p("ACCOUNTING CHECKS: gross profit = revenue - COGS is tagged directly; equity + NCI vs assets below")
for e in ends:
    r = rec[e]
    p(f"  {e[:4]}: GP/Rev {r['gp'] / r['rev']:.1%}; NI/Pretax {r['ni'] / r['pretax']:.2f}; OCF/NI {r['ocf'] / r['ni']:.2f}")

# ---- TTM to 30.09.2026
ttm = {}
for k in ["rev", "gp", "ebit", "pretax", "ni", "ocf", "capex", "da", "sbc", "dil_sh", "buyback", "dividends"]:
    ttm[k], src = f.ttm(k)
    p(f"TTM {k}: {fmt(ttm[k])}  <- {src}")
ttm["amort"] = rec[ends[-1]]["amort"] + (REL["amort_9m26"][0] - REL["amort_9m25"][0]) * M
ttm["dep"] = ttm["da"] - ttm["amort"]
p(f"TTM amortization of acquired intangibles {fmt(ttm['amort'])} (FY2025 XBRL + [REL3Q] 9M); depreciation {fmt(ttm['dep'])}")
oneoff = (REL["gw_impair_9m26"][0] + REL["hfs_impair_9m26"][0]) * M
p(f"One-offs inside TTM EBIT: impairments {fmt(oneoff)} [REL3Q]; restructuring 9M26 {REL['restr_9m26'][0]} vs 9M25 {REL['restr_9m25'][0]} (recurring every year: not added back)")
SH, sh_src, _ = f.cover_shares()
BS = "2026-09-30"
debt, debt_src = f.instant(["DebtAndCapitalLeaseObligations"], BS)
eq = f.instant("equity", BS)[0]; gw = f.instant("goodwill", BS)[0]; it = f.instant("intang", BS)[0]
op_lease = (REL["op_lease_cur"][0] + REL["op_lease_nc"][0]) * M
p(f"Balance sheet {BS}: debt {fmt(debt)} <- {debt_src} (balance sheet obligations {REL['lt_oblig'][0] + REL['cur_oblig'][0]:,} net of issuance costs [REL3Q]);")
p(f"  cash {REL['cash'][0]}; equity {fmt(eq)}; goodwill {fmt(gw)}; intangibles {fmt(it)}; tangible equity {fmt(eq - gw - it)}; operating leases {fmt(op_lease)} [REL3Q]")
p(f"  shares {SH:,} <- {sh_src}")
mats = {t.replace("LongTermDebtMaturitiesRepaymentsOfPrincipal", ""): f.instant([t], "2025-12-31")[0] for t in
        ["LongTermDebtMaturitiesRepaymentsOfPrincipalInNextTwelveMonths", "LongTermDebtMaturitiesRepaymentsOfPrincipalInYearTwo",
         "LongTermDebtMaturitiesRepaymentsOfPrincipalInYearThree", "LongTermDebtMaturitiesRepaymentsOfPrincipalInYearFour",
         "LongTermDebtMaturitiesRepaymentsOfPrincipalInYearFive", "LongTermDebtMaturitiesRepaymentsOfPrincipalAfterYearFive"]}
p("  debt maturities at 31.12.2025 [XBRL 10-K]: " + "; ".join(f"{k} {fmt(v)}" for k, v in mats.items()) + " (term loan 500 repaid in 2026 [REL3Q])")

# ---- segments
p("")
p("SEGMENTS: Segment EBITDA margin [REL4Q]/[REL3Q]")
for s, nm in [("na", "North America"), ("eu", "Europe"), ("sp", "Specialty")]:
    m24 = REL[f"{s}_ebitda_2024"][0] / REL[f"{s}_rev_2024"][0]
    m25 = REL[f"{s}_ebitda_2025"][0] / REL[f"{s}_rev_2025"][0]
    m9a = REL[f"{s}_ebitda_9m25"][0] / REL[f"{s}_rev_9m25"][0]
    m9b = REL[f"{s}_ebitda_9m26"][0] / REL[f"{s}_rev_9m26"][0]
    ttm_e = REL[f"{s}_ebitda_2025"][0] + REL[f"{s}_ebitda_9m26"][0] - REL[f"{s}_ebitda_9m25"][0]
    p(f"  {nm:<14} FY2024 {m24:.1%} | FY2025 {m25:.1%} | 9M2025 {m9a:.1%} | 9M2026 {m9b:.1%} | TTM EBITDA {ttm_e:,}m")
p(f"  Europe Q3 2026 {REL['eu_ebitda_q3_26'][1]}; North America share of FY2025 Segment EBITDA {REL['na_ebitda_2025'][0] / (REL['na_ebitda_2025'][0] + REL['eu_ebitda_2025'][0] + REL['sp_ebitda_2025'][0]):.0%}")

# ---- owner earnings, returns, growth
p("")
p("OWNER EARNINGS (d1) = OCF - SBC - maintenance capex (max(capex - growth capex, depreciation)), USD m")
oe = {}
for i, e in enumerate(ends):
    r = rec[e]
    prev = rec[ends[i - 1]] if i else None
    if i >= 5:
        w = ends[i - 5:i]
        avg_ppe_rev = statistics.mean(rec[x]["netppe"] / rec[x]["rev"] for x in w)
    else:
        avg_ppe_rev = r["netppe"] / r["rev"]
    d_rev = r["rev"] - prev["rev"] if prev else 0.0
    dep = r["dep"] if r["dep"] is not None else r["da"] - r["amort"]
    maint = cv.maintenance_capex(r["capex"], dep, avg_ppe_rev, d_rev)
    oe[e] = cv.owner_earnings_cash(r["ocf"], r["sbc"], maint)
    p(f"  {e[:4]}: OCF {fmt(r['ocf'])} - SBC {fmt(r['sbc'])} - maint {fmt(maint)} = {fmt(oe[e])}; NI {fmt(r['ni'])}; OE/NI {oe[e] / r['ni']:.2f}")
maint_ttm = max(ttm["capex"], ttm["dep"])
oe_ttm = cv.owner_earnings_cash(ttm["ocf"], ttm["sbc"], maint_ttm)
p(f"  TTM: OCF {fmt(ttm['ocf'])} - SBC {fmt(ttm['sbc'])} - maint {fmt(maint_ttm)} = {fmt(oe_ttm)}; NI {fmt(ttm['ni'])}")
p(f"  median OE/NI: {statistics.median(oe[e] / rec[e]['ni'] for e in ends):.2f}")
p("RETURN ON CAPITAL, pre-tax EBITA / tangible operating capital (receivables + inventory + net PPE - payables proxy not tagged -> gross of payables) and on total capital")
for e in ends:
    r = rec[e]
    tang = r["recv"] + r["inventory"] + r["netppe"]
    tot = r["equity"] + (r["nci"] or 0) + r["debt"] - r["cash"]
    p(f"  {e[:4]}: EBITA / (recv+inv+PPE) {(r['ebit'] + r['amort']) / tang:.1%}; EBITA x (1-26.8%) / (equity+NCI+debt-cash) {(r['ebit'] + r['amort']) * (1 - 0.268) / tot:.1%}")
e0, e1 = ends[0], ends[-1]
n = 9
for lab, a0, a1 in [("revenue", rec[e0]["rev"], rec[e1]["rev"]),
                    ("EBITA", rec[e0]["ebit"] + rec[e0]["amort"], rec[e1]["ebit"] + rec[e1]["amort"]),
                    ("diluted shares", rec[e0]["dil_sh"], rec[e1]["dil_sh"]),
                    ("EBITA per share", (rec[e0]["ebit"] + rec[e0]["amort"]) / rec[e0]["dil_sh"], (rec[e1]["ebit"] + rec[e1]["amort"]) / rec[e1]["dil_sh"]),
                    ("OE per share", oe[e0] / rec[e0]["dil_sh"], oe[e1] / rec[e1]["dil_sh"]),
                    ("goodwill + intangibles", rec[e0]["goodwill"] + rec[e0]["intang"], rec[e1]["goodwill"] + rec[e1]["intang"])]:
    p(f"  CAGR FY{e0[:4]}-FY{e1[:4]} {lab}: {(a1 / a0) ** (1 / n) - 1:.2%}")
acq_sum = sum(rec[e]["acq"] for e in ends[1:])
p(f"  acquisitions paid FY{ends[1][:4]}-FY{e1[:4]}: {fmt(acq_sum)}; buybacks {fmt(sum(rec[e]['buyback'] or 0 for e in ends))}")

# ---- d2
p("")
W = ends
rev_w = [rec[e]["rev"] for e in W] + [ttm["rev"]]
ebita_w = [rec[e]["ebit"] + rec[e]["amort"] for e in W] + [ttm["ebit"] + ttm["amort"]]
p("NORMALISED EBIT (d2) on EBITA (reported EBIT + amortization of acquired intangibles; impairments NOT added back), FY2016-FY2025 + TTM:")
p("  EBITA: " + ", ".join(fmt(x) for x in ebita_w))
p("  margin: " + ", ".join(f"{a / r:.2%}" for a, r in zip(ebita_w, rev_w)))
ne = cv.normalised_ebit(ttm["rev"], ebita_w, rev_w)
p(f"  cyclical = {ne.cyclical}; m_norm {ne.m_norm:.2%}; EBITA_norm (stable rule) = TTM revenue {fmt(ttm['rev'])} x m_norm = {fmt(ne.ebit_norm)}")
cyc = cv.normalised_ebit(ttm["rev"], ebita_w, rev_w, force_cyclical=True)
p(f"  for comparison, the cyclical formula: {fmt(cyc.ebit_norm)} ({ {k: round(v / M) for k, v in cyc.detail.items() if k != 'margins'} })")
ttm_ebita = ebita_w[-1]
p(f"  TTM EBITA {fmt(ttm_ebita)} = {ttm_ebita / ne.ebit_norm:.2f} x normalised ({fmt(ttm_ebita + oneoff)} before the impairments = {(ttm_ebita + oneoff) / ne.ebit_norm:.2f}x): a trough or a new lower level")
peak = max(ebita_w); p(f"  peak EBITA {fmt(peak)} (FY2022, post-COVID parts pricing): normalised is {ne.ebit_norm / peak:.2f} of the peak")
recent3 = statistics.mean(ebita_w[-3:]) if False else statistics.mean([ebita_w[-3], ebita_w[-2], ttm_ebita + oneoff])
p(f"  FY2024, FY2025 and TTM (before impairments) average EBITA {fmt(recent3)}")

# ---- d3 EPV
TAX = REL["tax_2026"][0]
dep = ttm["dep"]
maint = max(ttm["capex"], dep)
exc = cv.excess_cash(REL["cash"][0] * M, ttm["rev"] - ttm["ebit"])
nonop = REL["equity_method"][0] * M
nci = REL["nci"][0] * M


def epv(ebita, lease_deduct=0.0):
    oe_u = cv.unlevered_owner_earnings(ebita, 0.0, TAX, dep, maint)
    ops = cv.epv_operations(oe_u, R)
    eqv = cv.equity_bridge(ops, exc, nonop, debt, lease_deduct, 0.0, nci)
    return oe_u, ops, eqv / SH


oe_u, ops, epv_base = epv(ne.ebit_norm)
p("")
p(f"EPV (d3): OE_u = {fmt(ne.ebit_norm)} x (1 - {TAX:.1%}) + dep {fmt(dep)} - maint capex {fmt(maint)} (capex {fmt(ttm['capex'])} below depreciation: floor) = {fmt(oe_u)}")
p(f"  EPV operations {fmt(ops)} + equity-method investments {fmt(nonop)} + excess cash {fmt(exc)} - debt {fmt(debt)} - NCI {fmt(nci)}")
p(f"  operating leases {fmt(op_lease)} not deducted: US GAAP rent is inside EBIT (charter_valuation: leases in D for IFRS filers only)")
p(f"  -> base {epv_base:.2f}/share")
_, _, epv_lit = epv(ne.ebit_norm, op_lease)
p(f"  charter-literal bridge that also deducts operating leases: {epv_lit:.2f}/share (double counts rent; shown, not used)")
_, _, epv_recent = epv(recent3)
_, _, epv_ttm = epv(ttm_ebita + oneoff)
p(f"  low: EPV on TTM EBITA before impairments {fmt(ttm_ebita + oneoff)} -> {epv_ttm:.2f}/share")
p(f"  EPV on FY2024-TTM average EBITA {fmt(recent3)} -> {epv_recent:.2f}/share")
p(f"  leverage: debt / normalised EBITA {debt / ne.ebit_norm:.1f}x; debt / TTM EBITA before impairments {debt / (ttm_ebita + oneoff):.1f}x; credit-facility leverage {REL['leverage_cov'][0]}x [REL3Q]")

# ---- d4 DCF
ic_now = eq + nci + debt - REL["cash"][0] * M
ic0 = rec[e0]["equity"] + (rec[e0]["nci"] or 0) + rec[e0]["debt"] - rec[e0]["cash"]
nopat0 = (ebita_w[0]) * (1 - TAX)
roiic = (ne.ebit_norm * (1 - TAX) - nopat0) / (ic_now - ic0)
roic_tot = ne.ebit_norm * (1 - TAX) / ic_now
p("")
p(f"DCF (d4): incremental return FY2016 -> now = (normalised NOPAT - FY2016 NOPAT) / (capital now - FY2016) = {roiic:.1%}; total {roic_tot:.1%}")
g_rec = (ebita_w[-2] / ebita_w[0]) ** (1 / 9) - 1
g_ps = ((ebita_w[-2] / rec[e1]["dil_sh"]) / (ebita_w[0] / rec[e0]["dil_sh"])) ** (1 / 9) - 1
p(f"  record growth FY2016-FY2025: EBITA {g_rec:.2%}/yr (acquired), per share {g_ps:.2%}/yr")
roiic_used = max(roiic, 0.01)
g1 = cv.growth_cap(g_ps, None, None)
dcf = cv.dcf_operations(oe_u, R, g1, roiic_used)
dcf_ps = cv.equity_bridge(dcf.operations_value, exc, nonop, debt, 0, 0, nci) / SH
p(f"  g1 {g1:.2%} charged at ROIIC {roiic_used:.1%}: {dcf_ps:.2f}/share (terminal share {dcf.terminal_share:.0%}); ROIIC is barely above r, so growth adds almost nothing to EPV")
_, _, epv_peak = epv(statistics.median(sorted(ebita_w)[-3:]))
p(f"  high: EPV on the median of the three best EBITA years {fmt(statistics.median(sorted(ebita_w)[-3:]))} (margin recovery to FY2021-23 levels) -> {epv_peak:.2f}/share")

# ---- range, tier, margin
low, base, high = epv_ttm, epv_base, epv_peak
methods = {"EPV": epv_base, "DCF": dcf_ps}
spread = max(methods.values()) / min(methods.values()) - 1
mr = cv.required_margin("D", ["derived_tier2_field"], underlying_tier="B")
buy = base * mr.buy_fraction
mcap = PRICE * SH
ev = cv.enterprise_value(mcap, debt, exc + nonop, 0, nci)
ig = cv.implied_growth(ev, oe_u, R, roiic_used)
ig_ttm = cv.implied_growth(ev, cv.unlevered_owner_earnings(ttm_ebita + oneoff, 0, TAX, dep, maint), R, roiic_used)
p("")
p(f"VALUE RANGE per share: low {low:.2f} (TTM) | base {base:.2f} (EPV, stable rule) | high {high:.2f} (margin back to best years). EPV vs DCF spread {spread:.0%}")
p(f"  price / base {PRICE / base:.2f}; gap to base {1 - PRICE / base:.0%}; market cap {fmt(mcap)}; EV {fmt(ev)}; EV / normalised EBITA {ev / ne.ebit_norm:.1f}x; EV / TTM EBITA before impairments {ev / (ttm_ebita + oneoff):.1f}x")
p(f"  Tier D on B (Europe problem; underlying record Tier B, not A: EBITA per share grew {g_ps:.1%}/yr, incremental return {roiic:.1%}):")
p(f"  margin {mr.base_margin:.0%} + data {mr.data_addition:.0%} (derived_tier2_field: amortization and leases from releases) = {mr.total_margin:.0%} on post-cure (normalised) value")
p(f"  highest price that leaves the margin: {buy:.2f} USD, dated {PRICE_DATE}")
p(f"  implied growth at {PRICE}: on normalised OE {ig:.2%}/yr; on TTM OE {ig_ttm:.2%}/yr (ROIIC {roiic_used:.1%})")
p(f"  adjusted EPS [REL3Q]: 9M2026 {REL['adj_eps_9m26'][0]} vs 9M2025 {REL['adj_eps_9m25'][0]}; withdrawn 2026 guide {REL['guide_adj_eps_lo'][0]}-{REL['guide_adj_eps_hi'][0]}")
px = json.load(gzip.open(os.path.join(SCAN, "dl/us_price_hist/LKQ.json.gz")))["data"]["tradesTable"]["rows"]
closes = [(r["date"][6:] + r["date"][:2] + r["date"][3:5], float(r["close"].replace("$", "").replace(",", ""))) for r in px]
y1 = [c for d, c in closes if d >= "20251127"]; y10 = [c for d, c in closes]
p(f"  [PX] {len(closes)} closes; 1-year high {max(y1):.2f}; 10-year low {min(y10):.2f}; price / 1y high {PRICE / max(y1):.2f}")
RESULT = {"value_low": round(low, 2), "value_base": round(base, 2), "value_high": round(high, 2), "max_price": round(buy, 2),
          "price_to_base": round(PRICE / base, 3), "margin": mr.total_margin, "implied_growth": ig, "years": len(ends)}
p("RESULT " + json.dumps(RESULT))
print("\n".join(out))
