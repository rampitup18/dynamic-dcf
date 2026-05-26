import { ProjectedYear } from '@/lib/types';
import { fmt$, fmtPct } from '@/lib/formatters';

interface Props {
  years: ProjectedYear[];
}

export default function ProjectionTable({ years }: Props) {
  const rows: { label: string; bold?: boolean; green?: boolean; fmt: (y: ProjectedYear) => string }[] = [
    { label: 'Growth Rate', fmt: (y) => fmtPct(y.growth_rate) },
    { label: 'Revenue', bold: true, fmt: (y) => fmt$(y.revenue) },
    { label: 'EBIT', fmt: (y) => fmt$(y.ebit) },
    { label: 'EBIT Margin', fmt: (y) => fmtPct(y.ebit / y.revenue) },
    { label: 'NOPAT', fmt: (y) => fmt$(y.nopat) },
    { label: '+ D&A', fmt: (y) => fmt$(y.da) },
    { label: '− CapEx', fmt: (y) => fmt$(y.capex) },
    { label: '− ΔNWC', fmt: (y) => fmt$(y.delta_nwc) },
    { label: 'Free Cash Flow', bold: true, green: true, fmt: (y) => fmt$(y.fcf) },
    { label: 'PV of FCF', fmt: (y) => fmt$(y.pv_fcf) },
  ];

  const dividerAbove = new Set(['NOPAT', 'Free Cash Flow']);

  return (
    <div>
      <h2 className="text-sm font-semibold text-gray-400 uppercase tracking-wider mb-3">
        5-Year Projections
      </h2>
      <div className="overflow-x-auto rounded-xl" style={{ border: '1px solid var(--border)' }}>
        <table className="w-full text-sm">
          <thead>
            <tr style={{ background: 'var(--card)' }}>
              <th className="px-4 py-3 text-left text-xs text-gray-500 font-medium w-36">($)</th>
              {years.map((y) => (
                <th key={y.year} className="px-4 py-3 text-right text-xs text-gray-300 font-semibold">
                  {y.label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row, i) => (
              <tr
                key={row.label}
                style={{
                  background: i % 2 === 0 ? 'var(--surface)' : 'var(--card)',
                  borderTop: dividerAbove.has(row.label) ? '1px solid var(--border)' : undefined,
                }}
              >
                <td
                  className={`px-4 py-2.5 text-xs ${
                    row.bold ? 'font-semibold text-gray-200' : 'text-gray-400'
                  }`}
                >
                  {row.label}
                </td>
                {years.map((y) => (
                  <td
                    key={y.year}
                    className={`px-4 py-2.5 text-right tabular-nums text-xs ${
                      row.green
                        ? 'font-semibold text-green-400'
                        : row.bold
                        ? 'text-gray-200'
                        : 'text-gray-400'
                    }`}
                  >
                    {row.fmt(y)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
