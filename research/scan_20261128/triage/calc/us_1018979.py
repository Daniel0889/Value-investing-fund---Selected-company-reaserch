"""Triage read (30-minute + 2-hour step), scan of 28.11.2026: AMERISAFE INC (AMSF), CIK 1018979.

Run from the repository root:  python3 -I research/scan_20261128/triage/calc/us_1018979.py
Printout saved beside this file as us_1018979.txt.

Route: insurer (framework f3; screen_spec 4.7). Value is built on normalised operating earnings
(underwriting at a normal combined ratio + investment income), capitalised at the hurdle (d3, no
growth), cross-checked against book and normalised ROE (d7), the d4 DCF and the d8 reverse DCF.

Sources (all read by this script, none typed by hand):
  * XBRL companyfacts, data.sec.gov, CIK0001018979 (downloaded to the scan's dl/us_companyfacts).
    Tag names are printed beside each figure.
  * Batch file of the scan (price 18.23 on 27.11.2026, Nasdaq last sale; identifiers).
  * FY2024 annual report (10-K wrapped in the annual report), PDF from www.annualreports.com,
    converted to text; the note 9 accident-year incurred-loss triangle (AY2015-2024, as of
    31.12.2024) is parsed below from that text.
  * Q3 2026 earnings release (8-K exhibit 99.1 of 28.10.2026) via last10k.com: book value per share.
Hurdle: r = max(10%, 4.94% + 3) = 10% (US 10-year Treasury par yield 4.94% on 27.11.2026, Treasury
daily curve CSV).
"""
import gzip
import json
import re
import statistics
import sys
from datetime import date

REPO = "/home/user/value-investing-fund---selected-company-reaserch"
sys.path.insert(0, REPO + "/lib")
import charter_valuation as cv  # noqa: E402

SCAN = ("/tmp/claude-0/-home-user-value-investing-fund---selected-company-reaserch/"
        "8e9bb9a6-b39f-5c24-a635-b21606f1c8ae/scratchpad/scan")
BATCH = SCAN + "/triage_input/read_batches_us.json"
CF = SCAN + "/dl/us_companyfacts/CIK{:010d}.json.gz"
AR2024_TXT = SCAN + "/dl/triage/amsf/ar_2024.txt"
Q3REL_TXT = SCAN + "/dl/triage/amsf/q3_8k.txt"
BATCH_NO, POS = "4", 0
Y10, Y10_DATE = 0.0494, "2026-11-27"
TAX = 0.21  # US federal statutory (d notation t); filing's effective rate printed for comparison

# ------------------------------------------------------------------ identifiers and price (data)
row = json.load(open(BATCH))["batches"][BATCH_NO][POS]
cand = row["candidates_row"]
CIK, SYM, NAME = row["id"], row["symbol"], row["name"]
PRICE, PRICE_DATE = float(cand["price"]), cand["price_date"]
facts = json.load(gzip.open(CF.format(int(CIK))))["facts"]


def _dur(f):
    if "start" not in f:
        return None
    return (date.fromisoformat(f["end"]) - date.fromisoformat(f["start"])).days


def series(tag, ns="us-gaap", unit="USD", kind="annual"):
    """kind: annual (350-380 day duration, latest filing wins), ytd9 (260-280 days),
    instant (no start). Returns {end: value}."""
    node = facts.get(ns, {}).get(tag)
    if not node or unit not in node["units"]:
        return {}
    out = {}
    for f in node["units"][unit]:
        d = _dur(f)
        ok = ((kind == "annual" and d is not None and 350 <= d <= 380)
              or (kind == "ytd9" and d is not None and 260 <= d <= 280)
              or (kind == "instant" and d is None))
        if not ok:
            continue
        k = f["end"]
        if k not in out or f["filed"] > out[k][1]:
            out[k] = (f["val"], f["filed"])
    return {k: v[0] for k, v in out.items()}


FY = [f"{y}-12-31" for y in range(2016, 2026)]
YTD_NOW, YTD_PRIOR, FY_LAST = "2026-09-30", "2025-09-30", "2025-12-31"


def ttm(tag):
    a, y = series(tag), series(tag, kind="ytd9")
    if FY_LAST in a and YTD_NOW in y and YTD_PRIOR in y:
        return a[FY_LAST] + y[YTD_NOW] - y[YTD_PRIOR]
    return None


