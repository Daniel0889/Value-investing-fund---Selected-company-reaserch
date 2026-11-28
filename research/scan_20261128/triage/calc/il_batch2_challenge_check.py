"""Red-team check of the one fact each IL batch-2 rejection rests on (28.11.2026).
Inputs are the first reader's printed vendor figures (il_393017.txt, il_1175496.txt; sources [SP] S&P via
stockanalysis.com, [BP] Bizportal; vendor data, not filings). Prices: Bizportal, 27.11.2026. r = 10% (ILS,
0537 gross yield 4.19% on 27.11.2026 + 3 pts < 10%). Tier B margin 45% (framework (d), charter tiers)."""
r, t, keep = 0.10, 0.23, 0.55
names = {
 # id: (name, price, shares_m, debt_incl_leases, other_leases, pension, cash, ebit cases)
 "393017": ("Ralco", 39.93, 4.082947, 36.48, 1.18, 1.09, 2.05,
            {"stable EBIT_norm": 40.84, "reported TTM OI [SP]": 47.50, "best year FY2021 EBIT_adj": 53.97}),
 "1175496": ("Primotec", 12.11, 14.552336, 33.07, 0.0, 0.83, 3.82,
            {"stable EBIT_norm": 32.80, "reported TTM OI [SP]": 36.82, "best year FY2024 OI [SP]": 51.56}),
}
for i, (nm, px, sh, debt, ol, pen, cash, cases) in names.items():
    print(f"== {i} {nm} price {px} ILS (27.11.2026, Bizportal); shares {sh}m [BP]")
    for full_cash in (False, True):
        claims = debt + ol + pen - (cash if full_cash else 0.0)
        for k, ebit in cases.items():
            eq = ebit * (1 - t) / r - claims
            v = eq / sh
            print(f"  {k:28s} EBIT {ebit:6.2f} cash deducted={full_cash!s:5s} EPV/share {v:7.2f} line {keep*v:6.2f} price/line {px/(keep*v):5.2f}")
    # EBIT needed for the price to sit on the 45% line (cash fully deducted, most generous)
    need_eq = px / keep * sh + debt + ol + pen - cash
    print(f"  EBIT needed for price = line (EPV, cash deducted): {need_eq*r/(1-t):6.2f}m")
