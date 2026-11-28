# Red-team check of the DROP verdict: HENNESSY ADVISORS INC (HNNA), CIK 1145255. Run 28.11.2026.
# Price 9.89 USD on 2026-11-27 (Nasdaq last sale, batch file). Hurdle r = 10% (US 10y par 4.94% on 27.11.2026 + 3, floor 10%).
# Checks the fact the DROP rests on (organic outflows and AUM fall) and whether any value case in the first
# reader's printout puts the price under the Tier B line (framework (e); margin 35%).
# AUM table: Form 10-Q for the quarter to 30.06.2026, quarter-by-quarter AUM table (USD thousands), read from the PDF
# on the company investor site. AUM 27.11.2026: hennessyadvisors.com home page, "estimated as of November 27, 2026".
q = {  # quarter: (beginning, organic inflows, redemptions, market, ending)
 "Q1 FY26 (Dec 2025)": (4244768, 129602, -386594, 106379, 4094155),
 "Q2 FY26 (Mar 2026)": (4094155, 151133, -329410, 9322, 3925200),
 "Q3 FY26 (Jun 2026)": (3925200, 121939, -223377, 566863, 4390625),
}
aum_nov = 3756583.286  # thousands, company home page
print("quarter              net flow   annualised % of opening   roll-forward check")
for k, (b, i, r, m, e) in q.items():
    net = i + r
    print(f"{k:20s} {net/1e3:9.1f}  {4*net/b*100:8.1f}%                  {b+i+r+m-e:6d}")
net9 = sum(i + r for (b, i, r, m, e) in q.values())
print(f"nine months net flow {net9/1e3:.1f}m; annualised on opening AUM {net9*4/3/4244768*100:.1f}%")
print(f"AUM 30.06.2026 -> 27.11.2026: {(aum_nov/4390625-1)*100:.1f}%")
# Value cases from the first reader's printout us_1145255.txt (per share, USD): checked for the Tier B line
cases = {"DCF low (g -16.9%, gT 0)": 7.3501, "DCF base (g -4.2%)": 11.2757, "DCF on TTM OE (g -4.2%)": 12.21,
         "EPV run-rate (flat AUM)": 13.62, "EPV TTM revenue (high)": 14.8464}
price, margin = 9.89, 0.35
print("case                         value   Tier B line   price below line?")
for k, v in cases.items():
    line = v * (1 - margin)
    print(f"{k:28s} {v:6.2f}   {line:6.2f}        {price <= line}")
print(f"value needed for the price to sit on the Tier B line: {price/(1-margin):.2f}")
