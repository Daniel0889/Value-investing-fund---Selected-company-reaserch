"""Triage read (30-minute and 2-hour steps), scan of 28.11.2026: lululemon athletica inc.

Identifier, name, price and price date are loaded from the batch file (never retyped).
Hurdle: r = max(10%, US 10-year Treasury par yield 4.94% on 27.11.2026 + 3 points) = 10%.

Sources
  [XBRL]  SEC companyfacts CIK0001397187 (data.sec.gov), saved in the scan download folder:
          fiscal years and TTM are built from 10-K / 10-Q facts; each figure prints its tag and filing.
  [10-K]  Form 10-K for the year ended 01.02.2026, filed 17.03.2026, read as text from the copy at
          fortune.com/company-assets/2513/quartr/ (www.sec.gov refuses this container). Cover page:
          5,115,961 exchangeable shares of Lulu Canadian Holding, Inc. outstanding at 11.03.2026,
          exchangeable 1:1 into common and counted in EPS (10-K note on EPS).
  [Q2PR]  Press release "Second Quarter Fiscal 2026 Results", 03.09.2026, corporate.lululemon.com:
          Q2 operating income includes $134.5m of IEEPA tariff refunds (one-off, in cost of goods
          sold); FY2026 outlook: revenue $10.350-10.500bn, diluted EPS $9.48-9.73 including $0.86
          of refunds, tax rate about 30%; Q2 diluted weighted shares 112.919m.
  [PX]    Nasdaq daily closes (us_price_hist/LULU.json.gz) for the 52-week and 3-year range.
"""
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
POS = 0  # position of this name in batches["2"]

batch = json.load(open(BATCH))["batches"]["2"][POS]
CIK, SYM, NAME = batch["id"], batch["symbol"], batch["name"]
PRICE = float(batch["candidates_row"]["price"]); PRICE_DATE = batch["candidates_row"]["price_date"]
assert SYM == "LULU"
f = Facts(os.path.join(SCAN, "dl/us_companyfacts/CIK%010d.json.gz" % int(CIK)))

Y10 = 0.0494  # US 10-year Treasury par yield, 27.11.2026 (Treasury daily yield-curve CSV)
R = cv.hurdle(Y10)
TAX = 0.30    # [Q2PR] outlook tax rate "approximately 30%"; FY2025 effective rate printed below

# figures read from documents (not XBRL)
EXCHANGEABLE = 5_115_961          # [10-K] cover, 11.03.2026
TARIFF_REFUND_Q2 = 134.5e6        # [Q2PR] in Q2 FY2026 operating income
GUIDE_EPS = (9.48, 9.73)          # [Q2PR] FY2026 diluted EPS outlook incl. refunds
GUIDE_REFUND_EPS = 0.86           # [Q2PR]
GUIDE_REV = (10.350e9, 10.500e9)  # [Q2PR]
Q2_DIL_SH = 112.919e6             # [Q2PR]

out = []
def p(*a):
    out.append(" ".join(str(x) for x in a))

p(f"Triage calculation: {NAME} ({SYM}), CIK {CIK}. Price {PRICE} USD on {PRICE_DATE} (Nasdaq last sale, batch file).")
p(f"Hurdle r = {R:.2%} (US 10y 4.94% on 27.11.2026 + 3 pts, floor 10%). Run date 28.11.2026.")
p("Sources: SEC XBRL companyfacts (10-K/10-Q facts), 10-K FY2025 text (fortune.com Quartr copy), Q2 FY2026 press release 03.09.2026, Nasdaq price history.")
p("")

# ------------------------------------------------------------------ record
ends = f.fy_ends()[-10:]
keys = ["rev", "gp", "ebit", "pretax", "tax", "ni", "ocf", "capex", "da", "dep", "amort", "sbc", "restruct", "impair", "buyback", "acq"]
rec = {}
for e in ends:
    row = {k: f.flow(k, end=e)[0] for k in keys}
    row["dil_sh"] = f.flow("dil_sh", end=e)[0]
    for k in ["cash", "sti", "ca", "cl", "assets", "tl", "equity", "goodwill", "intang", "netppe", "op_lease_cur", "op_lease_nc", "inventory"]:
        row[k] = f.instant(k, e)[0]
    row["debt"], _ = f.debt(e)
    rec[e] = row

