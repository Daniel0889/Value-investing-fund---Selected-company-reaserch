"""Triage read (30-minute and 2-hour steps), scan of 28.11.2026: InMode Ltd.

Identifier, name, price and price date are loaded from the batch file (never retyped).
Hurdle: r = max(10%, US 10-year Treasury par yield 4.94% on 27.11.2026 + 3 points) = 10% (USD reporter).

Sources
  [XBRL]  SEC companyfacts CIK0001742692 (data.sec.gov): Form 20-F facts FY2017-FY2025 (US GAAP).
          InMode is a foreign private issuer; its quarterly 6-K releases carry no XBRL.
  [Q3PR]  Press release "InMode Reports Third Quarter 2026 Financial Results", 11.11.2026
          (PR Newswire; furnished on Form 6-K 12.11.2026): nine-month income statement, balance sheet
          at 30.09.2026, nine-month cash flow, Q3 weighted shares, FY2026 outlook, and the statement
          that the Special Committee "has completed its work and ceased its activities".
          The figures below are copied from that release with their line names; when the saved copy of
          the release is present, the script checks that each figure appears in it.
  [PX]    Nasdaq daily closes (us_price_hist/INMD.json.gz).
  Not read: the 20-F text (www.sec.gov, equibles.com and streetinsider.com refuse this container).
"""
import datetime as dt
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
batch = json.load(open(BATCH))["batches"]["2"][POS]
CIK, SYM, NAME = batch["id"], batch["symbol"], batch["name"]
PRICE = float(batch["candidates_row"]["price"]); PRICE_DATE = batch["candidates_row"]["price_date"]
assert SYM == "INMD"
f = Facts(os.path.join(SCAN, "dl/us_companyfacts/CIK%010d.json.gz" % int(CIK)))
R = cv.hurdle(0.0494)

# ---- [Q3PR] figures, USD thousands, (line name, 9M 2026, 9M 2025) or balance at 30.09.2026
Q3PR = {
    "rev": ("REVENUES", 269_744, 266_641),
    "gp": ("GROSS PROFIT", 204_862, 209_670),
    "ebit": ("OPERATING INCOME", 39_821, 59_396),
    "pretax": ("INCOME BEFORE INCOME TAXES", 56_259, 79_038),
    "tax": ("INCOME TAXES", 8_770, 12_232),
    "ni": ("NET INCOME", 47_489, 66_806),
    "ocf": ("Net cash provided by operating activities", 47_821, 62_583),
    "capex": ("Purchase of fixed assets", 578, 438),
    "da": ("Depreciation and amortization", 586, 521),
    "sbc": ("Share-based compensation expenses", 9_446, 8_632),
    "buyback": ("Repurchase of ordinary shares", 87_752, 127_444),
}
BS_Q3 = {  # 30.09.2026
    "cash": ("Cash and cash equivalents", 397_111), "sti_ms": ("Marketable securities", 4_700),
    "sti_dep": ("Short-term bank deposits", 110_916), "ca": ("TOTAL CURRENT ASSETS", 670_802),
    "cl": ("TOTAL CURRENT LIABILITIES", 78_180), "tl": ("TOTAL LIABILITIES", 89_257),
    "equity": ("TOTAL SHAREHOLDERS' EQUITY", 651_218), "inventory": ("Inventories", 72_415),
    "recv": ("Accounts receivable, net of allowance for credit losses", 49_955),
    "prepaid": ("Prepaid expenses and other receivables", 35_705),
    "netppe": ("Property and equipment, net", 2_591), "lease_nc": ("Operating lease liabilities", 3_576),
    "dta": ("Deferred income tax assets", 52_076),
}
Q3_BASIC_SH, Q3_DIL_SH = 57_568, 58_248      # [Q3PR] Q3 2026 weighted shares, thousands
Q3_OPINC, Q3_REV = 17_508, 92_138            # [Q3PR] Q3 2026
OUTLOOK_REV = (365e6, 375e6)                 # [Q3PR] FY2026, reaffirmed 11.11.2026
OUTLOOK_NG_OPINC = (68e6, 73e6)              # [Q3PR] non-GAAP income from operations (excludes SBC and Special Committee costs)
BIDS = {"Steel Partners, 51% stake (Jan 2026, rejected Feb 2026)": 18.00,
        "CEO-led group (M.N. Business Strategy), 17.06.2026, lapsed (disclosed 16.09.2026)": 16.20,
        "Steel Partners, up to 100%, 09.07.2026, expiry set 30.10.2026": 16.75}  # press: PR Newswire, Business Wire

