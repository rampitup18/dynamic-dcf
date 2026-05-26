import { fmtPrice, fmtUpside, fmt$ } from '@/lib/formatters';
import { DCFResult, CompanyProfile } from '@/lib/types';

interface Props {
  result: DCFResult;
  company: CompanyProfile;
  recalculating: boolean;
}

export default function ValuationCard({ result, company, recalculating }: Props) {
  const upside = result.upside_downside_pct ?? 0;
  const isUp = upside >= 0;

  return (
    <div className="rounded-xl p-6" style={{ background: 'var(--card)', border: '1px solid var(--border)' }}>
      {/* Main valuation row */}
      <div className="grid grid-cols-3 gap-6 mb-6">
        <div>
          <p className="text-xs text-gray-500 uppercase tracking-wider mb-1">Intrinsic Value</p>
          <p className={`text-3xl font-bold ${recalculating ? 'opacity-40' : ''} transition-opacity`}>
            {fmtPrice(result.price_per_share)}
          </p>
          {recalculating && <p className="text-xs text-blue-400 mt-1">Recalculating…</p>}
        </div>
        <div>
          <p className="text-xs text-gray-500 uppercase tracking-wider mb-1">Market Price</p>
          <p className="text-3xl font-bold text-gray-300">{fmtPrice(company.current_price)}</p>
        </div>
        <div>
          <p className="text-xs text-gray-500 uppercase tracking-wider mb-1">Upside / Downside</p>
          <p className={`text-3xl font-bold ${isUp ? 'text-green-400' : 'text-red-400'}`}>
            {fmtUpside(upside)}
          </p>
        </div>
      </div>

      {/* Secondary metrics */}
      <div className="grid grid-cols-3 gap-4 pt-4" style={{ borderTop: '1px solid var(--border)' }}>
        <Metric label="Enterprise Value" value={fmt$(result.enterprise_value)} />
        <Metric label="PV of FCFs" value={fmt$(result.pv_fcfs)} />
        <Metric label="Terminal Value" value={`${result.terminal_value_pct.toFixed(0)}% of EV`} />
      </div>
    </div>
  );
}

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <p className="text-xs text-gray-500 mb-0.5">{label}</p>
      <p className="text-sm font-medium text-gray-200">{value}</p>
    </div>
  );
}
