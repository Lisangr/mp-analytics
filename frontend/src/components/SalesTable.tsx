import type { SaleLine } from '../types/api'
import { formatIsoDate, formatRub, formatNumber } from '../lib/formatters'
import { Card, CardHeader } from './ui'

interface SalesTableProps {
  rows: SaleLine[]
  onSelect: (saleId: number) => void
}

const MP_LABELS: Record<string, string> = { ozon: 'Ozon', wb: 'WB' }

export function SalesTable({ rows, onSelect }: SalesTableProps) {
  return (
    <Card>
      <CardHeader title="Продажи" subtitle="Клик по строке — детализация FIFO и расходов" />
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-slate-100 text-left text-xs uppercase tracking-wide text-slate-500">
              <th className="px-5 py-3 font-medium">Дата</th>
              <th className="px-3 py-3 font-medium">Площадка</th>
              <th className="px-3 py-3 font-medium">Товар</th>
              <th className="px-3 py-3 text-right font-medium">Кол-во</th>
              <th className="px-3 py-3 text-right font-medium">Цена</th>
              <th className="px-3 py-3 text-right font-medium">Выручка</th>
              <th className="px-3 py-3 text-right font-medium">COGS</th>
              <th className="px-3 py-3 text-right font-medium">Расходы</th>
              <th className="px-5 py-3 text-right font-medium">Прибыль</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr
                key={row.sale_id}
                onClick={() => onSelect(row.sale_id)}
                className="cursor-pointer border-b border-slate-50 transition-colors last:border-0 hover:bg-indigo-50/50"
              >
                <td className="tabular-nums px-5 py-3 text-slate-700">{formatIsoDate(row.sold_at)}</td>
                <td className="px-3 py-3">
                  <span className="rounded-full bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-700 ring-1 ring-slate-200">
                    {MP_LABELS[row.marketplace] ?? row.marketplace}
                  </span>
                </td>
                <td className="px-3 py-3">
                  <div className="font-medium text-slate-900">{row.product_name}</div>
                  <div className="text-xs text-slate-500">{row.internal_sku}</div>
                </td>
                <td className="tabular-nums px-3 py-3 text-right text-slate-700">
                  {formatNumber(row.quantity)}
                </td>
                <td className="tabular-nums px-3 py-3 text-right text-slate-700">
                  {formatRub(row.unit_price_kop)}
                </td>
                <td className="tabular-nums px-3 py-3 text-right text-slate-700">
                  {formatRub(row.revenue_kop)}
                </td>
                <td className="tabular-nums px-3 py-3 text-right text-slate-700">
                  {formatRub(row.cogs_kop)}
                </td>
                <td className="tabular-nums px-3 py-3 text-right text-slate-700">
                  {formatRub(row.expenses_kop)}
                </td>
                <td
                  className={`tabular-nums px-5 py-3 text-right font-medium ${
                    row.profit_kop < 0 ? 'text-red-600' : 'text-slate-900'
                  }`}
                >
                  {formatRub(row.profit_kop)}
                </td>
              </tr>
            ))}
            {rows.length === 0 && (
              <tr>
                <td colSpan={9} className="px-5 py-8 text-center text-sm text-slate-400">
                  Нет продаж за выбранный период
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </Card>
  )
}