out = []
def p(*a):
    out.append(" ".join(str(x) for x in a))

# check the copied figures against the saved release text, when present
q3txt = os.path.join(SCAN, "dl/triage/b2_inmd/q3.txt")
if os.path.exists(q3txt):
    t = open(q3txt).read()
    missing = [k for k, v in list(Q3PR.items()) + list(BS_Q3.items())
               if not all(f"{x:,}" in t for x in v[1:])]
    p(f"[check] Q3PR figures found in the saved release text: {len(Q3PR) + len(BS_Q3) - len(missing)} of {len(Q3PR) + len(BS_Q3)}; missing {missing}")

p(f"Triage calculation: {NAME} ({SYM}), CIK {CIK}. Price {PRICE} USD on {PRICE_DATE} (Nasdaq last sale, batch file).")
p(f"Hurdle r = {R:.2%} (US 10y 4.94% on 27.11.2026 + 3 pts, floor 10%). Run date 28.11.2026.")
p("Sources: SEC XBRL companyfacts (20-F facts FY2017-FY2025); Q3 2026 release 11.11.2026 (6-K 12.11.2026); Nasdaq price history.")
p("")

ends = f.fy_ends()
keys = ["rev", "gp", "ebit", "pretax", "tax", "ni", "ocf", "capex", "da", "sbc", "buyback", "inv_income"]
rec = {}
for e in ends:
    row = {k: f.flow(k, end=e)[0] for k in keys}
    row["dil_sh"] = f.flow("dil_sh", end=e)[0]
    for k in ["cash", "sti", "ca", "cl", "assets", "tl", "equity", "netppe", "op_lease_cur", "op_lease_nc", "inventory", "goodwill", "intang"]:
        row[k] = f.instant(k, e)[0]
    row["deposits"] = f.instant(["ShortTermInvestments", "BankTimeDeposits", "OtherShortTermInvestments"], e)[0]
    row["debt"], _ = f.debt(e)
    rec[e] = row
p(f"RECORD, {len(ends)} fiscal years (USD m) [XBRL]")
p("FY | Rev | GP | EBIT | Pretax | Tax | NI | OCF | CapEx | D&A | SBC | Buyback | DilSh m | Cash | MktSec | Equity | OpMargin")
for e in ends:
    r = rec[e]
    p(" | ".join([e[:4], fmt(r["rev"]), fmt(r["gp"]), fmt(r["ebit"]), fmt(r["pretax"]), fmt(r["tax"]), fmt(r["ni"]), fmt(r["ocf"]),
                  fmt(r["capex"]), fmt(r["da"]), fmt(r["sbc"]), fmt(r["buyback"]), fmt(r["dil_sh"]), fmt(r["cash"]), fmt(r["sti"]),
                  fmt(r["equity"]), f"{r['ebit']/r['rev']:.1%}"]))
p("Debt tags present: " + (", ".join(f.debt_tags_present()) or "none (no borrowings tagged in any year)"))
p("Short-term bank deposits are not tagged in the XBRL (cash + marketable securities only); the cash column understates liquid assets in some years.")
p("ACCOUNTING CHECKS")
for e in ends:
    r = rec[e]
    bs = (r["assets"] - r["tl"] - r["equity"]) if None not in (r["assets"], r["tl"], r["equity"]) else None
    ni_chk = r["pretax"] - r["tax"] - r["ni"]
    p(f"  {e[:4]}: Assets-Liab-Equity = {fmt(bs)}; Pretax-Tax-NI = {fmt(ni_chk)}  (non-zero NI check = minority share in early years)")

# ---- TTM to 30.09.2026
fy = ends[-1]
ttm = {k: rec[fy][k] + (v[1] - v[2]) * 1e3 for k, v in Q3PR.items()}
p("")
p(f"TTM to 2026-09-30 = FY2025 [XBRL] + 9M 2026 - 9M 2025 [Q3PR]:")
for k, v in ttm.items():
    p(f"  {k:8s} {fmt(v):>8s}")
