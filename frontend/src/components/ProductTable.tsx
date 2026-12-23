import type { ProductRow } from '../types/api'
import { formatRub, formatNumber, formatMargin } from '../lib/formatters'
import { Card, CardHeader } from './ui'

interface ProductTableProps {
  rows: ProductRow[]
}

function marginBarClass(margin: number | null): string {
  if (margin === null) return 'bg-slate-200'
  if (margin < 0) return 'bg-red-500'
  if (margin < 15) return 'bg-amber-500'
  return 'bg-emerald-500'
}

const moneyCell = 'tabular-nums whitespace-nowrap px-3 py-2.5 text-right text-slate-700'

export function ProductTable({ rows }: ProductTableProps) {
  return (
    <Card>
      <CardHeader title="Эффективность по товарам" subtitle="FIFO-прибыль и остатки на конец периода" />
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-slate-100 text-left text-xs uppercase tracking-wide text-slate-500">
              <th className="px-3 py-2.5 font-medium">Товар</th>
              <th className="px-3 py-2.5 text-right font-medium">Выручка</th>
              <th className="px-3 py-2.5 text-right font-medium">COGS</th>
              <th className="px-3 py-2.5 text-right font-medium">Расходы</th>
              <th className="px-3 py-2.5 text-right font-medium">Прибыль</th>
              <th className="px-3 py-2.5 font-medium">Маржа</th>
              <th className="px-3 py-2.5 text-right font-medium">Остаток</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.product_id} className="border-b border-slate-50 last:border-0">
                <td className="px-3 py-2.5">
                  <div className="whitespace-nowrap font-medium text-slate-900">{row.product_name}</div>
                  <div className="whitespace-nowrap text-xs text-slate-500">{row.internal_sku}</div>
                </td>
                <td className={moneyCell}>{formatRub(row.revenue_kop)}</td>
                <td className={moneyCell}>{formatRub(row.cogs_kop)}</td>
                <td className={moneyCell}>{formatRub(row.expenses_kop)}</td>
                <td
                  className={`tabular-nums whitespace-nowrap px-3 py-2.5 text-right font-medium ${
                    row.profit_kop < 0 ? 'text-red-600' : 'text-slate-900'
                  }`}
                >
                  {formatRub(row.profit_kop)}
                </td>
                <td className="px-3 py-2.5">
                  <div className="flex items-center gap-2">
                    <div className="h-1.5 w-16 shrink-0 overflow-hidden rounded-full bg-slate-100">
                      <div
                        className={`h-full rounded-full ${marginBarClass(row.margin_pct)}`}
                        style={{
                          width: `${Math.min(Math.max(row.margin_pct ?? 0, 0), 100)}%`,
                        }}
                      />
                    </div>
                    <span className="tabular-nums whitespace-nowrap text-xs text-slate-600">
                      {formatMargin(row.margin_pct)}
                    </span>
                  </div>
                </td>
                <td className="tabular-nums whitespace-nowrap px-3 py-2.5 text-right text-slate-700">
                  {formatNumber(row.stock_qty)} шт
                  <div className="text-xs text-slate-500">{formatRub(row.stock_value_kop)}</div>
                </td>
              </tr>
            ))}
            {rows.length === 0 && (
              <tr>
                <td colSpan={7} className="px-3 py-8 text-center text-sm text-slate-400">
                  Нет данных за выбранный период
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </Card>
  )
}
