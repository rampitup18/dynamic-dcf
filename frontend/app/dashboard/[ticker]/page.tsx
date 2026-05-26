'use client';

import { useEffect, useState, useCallback } from 'react';
import { useParams, useRouter } from 'next/navigation';
import { AnalysisResponse, DCFAssumptions, DCFResult, HistoricalYear } from '@/lib/types';
import { fmt$, fmtPct } from '@/lib/formatters';
import { runDCF } from '@/lib/dcf';
import ValuationCard from '@/components/ValuationCard';
import AssumptionsPanel from '@/components/AssumptionsPanel';
import ProjectionTable from '@/components/ProjectionTable';
import SensitivityTable from '@/components/SensitivityTable';

function buildDCFParams(analysis: AnalysisResponse, assumptions: DCFAssumptions) {
  const latest: HistoricalYear = analysis.historical[analysis.historical.length - 1];
  return {
    baseRevenue: latest.revenue,
    baseNWC: latest.revenue * assumptions.nwc_pct_revenue,
    assumptions,
    sharesOutstanding: analysis.company.diluted_shares,
    netDebt: analysis.result.net_debt,
    minorityInterest: latest.minority_interest,
    preferredEquity: latest.preferred_equity,
    currentPrice: analysis.company.current_price,
    baseCalendarYear: latest.year,
  };
}

