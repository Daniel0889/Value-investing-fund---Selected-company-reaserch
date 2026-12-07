"""Short-form 2026-2031 model: existing business vs. incremental projects.

Every number in the report comes from these functions, driven by a per-company
JSON input file (models/<ticker>.json). Units: USD millions, shares in millions.

Method (consistent with lib/rev4_value.py, the fund's Rev 4 constitution):
  * hurdle r = 10% (max(10%, 10-year yield + 3 points)); no beta.
  * existing business = PV of unlevered owner earnings 2027-2031 plus a terminal
    multiple on 2031 owner earnings of min((1+g)/(r-g), 15).
  * project = PV of after-tax project cash flows: remaining construction cost,
    working capital, sustaining capex, ramp-up; terminal either a finite remaining
    life or the same capped multiple. Multiplied by a probability of success.
  * equity value = existing + risked project NPV - net debt - minorities + excess assets.
  * reverse DCF = the 10-year growth of existing owner earnings the price implies.
"""
from __future__ import annotations

import json
import sys
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
from rev4_value import MAX_TERMINAL_MULTIPLE, hurdle, reverse_dcf  # noqa: E402

R = hurdle(0.042)                 # US 10-year about 4.2% -> floor of 10% binds
BASE_YEAR = 2026
YEARS = [2027, 2028, 2029, 2030, 2031]


def capped_multiple(g: float, r: float = R) -> float:
    return min((1 + g) / (r - g), MAX_TERMINAL_MULTIPLE)


@dataclass
class Project:
    name: str
    run_rate_ebitda: float                 # incremental EBITDA at full ramp
    run_rate_revenue: float = 0.0
    start_year: int = 2027                 # first year with a contribution
    ramp: list[float] = field(default_factory=lambda: [0.5, 1.0])   # share of run-rate per year from start
    remaining_capex: dict[str, float] = field(default_factory=dict)  # year -> spend still to come
    depreciation: float = 0.0              # annual tax depreciation once in service
    sustaining_capex: float = 0.0          # annual, at full ramp
    wc_pct_revenue: float = 0.10
    growth_after_ramp: float = 0.0
    life_after_2031: int | None = None     # years of run-rate left after 2031 (None = going concern)
    probability: float = 1.0               # evidence-based probability of reaching the run-rate

    def share(self, year: int) -> float:
        i = year - self.start_year
        if i < 0:
            return 0.0
        base = self.ramp[min(i, len(self.ramp) - 1)]
        extra = max(i - (len(self.ramp) - 1), 0)
        return base * (1 + self.growth_after_ramp) ** extra


@dataclass
class Company:
    ticker: str
    name: str
    price: float
    shares: float
    net_debt: float                        # negative = net cash
    exist_ebitda: float                    # normalised EBITDA of the existing business, 2026 level
    exist_da: float
    exist_maint_capex: float
    exist_growth: float = 0.02
    tax_rate: float = 0.24
    minorities: float = 0.0
    excess_assets: float = 0.0
    interest_rate: float = 0.065           # on net debt
    cash_yield: float = 0.035              # on net cash
    dividend_per_share: float = 0.0
    dividend_growth: float = 0.0
    buyback_pct_fcf: float = 0.0           # share of post-dividend free cash flow used for buybacks
    dilution: float = 0.0                  # annual share issuance (stock compensation), fraction
    other_growth_capex: dict[str, float] = field(default_factory=dict)  # committed non-project growth spend
    projects: list[Project] = field(default_factory=list)
    r: float = R

    @property
    def mcap(self) -> float:
        return self.price * self.shares

    @property
    def ev(self) -> float:
        return self.mcap + self.net_debt + self.minorities - self.excess_assets


def load(path: Path, **override) -> Company:
    raw = json.loads(path.read_text())
    m = dict(raw["model"])
    m.update(override)
    projects = [Project(**p) for p in m.pop("projects", [])]
    return Company(projects=projects, **m)


def project_flows(p: Project, tax: float) -> dict[int, dict]:
    rows, prev_rev = {}, 0.0
    for y in YEARS:
        s = p.share(y)
        ebitda = p.run_rate_ebitda * s
        rev = p.run_rate_revenue * s
        dep = p.depreciation if s > 0 else 0.0
        capex = p.remaining_capex.get(str(y), 0.0) + p.sustaining_capex * min(s, 1.0)
        d_wc = p.wc_pct_revenue * (rev - prev_rev)
        prev_rev = rev
        ufcf = (ebitda - dep) * (1 - tax) + dep - capex - d_wc
        rows[y] = {"ebitda": ebitda, "revenue": rev, "dep": dep, "capex": capex, "d_wc": d_wc, "ufcf": ufcf}
    return rows


