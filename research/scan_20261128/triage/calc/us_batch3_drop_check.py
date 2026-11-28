"""Red-team check of two DROP verdicts (US batch 3), run 28.11.2026.
Tests the one fact each rejection rests on: price above (CI) or too close to (LKQ) the base value.
Source: SEC companyfacts (data.sec.gov), saved copy under the scan scratchpad dl/us_companyfacts/.
Prices: batch file, Nasdaq last sale 27.11.2026. Hurdle r = 10% (US 10y 4.94% on 27.11.2026 + 3, floor 10%).
Crude independent EPV: (EBITA_x*(1-t))/r - debt - NCI, per share. Maintenance capex taken = D&A ex-amortisation (neutral).
"""
import gzip, json, sys
D = sys.argv[1]
R = 0.10
def facts(cik):
    return json.load(gzip.open(f"{D}/CIK{int(cik):010d}.json.gz"))["facts"]
def latest_instant(f, tag, unit="USD", tax="us-gaap"):
    try: rows = f[tax][tag]["units"][unit]
    except KeyError: return None
    rows = [r for r in rows if "start" not in r]
    rows.sort(key=lambda r: (r["end"], r["filed"]))
    return rows[-1] if rows else None
def ttm(f, tag):
    try: rows = f["us-gaap"][tag]["units"]["USD"]
    except KeyError: return None
    fy = [r for r in rows if r.get("fp")=="FY" and r["form"]=="10-K" and r["start"][:4]==r["end"][:4]=="2025"]
    ytd = [r for r in rows if r["form"]=="10-Q" and r["start"]=="2026-01-01" and r["end"]=="2026-09-30"]
    pytd= [r for r in rows if r["form"]=="10-Q" and r["start"]=="2025-01-01" and r["end"]=="2025-09-30"]
    if not (fy and ytd and pytd): return None
    return fy[-1]["val"] + ytd[-1]["val"] - pytd[-1]["val"]
NAMES = [("1739940","CI","Cigna Group",272.07,0.19),("1065696","LKQ","LKQ CORP",19.86,0.268)]
for cik, sym, name, px, tax in NAMES:
    f = facts(cik)
    print(f"== {sym} CIK {cik} {name}; price {px} USD on 2026-11-27 (Nasdaq) ==")
    sh = latest_instant(f, "EntityCommonStockSharesOutstanding", "shares", "dei")
    print(f"shares {sh['val']:,} at {sh['end']} [XBRL dei]")
    debt = 0.0
    for t in ["LongTermDebtNoncurrent","LongTermDebtCurrent","DebtCurrent","CommercialPaper","ShortTermBorrowings","DebtAndCapitalLeaseObligations","LongTermDebt"]:
        r = latest_instant(f, t)
        if r and r["end"]>="2026-09-30": print(f"  {t}: {r['val']/1e6:,.0f}m at {r['end']} [XBRL]")
    oi = ttm(f,"OperatingIncomeLoss"); am = ttm(f,"AmortizationOfIntangibleAssets"); rev = ttm(f,"Revenues")
    print(f"TTM revenue {rev and rev/1e6:,.0f}m; TTM operating income {oi and oi/1e6}m; TTM amortisation {am and am/1e6}m [XBRL]")
    ok = sh["val"]; mcap = px*ok/1e6
    print(f"market cap {mcap:,.0f}m")
    sys.stdout.flush()
    globals()[sym] = dict(sh=ok, mcap=mcap, oi=oi, am=am, rev=rev, f=f, px=px, tax=tax)
# The bridges: debt and NCI as listed above (first reader's totals reproduced from the tags printed)
def epv(ebita_m, tax, debt_m, nci_m, add_m, sh):
    return ((ebita_m*(1-tax))/R - debt_m - nci_m + add_m)*1e6/sh
for sym, debt_m, nci_m, add_m, cases in [
    ("CI", 31142, 339, 0, {"first reader normalised 10,649":10649, "TTM EBITA (peak in window) 11,606":11606, "best year x1.10 = 12,767":11606*1.10}),
    ("LKQ",3743, 23, 126, {"first reader normalised 1,297":1297, "FY2022 peak EBITA 1,676":1581+95, "FY2021 EBITA 1,578":1474+104})]:
    g = globals()[sym]
    for k,v in cases.items():
        val = epv(v, g["tax"], debt_m, nci_m, add_m, g["sh"])
        print(f"{sym} EPV on {k}: {val:,.2f} per share; price/value {g['px']/val:.3f}")
# breakeven: EBITA needed for EPV to equal price, and for price to leave the tier margin
for sym, debt_m, nci_m, add_m, margin in [("CI",31142,339,0,0.45),("LKQ",3743,23,126,0.50)]:
    g = globals()[sym]
    need = (g["px"]*g["sh"]/1e6 + debt_m + nci_m - add_m)*R/(1-g["tax"])
    need_m = (g["px"]/(1-margin)*g["sh"]/1e6 + debt_m + nci_m - add_m)*R/(1-g["tax"])
    print(f"{sym}: EBITA for EPV = price: {need:,.0f}m; EBITA for price to leave {margin:.0%} margin: {need_m:,.0f}m")
# CI debt confirmed: LongTermDebtAndCapitalLeaseObligations 28,849m + DebtCurrent 2,293m = 31,142m at 30.09.2026 [XBRL 10-Q].
# Upper bound: count all CI cash and equivalents (6,186m at 30.09.2026 [XBRL 10-Q]) as excess, against the charter rule.
g = CI
print(f"CI EPV on 10,649 with all 6,186m cash added (upper bound): {epv(10649, g['tax'], 31142, 339, 6186, g['sh']):,.2f} per share")
print(f"CI EPV on TTM 11,606 with all cash added: {epv(11606, g['tax'], 31142, 339, 6186, g['sh']):,.2f} per share")
