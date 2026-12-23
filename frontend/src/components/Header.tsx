import { useState } from 'react'
import { PackagePlus, RotateCcw, ShoppingCart } from 'lucide-react'
import { Button, Input } from './ui'

interface HeaderProps {
  dateFrom: string
  dateTo: string
  onPeriodChange: (from: string, to: string) => void
  onNewReceipt: () => void
  onNewSale: () => void
  onResetDemo: () => void
  resetting: boolean
}

export function Header({
  dateFrom,
  dateTo,
  onPeriodChange,
  onNewReceipt,
  onNewSale,
  onResetDemo,
  resetting,
}: HeaderProps) {
  const [confirming, setConfirming] = useState(false)

  const handleReset = () => {
    if (!confirming) {
      setConfirming(true)
      return
    }
    setConfirming(false)
    onResetDemo()
  }

  return (
    <header className="border-b border-slate-200 bg-white">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center gap-x-6 gap-y-3 px-4 py-3 sm:px-6">
        <div className="flex items-center gap-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-indigo-600 text-sm font-bold text-white">
            MP
          </div>
          <div>
            <h1 className="text-base font-semibold text-slate-900">MP Analytics</h1>
            <p className="text-xs text-slate-500">
              Управленческая аналитика Ozon &amp; Wildberries (FIFO)
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Input
            type="date"
            className="w-auto px-2 py-1.5 text-xs"
            value={dateFrom}
            onChange={(e) => onPeriodChange(e.target.value, dateTo)}
            aria-label="Период с"
          />
          <span className="text-xs text-slate-400">—</span>
          <Input
            type="date"
            className="w-auto px-2 py-1.5 text-xs"
            value={dateTo}
            onChange={(e) => onPeriodChange(dateFrom, e.target.value)}
            aria-label="Период по"
          />
          <Button
            variant="ghost"
            className="px-2 py-1.5 text-xs"
            onClick={() => onPeriodChange('', '')}
          >
            Весь период
          </Button>
        </div>

        <div className="ml-auto flex flex-wrap items-center gap-2">
          <Button variant="outline" onClick={onNewReceipt}>
            <PackagePlus className="h-4 w-4" />
            Поступление
          </Button>
          <Button onClick={onNewSale}>
            <ShoppingCart className="h-4 w-4" />
            Продажа
          </Button>
          <Button variant="outline" onClick={handleReset} disabled={resetting}>
            <RotateCcw className="h-4 w-4" />
            {resetting ? 'Сброс…' : confirming ? 'Подтвердить сброс' : 'Сбросить демо'}
          </Button>
        </div>
      </div>
    </header>
  )
}