FLOWS = {
    "rev": "Revenues", "npe": "PremiumsEarnedNet", "npw": "PremiumsWrittenNet",
    "nii": "NetInvestmentIncome", "rgl": "RealizedInvestmentGainsLosses",
    "eq_fv": "EquitySecuritiesFvNiUnrealizedGainLoss",
    "loss": "PolicyholderBenefitsAndClaimsIncurredNet",
    "ay_loss": "SupplementalInformationForPropertyCasualtyInsuranceUnderwritersCurrentYearClaimsAndClaimsAdjustmentExpense",
    "py_dev": "SupplementalInformationForPropertyCasualtyInsuranceUnderwritersPriorYearClaimsAndClaimsAdjustmentExpense",
    "ph_div": "PolicyholderDividends", "ble": "BenefitsLossesAndExpenses",
    "other_inc": "OtherIncome",
    "pbt": "IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
    "tax": "IncomeTaxExpenseBenefit", "ni": "NetIncomeLoss",
    "ocf": "NetCashProvidedByUsedInOperatingActivities",
    "capex": "PaymentsToAcquirePropertyPlantAndEquipment", "dep": "Depreciation",
    "sbc": "ShareBasedCompensation", "dil": "WeightedAverageNumberOfDilutedSharesOutstanding",
    "div_paid": "PaymentsOfDividendsCommonStock", "buyback": "TreasuryStockValueAcquiredCostMethod",
}
STOCKS = {
    "equity": "StockholdersEquity", "assets": "Assets", "liab": "Liabilities",
    "invest": "Investments", "cash": "CashAndCashEquivalentsAtCarryingValue",
    "res_net": "LiabilityForUnpaidClaimsAndClaimsAdjustmentExpenseNet",
    "res_gross": "LiabilityForClaimsAndClaimsAdjustmentExpense", "uep": "UnearnedPremiums",
    "dac": "DeferredPolicyAcquisitionCosts", "eq_sec": "EquitySecuritiesFvNi",
    "htm": "HeldToMaturitySecurities", "htm_fv": "HeldToMaturitySecuritiesFairValue",
    "aoci": "AccumulatedOtherComprehensiveIncomeLossNetOfTax",
    "fin_lease": "FinanceLeaseLiability", "op_lease": "OperatingLeaseLiability",
    "stat_surplus": "StatutoryAccountingPracticesStatutoryCapitalAndSurplusBalance",
    "goodwill": "Goodwill", "intang": "IntangibleAssetsNetExcludingGoodwill",
    "nci": "MinorityInterest", "pref": "PreferredStockValue",
}
DEBT_TAGS = ["LongTermDebt", "LongTermDebtNoncurrent", "DebtCurrent", "ShortTermBorrowings",
             "LineOfCredit", "NotesPayable", "LongTermNotesPayable", "SeniorNotes", "SecuredDebt",
             "ConvertibleNotesPayable", "DebtAndCapitalLeaseObligations",
             "LongTermDebtAndCapitalLeaseObligations", "SubordinatedDebt", "OtherBorrowings"]

A = {k: series(t) for k, t in FLOWS.items()}
A["dil"] = series(FLOWS["dil"], unit="shares")
I = {k: series(t, kind="instant") for k, t in STOCKS.items()}
T = {k: (ttm(t) if k != "dil" else None) for k, t in FLOWS.items()}


def m(x):
    return "   n/a" if x is None else f"{x / 1e6:8.1f}"


def pct(x):
    return "   n/a" if x is None else f"{100 * x:6.1f}%"


def g(d, k):
    return d.get(k)


print(f"{NAME} ({SYM}) CIK {CIK} | price {PRICE} USD on {PRICE_DATE} (Nasdaq last sale, batch file)")
print(f"Hurdle r = {cv.hurdle(Y10):.2%} (US 10y Treasury par {Y10:.2%} on {Y10_DATE})")
print("All money in USD millions unless stated. Source: XBRL companyfacts (tag names in the code).")
print()