p(f"RECORD, {len(ends)} fiscal years (USD m; fiscal years end late Jan / early Feb; FY label = calendar year the fiscal year mostly covers)")
hdr = ["FY end", "Rev", "GP", "EBIT", "Pretax", "NI", "OCF", "CapEx", "D&A", "SBC", "Restr+Imp", "DilSh m", "Cash", "Debt", "OpLease", "Equity", "GW+Int"]
p(" | ".join(hdr))
for e in ends:
    r = rec[e]
    ri = (r["restruct"] or 0) + (r["impair"] or 0) if r["restruct"] is not None or r["impair"] is not None else None
    lease = (r["op_lease_cur"] or 0) + (r["op_lease_nc"] or 0) if r["op_lease_nc"] is not None else None
    p(" | ".join([e, fmt(r["rev"]), fmt(r["gp"]), fmt(r["ebit"]), fmt(r["pretax"]), fmt(r["ni"]), fmt(r["ocf"]),
                  fmt(r["capex"]), fmt(r["da"]), fmt(r["sbc"]), fmt(ri), fmt(r["dil_sh"]), fmt(r["cash"]), fmt(r["debt"]),
                  fmt(lease), fmt(r["equity"]), fmt((r["goodwill"] or 0) + (r["intang"] or 0))]))
p("Note: FY ending 2023-01-29 includes the Mirror impairment and restructuring; restructuring and impairment tags overlap (impairment is part of the restructuring line), so the column may double count that year and is used for display only.")
p("Debt tags present in the record: " + ", ".join(f.debt_tags_present()) + " (all zero at every date read).")

# identities
p("")
p("ACCOUNTING CHECKS")
for e in ends:
    r = rec[e]
    gp_chk = (r["gp"] - r["rev"] + f.flow("cogs", end=e)[0]) if f.flow("cogs", end=e)[0] is not None and r["gp"] is not None else None
    bs = (r["assets"] - r["tl"] - r["equity"]) if None not in (r["assets"], r["tl"], r["equity"]) else None
    ni_chk = (r["pretax"] - r["tax"] - r["ni"]) if None not in (r["pretax"], r["tax"], r["ni"]) else None
    p(f"  {e}: GP-(Rev-COGS) = {fmt(gp_chk)}; Assets-Liab-Equity = {fmt(bs)}; Pretax-Tax-NI = {fmt(ni_chk)}")

# ------------------------------------------------------------------ TTM and balance sheet
ytd = f.latest_ytd()
ttm = {k: f.ttm(k) for k in ["rev", "gp", "ebit", "pretax", "ni", "ocf", "capex", "da", "sbc", "buyback", "dil_sh"]}
BS = ytd[1]
bs = {k: f.instant(k, BS) for k in ["cash", "sti", "ca", "cl", "tl", "equity", "goodwill", "intang", "netppe", "op_lease_cur", "op_lease_nc", "inventory", "recv"]}
debt, debt_detail = f.debt(BS)
cover, cover_src, _ = f.cover_shares()
shares = cover + EXCHANGEABLE
p("")
p(f"TTM to {BS} (FY + YTD - prior YTD):")
for k, (v, s) in ttm.items():
    p(f"  {k:8s} {fmt(v):>10s}   [{s}]")
p(f"Balance sheet {BS}:")
for k, (v, s) in bs.items():
    p(f"  {k:12s} {fmt(v):>10s}   [{s}]")
p(f"  debt total {fmt(debt)}  detail {debt_detail}")
lease = bs["op_lease_cur"][0] + bs["op_lease_nc"][0]
p(f"  operating lease liabilities {fmt(lease)} (no finance-lease tag present)")
p(f"Shares: cover common {cover:,} [{cover_src}] + exchangeable {EXCHANGEABLE:,} [10-K cover 11.03.2026] = {shares:,.0f}")
p(f"  check: Q2 FY2026 diluted weighted {Q2_DIL_SH/1e6:.3f}m [Q2PR]; Q2 buyback 2.7m shares [Q2PR]; gap consistent with buybacks after the quarter's average.")
mcap = PRICE * shares
cash = bs["cash"][0] + (bs["sti"][0] or 0)
ev = cv.enterprise_value(mcap, debt or 0.0, cash, lease)
ev_ex_lease = cv.enterprise_value(mcap, debt or 0.0, cash, 0.0)
p(f"Market cap {fmt(mcap)}; EV incl. leases {fmt(ev)}; EV excl. leases {fmt(ev_ex_lease)}")

