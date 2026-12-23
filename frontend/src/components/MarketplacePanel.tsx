import type { MarketplaceRow } from '../types/api'
import { formatRub, formatMargin } from '../lib/formatters'
import { Card, CardHeader } from './ui'

interface MarketplacePanelProps {
  rows: MarketplaceRow[]
}

const MP_LABELS: Record<string, string> = { ozon: 'Ozon', wb: 'Wildberries' }
const CATEGORY_LABELS: Record<string, string> = {
  commission: 'Комиссия',
  logistics: 'Логистика',
  ads: 'Реклама',
  storage: 'Хранение',
  other: 'Прочее',
}
const CATEGORY_COLORS: Record<string, string> = {
  commission: 'bg-indigo-500',
  logistics: 'bg-sky-500',
  ads: 'bg-amber-500',
  storage: 'bg-slate-400',
  other: 'bg-slate-300',
}

export function MarketplacePanel({ rows }: MarketplacePanelProps) {
  return (
    <Card>
      <CardHeader title="Маркетплейсы и расходы" subtitle="Эффективность площадок и структура затрат" />
      <div className="grid gap-4 p-5 sm:grid-cols-2">
        {rows.map((row) => {
          const totalExpenses = row.expenses_kop
          const categories = Object.entries(row.expenses_by_category).sort(
            (a, b) => b[1] - a[1],
          )
          return (
            <div key={row.marketplace} className="rounded-lg border border-slate-200 p-4">
              <div className="flex items-baseline justify-between">
                <h3 className="text-sm font-semibold text-slate-900">
                  {MP_LABELS[row.marketplace] ?? row.marketplace}
                </h3>
                <span className="tabular-nums text-xs text-slate-500">
                  маржа {formatMargin(row.margin_pct)}
                </span>
              </div>
              <dl className="tabular-nums mt-3 space-y-1 text-sm">
                <div className="flex justify-between">
                  <dt className="text-slate-500">Выручка</dt>
                  <dd className="font-medium text-slate-900">{formatRub(row.revenue_kop)}</dd>
                </div>
                <div className="flex justify-between">
                  <dt className="text-slate-500">COGS</dt>
                  <dd className="text-slate-700">{formatRub(row.cogs_kop)}</dd>
                </div>
                <div className="flex justify-between">
                  <dt className="text-slate-500">Расходы</dt>
                  <dd className="text-slate-700">{formatRub(row.expenses_kop)}</dd>
                </div>
                <div className="flex justify-between border-t border-slate-100 pt-1">
                  <dt className="font-medium text-slate-700">Прибыль</dt>
                  <dd className={`font-semibold ${row.profit_kop < 0 ? 'text-red-600' : 'text-emerald-700'}`}>
                    {formatRub(row.profit_kop)}
                  </dd>
                </div>
              </dl>

              {totalExpenses > 0 && (
                <div className="mt-4">
                  <div className="flex h-2.5 w-full overflow-hidden rounded-full bg-slate-100">
                    {categories.map(([cat, amount]) => (
                      <div
                        key={cat}
                        className={CATEGORY_COLORS[cat] ?? 'bg-slate-400'}
                        style={{ width: `${(amount / totalExpenses) * 100}%` }}
                        title={`${CATEGORY_LABELS[cat] ?? cat}: ${formatRub(amount)}`}
                      />
                    ))}
                  </div>
                  <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-600">
                    {categories.map(([cat, amount]) => (
                      <span key={cat} className="inline-flex items-center gap-1.5">
                        <span
                          className={`inline-block h-2 w-2 rounded-full ${CATEGORY_COLORS[cat] ?? 'bg-slate-400'}`}
                        />
                        {CATEGORY_LABELS[cat] ?? cat} · {formatRub(amount)}
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )
        })}
        {rows.length === 0 && (
          <p className="col-span-2 py-6 text-center text-sm text-slate-400">
            Нет данных за выбранный период
          </p>
        )}
      </div>
    </Card>
  )
}
