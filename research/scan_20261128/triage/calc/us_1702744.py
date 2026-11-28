"""Triage read (30-minute and 2-hour steps), scan of 28.11.2026, new-names batch 1: The Simply Good Foods Company.

Identifier, symbol, name, price and price date are loaded from the batch file (never retyped).
Hurdle: r = max(10%, US 10-year Treasury par yield 4.94% on 27.11.2026 + 3 points) = 10% (USD).

Sources
  [XBRL]  SEC companyfacts CIK0001702744 (data.sec.gov), 10-K and 10-Q facts, from the scan's cache.
  [SUB]   SEC submissions CIK0001702744 (data.sec.gov): filing list and 8-K item numbers.
  [REL4Q] Q4 and FY2026 earnings release (8-K item 2.02 of 27.10.2026, Exhibit 99.1), read as
          reprinted on finviz.com news (page saved in the scan's download folder, not here).
  [EW]    Earnings Whispers review of 27.10.2026 on finviz.com (retail takeaway by brand, pricing).
  [PX]    Nasdaq daily closes (us_price_hist/SMPL.json.gz).
  Not read: the 10-K text (business, risk factors, debt note, related parties); www.sec.gov
  refuses this container and the company's investor site was not fetched.
Run from the repository root:  python3 -I research/scan_20261128/triage/calc/us_1702744.py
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
BATCH = os.path.join(SCAN, "triage_input/read_batches_us_new.json")
POS = 0
b = json.load(open(BATCH))["batches"]["1"][POS]
CIK, SYM, NAME = b["id"], b["symbol"], b["name"]
PRICE = float(b["candidates_row"]["price"]); PRICE_DATE = b["candidates_row"]["price_date"]
assert SYM == "SMPL"
f = Facts(os.path.join(SCAN, "dl/us_companyfacts/CIK%010d.json.gz" % int(CIK)))
Y10 = 0.0494
R = cv.hurdle(Y10)
M = 1e6

# ---- figures from the release (USD thousands unless stated), source beside each
REL = {
    "adj_ebitda_fy26": (225869, "[REL4Q] Adjusted EBITDA, 52 weeks to 29.08.2026"),
    "adj_ebitda_fy25": (278162, "[REL4Q] Adjusted EBITDA, 52 weeks to 30.08.2025"),
    "sbc_fy26": (17280, "[REL4Q] stock-based compensation, added back in Adjusted EBITDA"),
    "restruct_fy26": (19492, "[REL4Q] restructuring and other costs"),
    "integration_fy26": (10621, "[REL4Q] integration expense (incl. OWYN quality actions)"),
    "term_loan": (350000, "[REL4Q] principal outstanding on the term loan, 29.08.2026"),
    "atkins_fy26": (332674, "[REL4Q] Atkins net sales FY2026"),
    "atkins_fy25": (420787, "[REL4Q] Atkins net sales FY2025"),
    "quest_fy26": (869707, "[REL4Q] Quest net sales FY2026"),
    "quest_fy25": (863614, "[REL4Q] Quest net sales FY2025"),
    "owyn_fy26": (123785, "[REL4Q] OWYN net sales FY2026"),
    "owyn_fy25": (137020, "[REL4Q] OWYN net sales FY2025"),
    "adj_eps_fy26": (1.70, "[REL4Q] adjusted diluted EPS FY2026"),
    "adj_eps_fy25": (1.92, "[REL4Q] adjusted diluted EPS FY2025"),
}
GUIDE = {  # FY2027 outlook [REL4Q], as fractions of FY2026 / USD m
    "sales_chg": (-0.17, -0.13), "adj_ebitda_chg": (-0.14, -0.09), "capex_m": (15, 20), "interest_m": (18, 20),
}
TAKEAWAY_Q4 = {"Atkins": -0.23, "OWYN": -0.07, "Quest": -0.02}  # [REL4Q] Q4 retail takeaway, approx.
out = []


def p(*a):
    out.append(" ".join(str(x) for x in a))


p(f"Triage calculation: {NAME} ({SYM}), CIK {CIK}. Price {PRICE} USD on {PRICE_DATE} (Nasdaq last sale, batch file).")
p(f"Hurdle r = {R:.2%} (US 10y {Y10:.2%} on 27.11.2026 + 3 pts, floor 10%). Run date 28.11.2026.")
p("Sources: [XBRL] SEC companyfacts; [SUB] SEC submissions; [REL4Q] FY2026 release (8-K 27.10.2026, via finviz reprint); [PX] Nasdaq.")
chk = os.path.join(SCAN, "dl/triage/nb1/smpl_266c1755.txt")
if os.path.exists(chk):
    txt = open(chk).read()
    miss = [k for k, (v, _) in REL.items() if (f"{v:,.2f}" if isinstance(v, float) else f"{v:,}") not in txt]
    p(f"[check] release figures found in the saved release text: {len(REL) - len(miss)} of {len(REL)}; not found: {miss}")
p("")

# ---- the record
ends = [e for e in f.fy_ends() if f.flow("rev", end=e)[0] is not None]
keys = ["rev", "gp", "ebit", "pretax", "tax", "ni", "ocf", "capex", "da", "dep", "amort", "sbc", "dil_sh", "buyback", "acq", "restruct", "impair", "interest"]
rec = {}
for e in ends:
    row = {k: f.flow(k, end=e)[0] for k in keys}
    for k in ["cash", "equity", "nci", "goodwill", "intang", "netppe", "assets", "tl", "ca", "cl", "inventory", "recv", "op_lease"]:
        row[k] = f.instant(k, e)[0]
    # Debt: the builder sums LongTermDebt(Noncurrent) and LineOfCredit, but here LineOfCredit equals the
    # term-loan principal (same value as DebtInstrumentCarryingAmount): one debt, two tags. Use the
    # long-term debt line only (carrying value, net of issuance costs); principal noted separately.
    ltd = f.instant(["LongTermDebt"], e)[0]
    if ltd is None:
        ltd = (f.instant(["LongTermDebtNoncurrent"], e)[0] or 0) + (f.instant(["LongTermDebtCurrent"], e)[0] or 0) or None
    row["debt"] = ltd
    row["loc_tag"] = f.instant(["LineOfCredit"], e)[0]
    rec[e] = row
p(f"RECORD, {len(ends)} fiscal years with revenue (USD m) [XBRL]. FY ends late August. Company formed July 2017 (Atkins + SPAC); Quest acquired Nov 2019; OWYN acquired June 2024.")
p("FY | Rev | GP | EBIT | Pretax | NI | OCF | CapEx | D&A | Dep | Amort | SBC | Impair | Restr | DilSh m | Buyback | Acq | Cash | Equity | GW | Intang | Debt | LOC tag | EBIT%")
for e in ends:
    r = rec[e]
    p(" | ".join([e[:4]] + [fmt(r[k]) for k in ["rev", "gp", "ebit", "pretax", "ni", "ocf", "capex", "da", "dep", "amort", "sbc", "impair", "restruct", "dil_sh", "buyback", "acq", "cash", "equity", "goodwill", "intang", "debt", "loc_tag"]] + [f"{r['ebit'] / r['rev']:.1%}"]))
p("Debt tags present: " + ", ".join(f.debt_tags_present()) + "  (LineOfCredit = term-loan principal, not added again)")
p("ACCOUNTING CHECKS")
for e in ends:
    r = rec[e]
    s = f"  {e[:4]}: A-L-E = {fmt(r['assets'] - r['tl'] - r['equity'])}"
    if r["gp"] is not None:
        s += f"; GP/Rev {r['gp'] / r['rev']:.1%}"
    if r["pretax"] is not None and r["tax"] is not None:
        s += f"; Pretax-tax-NI = {fmt(r['pretax'] - r['tax'] - r['ni'])}"
    p(s)
p("  FY2018 A-L-E 51.8 is not explained by any equity tag read (first year after the July 2017 formation): counted, not resolved.")
p("  FY2026 is the latest fiscal year and ends 29.08.2026: TTM = FY2026 (no later 10-Q).")
SH, sh_src, _ = f.cover_shares()
p(f"  shares {SH:,} <- {sh_src}; FY2026 diluted average {fmt(rec[ends[-1]]['dil_sh'])}m (buybacks of {fmt(rec[ends[-1]]['buyback'])}m in FY2026 [XBRL])")

# ---- owner earnings (d1) and returns
p("")
p("OWNER EARNINGS (d1): OCF - SBC - maintenance capex (capex, never below depreciation); USD m")
oe = {}
for e in ends:
    r = rec[e]
    if None in (r["ocf"], r["sbc"], r["capex"]):
        continue
    maint = max(r["capex"], r["dep"] or 0)
    oe[e] = cv.owner_earnings_cash(r["ocf"], r["sbc"], maint)
    p(f"  {e[:4]}: OCF {fmt(r['ocf'])} - SBC {fmt(r['sbc'])} - {fmt(maint)} = OE {fmt(oe[e])}; per diluted share {oe[e] / r['dil_sh']:.2f}; OE/NI {oe[e] / r['ni']:.2f}")
conv = statistics.median([oe[e] / rec[e]["ni"] for e in oe if rec[e]["ni"] > 0])
p(f"  median OE / NI (years with positive NI): {conv:.2f}")
p("RETURN ON TANGIBLE CAPITAL (EBITA before impairment / (equity - goodwill - intangibles + debt - cash))")
for e in ends:
    r = rec[e]
    ebita = r["ebit"] + (r["impair"] or 0) + (r["amort"] or 0)
    tc = r["equity"] - r["goodwill"] - r["intang"] + (r["debt"] or 0) - r["cash"]
    p(f"  {e[:4]}: EBITA {fmt(ebita)}; tangible capital {fmt(tc)}; " + (f"pre-tax return {ebita / tc:.0%}" if tc > 0 else "tangible capital negative: return not meaningful (asset-light, brand-based)"))
e0, e1 = "2021-08-28", ends[-1]
for lab, a0, a1 in [("revenue", rec[e0]["rev"], rec[e1]["rev"]),
                    ("revenue per diluted share", rec[e0]["rev"] / rec[e0]["dil_sh"], rec[e1]["rev"] / rec[e1]["dil_sh"]),
                    ("OE per diluted share", oe[e0] / rec[e0]["dil_sh"], oe[e1] / rec[e1]["dil_sh"]),
                    ("diluted shares", rec[e0]["dil_sh"], rec[e1]["dil_sh"])]:
    p(f"  CAGR FY2021-FY2026 {lab}: {(a1 / a0) ** (1 / 5) - 1:.2%}")

# ---- brands
p("")
p("BRANDS (net sales USD m) [REL4Q]")
for br in ["atkins", "quest", "owyn"]:
    a, c = REL[f"{br}_fy25"][0], REL[f"{br}_fy26"][0]
    p(f"  {br}: FY2025 {a / 1e3:,.1f} -> FY2026 {c / 1e3:,.1f} ({c / a - 1:+.1%}); Q4 retail takeaway approx {TAKEAWAY_Q4[br.capitalize() if br != 'owyn' else 'OWYN']:+.0%}")
for br in ["quest", "atkins", "owyn"]:
    p(f"  {br} share of FY2026 net sales {REL[br + '_fy26'][0] / (rec[e1]['rev'] / 1e3):.1%}")
p(f"  FY2026 vs FY2025: net sales {rec[e1]['rev'] / rec[ends[-2]]['rev'] - 1:+.1%}; Adjusted EBITDA {REL['adj_ebitda_fy26'][0] / REL['adj_ebitda_fy25'][0] - 1:+.1%}; gross margin {rec[e1]['gp'] / rec[e1]['rev']:.1%} vs {rec[ends[-2]]['gp'] / rec[ends[-2]]['rev']:.1%}")

# ---- d2 normalised EBIT
p("")
p("NORMALISED EBITA (d2). One-offs removed first: impairments (FY2025 60.9, FY2026 331.0) are added back (endogenous add-back,")
p("  burden of proof per d2). Restructuring and integration are NOT added back (they recur: restructuring tagged in FY2020, 2021, 2022, 2026).")
W = ends
rev_w = [rec[e]["rev"] for e in W]
ebita_w = [rec[e]["ebit"] + (rec[e]["impair"] or 0) + (rec[e]["amort"] or 0) for e in W]
p("  EBITA_adj: " + ", ".join(f"{e[:4]} {fmt(x)}" for e, x in zip(W, ebita_w)))
p("  margin:    " + ", ".join(f"{e[:4]} {x / rv:.1%}" for e, x, rv in zip(W, ebita_w, rev_w)))
st = cv.normalised_ebit(rev_w[-1], ebita_w, rev_w)
p(f"  charter test: cyclical = {st.cyclical}; m_norm {st.m_norm:.2%}; stable rule Rev_FY2026 x m_norm = {fmt(st.ebit_norm)} (POST-CURE: FY2026 revenue at the median margin)")
p(f"  FY2026 EBITA_adj {fmt(ebita_w[-1])} = {ebita_w[-1] / st.ebit_norm:.2f} x normalised: a trough relative to the median margin")
# FY2027 guide, charter basis: Adjusted EBITDA - SBC (a cost, d1) - depreciation. Amortization is excluded because EBITA is the base.
dep26 = rec[e1]["dep"]
g_mid = sum(GUIDE["adj_ebitda_chg"]) / 2
guide = {}
for lab, chg in [("low", GUIDE["adj_ebitda_chg"][0]), ("mid", g_mid), ("high", GUIDE["adj_ebitda_chg"][1])]:
    ae = REL["adj_ebitda_fy26"][0] * 1e3 * (1 + chg)
    guide[lab] = ae - REL["sbc_fy26"][0] * 1e3 - dep26
    p(f"  FY2027 guide {lab}: Adj EBITDA {fmt(ae)} ({chg:+.1%}) - SBC {fmt(REL['sbc_fy26'][0] * 1e3)} - dep {fmt(dep26)} = EBITA {fmt(guide[lab])}")
rev27 = [rev_w[-1] * (1 + c) for c in GUIDE["sales_chg"]]
p(f"  FY2027 sales guide {fmt(rev27[0])} to {fmt(rev27[1])}; implied EBITA margin at mid {guide['mid'] / (sum(rev27) / 2):.1%}")
p("  The guide excludes restructuring (adjusted figure): it is the forward figure most favourable to the company.")

# ---- d3 EPV
p("")
TAX = 0.25  # the company's own assumed statutory rate in [REL4Q] adjusted EPS
maint = max(sum(GUIDE["capex_m"]) / 2 * M, dep26)
op_costs = rev_w[-1] - ebita_w[-1]
exc = cv.excess_cash(rec[e1]["cash"], op_costs)
DEBT = REL["term_loan"][0] * 1e3  # principal, the amount owed
p(f"EPV (d3): tax {TAX:.0%} (company's assumed statutory rate [REL4Q]); dep {fmt(dep26)}; maint capex {fmt(maint)} (FY2027 capex guide midpoint, above dep)")
p(f"  excess cash: cash {fmt(rec[e1]['cash'])} vs two months of costs {fmt(op_costs / 6)} -> {fmt(exc)}")
p(f"  debt: term loan principal {fmt(DEBT)} (carrying {fmt(rec[e1]['debt'])}); operating leases {fmt(rec[e1]['op_lease'])} not deducted (US GAAP: cost inside EBIT); no NCI, no preferred")


def epv(ebita):
    oe_u = cv.unlevered_owner_earnings(ebita, 0.0, TAX, dep26, maint)
    ops = cv.epv_operations(oe_u, R)
    eq = cv.equity_bridge(ops, excess_c=exc, debt=DEBT)
    return oe_u, ops, eq / SH


res = {}
for lab, x in [("post_cure_median_margin", st.ebit_norm), ("fy27_guide_high", guide["high"]), ("fy27_guide_mid", guide["mid"]),
               ("fy27_guide_low", guide["low"]), ("fy26_actual", ebita_w[-1])]:
    oe_u, ops, ps = epv(x)
    res[lab] = (x, oe_u, ps)
    p(f"  {lab}: EBITA {fmt(x)} -> OE_u {fmt(oe_u)} -> EPV ops {fmt(ops)} -> equity/share {ps:.2f}")
# a further-decline case: FY2027 guide low then sales -10% more at the guide-mid margin
dec = guide["low"] * 0.90
res["decline_case"] = (dec, *epv(dec)[::2])
p(f"  decline case (guide low, then -10%): EBITA {fmt(dec)} -> equity/share {epv(dec)[2]:.2f}")

# ---- d4 DCF (post-cure case, growth capped, reinvestment charged)
tc_now = rec[e1]["equity"] - rec[e1]["goodwill"] - rec[e1]["intang"] + DEBT - rec[e1]["cash"]
ic_now = rec[e1]["equity"] + DEBT - rec[e1]["cash"]
roiic = st.ebit_norm * (1 - TAX) / ic_now
p("")
p(f"DCF (d4): tangible capital {fmt(tc_now)} (small: returns on it are not a constraint); ROIIC proxy on total capital incl. acquired goodwill = {roiic:.1%}")
g_hist = (rev_w[-1] / rec[e1]["dil_sh"] / (rev_w[-6] / rec[ends[-6]]["dil_sh"])) ** (1 / 5) - 1
g1 = cv.growth_cap(min(g_hist, 0.03), None, None)
p(f"  growth record: revenue per share CAGR FY2021-26 {g_hist:.2%}; but FY2027 sales guided {GUIDE['sales_chg'][0]:.0%} to {GUIDE['sales_chg'][1]:.0%}; g1 used {g1:.2%} (high case only)")
d_post = cv.dcf_operations(res["post_cure_median_margin"][1], R, g1, roiic)
dcf_post = cv.equity_bridge(d_post.operations_value, exc, 0, DEBT) / SH
d_mid = cv.dcf_operations(res["fy27_guide_mid"][1], R, 0.0, roiic)
dcf_mid = cv.equity_bridge(d_mid.operations_value, exc, 0, DEBT) / SH
p(f"  post-cure OE, g1 {g1:.1%}: {dcf_post:.2f}/share (terminal share {d_post.terminal_share:.0%})")
p(f"  FY2027-guide OE, g1 0%: {dcf_mid:.2f}/share")

# ---- value range, tier, margin, implied growth
low = res["fy27_guide_low"][2]
base = res["post_cure_median_margin"][2]
high = dcf_post
spread = base / res["fy27_guide_mid"][2] - 1
p("")
p(f"VALUE RANGE per share: low {low:.2f} (EPV, FY2027 guide low) | base {base:.2f} (EPV, post-cure: FY2026 sales at the 9-year median margin) | high {high:.2f} (DCF post-cure, g1 {g1:.0%})")
p(f"  post-cure EPV vs FY2027-guide EPV: {spread:.0%} apart (> 30%): the base is the generous one; the guide EPV {res['fy27_guide_mid'][2]:.2f} is what the company itself forecasts for next year")
mr = cv.required_margin("D", ["history_7_to_9_years"], endogenous_addback=True, underlying_tier="B")
buy = base * mr.buy_fraction
mcap = PRICE * SH
ev = cv.enterprise_value(mcap, DEBT, exc)
mrA = cv.required_margin("D", ["history_7_to_9_years"], endogenous_addback=True, underlying_tier="A")
p(f"  Tier D on underlying B (pre-tax return on tangible capital above 100% since FY2022, but net debt / post-cure EBITA {(DEBT - rec[e1]['cash']) / st.ebit_norm:.1f}x and pricing power in question: price rise with elasticity guided above one [EW]): base {mr.base_margin:.0%} + data {mr.data_addition:.0%} (9 years) + endogenous add-back {mr.endogenous_addition:.0%} = {mr.total_margin:.0%}; notes {mr.notes}")
p(f"  (if underlying A were granted: margin {mrA.total_margin:.0%}, max price {base * mrA.buy_fraction:.2f})")
p(f"  highest price that leaves the margin: {buy:.2f} USD (on base {base:.2f}), dated {PRICE_DATE}; price / base {PRICE / base:.2f}; price / max {PRICE / buy:.2f}")
p(f"  market cap {fmt(mcap)}; EV {fmt(ev)}; EV / post-cure EBITA {ev / st.ebit_norm:.1f}x; EV / FY2027-guide EBITA {ev / guide['mid']:.1f}x; EV / FY2026 Adj EBITDA {ev / (REL['adj_ebitda_fy26'][0] * 1e3):.1f}x")
p(f"  P/E on FY2026 adjusted EPS {PRICE / REL['adj_eps_fy26'][0]:.1f}x (company's adjusted EPS adds back D&A and SBC)")
ig_post = cv.implied_growth(ev, res["post_cure_median_margin"][1], R, roiic)
ig_mid = cv.implied_growth(ev, res["fy27_guide_mid"][1], R, roiic)
p(f"  implied ten-year growth (d8) at {PRICE}: from FY2027-guide OE {ig_mid:.2%}/yr; from post-cure OE {ig_post:.2%}/yr")
lev = res["fy27_guide_mid"][0] - sum(GUIDE["interest_m"]) / 2 * M
p(f"  leverage: term loan / FY2027-guide EBITA {DEBT / guide['mid']:.1f}x; EBITA / guided interest {guide['mid'] / (sum(GUIDE['interest_m']) / 2 * M):.1f}x")
px = json.load(gzip.open(os.path.join(SCAN, "dl/us_price_hist/SMPL.json.gz")))["data"]["tradesTable"]["rows"]
closes = [(r["date"][6:] + r["date"][:2] + r["date"][3:5], float(r["close"].replace("$", "").replace(",", ""))) for r in px]
last3 = [c for d, c in closes if d >= "20231127"]
p(f"  [PX] {len(closes)} closes {min(d for d, _ in closes)}-{max(d for d, _ in closes)}; 3-year high {max(last3):.2f}, low {min(last3):.2f}; price / 3y high {PRICE / max(last3):.2f}")
RESULT = {"value_low": round(low, 2), "value_base": round(base, 2), "value_high": round(high, 2), "max_price": round(buy, 2),
          "price_to_base": round(PRICE / base, 3), "margin": round(mr.total_margin, 2), "implied_growth_from_guide": round(ig_mid, 4),
          "implied_growth_post_cure": round(ig_post, 4), "years": len(W), "epv_guide_mid": round(res["fy27_guide_mid"][2], 2)}
p("RESULT " + json.dumps(RESULT))
print("\n".join(out))