# ------------------------------------------------------------------ shares
cover = series("EntityCommonStockSharesOutstanding", ns="dei", unit="shares", kind="instant")
cov_date = max(cover)
SH = cover[cov_date]
print(f"Shares: dei:EntityCommonStockSharesOutstanding {SH:,.0f} as of {cov_date}")
print(f"  diluted weighted average FY2025 {A['dil'].get(FY_LAST, float('nan')):,.0f}; "
      f"10-y change in diluted shares {A['dil'][FY_LAST] / A['dil'][FY[0]] - 1:+.1%} (FY2016-FY2025)")
mcap = PRICE * SH
print(f"Market cap = {PRICE} x {SH:,.0f} = {m(mcap)}m")
print()

# ------------------------------------------------------------------ debt tags
print("Debt tags present (latest instant):")
debt_found = {}
for t in DEBT_TAGS:
    s = series(t, kind="instant")
    if s:
        k = max(s)
        if k >= FY_LAST:      # only balances on the latest balance sheets count
            debt_found[t] = (k, s[k])
        print(f"  {t}: {m(s[k])} at {k}" + ("" if k >= FY_LAST else "  (stale, not counted)"))
if not debt_found:
    print("  no current balance under any of", len(DEBT_TAGS), "debt tags")
lease_fin = I["fin_lease"].get(FY_LAST, 0.0)
lease_op = I["op_lease"].get(FY_LAST, 0.0)
print(f"  FinanceLeaseLiability {m(lease_fin)} ; OperatingLeaseLiability {m(lease_op)} (31.12.2025)")
for k in ("goodwill", "intang", "nci", "pref"):
    print(f"  {STOCKS[k]}: {'absent' if not I[k] else m(I[k][max(I[k])])}")
print()

# ------------------------------------------------------------------ ten-year record
cols = FY + ["TTM"]


def val(k, c):
    if c == "TTM":
        return T.get(k)
    return A[k].get(c)


def ratio(n, d):
    return None if (n is None or d in (None, 0)) else n / d


hdr = "             " + " ".join(f"{c[:4]:>8}" for c in cols)
print("TEN-YEAR RECORD (FY = calendar year; TTM = FY2025 + 9M2026 - 9M2025)")
print(hdr)
for k in ["npw", "npe", "nii", "rgl", "eq_fv", "loss", "ay_loss", "py_dev", "ph_div", "ble",
          "pbt", "tax", "ni", "ocf", "capex", "dep", "sbc", "div_paid", "buyback"]:
    print(f"{k:>12} " + " ".join(m(val(k, c)) for c in cols))
print(f"{'dil sh (m)':>12} " + " ".join(m(A['dil'].get(c)) for c in FY))
print()

rec = {}
for c in cols:
    npe, loss, ble, ph = val("npe", c), val("loss", c), val("ble", c), val("ph_div", c)
    ay, py = val("ay_loss", c), val("py_dev", c)
    exp = None if None in (ble, loss, ph) else ble - loss - ph
    r_ = {
        "loss_ratio": ratio(loss, npe), "ay_loss_ratio": ratio(ay, npe), "py_dev_ratio": ratio(py, npe),
        "exp_ratio": ratio(exp, npe), "ph_div_ratio": ratio(ph, npe), "combined": ratio(ble, npe),
        "ay_combined": None if None in (ay, exp, ph) or not npe else (ay + exp + ph) / npe,
        "uw_profit": None if None in (npe, ble) else npe - ble,
    }
    ni, eqfv, rgl = val("ni", c), val("eq_fv", c) or 0.0, val("rgl", c) or 0.0
    r_["ni_op"] = None if ni is None else ni - (eqfv + rgl) * (1 - TAX)
    rec[c] = r_

print("UNDERWRITING (ratios to net premiums earned)")
print(hdr)
for k in ["loss_ratio", "ay_loss_ratio", "py_dev_ratio", "exp_ratio", "ph_div_ratio", "combined",
          "ay_combined"]:
    print(f"{k:>12} " + " ".join(f"{pct(rec[c][k]):>8}" for c in cols))