cash = (BS_Q3["cash"][1] + BS_Q3["sti_ms"][1] + BS_Q3["sti_dep"][1]) * 1e3
lease_cur_fy, _ = f.instant("op_lease_cur", fy)
lease = BS_Q3["lease_nc"][1] * 1e3 + (lease_cur_fy or 0)
p(f"Cash + marketable securities + short-term deposits 30.09.2026: {fmt(cash)} [Q3PR]; debt: none on the balance sheet [Q3PR]")
p(f"Operating lease liabilities: non-current {BS_Q3['lease_nc'][1]/1e3:.1f}m (30.09.2026, Q3PR) + current {fmt(lease_cur_fy)} (31.12.2025, XBRL; the release folds it into other liabilities) = {fmt(lease)}")
cover, cover_src, _ = f.cover_shares()
shares = Q3_DIL_SH * 1e3
p(f"Shares: 20-F cover {cover:,} [{cover_src}]; 2026 buybacks {Q3PR['buyback'][1]/1e3:.1f}m, none in Q3 [Q3PR];")
p(f"  Q3 2026 weighted basic {Q3_BASIC_SH/1e3:.3f}m, diluted {Q3_DIL_SH/1e3:.3f}m [Q3PR]. Used: diluted {shares/1e6:.3f}m (derived: no cover count after 31.12.2025).")
mcap = PRICE * shares
ev = cv.enterprise_value(mcap, 0.0, cash, lease)
p(f"Market cap {fmt(mcap)}; cash/market cap {cash/mcap:.0%}; EV {fmt(ev)}")

# ---- owner earnings and returns
p("")
p("OWNER EARNINGS (d1) AND RETURNS")
def tang_cap(r):
    if None in (r["netppe"], r["ca"], r["cl"], r["cash"]):
        return None
    liquid = r["cash"] + (r["sti"] or 0) + (r["deposits"] or 0)
    return r["netppe"] + (r["ca"] - liquid) - (r["cl"] - (r["op_lease_cur"] or 0))
rows = []
for i, e in enumerate(ends):
    r = rec[e]
    w = [x for x in ends[max(0, i - 4): i + 1] if rec[x]["netppe"] is not None]
    ppe_rev = statistics.mean(rec[x]["netppe"] / rec[x]["rev"] for x in w) if w else 0.0
    drev = r["rev"] - rec[ends[i - 1]]["rev"] if i > 0 else 0.0
    maint = cv.maintenance_capex(r["capex"], r["da"], ppe_rev, drev)
    oe = cv.owner_earnings_cash(r["ocf"], r["sbc"], maint)
    tc = tang_cap(r)
    rows.append((e, oe, oe / r["ni"], tc, (r["ebit"] / tc) if tc else None, r["ni"] / r["dil_sh"], r["ebit"] / r["rev"]))
    p(f"  {e[:4]}: OE(cash) {fmt(oe)}  OE/NI {oe/r['ni']:.2f}  TangCap(ex liquid assets) {fmt(tc)}  EBIT/TangCap {('%.0f%%' % (100*r['ebit']/tc)) if tc else 'n/a'}  EPS {r['ni']/r['dil_sh']:.2f}")
p("  Note: the 2017 row has no balance sheet in the XBRL; tangible capital excludes 'cash' only where deposits are untagged, so EBIT/TangCap is understated where deposits sit in current assets.")
rot = [x[4] for x in rows if x[3] and x[3] > 0]
p(f"  pre-tax return on tangible capital (years with positive tangible capital): median {statistics.median(rot):.0%}, min {min(rot):.0%} ({len(rot)} years); 2018 capital negative, 2017 not tagged")
ttm_oe = cv.owner_earnings_cash(ttm["ocf"], ttm["sbc"], max(ttm["capex"], ttm["da"]))
p(f"  TTM OE(cash) {fmt(ttm_oe)}; TTM NI {fmt(ttm['ni'])}; OE/NI {ttm_oe/ttm['ni']:.2f}")
eps_a = statistics.mean(x[5] for x in rows[:3]); eps_b = statistics.mean(x[5] for x in rows[-3:])
g_eps = (eps_b / eps_a) ** (1 / (len(rows) - 3)) - 1
p(f"  EPS 3-year averages {eps_a:.2f} -> {eps_b:.2f} ({len(rows)-3} years apart): {g_eps:.1%} a year; EPS peak {max(x[5] for x in rows):.2f}")
p(f"  diluted shares peak {max(rec[e]['dil_sh'] for e in ends)/1e6:.1f}m -> FY2025 {rec[fy]['dil_sh']/1e6:.1f}m -> Q3 2026 {Q3_DIL_SH/1e3:.1f}m")
p(f"  buybacks FY2020-FY2025 {fmt(sum(rec[e]['buyback'] or 0 for e in ends))} [XBRL] + 9M 2026 {Q3PR['buyback'][1]/1e3:.1f}m [Q3PR]")
tax_9m = Q3PR["tax"][1] / Q3PR["pretax"][1]
p(f"  tax: 9M 2026 effective {tax_9m:.1%} [Q3PR]; FY2024 shows a tax benefit {fmt(rec[ends[-2]]['tax'])} (deferred-tax recognition, one-off)")