def project_npv(p: Project, tax: float, r: float = R, from_year: int = BASE_YEAR) -> float:
    """PV at the end of `from_year` of project cash flows after that year (unrisked)."""
    rows = project_flows(p, tax)
    pv = sum(rows[y]["ufcf"] / (1 + r) ** (y - from_year) for y in YEARS if y > from_year)
    steady = (p.run_rate_ebitda * p.share(2031) - p.depreciation) * (1 - tax) + p.depreciation - p.sustaining_capex
    if p.life_after_2031 is None:
        tv = steady * capped_multiple(min(p.growth_after_ramp, 0.02), r)
    else:
        n = p.life_after_2031
        tv = steady * (1 - (1 + r) ** -n) / r
    return pv + tv / (1 + r) ** (2031 - from_year)


def existing_owner_earnings(c: Company, year: int) -> float:
    g = (1 + c.exist_growth) ** (year - BASE_YEAR)
    ebitda, da, capex = c.exist_ebitda * g, c.exist_da * g, c.exist_maint_capex * g
    return (ebitda - da) * (1 - c.tax_rate) + da - capex


def existing_value(c: Company, from_year: int = BASE_YEAR) -> float:
    """Enterprise value of the existing business at the end of `from_year`."""
    pv = sum(existing_owner_earnings(c, y) / (1 + c.r) ** (y - from_year) for y in YEARS if y > from_year)
    tv = existing_owner_earnings(c, 2031) * capped_multiple(c.exist_growth, c.r)
    return pv + tv / (1 + c.r) ** (2031 - from_year)


def projection(c: Company) -> dict[int, dict]:
    """Consolidated income, cash flow, net debt and share count, 2027-2031."""
    flows = [project_flows(p, c.tax_rate) for p in c.projects]
    nd, shares, px, rows = c.net_debt, c.shares, c.price, {}
    for y in YEARS:
        g = (1 + c.exist_growth) ** (y - BASE_YEAR)
        ebitda = c.exist_ebitda * g + sum(f[y]["ebitda"] for f in flows)
        da = c.exist_da * g + sum(f[y]["dep"] for f in flows)
        capex = (c.exist_maint_capex * g + c.other_growth_capex.get(str(y), 0.0)
                 + sum(f[y]["capex"] for f in flows))
        d_wc = sum(f[y]["d_wc"] for f in flows)
        interest = nd * c.interest_rate if nd > 0 else nd * c.cash_yield
        pretax = ebitda - da - interest
        ni = pretax * (1 - c.tax_rate) if pretax > 0 else pretax
        fcf = ni + da - capex - d_wc
        dps = c.dividend_per_share * (1 + c.dividend_growth) ** (y - BASE_YEAR)
        div = dps * shares
        buyback = c.buyback_pct_fcf * max(fcf - div, 0.0)
        px *= 1 + c.r                                   # buybacks priced along a hurdle-rate path
        shares = shares * (1 + c.dilution) - buyback / px
        nd = nd - fcf + div + buyback
        rows[y] = {"ebitda": ebitda, "da": da, "ebit": ebitda - da, "interest": interest, "ni": ni,
                   "capex": capex, "fcf": fcf, "dps": dps, "buyback": buyback, "net_debt": nd,
                   "shares": shares, "eps": ni / shares, "fcf_ps": fcf / shares}
    return rows


def value_at(c: Company, year: int, risked: bool = True) -> float:
    """Per-share intrinsic value at the end of `year` (BASE_YEAR = today)."""
    proj = sum((p.probability if risked else 1.0) * project_npv(p, c.tax_rate, c.r, year) for p in c.projects)
    if year == BASE_YEAR:
        nd, shares = c.net_debt, c.shares
    else:
        row = projection(c)[year]
        nd, shares = row["net_debt"], row["shares"]
    return (existing_value(c, year) + proj - nd - c.minorities + c.excess_assets) / shares


def irr(cash: list[float]) -> float:
    lo, hi = -0.95, 3.0
    for _ in range(200):
        mid = (lo + hi) / 2
        npv = sum(cf / (1 + mid) ** i for i, cf in enumerate(cash))
        lo, hi = (mid, hi) if npv > 0 else (lo, mid)
    return (lo + hi) / 2


