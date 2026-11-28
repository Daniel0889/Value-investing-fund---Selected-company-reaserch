"""Triage read (30-minute and 2-hour steps), scan of 28.11.2026, new-names batch 1: Molina Healthcare, Inc.

Identifier, symbol, name, price and price date are loaded from the batch file (never retyped).
Hurdle: r = max(10%, US 10-year Treasury par yield 4.94% on 27.11.2026 + 3 points) = 10% (USD).
Route: managed care is a fee-based financial and goes through the general lenses (framework f3,
last paragraph); cash and investments held in regulated subsidiaries back medical claims and are
operating assets; only parent-company cash is treated as excess.

Sources
  [XBRL]  SEC companyfacts CIK0001179929 (data.sec.gov), 10-K and 10-Q facts, from the scan's cache.
  [SUB]   SEC submissions CIK0001179929: filing list and 8-K item numbers.
  [REL3Q] Q3 2026 earnings release (8-K item 2.02 of 21.10.2026), Business Wire text reprinted on
          finviz.com (saved in the scan's download folder, not here).
  [HCD]   Healthcare Dive, 23.10.2026, report of the Q3 2026 call (rates, trend, work requirements).
  [BZ]    Benzinga summary of the Q3 2026 call, seen only as a WebSearch result (page refused, 403):
          2027 premium at least 45 bn; known 2027 building blocks above 9.50 per share; Georgia and
          Texas contract delays cut 1.3 bn from 2027 premium. Not verified in a filing.
  [PX]    Nasdaq daily closes (us_price_hist/MOH.json.gz).
  Not read: the 10-K and 10-Q text (www.sec.gov refuses this container; the investor site's PDF
  refused, 403): debt note, statutory capital, related parties, segment note, auditor's report.
Run from the repository root:  python3 -I research/scan_20261128/triage/calc/us_1179929.py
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
POS = 1
b = json.load(open(BATCH))["batches"]["1"][POS]
CIK, SYM, NAME = b["id"], b["symbol"], b["name"]
PRICE = float(b["candidates_row"]["price"]); PRICE_DATE = b["candidates_row"]["price_date"]
assert SYM == "MOH"
f = Facts(os.path.join(SCAN, "dl/us_companyfacts/CIK%010d.json.gz" % int(CIK)))
Y10 = 0.0494
R = cv.hurdle(Y10)
M = 1e6

REL = {  # USD m unless stated
    "parent_cash_q3": (608, "[REL3Q] cash and investments at the parent, 30.09.2026"),
    "parent_cash_fy25": (223, "[REL3Q] same, 31.12.2025"),
    "premium_9m26": (30873, "[REL3Q] premium revenue, 9 months 2026"),
    "premium_9m25": (32337, "[REL3Q] premium revenue, 9 months 2025"),
    "mcr_9m26": (92.1, "[REL3Q] consolidated MCR, 9 months 2026 (%)"),
    "mcr_9m25": (90.8, "[REL3Q] consolidated MCR, 9 months 2025 (%)"),
    "medicaid_mcr_q3": (93.0, "[REL3Q] Medicaid MCR Q3 2026 (%)"),
    "members_q3": (4862000, "[REL3Q] members 30.09.2026"),
    "members_q3_25": (5628000, "[REL3Q] members 30.09.2025"),
    "fin_lease_q3": (179, "[REL3Q] finance lease liabilities 30.09.2026"),
    "impair_9m26": (93, "[REL3Q] impairment, 9 months 2026"),
    "gaap_eps_26_guide": (2.38, "[REL3Q] FY2026 GAAP EPS, at least"),
    "adj_eps_26_guide": (5.25, "[REL3Q] FY2026 adjusted EPS, at least"),
    "premium_26_guide": (42, "[REL3Q] FY2026 premium revenue guide, USD bn"),
}
OTHER = {
    "premium_27_prelim": (45, "[BZ] 2027 premium revenue at least, USD bn (not verified)"),
    "eps_27_blocks": (9.50, "[BZ] known 2027 earnings building blocks, above, per share (not verified)"),
    "rates_27": (0.06, "[HCD] CEO: 2027 Medicaid rates about 6%"),
    "trend_26": (0.055, "[HCD] 2026 medical cost trend outlook"),
    "rates_26": (0.045, "[HCD] 2026 rates net"),
    "work_req_loss": (0.06, "[HCD] expected 2027 Medicaid enrollee loss from work requirements"),
}
out = []


def p(*a):
    out.append(" ".join(str(x) for x in a))


p(f"Triage calculation: {NAME} ({SYM}), CIK {CIK}. Price {PRICE} USD on {PRICE_DATE} (Nasdaq last sale, batch file).")
p(f"Hurdle r = {R:.2%} (US 10y {Y10:.2%} on 27.11.2026 + 3 pts, floor 10%). Run date 28.11.2026.")
p("Sources: [XBRL] SEC companyfacts; [SUB] submissions; [REL3Q] Q3 2026 release (8-K 21.10.2026); [HCD] Healthcare Dive; [BZ] Benzinga (search result only); [PX] Nasdaq.")
chk = os.path.join(SCAN, "dl/triage/nb1/moh_46ba3646.flat.txt")
if os.path.exists(chk):
    txt = open(chk).read()
    def shown(v):
        return any(s in txt for s in (f"{v:,}", f"{v}", f"{v:.1f}", f"{v:.2f}"))
    miss = [k for k, (v, _) in REL.items() if not shown(v)]
    p(f"[check] release figures found in the saved release text: {len(REL) - len(miss)} of {len(REL)}; not found: {miss}")
p("")

ends = [e for e in f.fy_ends() if e >= "2014-12-31"]
keys = ["rev", "ebit", "pretax", "tax", "ni", "ocf", "capex", "da", "amort", "sbc", "dil_sh", "buyback", "acq", "restruct", "impair", "interest"]
rec = {}
for e in ends:
    row = {k: f.flow(k, end=e)[0] for k in keys}
    for k in ["cash", "sti", "equity", "nci", "goodwill", "intang", "assets", "tl"]:
        row[k] = f.instant(k, e)[0]
    row["debt"] = f.debt(e)[0]
    row["dep"] = row["da"] - (row["amort"] or 0)
    rec[e] = row
p(f"RECORD, {len(ends)} fiscal years (USD m) [XBRL]. Calendar year. Depreciation = D&A less amortization of intangibles.")
p("FY | Rev | EBIT | Pretax | NI | OCF | CapEx | Dep | Amort | SBC | Impair | Restr | DilSh m | Buyback | Acq | Interest | Cash | ST inv | Equity | GW | Intang | Debt | EBIT% | Pretax%")
for e in ends:
    r = rec[e]
    p(" | ".join([e[:4]] + [fmt(r[k]) for k in ["rev", "ebit", "pretax", "ni", "ocf", "capex", "dep", "amort", "sbc", "impair", "restruct", "dil_sh", "buyback", "acq", "interest", "cash", "sti", "equity", "goodwill", "intang", "debt"]] + [f"{r['ebit'] / r['rev']:.1%}", f"{r['pretax'] / r['rev']:.1%}"]))
p("Debt tags present: " + ", ".join(f.debt_tags_present()) + "; finance leases are a separate line (not inside LongTermDebt)")
p("Note: goodwill and intangibles from 2019 are tagged as one line in the release (2,073 at 30.09.2026 [REL3Q]); XBRL intangibles missing from 2019: counted.")
p("ACCOUNTING CHECKS")
for e in ends:
    r = rec[e]
    if None not in (r["assets"], r["tl"], r["equity"]):
        p(f"  {e[:4]}: A-L-E = {fmt(r['assets'] - r['tl'] - r['equity'])}; Pretax-tax-NI = {fmt(r['pretax'] - r['tax'] - r['ni'])}; EBIT-interest-pretax = {fmt(r['ebit'] - (r['interest'] or 0) - r['pretax'])}")

# TTM to 30.09.2026
ttm = {}
for k in ["rev", "ebit", "pretax", "ni", "ocf", "capex", "da", "sbc", "dil_sh", "buyback", "interest"]:
    ttm[k], src = f.ttm(k)
    p(f"TTM {k}: {fmt(ttm[k])}  <- {src}")
BS = "2026-09-30"
bs = {k: f.instant(k, BS)[0] for k in ["cash", "sti", "equity", "assets", "tl"]}
bs["debt"] = f.debt(BS)[0]
SH, sh_src, _ = f.cover_shares()
FINL = REL["fin_lease_q3"][0] * M
p(f"Balance sheet {BS}: cash {fmt(bs['cash'])}, investments {fmt(bs['sti'])}, equity {fmt(bs['equity'])}, long-term debt {fmt(bs['debt'])}, finance leases {fmt(FINL)} [REL3Q]")
p(f"  parent cash and investments {REL['parent_cash_q3'][0]:,} (31.12.2025: {REL['parent_cash_fy25'][0]:,}) [REL3Q]; the rest sits in regulated subsidiaries")
p(f"  shares {SH:,} <- {sh_src}; no buyback in the TTM ({fmt(ttm['buyback'])}); 1,000m bought in each of FY2024 and FY2025 [XBRL]")
p(f"  premium 9M2026 vs 9M2025 {REL['premium_9m26'][0] / REL['premium_9m25'][0] - 1:+.1%}; MCR {REL['mcr_9m26'][0]}% vs {REL['mcr_9m25'][0]}%; members {REL['members_q3'][0]:,} vs {REL['members_q3_25'][0]:,} ({REL['members_q3'][0] / REL['members_q3_25'][0] - 1:+.1%}) [REL3Q]")

# owner earnings and returns
p("")
p("OWNER EARNINGS (d1): OCF - SBC - max(capex, dep). OCF swings with government receivables and payables; read the 5-year sums.")
oe = {}
for e in ends:
    r = rec[e]
    if None in (r["ocf"], r["sbc"], r["capex"]):
        continue
    oe[e] = cv.owner_earnings_cash(r["ocf"], r["sbc"], max(r["capex"], r["dep"]))
    p(f"  {e[:4]}: OE {fmt(oe[e])}; NI {fmt(r['ni'])}")
for a, z in [("2016", "2020"), ("2021", "2025")]:
    ks = [e for e in oe if a <= e[:4] <= z]
    p(f"  sum {a}-{z}: OE {fmt(sum(oe[e] for e in ks))}; NI {fmt(sum(rec[e]['ni'] for e in ks))}; conversion {sum(oe[e] for e in ks) / sum(rec[e]['ni'] for e in ks):.2f}")
p("RETURN ON EQUITY and on tangible equity (NI / average equity; tangible = equity - goodwill and intangibles)")
for i, e in enumerate(ends[1:], 1):
    r, r0 = rec[e], rec[ends[i - 1]]
    roe = r["ni"] / ((r["equity"] + r0["equity"]) / 2)
    p(f"  {e[:4]}: ROE {roe:.1%}; equity / assets {r['equity'] / r['assets']:.1%}")
e0, e1 = "2016-12-31", "2025-12-31"
for lab, a0, a1 in [("revenue", rec[e0]["rev"], rec[e1]["rev"]),
                    ("revenue per diluted share", rec[e0]["rev"] / rec[e0]["dil_sh"], rec[e1]["rev"] / rec[e1]["dil_sh"]),
                    ("diluted shares", rec[e0]["dil_sh"], rec[e1]["dil_sh"])]:
    p(f"  CAGR FY2016-FY2025 {lab}: {(a1 / a0) ** (1 / 9) - 1:.2%}")

# d2
p("")
W = [e for e in ends if e >= "2016-12-31"]
p("NORMALISED EBIT (d2), window FY2016-FY2025 (ten years). One-offs removed: impairments (2017 434, 2022 208) and 2017 restructuring 150 added back")
p("  (endogenous add-backs: they recur, so the burden of proof applies). EBITA adds amortization of acquired intangibles.")
rev_w = [rec[e]["rev"] for e in W]
ebit_w = [rec[e]["ebit"] + (rec[e]["impair"] or 0) + (rec[e]["restruct"] or 0) for e in W]
ebita_w = [x + (rec[e]["amort"] or 0) for x, e in zip(ebit_w, W)]
p("  EBITA_adj: " + ", ".join(f"{e[:4]} {fmt(x)}" for e, x in zip(W, ebita_w)))
p("  margin:    " + ", ".join(f"{e[:4]} {x / rv:.2%}" for e, x, rv in zip(W, ebita_w, rev_w)))
ttm_ebita = ttm["ebit"] + REL["impair_9m26"][0] * M + rec[e1]["amort"]
p(f"  TTM EBITA_adj (TTM EBIT {fmt(ttm['ebit'])} + 2026 impairment {REL['impair_9m26'][0]} + FY2025 amortization {fmt(rec[e1]['amort'])}) = {fmt(ttm_ebita)}; margin {ttm_ebita / ttm['rev']:.2%}")
tst = cv.normalised_ebit(ttm["rev"], ebita_w, rev_w)
p(f"  charter test on the adjusted series: cyclical = {tst.cyclical}; m_norm {tst.m_norm:.2%}; margin stdev {statistics.pstdev([x / rv for x, rv in zip(ebita_w, rev_w)]):.2%} vs half the median {tst.m_norm / 2:.2%}")
p(f"  but reported operating income was a loss in FY2017 ({fmt(rec['2017-12-31']['ebit'])}) and the loss is erased only by endogenous add-backs:")
p("  the second leg of the d2 test (an operating loss in any year of the window) makes it CYCLICAL. The charter rule follows.")
cyc = cv.normalised_ebit(ttm["rev"], ebita_w, rev_w, force_cyclical=True)
p(f"  charter cyclical rule: min(mean {fmt(cyc.detail.get('mean_ebit_adj'))}, median {fmt(cyc.detail.get('median_ebit_adj'))}, mean Rev x m_norm {fmt(cyc.detail.get('mean_rev_x_m_norm'))}) = {fmt(cyc.ebit_norm)}")
post = ttm["rev"] * cyc.m_norm
p(f"  post-cure (margin rule on today's revenue): Rev_TTM {fmt(ttm['rev'])} x m_norm {cyc.m_norm:.2%} = {fmt(post)}")
p("  The cyclical dollar rule averages years when revenue was 14-34 bn; revenue is now 44 bn. The post-cure figure is the Lane D")
p("  basis (value measured on post-cure earnings, d11), and the charter figure is the floor.")
# 2027 building blocks [BZ]: EPS > 9.50 -> NI; pretax at the FY2023-24 effective tax; + interest TTM -> EBIT; + amortization
tax_rates = [rec[e]["tax"] / rec[e]["pretax"] for e in W if e >= "2018-12-31" and rec[e]["pretax"] > 0]
TAX = statistics.median(tax_rates)
ni27 = OTHER["eps_27_blocks"][0] * SH
ebita27 = ni27 / (1 - TAX) + ttm["interest"] + rec[e1]["amort"]
p(f"  median effective tax FY2018-2025 {TAX:.1%}")
p(f"  2027 building blocks [BZ]: EPS 9.50 x {SH / 1e6:.1f}m shares = NI {fmt(ni27)} -> pretax {fmt(ni27 / (1 - TAX))} -> + interest {fmt(ttm['interest'])} + amort {fmt(rec[e1]['amort'])} = EBITA {fmt(ebita27)}")
prem27 = OTHER["premium_27_prelim"][0] * 1e9
p(f"  at 2027 premium {prem27 / 1e9:.0f} bn that is an EBITA margin on premium of {ebita27 / prem27:.2%} (post-cure m_norm on total revenue {cyc.m_norm:.2%})")

# d3 EPV
p("")
dep = ttm["da"] - rec[e1]["amort"]
maint = max(ttm["capex"], dep)
EXC = REL["parent_cash_q3"][0] * M
DEBT = bs["debt"]
p(f"EPV (d3): tax {TAX:.1%}; dep (TTM D&A less FY2025 amortization) {fmt(dep)}; maint capex max(TTM capex {fmt(ttm['capex'])}, dep) = {fmt(maint)}")
p(f"  excess cash = parent cash {fmt(EXC)} only; subsidiary cash and investments back claims (statutory capital) and their income is inside EBIT")
p(f"  less long-term debt {fmt(DEBT)} and finance leases {fmt(FINL)}; operating leases not deducted (US GAAP); no NCI, no preferred")


def epv(ebita):
    oe_u = cv.unlevered_owner_earnings(ebita, 0.0, TAX, dep, maint)
    ops = cv.epv_operations(oe_u, R)
    eq = cv.equity_bridge(ops, excess_c=EXC, debt=DEBT, lease_liabilities=FINL)
    return oe_u, ops, eq / SH


res = {}
for lab, x in [("charter_cyclical", cyc.ebit_norm), ("post_cure", post), ("blocks_2027", ebita27), ("ttm", ttm_ebita)]:
    oe_u, ops, ps = epv(x)
    res[lab] = (x, oe_u, ps)
    p(f"  {lab}: EBITA {fmt(x)} -> OE_u {fmt(oe_u)} -> EPV ops {fmt(ops)} -> equity/share {ps:.2f}")
# stress: post-cure revenue less work-requirement attrition on the Medicaid book, at the post-cure margin
med_share = 0.80  # [HCD] Medicaid is "almost 80%" of premiums
stress = post * (1 - OTHER["work_req_loss"][0] * med_share)
res["stress"] = (stress, *epv(stress)[::2])
p(f"  stress: post-cure less 6% of the Medicaid book ([HCD], Medicaid ~80% of premium) -> EBITA {fmt(stress)} -> {epv(stress)[2]:.2f}/share")

# d4 DCF
ic = bs["equity"] + DEBT + FINL - EXC
roiic = post * (1 - TAX) / ic
g_ps = ((post / SH) / (statistics.median(ebita_w[:5]) / statistics.median([rec[e]["dil_sh"] for e in W[:5]]))) ** (1 / 7) - 1
g1_hi = cv.growth_cap(g_ps, None, None)
g1_b = 0.04
p("")
p(f"DCF (d4): ROIIC proxy = post-cure NOPAT / (equity + debt + finance leases - parent cash) = {roiic:.1%}")
p(f"  per-share EBITA growth, median FY2016-20 to post-cure: {g_ps:.1%}/yr -> capped g1 {g1_hi:.1%} (high case)")
p(f"  base g1 {g1_b:.0%}: premium growth is now government-driven (2026 premium guide {REL['premium_26_guide'][0]} bn vs FY2025 revenue {fmt(rec[e1]['rev'])}; 2027 at least 45 bn [BZ]; work requirements -6% of Medicaid members [HCD])")
d_b = cv.dcf_operations(res["post_cure"][1], R, g1_b, roiic)
d_h = cv.dcf_operations(res["post_cure"][1], R, g1_hi, roiic)
dcf_b = cv.equity_bridge(d_b.operations_value, EXC, 0, DEBT, FINL) / SH
dcf_h = cv.equity_bridge(d_h.operations_value, EXC, 0, DEBT, FINL) / SH
p(f"  post-cure OE, g1 {g1_b:.0%}: {dcf_b:.2f}/share (terminal share {d_b.terminal_share:.0%}); g1 {g1_hi:.0%}: {dcf_h:.2f}/share (terminal share {d_h.terminal_share:.0%})")

# value range
low = res["charter_cyclical"][2]
base = res["post_cure"][2]
high = dcf_h
p("")
p(f"VALUE RANGE per share: low {low:.2f} (EPV, charter cyclical rule) | base {base:.2f} (EPV, post-cure m_norm on TTM revenue) | high {high:.2f} (DCF post-cure, g1 {g1_hi:.0%})")
p(f"  method spread: DCF base {dcf_b:.2f} vs EPV base {base:.2f}: {dcf_b / base - 1:.0%}; charter-rule EPV vs post-cure EPV {base / low - 1:.0%}")
p("  trusted: EPV post-cure. Growth needs new state contracts and statutory capital, and the record holds two loss/near-loss troughs (2017, 2025-26).")
mr = cv.required_margin("D", [], endogenous_addback=True, underlying_tier="B")
buy = base * mr.buy_fraction
mcap = PRICE * SH
ev = cv.enterprise_value(mcap, DEBT + FINL, EXC)
p(f"  Tier D on underlying B (ROE median high-20s but on thin, rate-set margins; net debt / post-cure EBITA {(DEBT + FINL - EXC) / post:.1f}x): base {mr.base_margin:.0%} + endogenous add-back {mr.endogenous_addition:.0%} = {mr.total_margin:.0%}")
p(f"  highest price that leaves the margin: {buy:.2f} USD (on base {base:.2f}), dated {PRICE_DATE}; price / base {PRICE / base:.2f}; price / max {PRICE / buy:.2f}")
p(f"  market cap {fmt(mcap)}; EV (with finance leases, less parent cash) {fmt(ev)}; EV / post-cure EBITA {ev / post:.1f}x; EV / 2027-blocks EBITA {ev / ebita27:.1f}x; EV / TTM EBITA {ev / ttm_ebita:.1f}x")
p(f"  P/E: on 2026 adjusted EPS guide {PRICE / REL['adj_eps_26_guide'][0]:.1f}x; on 2026 GAAP guide {PRICE / REL['gaap_eps_26_guide'][0]:.1f}x; on 2027 building blocks {PRICE / OTHER['eps_27_blocks'][0]:.1f}x")
ig_post = cv.implied_growth(ev, res["post_cure"][1], R, roiic)
ig_27 = cv.implied_growth(ev, res["blocks_2027"][1], R, roiic)
p(f"  implied ten-year growth (d8) at {PRICE}: from post-cure OE {ig_post:.2%}/yr; from 2027-blocks OE {ig_27:.2%}/yr")
p(f"  interest cover: TTM EBITA / TTM interest {ttm_ebita / ttm['interest']:.1f}x; post-cure {post / ttm['interest']:.1f}x")
px = json.load(gzip.open(os.path.join(SCAN, "dl/us_price_hist/MOH.json.gz")))["data"]["tradesTable"]["rows"]
closes = [(r["date"][6:] + r["date"][:2] + r["date"][3:5], float(r["close"].replace("$", "").replace(",", ""))) for r in px]
last3 = [c for d, c in closes if d >= "20231127"]
p(f"  [PX] {len(closes)} closes; 3-year high {max(last3):.2f}, low {min(last3):.2f}; price / 3y high {PRICE / max(last3):.2f}")
RESULT = {"value_low": round(low, 2), "value_base": round(base, 2), "value_high": round(high, 2), "max_price": round(buy, 2),
          "price_to_base": round(PRICE / base, 3), "margin": round(mr.total_margin, 2), "implied_growth_post_cure": round(ig_post, 4),
          "implied_growth_2027": round(ig_27, 4), "years": len(W), "epv_blocks_2027": round(res["blocks_2027"][2], 2)}
p("RESULT " + json.dumps(RESULT))
print("\n".join(out))