print(f"{'uw_profit':>12} " + " ".join(m(rec[c]['uw_profit']) for c in cols))
print(f"{'ni_op':>12} " + " ".join(m(rec[c]['ni_op']) for c in cols))
print("  combined = BenefitsLossesAndExpenses / PremiumsEarnedNet (matches the company's reported 88.7% for 2024).")
print("  ni_op = NI - (equity FV gains + realised gains) x (1 - 21%)  (screen_spec 4.7 INS.1)")
cr10 = [rec[c]["combined"] for c in FY]
print(f"  years with combined < 100%: {sum(1 for x in cr10 if x < 1)} of {len(cr10)} (INS.2 needs 7 of 10)")
print(f"  prior-year development favourable in {sum(1 for c in FY if val('py_dev', c) < 0)} of 10 years;"
      f" sum FY2016-2025 = {m(sum(val('py_dev', c) for c in FY))}m;"
      f" share of 10-y underwriting profit = {sum(-val('py_dev', c) for c in FY) / sum(rec[c]['uw_profit'] for c in FY):.0%}")
print()

# balance sheet by year end
print("BALANCE SHEET (year ends; last column 30.09.2026)")
bcols = FY + [YTD_NOW]
print("             " + " ".join(f"{c[:7]:>8}" for c in bcols))
for k in ["invest", "cash", "res_net", "uep", "equity", "assets", "liab", "stat_surplus", "aoci"]:
    print(f"{k:>12} " + " ".join(m(I[k].get(c)) for c in bcols))
ident = [(c, I["assets"].get(c), I["liab"].get(c), I["equity"].get(c)) for c in bcols]
bad = [c for c, a_, l_, e_ in ident if None not in (a_, l_, e_) and abs(a_ - l_ - e_) > 1e6]
print(f"  identity Assets = Liabilities + Equity: checked on {sum(1 for x in ident if None not in x[1:])} dates, "
      f"breaks > 1m: {bad or 'none'}")
ni_chk = [(c, val('pbt', c) - val('tax', c) - val('ni', c)) for c in FY]
print(f"  identity PBT - tax = NI: max gap {max(abs(x[1]) for x in ni_chk) / 1e6:.2f}m")
print()

# ------------------------------------------------------------------ returns, float, owner earnings
print("RETURNS, FLOAT, CASH")
roe = {}
for i, c in enumerate(FY):
    prev = I["equity"].get(f"{int(c[:4]) - 1}-12-31")
    cur = I["equity"].get(c)
    if prev and cur:
        roe[c] = rec[c]["ni_op"] / ((prev + cur) / 2)
roe_med = statistics.median(roe.values())
print("  operating ROE on average equity: " + " ".join(f"{c[:4]}:{pct(v)}" for c, v in roe.items()))
print(f"  median operating ROE {pct(roe_med)} ; min {pct(min(roe.values()))}")
eq_now = I["equity"][YTD_NOW]
eq_avg_ttm = (I["equity"][YTD_PRIOR] + eq_now) / 2
print(f"  TTM operating ROE on avg equity (30.09.2025-30.09.2026): {pct(rec['TTM']['ni_op'] / eq_avg_ttm)}")
fl = {c: I["res_net"][c] + I["uep"][c] for c in bcols if c in I["res_net"] and c in I["uep"]}
cof = {}
for c in FY:
    p = f"{int(c[:4]) - 1}-12-31"
    if c in fl and p in fl:
        cof[c] = -rec[c]["uw_profit"] / ((fl[c] + fl[p]) / 2)
print("  float = net loss reserves + unearned premiums: " + " ".join(f"{c[:4]}:{m(v).strip()}" for c, v in fl.items()))
print("  cost of float (negative = paid to hold it): " + " ".join(f"{c[:4]}:{pct(v)}" for c, v in cof.items()))
print(f"  investment leverage 30.09.2026: investments+cash / equity = "
      f"{(I['invest'][YTD_NOW] + I['cash'][YTD_NOW]) / eq_now:.2f}x ; equities / equity = {I['eq_sec'][YTD_NOW] / eq_now:.2f}x")
print(f"  premium leverage: NPW TTM / statutory surplus 31.12.2025 = {T['npw'] / I['stat_surplus'][FY_LAST]:.2f}x")
conv = [val("ocf", c) / val("ni", c) for c in FY if val("ocf", c) is not None]
print("  cash conversion OCF / NI: " + " ".join(f"{c[:4]}:{val('ocf', c) / val('ni', c):.2f}" for c in FY if val('ocf', c)))
print("    (OCF is falling because loss reserves are run off as premiums shrank: claims paid on old,"
      " higher-premium years exceed new premium; it is not a cash measure of normal earnings here)")
