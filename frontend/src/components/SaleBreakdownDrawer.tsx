import { useEffect, useState } from 'react'
import { api, ApiError } from '../api/client'
import type { SaleBreakdown } from '../types/api'
import { formatIsoDate, formatRub, formatNumber, formatMargin } from '../lib/formatters'
import { Modal } from './Modal'

const MP_LABELS: Record<string, string> = { ozon: 'Ozon', wb: 'Wildberries' }
const CATEGORY_LABELS: Record<string, string> = {
  commission: 'Комиссия',
  logistics: 'Логистика',
  ads: 'Реклама',
  storage: 'Хранение',
  other: 'Прочее',
}

interface SaleBreakdownDrawerProps {
  saleId: number | null
  onClose: () => void
}

export function SaleBreakdownDrawer({ saleId, onClose }: SaleBreakdownDrawerProps) {
  const [data, setData] = useState<SaleBreakdown | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    if (saleId === null) {
      setData(null)
      setError('')
      return
    }
    setData(null)
    setError('')
    api
      .getSaleBreakdown(saleId)
      .then(setData)
      .catch((err) =>
        setError(err instanceof ApiError ? err.message : 'Не удалось загрузить детализацию'),
      )
  }, [saleId])

  const sale = data?.sale
  const margin = data?.margin_pct

  return (
    <Modal open={saleId !== null} onClose={onClose} title="Детализация продажи" wide>
      {error && <p className="py-6 text-center text-sm text-red-600">{error}</p>}
      {!data && !error && <p className="py-6 text-center text-sm text-slate-400">Загрузка…</p>}

      {data && sale && (
        <div className="space-y-5">
          <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-slate-600">
            <span className="font-medium text-slate-900">
              {formatIsoDate(sale.sold_at)} · {MP_LABELS[sale.marketplace] ?? sale.marketplace}
            </span>
            <span>
              {sale.product_name} ({sale.internal_sku})
            </span>
            <span>
              {formatNumber(sale.quantity)} шт × {formatRub(sale.unit_price_kop)}
            </span>
          </div>

          {/* Формула прибыли */}
          <div className="rounded-lg bg-slate-50 p-4 text-sm">
            <p className="tabular-nums text-slate-700">
              Выручка {formatRub(sale.revenue_kop)} − FIFO {formatRub(data.cogs_kop)} − Расходы{' '}
              {formatRub(data.expenses_kop)} ={' '}
              <span className={`font-semibold ${data.profit_kop < 0 ? 'text-red-600' : 'text-emerald-700'}`}>
                Прибыль {formatRub(data.profit_kop)}
              </span>
              {margin !== null && margin !== undefined && (
                <span className="text-slate-500">
                  {' '}
                  (Маржа {formatMargin(margin ?? null)})
                </span>
              )}
            </p>
          </div>

          <div>
            <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
              Списанные партии FIFO
            </h3>
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-slate-100 text-left text-xs text-slate-500">
                  <th className="py-2 font-medium">Партия от</th>
                  <th className="py-2 text-right font-medium">Кол-во</th>
                  <th className="py-2 text-right font-medium">Себестоимость</th>
                  <th className="py-2 text-right font-medium">Сумма</th>
                </tr>
              </thead>
              <tbody>
                {data.fifo.map((line) => (
                  <tr key={line.batch_id} className="border-b border-slate-50 last:border-0">
                    <td className="tabular-nums py-2 text-slate-700">{formatIsoDate(line.received_at)}</td>
                    <td className="tabular-nums py-2 text-right text-slate-700">
                      {formatNumber(line.quantity)}
                    </td>
                    <td className="tabular-nums py-2 text-right text-slate-700">
                      {formatRub(line.unit_cost_kop)}
                    </td>
                    <td className="tabular-nums py-2 text-right font-medium text-slate-900">
                      {formatRub(line.line_kop)}
                    </td>
                  </tr>
                ))}
                {data.fifo.length === 0 && (
                  <tr>
                    <td colSpan={4} className="py-4 text-center text-sm text-slate-400">
                      Нет FIFO-списаний
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>

          <div>
            <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
              Расходы по статьям
            </h3>
            <ul className="space-y-1 text-sm">
              {data.expenses.map((e) => (
                <li key={e.category} className="flex justify-between">
                  <span className="text-slate-600">{CATEGORY_LABELS[e.category] ?? e.category}</span>
                  <span className="tabular-nums font-medium text-slate-900">
                    {formatRub(e.amount_kop)}
                  </span>
                </li>
              ))}
              {data.expenses.length === 0 && (
                <li className="text-sm text-slate-400">Расходов нет</li>
              )}
            </ul>
          </div>
        </div>
      )}
    </Modal>
  )
}
