import type { Dashboard } from '../types/api'
import { formatRub, formatNumber, formatMargin } from '../lib/formatters'
import { Card } from './ui'

interface KpiCardsProps {
  summary: Dashboard['summary']
}

function KpiCard({
  label,
  value,
  hint,
  badge,
}: {
  label: string
  value: string
  hint?: string
  badge?: string
}) {
  return (
    <Card className="p-4">
      <p className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</p>
      <p className="tabular-nums mt-1 text-xl font-semibold text-slate-900">{value}</p>
      <div className="mt-1 flex items-center gap-2 text-xs text-slate-500">
        {hint && <span>{hint}</span>}
        {badge && (
          <span className="rounded-full bg-indigo-50 px-2 py-0.5 font-medium text-indigo-700 ring-1 ring-indigo-200">
            {badge}
          </span>
        )}
      </div>
    </Card>
  )
}

export function KpiCards({ summary }: KpiCardsProps) {
  return (
    <div className="grid grid-cols-2 gap-4 md:grid-cols-3 xl:grid-cols-5">
      <KpiCard label="Выручка" value={formatRub(summary.revenue_kop)} />
      <KpiCard label="Себестоимость (FIFO)" value={formatRub(summary.cogs_kop)} />
      <KpiCard label="Расходы" value={formatRub(summary.expenses_kop)} />
      <KpiCard
        label="Прибыль"
        value={formatRub(summary.profit_kop)}
        badge={formatMargin(summary.margin_pct)}
      />
      <KpiCard
        label="Деньги в остатках"
        value={formatRub(summary.stock_value_kop)}
        hint={`${formatNumber(summary.stock_qty)} шт · на конец периода`}
      />
    </div>
  )
}