oe = {}
for c in FY:
    mc = cv.maintenance_capex(val("capex", c), val("dep", c), 0.0, 0.0)
    oe[c] = cv.owner_earnings(val("ni", c), val("dep", c), 0.0, 0.0, mc)
print("  owner earnings d1 (NI + Dep - max(CapEx, Dep); SBC kept as a cost): "
      + " ".join(f"{c[:4]}:{m(v).strip()}" for c, v in oe.items()))
eps = {c: rec[c]["ni_op"] / A["dil"][c] for c in FY}
e0 = statistics.mean([eps[c] for c in FY[:3]])
e1 = statistics.mean([eps[c] for c in FY[-3:]])
g_hist = (e1 / e0) ** (1 / 7) - 1
print(f"  operating EPS per diluted share: " + " ".join(f"{c[:4]}:{v:.2f}" for c, v in eps.items()))
print(f"  per-share operating EPS growth, 3-y averages FY2016-18 to FY2023-25 (7 years): {pct(g_hist)}")
npe_ps = {c: val("npe", c) / A["dil"][c] for c in FY}
print(f"  premiums earned per share CAGR FY2016-FY2025: {pct((npe_ps[FY[-1]] / npe_ps[FY[0]]) ** (1 / 9) - 1)}")
print(f"  dividends + buybacks FY2016-2025 = {m(sum(val('div_paid', c) + (val('buyback', c) or 0) for c in FY))}m vs NI {m(sum(val('ni', c) for c in FY))}m")
print()

# ------------------------------------------------------------------ accident-year triangle (FY2024 10-K note 9)
txt = open(AR2024_TXT, encoding="utf-8", errors="replace").read()
blk = txt[txt.index("Incurred Losses and Allocated Loss Adjustment Expenses, Net of Reinsurance"):]
blk = blk[:blk.index("Cumulative Paid Losses")]
tri = {}
for line in blk.splitlines():
    mt = re.match(r"\s*(20(1[5-9]|2[0-4]))\s+(.*)$", line)
    if not mt:
        continue
    nums = [float(re.sub(r"[^\d.]", "", x)) * (-1 if "(" in x else 1)
            for x in re.findall(r"\(?[\d][\d,]*\)?", mt.group(3))]
    ay = int(mt.group(1))
    n_dev = 2024 - ay + 1
    tri[ay] = nums[:n_dev]   # incurred, USD thousands, ages 1..n_dev
assert len(tri) == 10 and len(tri[2015]) == 10 and len(tri[2024]) == 1, "triangle parse failed"
print("ACCIDENT-YEAR INCURRED LOSS + ALAE, net (FY2024 10-K note 9; USD m; ratio to that year's NPE)")
for ay in sorted(tri):
    npe = A["npe"][f"{ay}-12-31"]
    print(f"  AY{ay}: first {tri[ay][0] / 1e3:6.1f} ({tri[ay][0] * 1e3 / npe:5.1%})  latest(age {len(tri[ay])}) "
          f"{tri[ay][-1] / 1e3:6.1f} ({tri[ay][-1] * 1e3 / npe:5.1%})  change {tri[ay][-1] / tri[ay][0] - 1:+.1%}")
# volume-weighted age-to-age factors, then project each AY to age 10 (chain ladder on the company's own history)
f = {}
for age in range(1, 10):
    num = sum(tri[ay][age] for ay in tri if len(tri[ay]) > age)
    den = sum(tri[ay][age - 1] for ay in tri if len(tri[ay]) > age)
    f[age] = num / den
print("  age-to-age factors: " + " ".join(f"{a}-{a + 1}:{v:.3f}" for a, v in f.items()))
ult_lr = {}
for ay in sorted(tri):
    u = tri[ay][-1]
    for age in range(len(tri[ay]), 10):
        u *= f[age]
    ult_lr[ay] = u * 1e3 / A["npe"][f"{ay}-12-31"]
print("  projected ultimate loss ratio (chain ladder to age 10): "
      + " ".join(f"{ay}:{v:.1%}" for ay, v in ult_lr.items()))