# ------------------------------------------------------------------ owner earnings, returns
p("")
p("OWNER EARNINGS (d1: SBC is a cost; MaintCapEx = max(CapEx - GrowthCapEx, Dep)) and RETURNS")
def tang_cap(r):
    if None in (r["netppe"], r["ca"], r["cl"], r["cash"]):
        return None
    return r["netppe"] + (r["ca"] - r["cash"] - (r["sti"] or 0)) - (r["cl"] - (r["op_lease_cur"] or 0))
oe_rows = []
for i, e in enumerate(ends):
    r = rec[e]
    w = ends[max(0, i - 4): i + 1]
    ppe_rev = statistics.mean(rec[x]["netppe"] / rec[x]["rev"] for x in w)
    drev = r["rev"] - rec[ends[i - 1]]["rev"] if i > 0 else 0.0
    dep = r["dep"] if r["dep"] is not None else r["da"]
    maint = cv.maintenance_capex(r["capex"], dep, ppe_rev, drev)
    oe_cash = cv.owner_earnings_cash(r["ocf"], r["sbc"], maint)
    tc = tang_cap(r)
    rotc = r["ebit"] / tc if tc else None
    conv = oe_cash / r["ni"] if r["ni"] else None
    eps = r["ni"] / r["dil_sh"]
    oe_rows.append((e, maint, oe_cash, tc, rotc, conv, eps, r["ebit"] / r["rev"]))
    p(f"  {e}: MaintCapEx {fmt(maint)}  OE(cash) {fmt(oe_cash)}  OE/NI {conv:.2f}  TangCap {fmt(tc)}  EBIT/TangCap {rotc:.1%}  EPS {eps:.2f}  OpMargin {r['ebit']/r['rev']:.1%}")
rotcs = [x[4] for x in oe_rows]
p(f"  pre-tax return on tangible capital: median {statistics.median(rotcs):.1%}, min {min(rotcs):.1%}")
p(f"  cash conversion OE/NI: median {statistics.median(x[5] for x in oe_rows):.2f}")
eps3_start = statistics.mean(x[6] for x in oe_rows[:3]); eps3_end = statistics.mean(x[6] for x in oe_rows[-3:])
yrs = len(oe_rows) - 3
g_eps = (eps3_end / eps3_start) ** (1 / yrs) - 1
p(f"  per-share EPS growth, 3-year averages at both ends ({yrs} years apart): {eps3_start:.2f} -> {eps3_end:.2f} = {g_eps:.1%} a year")
sh_first, sh_last = rec[ends[0]]["dil_sh"], rec[ends[-1]]["dil_sh"]
p(f"  diluted shares {sh_first/1e6:.1f}m -> {sh_last/1e6:.1f}m over {len(ends)-1} years ({(sh_last/sh_first)**(1/(len(ends)-1))-1:.1%} a year)")
buy10 = sum(rec[e]["buyback"] or 0 for e in ends)
p(f"  buybacks over the {len(ends)} years: {fmt(buy10)}; TTM {fmt(ttm['buyback'][0])}")
eff_tax = rec[ends[-1]]["tax"] / rec[ends[-1]]["pretax"]
p(f"  FY{ends[-1]} effective tax rate {eff_tax:.1%}; valuation uses {TAX:.0%} per the outlook")

# incremental return and reinvestment (last five years)
e0, e5 = ends[-6], ends[-1]
nopat = lambda e: rec[e]["ebit"] * (1 - TAX)
roiic = (nopat(e5) - nopat(e0)) / (tang_cap(rec[e5]) - tang_cap(rec[e0]))
reinv = sum((rec[e]["capex"] - (rec[e]["dep"] or rec[e]["da"])) for e in ends[-5:]) + (tang_cap(rec[e5]) - rec[e5]["netppe"]) - (tang_cap(rec[e0]) - rec[e0]["netppe"])
reinv_rate = reinv / sum(nopat(e) for e in ends[-5:])
p(f"  5-year incremental pre-tax-to-after-tax ROIIC ({e0}->{e5}): {roiic:.1%}; reinvestment rate {reinv_rate:.1%}; product {reinv_rate*roiic:.1%}")

