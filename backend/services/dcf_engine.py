from typing import List, Optional

from models.schemas import DCFAssumptions, DCFResult, ProjectedYear, SensitivityTable

RISK_FREE_RATE = 0.045
EQUITY_RISK_PREMIUM = 0.055


def growth_schedule(base_rate: float, terminal_rate: float, n: int = 5) -> List[float]:
    """
    Linear taper from base_rate toward terminal_rate over n years.
    Year n ends at 80% of the way to terminal — the TV Gordon Growth formula
    handles the remaining convergence.
    """
    return [base_rate - (base_rate - terminal_rate) * (i / n) for i in range(n)]


def calculate_wacc(
    market_cap: float,
    total_debt: float,
    interest_expense: float,
    beta: float,
    tax_rate: float,
) -> float:
    """
    Real WACC from actual capital structure weights.
    Uses market cap (not book equity) for equity weight.
    """
    total_capital = market_cap + total_debt
    if total_capital <= 0:
        return RISK_FREE_RATE + beta * EQUITY_RISK_PREMIUM

    equity_weight = market_cap / total_capital
    debt_weight = total_debt / total_capital

    cost_of_equity = RISK_FREE_RATE + beta * EQUITY_RISK_PREMIUM
    cost_of_debt = (interest_expense / total_debt) if total_debt > 0 else 0.04
    cost_of_debt = max(0.02, min(cost_of_debt, 0.15))  # sanity bounds

    return equity_weight * cost_of_equity + debt_weight * cost_of_debt * (1 - tax_rate)


def calculate_dcf(
    base_revenue: float,
    base_nwc: float,
    assumptions: DCFAssumptions,
    shares_outstanding: float,          # should be diluted shares
    net_debt: float,
    minority_interest: float = 0.0,     # subtracted in equity bridge
    preferred_equity: float = 0.0,      # subtracted in equity bridge
    current_price: Optional[float] = None,
    projection_years: int = 5,
    base_calendar_year: int = 2023,
) -> DCFResult:
    wacc = assumptions.wacc
    g = assumptions.terminal_growth_rate

    schedule = growth_schedule(assumptions.revenue_growth_rate, g, projection_years)

    projected_years: List[ProjectedYear] = []
    fcfs: List[float] = []
    prev_revenue = base_revenue
    prev_nwc = base_nwc

    for t in range(projection_years):
        rate = schedule[t]
        revenue = prev_revenue * (1 + rate)
        ebit = revenue * assumptions.ebit_margin
        nopat = ebit * (1 - assumptions.tax_rate)
        da = revenue * assumptions.da_pct_revenue
        capex = revenue * assumptions.capex_pct_revenue
        nwc = revenue * assumptions.nwc_pct_revenue
        delta_nwc = nwc - prev_nwc
        fcf = nopat + da - capex - delta_nwc
        pv_fcf = fcf / (1 + wacc) ** (t + 1)

        projected_years.append(
            ProjectedYear(
                year=t + 1,
                label=f"FY{base_calendar_year + t + 1}E",
                revenue=revenue,
                ebit=ebit,
                nopat=nopat,
                da=da,
                capex=capex,
                delta_nwc=delta_nwc,
                fcf=fcf,
                pv_fcf=pv_fcf,
                growth_rate=rate,
            )
        )
        fcfs.append(fcf)
        prev_revenue = revenue
        prev_nwc = nwc

    terminal_value = fcfs[-1] * (1 + g) / (wacc - g) if wacc > g else 0.0
    pv_terminal_value = terminal_value / (1 + wacc) ** projection_years

    pv_fcfs = sum(py.pv_fcf for py in projected_years)
    enterprise_value = pv_fcfs + pv_terminal_value

    # Full EV → equity bridge
    equity_value = enterprise_value - net_debt - minority_interest - preferred_equity
    price_per_share = equity_value / shares_outstanding if shares_outstanding > 0 else 0.0

    tv_pct = (pv_terminal_value / enterprise_value * 100) if enterprise_value > 0 else 0.0
    tv_warning = tv_pct > 75.0

    upside_downside = None
    if current_price and current_price > 0:
        upside_downside = (price_per_share - current_price) / current_price * 100

    total_adj = net_debt + minority_interest + preferred_equity
    sensitivity = _build_sensitivity(fcfs, wacc, g, total_adj, shares_outstanding, projection_years)

    return DCFResult(
        equity_value=equity_value,
        price_per_share=price_per_share,
        enterprise_value=enterprise_value,
        pv_fcfs=pv_fcfs,
        pv_terminal_value=pv_terminal_value,
        terminal_value=terminal_value,
        terminal_value_pct=tv_pct,
        net_debt=net_debt,
        upside_downside_pct=upside_downside,
        sensitivity=sensitivity,
        projected_years=projected_years,
        tv_warning=tv_warning,
        growth_schedule=schedule,
    )


def _build_sensitivity(
    fcfs: List[float],
    base_wacc: float,
    base_g: float,
    total_adjustments: float,
    shares_outstanding: float,
    projection_years: int,
) -> SensitivityTable:
    wacc_deltas = [-0.020, -0.015, -0.010, -0.005, 0.0, 0.005, 0.010, 0.015, 0.020]
    wacc_range = [round(base_wacc + d, 4) for d in wacc_deltas]
    growth_range = [round(0.010 + i * 0.005, 3) for i in range(7)]

    prices: List[List[float]] = []
    for wacc in wacc_range:
        row: List[float] = []
        for g in growth_range:
            if wacc <= g:
                row.append(0.0)
                continue
            pv_fcfs = sum(fcf / (1 + wacc) ** (i + 1) for i, fcf in enumerate(fcfs))
            tv = fcfs[-1] * (1 + g) / (wacc - g)
            pv_tv = tv / (1 + wacc) ** projection_years
            ev = pv_fcfs + pv_tv
            equity = ev - total_adjustments
            price = round(equity / shares_outstanding, 2) if shares_outstanding > 0 else 0.0
            row.append(price)
        prices.append(row)

    return SensitivityTable(wacc_range=wacc_range, growth_range=growth_range, prices=prices)
