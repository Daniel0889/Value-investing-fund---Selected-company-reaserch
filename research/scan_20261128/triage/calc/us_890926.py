"""Triage read (30-minute + 2-hour step), scan of 28.11.2026: RADIAN GROUP INC (RDN), CIK 890926.

Run from the repository root:  python3 -I research/scan_20261128/triage/calc/us_890926.py
Printout saved beside this file as us_890926.txt.

Route: insurer (framework f3; screen_spec 4.7). Since 02.02.2026 Radian is two insurers: Mortgage
(Radian Guaranty, US private mortgage insurance, the whole ten-year record) and Specialty (Inigo, a
Lloyd's specialty insurer and reinsurer; the purchase price was not read from a filing in this
triage). Value is a sum of the parts on
normal adjusted pre-tax operating earnings, less the corporate run-rate (holding-company interest and
costs), taxed and capitalised at the hurdle with no growth (d3). The earnings are after interest, so
the capitalised figure is equity value directly (no second debt deduction). Cross-checks: tangible
book x normal ROE (d7/f3), the d8 reverse DCF and the d5 multiple.

Sources (read by this script, none typed by hand):
  * XBRL companyfacts, data.sec.gov, CIK0000890926 (scan dl/us_companyfacts). Tag names in the code.
  * Q3 2026 earnings release and financial supplement, 8-K of 05.11.2026 (accession
    0001193125-26-448639), read through last10k.com and converted to text: segment tables
    (Exhibit E), Inigo pre-acquisition results (Exhibit J), book value per share, PMIERs excess,
    holding-company liquidity. Parsed below by anchor text.
  * Batch file of the scan: price 37.12 on 27.11.2026 (Nasdaq last sale) and identifiers.
Hurdle: r = max(10%, 4.94% + 3) = 10% (US 10-year Treasury par yield 4.94% on 27.11.2026).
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
Q3_TXT = SCAN + "/dl/triage/rdn/q3_clean.txt"
BATCH_NO, POS = "4", 1
Y10, Y10_DATE = 0.0494, "2026-11-27"
TAX = 0.21  # US statutory (charter t); Inigo's UK profits are taxed at 25%, so this flatters Specialty slightly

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


def m(x):
    return "    n/a" if x is None else f"{x / 1e6:8.1f}"


def pct(x):
    return "   n/a" if x is None else f"{100 * x:6.1f}%"


FLOWS = {
    "rev": "Revenues", "npe": "PremiumsEarnedNet", "nii": "NetInvestmentIncome",
    "inv_gl": "GainLossOnInvestments", "loss": "PolicyholderBenefitsAndClaimsIncurredNet",
    "opex": "OtherCostAndExpenseOperating", "int": "InterestExpense",
    "pbt": "IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
    "tax": "IncomeTaxExpenseBenefit", "ni_cont": "IncomeLossFromContinuingOperations",
    "ni_disc": "IncomeLossFromDiscontinuedOperationsNetOfTax", "ni": "NetIncomeLoss",
    "ocf": "NetCashProvidedByUsedInOperatingActivities", "sbc": "AllocatedShareBasedCompensationExpense",
    "capex": "PaymentsToAcquireProductiveAssets", "dda": "DepreciationDepletionAndAmortization",
    "buyback": "PaymentsForRepurchaseOfCommonStock", "div": "PaymentsOfDividendsCommonStock",
}
A = {k: series(t) for k, t in FLOWS.items()}
A["dil"] = series("WeightedAverageNumberOfDilutedSharesOutstanding", unit="shares")
A_npe_all = series("PremiumsEarnedNet")
T = {k: ttm(t) for k, t in FLOWS.items()}
STOCKS = {"equity": "StockholdersEquity", "assets": "Assets", "liab": "Liabilities",
          "invest": "Investments", "cash": "CashAndCashEquivalentsAtCarryingValue",
          "intang": "IntangibleAssetsNetIncludingGoodwill", "aoci": "AccumulatedOtherComprehensiveIncomeLossNetOfTax",
          "res": "LiabilityForClaimsAndClaimsAdjustmentExpense", "uep": "UnearnedPremiums",
          "op_lease": "OperatingLeaseLiability", "stat": "StatutoryAccountingPracticesStatutoryCapitalAndSurplusBalance",
          "stat_req": "StatutoryAccountingPracticesStatutoryCapitalAndSurplusRequired",
          "nci": "MinorityInterest", "pref": "PreferredStockValue"}
I = {k: series(t, kind="instant") for k, t in STOCKS.items()}

print(f"{NAME} ({SYM}) CIK {CIK} | price {PRICE} USD on {PRICE_DATE} (Nasdaq last sale, batch file)")
r = cv.hurdle(Y10)
print(f"Hurdle r = {r:.2%} (US 10y Treasury par {Y10:.2%} on {Y10_DATE}). USD millions unless stated.")
print()

# ------------------------------------------------------------------ shares and debt
cover = series("EntityCommonStockSharesOutstanding", ns="dei", unit="shares", kind="instant")
cov_date = max(cover)
SH = cover[cov_date]
mcap = PRICE * SH
print(f"Shares: dei:EntityCommonStockSharesOutstanding {SH:,.0f} as of {cov_date}; market cap {m(mcap)}m")
print(f"  diluted weighted average FY2016 {A['dil'][FY[0]]:,.0f} -> FY2025 {A['dil'][FY_LAST]:,.0f} "
      f"({A['dil'][FY_LAST] / A['dil'][FY[0]] - 1:+.1%})")
DEBT_TAGS = ["LongTermDebt", "SeniorNotes", "ShortTermBorrowings", "SecuredDebtRepurchaseAgreements",
             "LongTermDebtNoncurrent", "DebtCurrent", "NotesPayable", "LongTermNotesPayable",
             "ConvertibleNotesPayable", "DebtAndCapitalLeaseObligations", "LineOfCredit",
             "FederalHomeLoanBankAdvances", "AdvancesFromFederalHomeLoanBanks", "SecuredDebt",
             "OtherBorrowings", "SubordinatedDebt"]
print("Debt tags (latest instant):")
latest = {}
for t in DEBT_TAGS:
    s = series(t, kind="instant")
    if s:
        k = max(s)
        latest[t] = (k, s[k])
        print(f"  {t}: {m(s[k])} at {k}")
# At 30.09.2026 the record carries LongTermDebt and ShortTermBorrowings; SeniorNotes stops at 31.12.2025,
# where it is a part of LongTermDebt (1067.9 of 1075.8), so it is not added (no double count).
debt_now = sum(v for t, (k, v) in latest.items() if k == YTD_NOW and t in ("LongTermDebt", "ShortTermBorrowings"))
repo_now = latest.get("SecuredDebtRepurchaseAgreements", (None, 0))[1] if latest.get("SecuredDebtRepurchaseAgreements", ("", 0))[0] >= YTD_NOW else 0
print(f"  debt counted at 30.09.2026 = LongTermDebt + ShortTermBorrowings = {m(debt_now)}m"
      f" (repo agreements counted {m(repo_now)}); operating leases {m(I['op_lease'].get(YTD_NOW))}")
print(f"  NCI: {'absent' if not I['nci'] else I['nci']}; preferred: {'absent' if not I['pref'] else I['pref']}")
print()

# ------------------------------------------------------------------ ten-year record
cols = FY + ["TTM"]


def v(k, c):
    return T.get(k) if c == "TTM" else A[k].get(c)


print("TEN-YEAR RECORD (as last reported; FY2023-25 restated to continuing operations; TTM mixes in"
      " Inigo from 02.02.2026)")
print("             " + " ".join(f"{c[:4]:>8}" for c in cols))
for k in ["rev", "npe", "nii", "inv_gl", "loss", "opex", "int", "pbt", "tax", "ni_cont", "ni_disc", "ni",
          "ocf", "sbc", "capex", "buyback", "div"]:
    print(f"{k:>12} " + " ".join(m(v(k, c)) for c in cols))
print(f"{'dil sh (m)':>12} " + " ".join(m(A['dil'].get(c)) for c in FY))
lr = {c: v("loss", c) / v("npe", c) for c in cols if v("loss", c) is not None and v("npe", c)}
print(f"{'loss ratio':>12} " + " ".join(f"{pct(lr.get(c)):>8}" for c in cols))
print("  FY2016 losses not tagged under PolicyholderBenefitsAndClaimsIncurredNet: 9 years of loss ratio")
eqs = {c: I["equity"].get(c) for c in FY}
print(f"{'equity':>12} " + " ".join(m(eqs[c]) for c in FY) + f" {m(I['equity'][YTD_NOW])}")
ni_op = {c: v("ni_cont", c) - (v("inv_gl", c) or 0) * (1 - TAX) for c in cols}
print(f"{'ni_op':>12} " + " ".join(m(ni_op[c]) for c in cols))
print("  ni_op = income from continuing operations - investment gains x (1 - 21%) (INS.1)")
roe = {}
for c in FY:
    p = f"{int(c[:4]) - 1}-12-31"
    if I["equity"].get(p) and I["equity"].get(c):
        roe[c] = ni_op[c] / ((I["equity"][p] + I["equity"][c]) / 2)
print("  operating ROE: " + " ".join(f"{c[:4]}:{pct(x)}" for c, x in roe.items()))
roe_med = statistics.median(roe.values())
print(f"  median {pct(roe_med)} ; min {pct(min(roe.values()))}")
eps = {c: ni_op[c] / A["dil"][c] for c in FY}
print("  operating EPS: " + " ".join(f"{c[:4]}:{x:.2f}" for c, x in eps.items()))
g_hist = (statistics.mean([eps[c] for c in FY[-3:]]) / statistics.mean([eps[c] for c in FY[:3]])) ** (1 / 7) - 1
print(f"  per-share operating EPS growth, 3-y averages (7 years): {pct(g_hist)}")
print(f"  OCF / NI: " + " ".join(f"{c[:4]}:{v('ocf', c) / v('ni', c):.2f}" for c in FY))
print(f"  buybacks + dividends FY2016-25 {m(sum((v('buyback', c) or 0) + (v('div', c) or 0) for c in FY))}m vs NI {m(sum(v('ni', c) for c in FY))}m")
idb = [c for c in FY + [YTD_NOW] if None not in (I["assets"].get(c), I["liab"].get(c), I["equity"].get(c))
       and abs(I["assets"][c] - I["liab"][c] - I["equity"][c]) > 1e6]
print(f"  identity Assets = Liabilities + Equity: breaks > 1m on {idb or 'no date'}")
print()

# ------------------------------------------------------------------ segment record from the Q3 2026 supplement
flat = re.sub(r"\s+", " ", open(Q3_TXT, encoding="utf-8", errors="replace").read().replace("\xa0", " ").replace(" | ", " "))


def nums_after(block, label, n):
    i = block.index(label) + len(label)
    toks = re.findall(r"\(?-?[\d,]+(?:\.\d+)?\s?\)?|N/A|—", block[i:i + 400])
    out = []
    for t in toks[:n]:
        if t in ("N/A", "—"):
            out.append(None)
        else:
            neg = "(" in t
            out.append(float(re.sub(r"[^\d.]", "", t)) * (-1 if neg else 1) * 1e3)  # thousands -> USD
    return out


def block_after(anchor, length=2500):
    i = flat.index(anchor)
    return flat[i:i + length]


mi = block_after("Mortgage 2026 2025 (In thousands) Qtr 3 Qtr 2 Qtr 1 Qtr 4 Qtr 3 Net premiums written")
sp = block_after("Specialty 2026 2025 (1) (In thousands) Qtr 3 Qtr 2 Qtr 1 (2) Qtr 4 Qtr 3 Net premiums written")
co = block_after("Corporate 2026 2025 (In thousands) Qtr 3 Qtr 2 Qtr 1 Qtr 4 Qtr 3 Net investment income")
ij = block_after("Specialty 2026 2025 (In thousands) Qtr 1 Qtr 4 Qtr 3 Qtr 2 Qtr 1 Net premiums written")
Q = ["Q3-26", "Q2-26", "Q1-26", "Q4-25", "Q3-25"]
MI = {k: nums_after(mi, k, 5) for k in ["Net premiums earned", "Net investment income (1)", "Other income",
                                         "Provision for losses", "Amortization of deferred policy acquisition costs",
                                         "Other operating expenses", "Interest expense", "Adjusted pretax operating income"]}
SP = {k: nums_after(sp, k, 3) for k in ["Net premiums earned", "Net investment income", "Provision for losses",
                                         "Adjusted pretax operating income"]}
CO = {k: nums_after(co, k, 5) for k in ["Net investment income", "Other operating expenses", "Interest expense (1)",
                                         "Adjusted pretax operating income (loss)"]}
IJ = {k: nums_after(ij, k, 5) for k in ["Net premiums earned", "Net investment income", "Provision for losses",
                                         "Adjusted pretax operating income"]}
QJ = ["Q1-26 (full)", "Q4-25", "Q3-25", "Q2-25", "Q1-25"]
print("SEGMENTS (Q3 2026 supplement, Exhibit E and J; USD m)")
for name, D, qs in (("Mortgage", MI, Q), ("Specialty since 02.02.2026", SP, Q[:3]), ("Corporate", CO, Q),
                    ("Inigo incl. pre-acquisition (Exhibit J)", IJ, QJ)):
    print(f"  {name}: " + " ".join(f"{q:>12}" for q in qs))
    for k, xs in D.items():
        print(f"    {k[:44]:>44} " + " ".join(m(x) for x in xs))
kr = block_after("Selected Key Segment Ratios", 1500)
mort_cur = [float(x) for x in re.findall(r"Mortgage Loss Ratio \(2\) Current period ([\d.]+) % ([\d.]+) % ([\d.]+) % ([\d.]+) % ([\d.]+) %", kr)[0]]
mort_ppd = [-float(x) for x in re.findall(r"Prior period development \(([\d.]+) \)% \(([\d.]+) \)% \(([\d.]+) \)% \(([\d.]+) \)% \(([\d.]+) \)%", kr)[0]]
spec_cr = [float(x) for x in re.findall(r"Specialty .*?Combined Ratio \(4\) ([\d.]+) % ([\d.]+) % ([\d.]+) %", kr)[0]]
print(f"  Mortgage current-period loss ratio (%): {mort_cur} ; prior-period development (%): {mort_ppd}")
print(f"  Specialty combined ratio Q3, Q2, Q1-26 (%): {spec_cr}")
print()

# ------------------------------------------------------------------ normal earning power, by part
# intercompany loan interest per quarter, from footnote (1) of Exhibit E
mic = re.search(r"each include \$(\d+) million related to interest on an intercompany loan", flat)
INTERCO = float(mic.group(1)) * 1e6
mi_npe = sum(MI["Net premiums earned"][:4])
mi_nii = sum(MI["Net investment income (1)"][:4]) - 3 * INTERCO          # 2026 quarters carry the loan interest
mi_oth = sum(MI["Other income"][:4])
mi_exp = sum(MI["Amortization of deferred policy acquisition costs"][:4]) + sum(MI["Other operating expenses"][:4]) + sum(MI["Interest expense"][:4])
mi_loss_ttm = sum(MI["Provision for losses"][:4])
mi_pbt_ttm = sum(MI["Adjusted pretax operating income"][:4]) - 3 * INTERCO
print("NORMAL EARNING POWER")
print(f"  Mortgage TTM: NPE {m(mi_npe)}, NII ex intercompany {m(mi_nii)}, other {m(mi_oth)}, expenses {m(mi_exp)}"
      f" (expense ratio {mi_exp / mi_npe:.1%}), losses {m(mi_loss_ttm)} ({mi_loss_ttm / mi_npe:.1%}), adjusted pre-tax ex intercompany {m(mi_pbt_ttm)}")
lr_hist = [lr[c] for c in FY if c in lr]
lr_mean = statistics.mean(lr_hist)
lr_cur = statistics.mean(mort_cur[:4]) / 100
print(f"  Mortgage loss ratio FY2017-25: mean {lr_mean:.1%}, median {statistics.median(lr_hist):.1%} (includes the COVID"
      f" provision of 2020 and the releases of 2022-24); current-period (new defaults) ratio, last 4 quarters {lr_cur:.1%}")
# Older record: the first-filed annual incurred losses FY2009-2013 sit under another tag; they show the
# mortgage-credit tail that the ten-year window (FY2016-25, a benign housing era) does not contain.
gfc_loss = {}
for f in facts["us-gaap"]["IncurredClaimsPropertyCasualtyAndLiability"]["units"]["USD"]:
    if "start" in f and 350 <= _dur(f) <= 380 and f["end"][5:] == "12-31":
        gfc_loss.setdefault(f["end"], f["val"])
gfc_lr = {k: gfc_loss[k] / A_npe_all[k] for k in sorted(gfc_loss) if k in A_npe_all}
print("  FY2009-13 loss ratio (IncurredClaimsPropertyCasualtyAndLiability / PremiumsEarnedNet): "
      + " ".join(f"{k[:4]}:{x:.0%}" for k, x in gfc_lr.items()))
lr_all = list(gfc_lr.values()) + lr_hist
lr_through = statistics.mean(lr_all)
print(f"  through-cycle mean loss ratio over the {len(lr_all)} years with data (FY2009-13, FY2017-25): {lr_through:.1%}")
mi_scen = {"low": lr_through, "base": lr_cur, "high": mi_loss_ttm / mi_npe}
# low: a through-cycle ratio that includes the 2009-13 housing bust (today's book is better underwritten
#      and reinsured, so this is a severe low, not a forecast);
# base: today's new-default (current-period) ratio with no future releases: reserve picks taken as right;
# high: the TTM ratio, i.e. releases on cured defaults continue as in 2022-26
sp_7q = IJ["Adjusted pretax operating income"][1:] + SP["Adjusted pretax operating income"][:2]  # Q4-25..Q1-25, Q3-26, Q2-26
sp_7q = [x for x in sp_7q if x is not None] + [IJ["Adjusted pretax operating income"][0]]       # + Q1-26 full quarter
sp_avg = sum(sp_7q) / len(sp_7q) * 4
sp_2025 = sum(IJ["Adjusted pretax operating income"][1:5])
sp_nii_ann = SP["Net investment income"][0] * 4
print(f"  Specialty (Inigo) quarterly adjusted pre-tax, 7 quarters Q1-25..Q3-26: " + " ".join(m(x).strip() for x in sp_7q))
print(f"    7-quarter annualised {m(sp_avg)} ; calendar 2025 (pre-acquisition, LA wildfire Q1) {m(sp_2025)} ;"
      f" Q3-26 NII annualised {m(sp_nii_ann)}")
sp_scen = {"low": sp_nii_ann, "base": sp_avg, "high": sp_2025}
# low: underwriting breaks even (combined 100%), NII only; base: the seven observed quarters, one heavy
# and one benign catastrophe quarter among them; high: calendar 2025
co_run = CO["Adjusted pretax operating income (loss)"][0] * 4 + 4 * INTERCO   # Q3-26 run-rate, intercompany removed
print(f"  Corporate run-rate (Q3-26 x 4, intercompany interest removed): {m(co_run)}")
res = {}
for k in ("low", "base", "high"):
    mi_pbt = mi_npe * (1 - mi_scen[k]) - mi_exp + mi_nii + mi_oth
    pbt = mi_pbt + sp_scen[k] + co_run
    ni_n = pbt * (1 - TAX)
    res[k] = dict(mi_lr=mi_scen[k], mi_pbt=mi_pbt, sp=sp_scen[k], pbt=pbt, ni=ni_n)
    print(f"  {k:>4}: Mortgage loss ratio {mi_scen[k]:.1%} -> Mortgage pre-tax {m(mi_pbt)}; Specialty {m(sp_scen[k])};"
          f" corporate {m(co_run)}; total pre-tax {m(pbt)}; NI_norm {m(ni_n)}")
print()

# ------------------------------------------------------------------ value
eq = I["equity"][YTD_NOW]
intang = I["intang"][YTD_NOW]
tbv = cv.tangible_book(eq, intang, 0.0)
sh_q3 = nums_after(block_after("Shares outstanding", 200), "Shares outstanding", 1)[0]  # thousands -> x1e3 already
bvps_rel = re.search(r"Book value per share at September 30, 2026, was \$([\d.]+)", flat).group(1)
print("VALUE")
print(f"  equity 30.09.2026 {m(eq)}; intangibles incl. goodwill {m(intang)}; tangible book {m(tbv)}")
print(f"  shares at 30.09.2026 (supplement) {sh_q3:,.0f}; book/share {eq / sh_q3:.2f} (release: {bvps_rel});"
      f" tangible book/share {tbv / sh_q3:.2f}")
print(f"  price / tangible book = {PRICE / (tbv / sh_q3):.2f} ; price / book = {PRICE / (eq / sh_q3):.2f}")
vals = {}
for k in ("low", "base", "high"):
    eqv = cv.epv_operations(res[k]["ni"], r)   # earnings already after all interest: equity value
    vals[k] = eqv / SH
    print(f"  {k:>4}: EPV equity {m(eqv)} = {vals[k]:.2f}/share (cover shares) ; normal ROE on tangible book {res[k]['ni'] / tbv:.1%}")
pmi = re.search(r"Available Assets under PMIERs totaled \$([\d.]+) billion, resulting in PMIERs excess Available Assets of \$([\d.]+) billion", flat)
liq = re.search(r"Radian Group.s available liquidity was \$(\d+) million as of September 30, 2026", flat)
print(f"  PMIERs available assets {pmi.group(1)}bn, excess {pmi.group(2)}bn ; holding-company liquidity {liq.group(1)}m (release)")
print("  Excess capital is not added: its investment income is already in earnings and part of it is the"
      " buffer the mortgage book needs in a recession (conservative).")
g1 = cv.growth_cap(g_hist, None, None)
print(f"  d4: per-share record {pct(g_hist)} (driven by buybacks and the 2021-24 release of COVID reserves) ; g1 capped {pct(g1)}")
npe_ps = {c: v("npe", c) / A["dil"][c] for c in FY}
print(f"  premiums earned per share CAGR FY2016-25 {pct((npe_ps[FY[-1]] / npe_ps[FY[0]]) ** (1 / 9) - 1)};"
      f" premiums earned in total CAGR {pct((v('npe', FY[-1]) / v('npe', FY[0])) ** (1 / 9) - 1)} (the rest is buybacks)")
dcf = cv.dcf_operations(res["base"]["ni"], r, g1, roe_med, gT=0.0)
print(f"  d4 DCF on base earnings, g1 {pct(g1)}, reinvestment at median ROE {pct(roe_med)}, gT 0: "
      f"{dcf.operations_value / SH:.2f}/share ; terminal share {dcf.terminal_share:.0%}")
print(f"  d7 cross-check tangible book x normal ROE / r = same earnings (not independent): {tbv / SH * (res['base']['ni'] / tbv) / r:.2f}")
spread = max(vals["base"], dcf.operations_value / SH) / min(vals["base"], dcf.operations_value / SH) - 1
print(f"  spread EPV vs DCF: {spread:.0%}")
print(f"  debt / base normal pre-tax earnings: {debt_now / res['base']['pbt']:.2f}x ; holding-company debt in release: debt-to-capital"
      f" {re.search(r'Holding company debt-to-capital ratio \(1\) ([\d.]+) %', flat).group(1)}%")
print()

tier = "B"
flags = ["derived_tier2_field", "history_7_to_9_years"]
mr = cv.required_margin(tier, flags)
buy = vals["base"] * mr.buy_fraction
print("TIER AND MARGIN (d11)")
print(f"  tier {tier}: mortgage insurance earned median operating ROE {pct(roe_med)} with a regulated capital"
      f" regime; Specialty (Lloyd's) is new to the record, catastrophe-exposed and outside a ten-year history.")
print(f"  data flags {flags} -> required margin {mr.total_margin:.0%} ; notes {mr.notes}")
print(f"  base {vals['base']:.2f} ; highest price leaving the margin {buy:.2f} ; price / base {PRICE / vals['base']:.2f}")
ig = cv.implied_growth(mcap, res["base"]["ni"], r, roe_med, gT=0.0)
print(f"  d8 implied 10-y growth of base normal earnings at the price (reinvestment at {pct(roe_med)}): {pct(ig)}")
pe = cv.pretax_multiple(mcap, res["base"]["pbt"])
print(f"  d5 market cap / base normal pre-tax: {pe['ev_to_ebit_norm']:.1f}x ; P/E on TTM ni_op {mcap / ni_op['TTM']:.1f}x")