# ------------------------------------------------------------------ cycle position
margins = [x[7] for x in oe_rows]
m_ttm = ttm["ebit"][0] / ttm["rev"][0]
m_ttm_ex = (ttm["ebit"][0] - TARIFF_REFUND_Q2) / ttm["rev"][0]
p("")
p("CYCLE POSITION")
p(f"  operating margin: 10-year median {statistics.median(margins):.1%}, max {max(margins):.1%} ({ends[margins.index(max(margins))]}), latest FY {margins[-1]:.1%}, TTM {m_ttm:.1%}, TTM excl. tariff refund {m_ttm_ex:.1%}")
# FY2026 outlook implied EBIT (derived): pretax = (EPS - refund EPS) x Q2 diluted shares / (1 - tax); less TTM other income
other_inc_ttm = ttm["pretax"][0] - ttm["ebit"][0]
g_mid = statistics.mean(GUIDE_EPS) - GUIDE_REFUND_EPS
ebit_guide = g_mid * Q2_DIL_SH / (1 - TAX) - other_inc_ttm
rev_guide = statistics.mean(GUIDE_REV)
p(f"  FY2026 outlook (derived): EPS ex refund {g_mid:.2f} x {Q2_DIL_SH/1e6:.1f}m / (1-{TAX:.0%}) - TTM other income {fmt(other_inc_ttm)} = EBIT {fmt(ebit_guide)} on revenue {fmt(rev_guide)} = margin {ebit_guide/rev_guide:.1%}")
p(f"  verdict on the latest year: below the 10-year median and falling; not a peak. Whether it is a trough is the open question.")

# ------------------------------------------------------------------ value
p("")
p("VALUE (d2-d8)")
ebit_adj = [rec[e]["ebit"] for e in ends]  # reported EBIT: no add-backs relied on
revs = [rec[e]["rev"] for e in ends]
rev_ttm = ttm["rev"][0]
ne = cv.normalised_ebit(rev_ttm, ebit_adj, revs)
p(f"  d2 on reported EBIT (no add-back relied on): cyclical={ne.cyclical}; m_norm {ne.m_norm:.1%}; EBIT_norm {fmt(ne.ebit_norm)} (TTM revenue {fmt(rev_ttm)})")
ebit_adj_ab = [rec[e]["ebit"] + ((rec[e]["restruct"] or 0) if rec[e]["restruct"] else (rec[e]["impair"] or 0)) for e in ends]
ne_ab = cv.normalised_ebit(rev_ttm, ebit_adj_ab, revs)
p(f"  sensitivity, with restructuring/impairment added back: m_norm {ne_ab.m_norm:.1%}, EBIT_norm {fmt(ne_ab.ebit_norm)} (not used)")

ttm_dep = ttm["da"][0] - (f.ttm("amort")[0] or 0)
ttm_maint = cv.maintenance_capex(ttm["capex"][0], ttm_dep, statistics.mean(rec[x]["netppe"] / rec[x]["rev"] for x in ends[-5:]),
                                 rev_ttm - rec[ends[-1]]["rev"])
amort = f.ttm("amort")[0] or 0
opcost = rev_ttm - ttm["ebit"][0]
exc = cv.excess_cash(cash, opcost)
p(f"  TTM depreciation {fmt(ttm_dep)}, amortisation {fmt(amort)}, MaintCapEx {fmt(ttm_maint)}; excess cash {fmt(exc)} (cash {fmt(cash)} less two months of operating costs {fmt(opcost/6)})")

def epv_ps(ebit_n):
    oe_u = cv.unlevered_owner_earnings(ebit_n, amort, TAX, ttm_dep, ttm_maint)
    ops = cv.epv_operations(oe_u, R)
    eq = cv.equity_bridge(ops, excess_c=exc, debt=debt or 0.0, lease_liabilities=lease)
    return oe_u, ops, eq / shares

cases = {
    "low: FY2026 outlook EBIT (derived)": ebit_guide,
    "TTM EBIT excl. tariff refund": ttm["ebit"][0] - TARIFF_REFUND_Q2,
    "base: d2 EBIT_norm (median margin x TTM revenue)": ne.ebit_norm,
}
vals = {}
for k, v in cases.items():
    oe_u, ops, ps = epv_ps(v)
    vals[k] = (oe_u, ps)
    p(f"  EPV  {k}: EBIT {fmt(v)} -> OE_unlev {fmt(oe_u)} -> EPV ops {fmt(ops)} -> equity/share {ps:.2f}")

