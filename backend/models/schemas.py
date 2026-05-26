from pydantic import BaseModel
from typing import Optional, List


class CompanyProfile(BaseModel):
    ticker: str
    name: str
    sector: str
    industry: str
    description: str
    current_price: float
    market_cap: float
    shares_outstanding: float
    diluted_shares: float           # for price-per-share calculation
    beta: float
    currency: str = "USD"


class HistoricalYear(BaseModel):
    year: int
    revenue: float
    ebit: float
    ebit_margin: float
    net_income: float
    da: float
    capex: float
    free_cash_flow: float
    total_debt: float
    cash: float
    tax_rate: float
    interest_expense: float = 0.0   # for real cost-of-debt in WACC
    minority_interest: float = 0.0  # subtracted in EV → equity bridge
    preferred_equity: float = 0.0   # subtracted in EV → equity bridge


class DCFAssumptions(BaseModel):
    revenue_growth_rate: float      # year-1 rate; schedule tapers toward terminal
    ebit_margin: float
    tax_rate: float
    da_pct_revenue: float
    capex_pct_revenue: float
    nwc_pct_revenue: float
    wacc: float
    terminal_growth_rate: float


class AssumptionWithSource(BaseModel):
    value: float
    source_text: str
    confidence: str                 # "high" | "medium" | "low"
    is_ai_suggested: bool


class AIAssumptions(BaseModel):
    revenue_growth_rate: AssumptionWithSource
    ebit_margin: AssumptionWithSource
    tax_rate: AssumptionWithSource
    da_pct_revenue: AssumptionWithSource
    capex_pct_revenue: AssumptionWithSource
    nwc_pct_revenue: AssumptionWithSource
    wacc: AssumptionWithSource
    terminal_growth_rate: AssumptionWithSource
    data_sources: List[str] = []    # documents that were analyzed


class ProjectedYear(BaseModel):
    year: int
    label: str
    revenue: float
    ebit: float
    nopat: float
    da: float
    capex: float
    delta_nwc: float
    fcf: float
    pv_fcf: float
    growth_rate: float = 0.0        # actual rate applied this year


class SensitivityTable(BaseModel):
    wacc_range: List[float]
    growth_range: List[float]
    prices: List[List[float]]


class DCFResult(BaseModel):
    equity_value: float
    price_per_share: float
    enterprise_value: float
    pv_fcfs: float
    pv_terminal_value: float
    terminal_value: float
    terminal_value_pct: float
    net_debt: float
    upside_downside_pct: Optional[float]
    sensitivity: SensitivityTable
    projected_years: List[ProjectedYear]
    tv_warning: bool = False        # True when terminal value > 75% of EV
    growth_schedule: List[float] = []


class AnalysisResponse(BaseModel):
    company: CompanyProfile
    historical: List[HistoricalYear]
    ai_assumptions: AIAssumptions
    assumptions: DCFAssumptions
    result: DCFResult
    sector_warning: Optional[str] = None


class RecalculateRequest(BaseModel):
    assumptions: DCFAssumptions
    current_price: float
    shares_outstanding: float
    net_debt: float
    base_revenue: float
    base_calendar_year: int = 2023
    minority_interest: float = 0.0
    preferred_equity: float = 0.0


class RecalculateResponse(BaseModel):
    result: DCFResult