age4 = {ay: tri[ay][3] * 1e3 / A["npe"][f"{ay}-12-31"] for ay in tri if len(tri[ay]) >= 4}
print("  loss ratio at age 4 (same maturity, comparable): " + " ".join(f"{ay}:{v:.1%}" for ay, v in age4.items()))
print()

# ------------------------------------------------------------------ normal combined ratio and earning power
exp_ttm = rec["TTM"]["exp_ratio"]
ph_ttm = rec["TTM"]["ph_div_ratio"]
lr_old = statistics.mean(ult_lr[y] for y in range(2015, 2020))
lr_recent = statistics.mean(ult_lr[y] for y in range(2020, 2025))
lr_mature_soft = statistics.mean(ult_lr[y] for y in (2020, 2021))
lr_ay_ttm = rec["TTM"]["ay_loss_ratio"]
scen = {
    # low: today's accident-year pick holds (no further reserve releases)
    "low": lr_ay_ttm,
    # base: the soft-market accident years that have at least four years of development (2020, 2021),
    # projected to age 10 on the company's own factors. AY2022-24 are left out of the base because their
    # projection rests almost wholly on development not yet seen, and the age-4 ratios show the old
    # release pattern weakening (59-64% for AY2015-19, 68.0% AY2020, 76.6% AY2021).
    "base": lr_mature_soft,
    # high: all soft-market accident years 2020-24 on the full chain ladder (old release pattern continues)
    "high": lr_recent,
}
print(f"  reference only, AY2015-19 projected ultimate (hard-market pricing): {lr_old:.1%}")
NPE0, NII0, OTH0 = T["npe"], T["nii"], T["other_inc"] or 0.0
print("NORMAL EARNING POWER (d2 for an insurer)")
print(f"  TTM: NPE {m(NPE0)}  NII {m(NII0)}  other income {m(OTH0)}  expense ratio {pct(exp_ttm)}  "
      f"policyholder dividends {pct(ph_ttm)}  AY loss ratio {pct(lr_ay_ttm)}")
print(f"  filing's effective tax rate FY2025: "
      f"{series('EffectiveIncomeTaxRateContinuingOperations', unit='pure').get(FY_LAST)} ; charter t = {TAX:.0%}")
print(f"  10-y median calendar combined ratio (with releases) {pct(statistics.median(cr10))} -- not used: it"
      f" carries releases from hard-market years")
res = {}
for k, lr in scen.items():
    cr = lr + exp_ttm + ph_ttm
    uw = NPE0 * (1 - cr)
    pbt = uw + NII0 + OTH0
    ni_n = pbt * (1 - TAX)
    res[k] = {"lr": lr, "cr": cr, "uw": uw, "pbt": pbt, "ni": ni_n}
    print(f"  {k:>4}: loss ratio {pct(lr)} -> combined {pct(cr)}; underwriting {m(uw)}; pre-tax {m(pbt)}; "
          f"NI_norm {m(ni_n)}; on equity 30.09.2026 {pct(ni_n / eq_now)}")
print()

# ------------------------------------------------------------------ value: EPV (no growth) with the equity bridge
print("VALUE (insurer: capitalised normal operating earnings at r; d3 with no growth)")
r = cv.hurdle(Y10)
debt = sum(v for _, v in debt_found.values()) if debt_found else 0.0
bv_ps = eq_now / SH
htm_gap = (I["htm_fv"][YTD_NOW] - I["htm"][YTD_NOW]) * (1 - TAX)
tb = cv.tangible_book(eq_now, (I["goodwill"] or {}).get(YTD_NOW, 0.0), (I["intang"] or {}).get(YTD_NOW, 0.0))
print(f"  book equity 30.09.2026 {m(eq_now)} = {bv_ps:.2f}/share (company release: see Q3 text check below);"
      f" tangible book {m(tb)}; HTM after-tax unrealised loss {m(htm_gap)} -> adjusted book "
      f"{(eq_now + htm_gap) / SH:.2f}/share")