# ---- cycle
margins = [x[6] for x in rows]
p("")
p("CYCLE POSITION")
p(f"  operating margin by year: " + ", ".join(f"{e[:4]} {m:.1%}" for e, m in zip(ends, margins)))
p(f"  median {statistics.median(margins):.1%}; peak {max(margins):.1%}; TTM {ttm['ebit']/ttm['rev']:.1%}; Q3 2026 {Q3_OPINC/Q3_REV:.1%} [Q3PR]")
p(f"  revenue: peak {fmt(max(rec[e]['rev'] for e in ends))} (2023) -> TTM {fmt(ttm['rev'])} ({ttm['rev']/max(rec[e]['rev'] for e in ends)-1:.0%}); FY2026 outlook {OUTLOOK_REV[0]/1e6:.0f}-{OUTLOOK_REV[1]/1e6:.0f}m")
p("  The latest year is a trough relative to 2021-2023, which were a peak (aesthetics boom). The company says the higher sales,")
p("  marketing and G&A costs 'are expected to continue to affect expenses for the foreseeable future' [Q3PR].")

# ---- value
p("")
p("VALUE")
revs = [rec[e]["rev"] for e in ends]; ebits = [rec[e]["ebit"] for e in ends]
ne = cv.normalised_ebit(ttm["rev"], ebits, revs)
p(f"  d2 (charter rule on the 9-year record): cyclical={ne.cyclical}; m_norm {ne.m_norm:.1%}; EBIT_norm {fmt(ne.ebit_norm)}")
ebit_outlook = statistics.mean(OUTLOOK_NG_OPINC) - ttm["sbc"]
p(f"  FY2026 outlook EBIT (derived): non-GAAP operating income midpoint {statistics.mean(OUTLOOK_NG_OPINC)/1e6:.1f}m less TTM SBC {fmt(ttm['sbc'])} = {fmt(ebit_outlook)} (Special Committee costs treated as one-off, i.e. excluded)")
opcost = ttm["rev"] - ttm["ebit"]
exc = cv.excess_cash(cash, opcost)
p(f"  excess cash {fmt(exc)} = liquid assets {fmt(cash)} less two months of operating costs {fmt(opcost/6)}")
dep = ttm["da"]; maint = max(ttm["capex"], dep)
def epv(ebit_n):
    oe_u = cv.unlevered_owner_earnings(ebit_n, 0.0, tax_9m, dep, maint)
    ops = cv.epv_operations(oe_u, R)
    return oe_u, ops, cv.equity_bridge(ops, excess_c=exc, lease_liabilities=lease) / shares
cases = {"low: FY2026 outlook EBIT (derived)": ebit_outlook, "base: TTM GAAP EBIT": ttm["ebit"],
         "high: d2 median margin x TTM revenue": ne.ebit_norm}
res = {}
for k, v in cases.items():
    oe_u, ops, ps = epv(v)
    res[k] = (oe_u, ops, ps)
    p(f"  EPV {k}: EBIT {fmt(v)} -> OE_unlev {fmt(oe_u)} -> EPV ops {fmt(ops)} -> equity/share {ps:.2f}")