# DCF on base OE with the charter's growth cap
oe0 = vals["base: d2 EBIT_norm (median margin x TTM revenue)"][0]
g1 = cv.growth_cap(g_eps, reinv_rate, roiic)
dcf = cv.dcf_operations(oe0, R, g1, roiic)
dcf_ps = cv.equity_bridge(dcf.operations_value, excess_c=exc, debt=debt or 0.0, lease_liabilities=lease) / shares
p(f"  DCF  g1 = min(EPS record {g_eps:.1%}, reinvestment x ROIIC {reinv_rate*roiic:.1%}, 10%) = {g1:.1%}; ROIIC {roiic:.1%}; terminal share {dcf.terminal_share:.0%} -> {dcf_ps:.2f}/share")
dcf0 = cv.dcf_operations(oe0, R, 0.0, None)
p(f"  DCF at zero growth (check, equals EPV): {cv.equity_bridge(dcf0.operations_value, excess_c=exc, lease_liabilities=lease)/shares:.2f}/share")
tb = cv.tangible_book(bs["equity"][0], bs["goodwill"][0], bs["intang"][0])
nc = cv.ncav(bs["ca"][0], bs["tl"][0])
p(f"  tangible book {fmt(tb)} = {tb/shares:.2f}/share; NCAV {fmt(nc)} = {nc/shares:.2f}/share (not an asset case)")

low = vals["low: FY2026 outlook EBIT (derived)"][1]
base = vals["base: d2 EBIT_norm (median margin x TTM revenue)"][1]
high = dcf_ps
p(f"  RANGE per share: low {low:.2f} | base {base:.2f} | high {high:.2f}")
p(f"  d5 method gap: DCF/EPV(base) - 1 = {dcf_ps/base-1:.0%}. Base = EPV: revenue is guided down 5-7% for FY2026 and Americas comparable sales fell 12% in Q2, so the growth the DCF assumes is not on the record today.")
pm = cv.pretax_multiple(ev, ne.ebit_norm)
pm_g = cv.pretax_multiple(ev, ebit_guide)
p(f"  d5: EV/EBIT_norm {pm['ev_to_ebit_norm']:.1f}x; EV/EBIT on the FY2026 outlook {pm_g['ev_to_ebit_norm']:.1f}x; EV excl. leases / outlook EBIT {ev_ex_lease/ebit_guide:.1f}x")

# tier and margin
m = cv.required_margin("D", [], underlying_tier="A")
buy_line = m.buy_fraction * base
p(f"  tier D on underlying A (record: 10 years, ROTC median {statistics.median(rotcs):.0%}, no debt): required margin {m.total_margin:.0%}; highest price that leaves it {buy_line:.2f}")
mB = cv.required_margin("D", [], underlying_tier="B")
p(f"  if the read downgrades to D on B: margin {mB.total_margin:.0%}, line {mB.buy_fraction*base:.2f}")
p(f"  price / base {PRICE/base:.2f}; price / low {PRICE/low:.2f}; price / high {PRICE/high:.2f}")

# implied growth
ig = cv.implied_growth(ev - exc, oe0, R, roiic)
ig_g = cv.implied_growth(ev - exc, vals["low: FY2026 outlook EBIT (derived)"][0], R, roiic)
p(f"  d8 implied ten-year OE growth at today's EV: {ig:.1%} on base OE; {ig_g:.1%} on the FY2026-outlook OE")
grid = cv.sensitivity_grid(lambda r, g: cv.equity_bridge(cv.dcf_operations(oe0, r, max(g, 0.0), roiic).operations_value, excess_c=exc, lease_liabilities=lease) / shares, R, 0.02)
p("  sensitivity (DCF on base OE, r 9/10/11%, g1 0/2/4%): " + ", ".join(f"r={k[0]:.0%} g={k[1]:.0%}: {v:.0f}" for k, v in grid["grid"].items()) + f"; min {grid['min']:.0f}")

# price path
import gzip
px = json.load(gzip.open(os.path.join(SCAN, "dl/us_price_hist/LULU.json.gz")))["data"]["tradesTable"]["rows"]
import datetime as dt
pts = [(dt.datetime.strptime(x["date"], "%m/%d/%Y").date(), float(x["close"].strip("$").replace(",", ""))) for x in px]
ref = dt.date(2026, 11, 27)
hi52 = max(c for d, c in pts if (ref - d).days <= 365); hi3 = max(c for d, c in pts if (ref - d).days <= 3 * 365)
p("")
p(f"PRICE PATH [PX]: last close in file {pts[0][0]} {pts[0][1]}; 52-week high close {hi52}; 3-year high close {hi3}; price/52w high {PRICE/hi52:.2f}; price/3y high {PRICE/hi3:.2f}")

txt = "\n".join(out)
print(txt)
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), f"us_{CIK}.txt"), "w") as fh:
    fh.write(txt + "\n")