export default function Dashboard() {
  const { ticker } = useParams<{ ticker: string }>();
  const router = useRouter();

  const [analysis, setAnalysis] = useState<AnalysisResponse | null>(null);
  const [assumptions, setAssumptions] = useState<DCFAssumptions | null>(null);
  const [result, setResult] = useState<DCFResult | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [isDemo, setIsDemo] = useState(false);

  useEffect(() => {
    fetch('/api/health')
      .then((r) => r.json())
      .then((d) => setIsDemo(d.mode === 'demo'))
      .catch(() => {});
  }, []);

  useEffect(() => {
    if (!ticker) return;
    setLoading(true);
    setError(null);

    fetch(`/api/analyze/${ticker}`, { method: 'POST' })
      .then((r) => {
        if (!r.ok) return r.json().then((e) => Promise.reject(e.detail ?? 'Request failed'));
        return r.json();
      })
      .then((data: AnalysisResponse) => {
        setAnalysis(data);
        setAssumptions(data.assumptions);
        setResult(data.result);
      })
      .catch((e) => setError(String(e)))
      .finally(() => setLoading(false));
  }, [ticker]);

  // Instant client-side recalculation — no API round-trip
  const handleAssumptionChange = useCallback(
    (key: keyof DCFAssumptions, value: number) => {
      if (!assumptions || !analysis) return;
      const next = { ...assumptions, [key]: value };
      setAssumptions(next);
      setResult(runDCF(buildDCFParams(analysis, next)));
    },
    [assumptions, analysis],
  );

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center" style={{ background: 'var(--bg)' }}>
        <div className="text-center">
          <div className="w-8 h-8 border-2 border-blue-500 border-t-transparent rounded-full animate-spin mx-auto mb-3" />
          <p className="text-gray-400 text-sm">Analyzing {ticker}…</p>
          <p className="text-gray-600 text-xs mt-1">Fetching financials and SEC filings</p>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="min-h-screen flex items-center justify-center" style={{ background: 'var(--bg)' }}>
        <div className="text-center max-w-sm">
          <p className="text-red-400 mb-4">{error}</p>
          <button onClick={() => router.push('/')} className="text-blue-400 text-sm hover:underline">
            ← Back to search
          </button>
        </div>
      </div>
    );
  }

  if (!analysis || !assumptions || !result) return null;

  const { company, historical, ai_assumptions, sector_warning } = analysis;
  const latest = historical[historical.length - 1];

  return (
    <div className="min-h-screen" style={{ background: 'var(--bg)' }}>
      {/* Demo banner */}
      {isDemo && (
        <div className="text-center py-2 text-xs text-amber-400/80" style={{ background: '#1c1400', borderBottom: '1px solid #78350f40' }}>
          Demo mode — using Apple sample data. Add FMP + Anthropic keys to analyze any company.
        </div>
      )}

      {/* Nav */}
      <nav
        className="sticky top-0 z-10 flex items-center justify-between px-6 py-3"
        style={{ background: 'var(--surface)', borderBottom: '1px solid var(--border)' }}
      >
        <button onClick={() => router.push('/')} className="text-sm font-bold tracking-tight">
          <span className="text-white">Dynamic</span>
          <span className="text-blue-400"> DCF</span>
        </button>
        <div className="flex items-center gap-3">
          <span className="text-white font-semibold">{company.ticker}</span>
          <span className="text-gray-500 text-sm">—</span>
          <span className="text-gray-300 text-sm">{company.name}</span>
          <span className="text-xs px-2 py-0.5 rounded-full text-blue-300" style={{ background: '#1e3a5f' }}>
            {company.sector}
          </span>
        </div>
        <div className="text-right">
          <p className="text-xs text-gray-500">Market Price</p>
          <p className="text-sm font-medium text-gray-200">${company.current_price.toFixed(2)}</p>
        </div>
      </nav>

      <div className="max-w-7xl mx-auto px-6 py-8 space-y-6">

        {/* Sector warning */}
        {sector_warning && (
          <div className="rounded-lg px-4 py-3 text-sm text-amber-300" style={{ background: '#1c1400', border: '1px solid #78350f60' }}>
            <span className="font-semibold">Model reliability warning: </span>
            {sector_warning}
          </div>
        )}

        {/* Valuation hero */}
        <ValuationCard result={result} company={company} recalculating={false} />

        {/* Terminal value warning */}
        {result.tv_warning && (
          <div className="rounded-lg px-4 py-3 text-sm text-amber-300" style={{ background: '#1c1400', border: '1px solid #78350f60' }}>
            <span className="font-semibold">Terminal value is {result.terminal_value_pct.toFixed(0)}% of enterprise value.</span>
            {' '}The model is highly sensitive to small changes in WACC and terminal growth rate.
            Use the sensitivity table below to stress-test the assumptions.
          </div>
        )}

        {/* Data sources */}
        {ai_assumptions.data_sources.length > 0 && (
          <div className="flex items-center gap-2 text-xs text-gray-500">
            <span className="text-blue-500">●</span>
            <span>AI analyzed: {ai_assumptions.data_sources.join(' · ')}</span>
          </div>
        )}

        {/* Historical snapshot */}
        <div>
          <h2 className="text-sm font-semibold text-gray-400 uppercase tracking-wider mb-3">
            Historical Financials
          </h2>
          <div className="overflow-x-auto rounded-xl" style={{ border: '1px solid var(--border)' }}>
            <table className="w-full text-sm">
              <thead>
                <tr style={{ background: 'var(--card)' }}>
                  {['Year', 'Revenue', 'EBIT', 'Margin', 'FCF', 'Net Debt'].map((h) => (
                    <th key={h} className={`px-4 py-3 text-xs text-gray-500 font-medium ${h === 'Year' ? 'text-left' : 'text-right'}`}>{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {historical.map((h, i) => (
                  <tr key={h.year} style={{ background: i % 2 === 0 ? 'var(--surface)' : 'var(--card)' }}>
                    <td className="px-4 py-2.5 text-gray-300 font-medium">{h.year}</td>
                    <td className="px-4 py-2.5 text-right text-gray-300 tabular-nums">{fmt$(h.revenue)}</td>
                    <td className="px-4 py-2.5 text-right text-gray-300 tabular-nums">{fmt$(h.ebit)}</td>
                    <td className="px-4 py-2.5 text-right text-gray-400 tabular-nums">{fmtPct(h.ebit_margin)}</td>
                    <td className="px-4 py-2.5 text-right text-green-400 tabular-nums">{fmt$(h.free_cash_flow)}</td>
                    <td className="px-4 py-2.5 text-right text-gray-400 tabular-nums">{fmt$(h.total_debt - h.cash)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        {/* Assumptions */}
        <AssumptionsPanel
          assumptions={assumptions}
          aiAssumptions={ai_assumptions}
          onChange={handleAssumptionChange}
        />

        {/* Projections */}
        <ProjectionTable years={result.projected_years} />

        {/* Sensitivity */}
        <SensitivityTable
          sensitivity={result.sensitivity}
          currentPrice={company.current_price}
          baseWacc={assumptions.wacc}
          baseGrowth={assumptions.terminal_growth_rate}
        />

        <p className="text-xs text-gray-700 text-center pb-4">
          For informational purposes only. Not financial advice.
          {' '}Net debt: {fmt$(result.net_debt)} · Diluted shares: {(company.diluted_shares / 1e9).toFixed(2)}B · Beta: {company.beta.toFixed(2)}
        </p>
      </div>
    </div>
  );
}