def expected_return(c: Company, horizon: int) -> float:
    """Annual return if the price converges to intrinsic value after `horizon` years,
    dividends received along the way (an IRR, so reinvested at the same rate)."""
    rows = projection(c)
    cash = [-c.price] + [rows[BASE_YEAR + i]["dps"] for i in range(1, horizon + 1)]
    cash[-1] += value_at(c, BASE_YEAR + horizon)
    return irr(cash)


def summary(c: Company) -> dict:
    rows = projection(c)
    ex = existing_value(c)
    unrisked = sum(project_npv(p, c.tax_rate, c.r) for p in c.projects)
    risked = sum(p.probability * project_npv(p, c.tax_rate, c.r) for p in c.projects)
    fair = value_at(c, BASE_YEAR)
    oe0 = existing_owner_earnings(c, BASE_YEAR)
    interest0 = c.net_debt * c.interest_rate if c.net_debt > 0 else c.net_debt * c.cash_yield
    levered_oe0 = oe0 - interest0 * (1 - c.tax_rate)
    implied_g = reverse_dcf(c.mcap, levered_oe0, c.r, capped_multiple(0.02, c.r),
                            net_cash=c.excess_assets) if levered_oe0 > 0 else float("nan")
    model_oe_2031 = rows[2031]["fcf"] + sum(p.remaining_capex.get("2031", 0.0) for p in c.projects)
    out = {
        "ticker": c.ticker, "price": c.price, "mcap": c.mcap, "net_debt": c.net_debt, "ev": c.ev,
        "existing_ev": ex, "existing_equity": ex - c.net_debt - c.minorities + c.excess_assets,
        "existing_cover_of_ev": ex / c.ev if c.ev > 0 else float("nan"),
        "project_npv_unrisked": unrisked, "project_npv_risked": risked,
        "market_price_for_projects": c.ev - ex,
        "share_of_project_npv_priced_in": (c.ev - ex) / unrisked if unrisked > 0 else float("nan"),
        "fair_value_ps": fair, "margin_of_safety": 1 - c.price / fair if fair > 0 else float("nan"),
        "implied_10y_growth_existing": implied_g,
        "model_fcf_cagr_2026_2031": ((model_oe_2031 / levered_oe0) ** 0.2 - 1)
        if levered_oe0 > 0 and model_oe_2031 > 0 else float("nan"),
        "ret_3y": expected_return(c, 3), "ret_5y": expected_return(c, 5),
    }
    for y in YEARS:
        r = rows[y]
        out[f"ebitda_{y}"], out[f"ni_{y}"], out[f"fcf_{y}"] = r["ebitda"], r["ni"], r["fcf"]
        out[f"pe_{y}"] = c.mcap / r["ni"] if r["ni"] > 0 else float("nan")
        out[f"ev_ebitda_{y}"] = c.ev / r["ebitda"] if r["ebitda"] > 0 else float("nan")
        out[f"p_fcf_{y}"] = c.mcap / r["fcf"] if r["fcf"] > 0 else float("nan")
    return out


def bear_case(path: Path, delay: int = 2, overrun: float = 0.25, ebitda_cut: float = 0.25,
              exist_cut: float = 0.10) -> Company:
    """The stress the mandate asks for: projects two years late, 25% over total budget,
    revenue and EBITDA below plan; existing business weaker too."""
    raw = json.loads(path.read_text())
    m = raw["model"]
    c = load(path)
    c.exist_ebitda *= 1 - exist_cut
    c.exist_growth = min(c.exist_growth, 0.0)
    for p, src in zip(c.projects, m.get("projects", [])):
        total = raw.get("project_budget_total", {}).get(p.name)
        remaining = sum(p.remaining_capex.values())
        extra = overrun * (total if total else remaining)
        sched = {str(int(y) + 0): v for y, v in p.remaining_capex.items()}
        last = max([int(y) for y in sched] + [BASE_YEAR + 1])
        # overrun is spent over the two extra years of construction
        for i in range(1, delay + 1):
            key = str(min(last + i, 2031))
            sched[key] = sched.get(key, 0.0) + extra / delay
        p.remaining_capex = sched
        p.start_year += delay
        p.run_rate_ebitda *= 1 - ebitda_cut
        p.run_rate_revenue *= 1 - ebitda_cut
        p.probability = 1.0            # the scenario itself is the risk adjustment
    return c
