'use client';

import { useState } from 'react';
import { DCFAssumptions, AIAssumptions } from '@/lib/types';

interface Props {
  assumptions: DCFAssumptions;
  aiAssumptions: AIAssumptions;
  onChange: (key: keyof DCFAssumptions, value: number) => void;
}

const ASSUMPTION_META: {
  key: keyof DCFAssumptions;
  label: string;
  hint: string;
  isPct: boolean;
}[] = [
  { key: 'revenue_growth_rate', label: 'Revenue Growth', hint: 'Annual top-line growth rate', isPct: true },
  { key: 'ebit_margin', label: 'EBIT Margin', hint: 'Operating income as % of revenue', isPct: true },
  { key: 'tax_rate', label: 'Tax Rate', hint: 'Effective corporate tax rate', isPct: true },
  { key: 'da_pct_revenue', label: 'D&A / Revenue', hint: 'Depreciation & amortisation as % of revenue', isPct: true },
  { key: 'capex_pct_revenue', label: 'CapEx / Revenue', hint: 'Capital expenditure as % of revenue', isPct: true },
  { key: 'nwc_pct_revenue', label: 'NWC / Revenue', hint: 'Net working capital as % of revenue', isPct: true },
  { key: 'wacc', label: 'WACC', hint: 'Weighted average cost of capital', isPct: true },
  { key: 'terminal_growth_rate', label: 'Terminal Growth', hint: 'Long-run perpetuity growth rate', isPct: true },
];

const CONFIDENCE_COLORS: Record<string, string> = {
  high: 'text-green-400 bg-green-400/10',
  medium: 'text-amber-400 bg-amber-400/10',
  low: 'text-red-400 bg-red-400/10',
};

export default function AssumptionsPanel({ assumptions, aiAssumptions, onChange }: Props) {
  return (
    <div>
      <h2 className="text-sm font-semibold text-gray-400 uppercase tracking-wider mb-3">
        Model Assumptions
        <span className="ml-2 text-xs font-normal text-blue-400 normal-case">— edit any value to update the model</span>
      </h2>
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {ASSUMPTION_META.map((meta) => (
          <AssumptionCard
            key={meta.key}
            meta={meta}
            value={assumptions[meta.key]}
            source={aiAssumptions[meta.key]}
            onChange={(v) => onChange(meta.key, v)}
          />
        ))}
      </div>
    </div>
  );
}

function AssumptionCard({
  meta,
  value,
  source,
  onChange,
}: {
  meta: (typeof ASSUMPTION_META)[0];
  value: number;
  source: { source_text: string; confidence: string; is_ai_suggested: boolean };
  onChange: (v: number) => void;
}) {
  const [expanded, setExpanded] = useState(false);
  const displayValue = meta.isPct ? (value * 100).toFixed(1) : value.toFixed(2);

  const handleBlur = (e: React.FocusEvent<HTMLInputElement>) => {
    const raw = parseFloat(e.target.value);
    if (!isNaN(raw)) {
      onChange(meta.isPct ? raw / 100 : raw);
    }
  };

  const confidenceClass = CONFIDENCE_COLORS[source.confidence] ?? CONFIDENCE_COLORS.medium;

  return (
    <div
      className="rounded-lg p-3 flex flex-col gap-2"
      style={{ background: 'var(--card)', border: '1px solid var(--border)' }}
    >
      <div className="flex items-center justify-between">
        <span className="text-xs text-gray-400">{meta.label}</span>
        <span className={`text-xs px-1.5 py-0.5 rounded font-medium ${confidenceClass}`}>
          {source.confidence}
        </span>
      </div>

      <div className="flex items-baseline gap-1">
        <input
          type="number"
          defaultValue={displayValue}
          key={displayValue}
          onBlur={handleBlur}
          step="0.1"
          className="w-full bg-transparent text-white text-xl font-bold outline-none focus:text-blue-300 transition-colors"
          style={{ minWidth: 0 }}
        />
        {meta.isPct && <span className="text-gray-500 text-sm">%</span>}
      </div>

      <button
        onClick={() => setExpanded((p) => !p)}
        className="text-left text-xs text-gray-600 hover:text-gray-400 transition-colors line-clamp-1"
      >
        {expanded ? source.source_text : source.source_text.slice(0, 55) + (source.source_text.length > 55 ? '…' : '')}
      </button>

      {source.is_ai_suggested && (
        <span className="text-xs text-blue-500/70">AI suggested</span>
      )}
    </div>
  );
}
