export interface CompanyProfile {
  ticker: string;
  name: string;
  sector: string;
  industry: string;
  description: string;
  current_price: number;
  market_cap: number;
  shares_outstanding: number;
  diluted_shares: number;
  beta: number;
  currency: string;
}

export interface HistoricalYear {
  year: number;
  revenue: number;
  ebit: number;
  ebit_margin: number;
  net_income: number;
  da: number;
  capex: number;
  free_cash_flow: number;
  total_debt: number;
  cash: number;
  tax_rate: number;
  interest_expense: number;
  minority_interest: number;
  preferred_equity: number;
}

export interface DCFAssumptions {
  revenue_growth_rate: number;
  ebit_margin: number;
  tax_rate: number;
  da_pct_revenue: number;
  capex_pct_revenue: number;
  nwc_pct_revenue: number;
  wacc: number;
  terminal_growth_rate: number;
}

export interface AssumptionWithSource {
  value: number;
  source_text: string;
  confidence: 'high' | 'medium' | 'low';
  is_ai_suggested: boolean;
}

export interface AIAssumptions {
  revenue_growth_rate: AssumptionWithSource;
  ebit_margin: AssumptionWithSource;
  tax_rate: AssumptionWithSource;
  da_pct_revenue: AssumptionWithSource;
  capex_pct_revenue: AssumptionWithSource;
  nwc_pct_revenue: AssumptionWithSource;
  wacc: AssumptionWithSource;
  terminal_growth_rate: AssumptionWithSource;
  data_sources: string[];
}

export interface ProjectedYear {
  year: number;
  label: string;
  revenue: number;
  ebit: number;
  nopat: number;
  da: number;
  capex: number;
  delta_nwc: number;
  fcf: number;
  pv_fcf: number;
  growth_rate: number;
}

export interface SensitivityData {
  wacc_range: number[];
  growth_range: number[];
  prices: number[][];
}

export interface DCFResult {
  equity_value: number;
  price_per_share: number;
  enterprise_value: number;
  pv_fcfs: number;
  pv_terminal_value: number;
  terminal_value: number;
  terminal_value_pct: number;
  net_debt: number;
  upside_downside_pct: number | null;
  sensitivity: SensitivityData;
  projected_years: ProjectedYear[];
  tv_warning: boolean;
  growth_schedule: number[];
}

export interface AnalysisResponse {
  company: CompanyProfile;
  historical: HistoricalYear[];
  ai_assumptions: AIAssumptions;
  assumptions: DCFAssumptions;
  result: DCFResult;
  sector_warning: string | null;
}

export interface RunDCFParams {
  baseRevenue: number;
  baseNWC: number;
  assumptions: DCFAssumptions;
  sharesOutstanding: number;
  netDebt: number;
  minorityInterest?: number;
  preferredEquity?: number;
  currentPrice: number | null;
  baseCalendarYear: number;
}
