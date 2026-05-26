import { DCFAssumptions, DCFResult, ProjectedYear, RunDCFParams, SensitivityData } from './types';

function growthSchedule(baseRate: number, terminalRate: number, n = 5): number[] {
  // Linear taper: year 1 = baseRate, year n = 80% of the way to terminalRate.
  // Terminal value formula handles the remaining convergence.
  return Array.from({ length: n }, (_, i) => baseRate - (baseRate - terminalRate) * (i / n));
}

export function runDCF({
  baseRevenue,
  baseNWC,
  assumptions,
  sharesOutstanding,
  netDebt,
  minorityInterest = 0,
  preferredEquity = 0,
  currentPrice,
  baseCalendarYear,
}: RunDCFParams): DCFResult {
  const { wacc, terminal_growth_rate: g } = assumptions;
  const schedule = growthSchedule(assumptions.revenue_growth_rate, g);

  const projectedYears: ProjectedYear[] = [];
  const fcfs: number[] = [];
  let prevRevenue = baseRevenue;
  let prevNWC = baseNWC;

  for (let t = 0; t < 5; t++) {
    const rate = schedule[t];
    const revenue = prevRevenue * (1 + rate);
    const ebit = revenue * assumptions.ebit_margin;
    const nopat = ebit * (1 - assumptions.tax_rate);
    const da = revenue * assumptions.da_pct_revenue;
    const capex = revenue * assumptions.capex_pct_revenue;
    const nwc = revenue * assumptions.nwc_pct_revenue;
    const deltaNWC = nwc - prevNWC;
    const fcf = nopat + da - capex - deltaNWC;
    const pvFCF = fcf / (1 + wacc) ** (t + 1);

    projectedYears.push({
      year: t + 1,
      label: `FY${baseCalendarYear + t + 1}E`,
      revenue,
      ebit,
      nopat,
      da,
      capex,
      delta_nwc: deltaNWC,
      fcf,
      pv_fcf: pvFCF,
      growth_rate: rate,
    });

    fcfs.push(fcf);
    prevRevenue = revenue;
    prevNWC = nwc;
  }

  const terminalValue = wacc > g ? (fcfs[4] * (1 + g)) / (wacc - g) : 0;
  const pvTerminalValue = terminalValue / (1 + wacc) ** 5;
  const pvFCFs = projectedYears.reduce((s, y) => s + y.pv_fcf, 0);
  const enterpriseValue = pvFCFs + pvTerminalValue;

  // Full EV → equity bridge
  const totalAdj = netDebt + minorityInterest + preferredEquity;
  const equityValue = enterpriseValue - totalAdj;
  const pricePerShare = sharesOutstanding > 0 ? equityValue / sharesOutstanding : 0;

  const tvPct = enterpriseValue > 0 ? (pvTerminalValue / enterpriseValue) * 100 : 0;
  const tvWarning = tvPct > 75;

  const upsideDownside =
    currentPrice && currentPrice > 0
      ? ((pricePerShare - currentPrice) / currentPrice) * 100
      : null;

  const sensitivity = buildSensitivity(fcfs, wacc, totalAdj, sharesOutstanding);

  return {
    equity_value: equityValue,
    price_per_share: pricePerShare,
    enterprise_value: enterpriseValue,
    pv_fcfs: pvFCFs,
    pv_terminal_value: pvTerminalValue,
    terminal_value: terminalValue,
    terminal_value_pct: tvPct,
    net_debt: netDebt,
    upside_downside_pct: upsideDownside,
    sensitivity: {
      wacc_range: sensitivity.waccRange,
      growth_range: sensitivity.growthRange,
      prices: sensitivity.prices,
    },
    projected_years: projectedYears,
    tv_warning: tvWarning,
    growth_schedule: schedule,
  };
}

export function buildSensitivity(
  fcfs: number[],
  baseWacc: number,
  totalAdjustments: number,
  sharesOutstanding: number,
): { waccRange: number[]; growthRange: number[]; prices: number[][] } {
  const deltas = [-0.02, -0.015, -0.01, -0.005, 0, 0.005, 0.01, 0.015, 0.02];
  const waccRange = deltas.map((d) => Math.round((baseWacc + d) * 10000) / 10000);
  const growthRange = Array.from({ length: 7 }, (_, i) => Math.round((0.01 + i * 0.005) * 1000) / 1000);

  const prices = waccRange.map((wacc) =>
    growthRange.map((g) => {
      if (wacc <= g) return 0;
      const pvFCFs = fcfs.reduce((s, fcf, i) => s + fcf / (1 + wacc) ** (i + 1), 0);
      const tv = (fcfs[fcfs.length - 1] * (1 + g)) / (wacc - g);
      const pvTV = tv / (1 + wacc) ** fcfs.length;
      const equity = pvFCFs + pvTV - totalAdjustments;
      return Math.round((equity / sharesOutstanding) * 100) / 100;
    }),
  );

  return { waccRange, growthRange, prices };
}