low, base, high = (res[k][2] for k in cases)
dcf = cv.dcf_operations(res["base: TTM GAAP EBIT"][0], R, 0.0, None)
p(f"  DCF on base OE at zero growth = EPV ({cv.equity_bridge(dcf.operations_value, excess_c=exc, lease_liabilities=lease)/shares:.2f}); no growth is charged: revenue is guided flat-to-down and EPS fell from {max(x[5] for x in rows):.2f} (peak) to {rows[-1][5]:.2f} in FY2025.")
ncav_v = cv.ncav(BS_Q3["ca"][1] * 1e3, BS_Q3["tl"][1] * 1e3)
demp = cv.dempster_value(cash, BS_Q3["recv"][1] * 1e3, BS_Q3["inventory"][1] * 1e3, BS_Q3["prepaid"][1] * 1e3, 0.0, BS_Q3["tl"][1] * 1e3)
tb = BS_Q3["equity"][1] * 1e3
p(f"  NCAV {fmt(ncav_v)} = {ncav_v/shares:.2f}/share; Dempster {fmt(demp)} = {demp/shares:.2f}/share; tangible book (no goodwill) {fmt(tb)} = {tb/shares:.2f}/share; liquid assets alone {cash/shares:.2f}/share")
p(f"  RANGE per share: low {low:.2f} | base {base:.2f} | high {high:.2f}")
p(f"  d5 high/base - 1 = {high/base-1:.0%}: trust the base. The median margin ({ne.m_norm:.1%}) comes from the 2019-2023 boom; the company guides costs to stay up.")
p(f"  d5: EV/TTM EBIT {ev/ttm['ebit']:.1f}x; EV/outlook EBIT {ev/ebit_outlook:.1f}x; EV/EBIT_norm {ev/ne.ebit_norm:.1f}x")
p(f"  price/NCAV {mcap/ncav_v:.2f}; Tier C net-net test (2/3 NCAV and Dempster): {cv.netnet_buy_test(mcap, ncav_v, demp)}")

flags = ["history_7_to_9_years", "derived_tier2_field"]
mB = cv.required_margin("D", flags, underlying_tier="B")
mC = cv.required_margin("C", flags)
p(f"  tier D on B (9 years, so not A; record returns qualify above B): margin {mB.total_margin:.0%} ({mB.notes}); line {mB.buy_fraction*base:.2f}")
p(f"  tier C private-owner case (depressed earnings): margin {mC.total_margin:.0%}; line {mC.buy_fraction*base:.2f}")
p(f"  price/base {PRICE/base:.2f}; price/low {PRICE/low:.2f}; price/high {PRICE/high:.2f}")
ig = cv.implied_growth(mcap - exc + lease, res["base: TTM GAAP EBIT"][0], R, None)
p(f"  d8: operating value implied by the price = mcap - excess cash + leases = {fmt(mcap - exc + lease)}; implied ten-year OE growth {ig:.1%} a year (no reinvestment charged, the generous reading)")
oe0 = res["base: TTM GAAP EBIT"][0]
grid = cv.sensitivity_grid(lambda r, g: cv.equity_bridge(cv.dcf_operations(oe0, r, g, 0.5 if g > 0 else None).operations_value,
                                                         excess_c=exc, lease_liabilities=lease) / shares, R, 0.0)
p("  sensitivity (base OE, r 9/10/11%, g1 -2/0/+2%, ROIIC 50% when growing): " + ", ".join(f"r={k[0]:.0%} g={k[1]:+.0%}: {v:.2f}" for k, v in grid["grid"].items()))
for k, v in BIDS.items():
    p(f"  bid {k}: {v:.2f} = {v/base:.2f} x base, {v/PRICE:.2f} x price")

# ---- price path
px = json.load(gzip.open(os.path.join(SCAN, "dl/us_price_hist/INMD.json.gz")))["data"]["tradesTable"]["rows"]
pts = [(dt.datetime.strptime(x["date"], "%m/%d/%Y").date(), float(x["close"].strip("$").replace(",", ""))) for x in px]
ref = dt.date(2026, 11, 27)
def rng(a, b):
    v = [c for d, c in pts if a <= d <= b]
    return (min(v), max(v)) if v else (None, None)
p("")
p("PRICE PATH [PX]")
p(f"  last close in file {pts[0][0]} {pts[0][1]}; 52-week high {max(c for d, c in pts if (ref-d).days <= 365)}; 3-year high {max(c for d, c in pts if (ref-d).days <= 3*365)}")
for a, b in [("2026-01-01", "2026-06-16"), ("2026-06-17", "2026-09-15"), ("2026-09-16", "2026-10-30"), ("2026-10-31", "2026-11-27")]:
    lo, hi = rng(dt.date.fromisoformat(a), dt.date.fromisoformat(b))
    p(f"  {a}..{b}: close range {lo} - {hi}")

txt = "\n".join(out)
print(txt)
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), f"us_{CIK}.txt"), "w") as fh:
    fh.write(txt + "\n")