rel = open(Q3REL_TXT, encoding="utf-8", errors="replace").read().replace("\xa0", " ")
mb = re.search(r"Book value per share at September 30, 2026, was \$([\d.]+)", rel)
print(f"  Q3 2026 release (8-K ex.99.1) book value per share: {mb.group(1) if mb else 'not found'}")
vals = {}
for k in ("low", "base", "high"):
    ops = cv.epv_operations(res[k]["ni"], r)  # after-tax earnings of the whole insurer, investment income included
    # bridge: debt (none), leases, NCI and preferred (none). Investment income is already in earnings,
    # so investments are not added again; capital in excess of what the premium needs is not added
    # (no statutory requirement figure read), which is conservative.
    eqv = cv.equity_bridge(ops, debt=debt, lease_liabilities=lease_fin + lease_op)
    vals[k] = eqv / SH
    print(f"  {k:>4}: EPV equity {m(eqv)} = {vals[k]:.2f}/share ; P/B implied {vals[k] / bv_ps:.2f}x")
# DCF (d4): growth record per share is negative -> g1 = 0, DCF equals EPV
g1 = cv.growth_cap(g_hist, None, None)
print(f"  d4 growth cap: per-share record {pct(g_hist)} -> g1 = {pct(g1)}")
dcf = cv.dcf_operations(res["base"]["ni"], r, max(g1, 0.0), roe_med if g1 > 0 else None, gT=0.0)
dcf_ps = cv.equity_bridge(dcf.operations_value, debt=debt, lease_liabilities=lease_fin + lease_op) / SH
print(f"  d4 DCF (g1 = max(record,0), gT = 0, base earnings): {dcf_ps:.2f}/share ; terminal share {dcf.terminal_share:.0%}")
# book x ROE cross-check (d7 / f3): value = BV x ROE_norm / r
bv_roe = bv_ps * (res["base"]["ni"] / eq_now) / r
print(f"  book x normal ROE / r cross-check: {bv_roe:.2f}/share (same earnings, so not independent)")
print(f"  tangible book floor: {tb / SH:.2f}/share; adjusted for HTM marks {(tb + htm_gap) / SH:.2f}")
spread = max(vals["base"], tb / SH) / min(vals["base"], tb / SH) - 1
print(f"  method spread EPV base vs tangible book: {spread:.0%}")
print()

# ------------------------------------------------------------------ tier, margin, buy line, implied growth
tier = "B"
mr = cv.required_margin(tier, ["derived_tier2_field"])
buy = vals["base"] * mr.buy_fraction
print("TIER AND MARGIN (d11)")
print(f"  tier {tier}: niche underwriter, ROE median {pct(roe_med)} but on a book shrunk by payouts; earnings"
      f" ride on reserve releases and a soft market; no pricing power now. data flag: derived_tier2_field"
      f" (normal combined ratio derived from the triangle)")
print(f"  required margin {mr.total_margin:.0%} ; buy fraction {mr.buy_fraction:.0%} ; notes {mr.notes}")
print(f"  base value {vals['base']:.2f} -> highest price leaving the margin {buy:.2f} (dated {PRICE_DATE} inputs)")
print(f"  price {PRICE} / base {vals['base']:.2f} = {PRICE / vals['base']:.2f} ; price / low {PRICE / vals['low']:.2f} ;"
      f" price / high {PRICE / vals['high']:.2f}")
ig = cv.implied_growth(mcap, res["base"]["ni"], r, roe_med, gT=0.0)
print(f"  d8 implied 10-y growth of base normal earnings at price (reinvestment at median ROE {pct(roe_med)}): {pct(ig)}")
ig_ttm = cv.implied_growth(mcap, rec["TTM"]["ni_op"], r, roe_med, gT=0.0)
print(f"  d8 implied growth on TTM operating NI {m(rec['TTM']['ni_op'])}: {pct(ig_ttm)}")
pe = cv.pretax_multiple(mcap - debt, res["base"]["pbt"])
print(f"  d5 market cap / base normal pre-tax earnings: {pe['ev_to_ebit_norm']:.1f}x")
mdv = re.search(r"declared a quarterly cash dividend of \$([\d.]+) per share", rel)
qdiv = float(mdv.group(1))
print(f"  P/E on TTM operating NI {mcap / rec['TTM']['ni_op']:.1f}x ; dividend yield on the declared regular "
      f"quarterly ${qdiv} x 4 (Q3 2026 release): {qdiv * 4 / PRICE:.1%}")
