import { SensitivityData } from '@/lib/types';
import { fmtPrice } from '@/lib/formatters';

interface Props {
  sensitivity: SensitivityData;
  currentPrice: number;
  baseWacc: number;
  baseGrowth: number;
}

function cellColor(price: number, current: number): string {
  if (current <= 0 || price <= 0) return '#374151';
  const r = price / current;
  if (r >= 1.30) return '#14532d';
  if (r >= 1.15) return '#166534';
  if (r >= 1.05) return '#15803d';
  if (r >= 0.95) return '#374151';
  if (r >= 0.85) return '#7f1d1d';
  if (r >= 0.70) return '#991b1b';
  return '#450a0a';
}

function cellText(price: number, current: number): string {
  if (current <= 0 || price <= 0) return '#9ca3af';
  const r = price / current;
  return r >= 0.95 && r <= 1.05 ? '#e5e7eb' : r > 1.05 ? '#bbf7d0' : '#fecaca';
}

export default function SensitivityTable({ sensitivity, currentPrice, baseWacc, baseGrowth }: Props) {
  const { wacc_range, growth_range, prices } = sensitivity;

  return (
    <div>
      <h2 className="text-sm font-semibold text-gray-400 uppercase tracking-wider mb-3">
        Sensitivity — Implied Price per Share
        <span className="ml-2 text-xs font-normal normal-case text-gray-600">WACC vs. Terminal Growth</span>
      </h2>
      <div className="overflow-x-auto rounded-xl" style={{ border: '1px solid var(--border)' }}>
        <table className="w-full text-xs">
          <thead>
            <tr style={{ background: 'var(--card)' }}>
              <th className="px-3 py-2 text-left text-gray-500 font-medium">WACC \ g</th>
              {growth_range.map((g) => (
                <th
                  key={g}
                  className="px-3 py-2 text-center font-medium"
                  style={{ color: Math.abs(g - baseGrowth) < 0.001 ? '#93c5fd' : '#6b7280' }}
                >
                  {(g * 100).toFixed(1)}%
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {wacc_range.map((wacc, wi) => (
              <tr key={wacc}>
                <td
                  className="px-3 py-2 font-medium tabular-nums"
                  style={{ color: Math.abs(wacc - baseWacc) < 0.001 ? '#93c5fd' : '#6b7280', background: 'var(--card)' }}
                >
                  {(wacc * 100).toFixed(1)}%
                </td>
                {growth_range.map((g, gi) => {
                  const price = prices[wi]?.[gi] ?? 0;
                  const isBase = Math.abs(wacc - baseWacc) < 0.001 && Math.abs(g - baseGrowth) < 0.001;
                  return (
                    <td
                      key={g}
                      className="px-3 py-2 text-center tabular-nums"
                      style={{
                        background: cellColor(price, currentPrice),
                        color: cellText(price, currentPrice),
                        outline: isBase ? '2px solid #3b82f6' : undefined,
                        outlineOffset: isBase ? '-2px' : undefined,
                        fontWeight: isBase ? 700 : 400,
                      }}
                    >
                      {price > 0 ? fmtPrice(price) : '—'}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="mt-2 flex items-center gap-4 text-xs text-gray-600">
        <span>
          <span className="inline-block w-3 h-3 rounded-sm mr-1" style={{ background: '#15803d' }} />
          Upside
        </span>
        <span>
          <span className="inline-block w-3 h-3 rounded-sm mr-1" style={{ background: '#374151' }} />
          Near current
        </span>
        <span>
          <span className="inline-block w-3 h-3 rounded-sm mr-1" style={{ background: '#991b1b' }} />
          Downside
        </span>
        <span className="ml-auto text-blue-400/60">Blue border = current assumptions</span>
      </div>
    </div>
  );
}
