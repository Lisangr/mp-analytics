import type { Receipt } from '../types/api'
import { formatIsoDate, formatRub, formatNumber } from '../lib/formatters'
import { Card, CardHeader } from './ui'

interface ReceiptsTableProps {
  rows: Receipt[]
}

export function ReceiptsTable({ rows }: ReceiptsTableProps) {
  return (
    <Card>
      <CardHeader
        title="Поступления и остатки партий"
        subtitle="Списано FIFO / осталось на конец периода"
      />
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-slate-100 text-left text-xs uppercase tracking-wide text-slate-500">
              <th className="px-5 py-3 font-medium">Товар</th>
              <th className="px-3 py-3 font-medium">Партия от</th>
              <th className="px-3 py-3 text-right font-medium">Закуплено</th>
              <th className="px-3 py-3 font-medium">Списано / остаток</th>
              <th className="px-3 py-3 text-right font-medium">Цена закупки</th>
              <th className="px-5 py-3 text-right font-medium">Стоимость остатка</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => {
              const allocatedPct =
                row.quantity > 0 ? Math.min((row.allocated_qty / row.quantity) * 100, 100) : 0
              return (
                <tr key={row.batch_id} className="border-b border-slate-50 last:border-0">
                  <td className="px-5 py-3">
                    <div className="font-medium text-slate-900">{row.product_name}</div>
                    <div className="text-xs text-slate-500">{row.internal_sku}</div>
                  </td>
                  <td className="tabular-nums px-3 py-3 text-slate-700">
                    {formatIsoDate(row.received_at)}
                  </td>
                  <td className="tabular-nums px-3 py-3 text-right text-slate-700">
                    {formatNumber(row.quantity)} шт
                  </td>
                  <td className="px-3 py-3">
                    <div className="flex items-center gap-2">
                      <div className="h-1.5 w-20 overflow-hidden rounded-full bg-slate-100">
                        <div
                          className="h-full rounded-full bg-indigo-500"
                          style={{ width: `${allocatedPct}%` }}
                        />
                      </div>
                      <span className="tabular-nums text-xs text-slate-600">
                        {formatNumber(row.allocated_qty)} / {formatNumber(row.remaining_qty)} шт
                      </span>
                    </div>
                  </td>
                  <td className="tabular-nums px-3 py-3 text-right text-slate-700">
                    {formatRub(row.unit_cost_kop)}
                  </td>
                  <td className="tabular-nums px-5 py-3 text-right font-medium text-slate-900">
                    {formatRub(row.remaining_value_kop)}
                  </td>
                </tr>
              )
            })}
            {rows.length === 0 && (
              <tr>
                <td colSpan={6} className="px-5 py-8 text-center text-sm text-slate-400">
                  Нет партий
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </Card>
  )
}
