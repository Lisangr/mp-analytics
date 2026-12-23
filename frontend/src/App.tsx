import { useCallback, useEffect, useState } from 'react'
import { AlertCircle, RefreshCw } from 'lucide-react'
import { api, ApiError } from './api/client'
import type { Dashboard, Product, Receipt, SaleLine } from './types/api'
import { Header } from './components/Header'
import { KpiCards } from './components/KpiCards'
import { ProductTable } from './components/ProductTable'
import { MarketplacePanel } from './components/MarketplacePanel'
import { SalesTable } from './components/SalesTable'
import { ReceiptsTable } from './components/ReceiptsTable'
import { SaleBreakdownDrawer } from './components/SaleBreakdownDrawer'
import { ReceiptModal } from './components/ReceiptModal'
import { SaleModal } from './components/SaleModal'
import { Button, Card } from './components/ui'

type Tab = 'sales' | 'receipts'

interface DashboardData {
  dashboard: Dashboard
  sales: SaleLine[]
  receipts: Receipt[]
  products: Product[]
}

type LoadState =
  | { kind: 'loading' }
  | { kind: 'error'; message: string }
  | { kind: 'ready'; data: DashboardData }

function Skeleton({ className = '' }: { className?: string }) {
  return <div className={`animate-pulse rounded-lg bg-slate-200 ${className}`} />
}

function LoadingSkeleton() {
  return (
    <div className="mx-auto max-w-7xl space-y-6 px-4 py-6 sm:px-6">
      <div className="grid grid-cols-2 gap-4 md:grid-cols-3 xl:grid-cols-5">
        {Array.from({ length: 5 }).map((_, i) => (
          <Skeleton key={i} className="h-24" />
        ))}
      </div>
      <div className="grid gap-6 lg:grid-cols-2">
        <Skeleton className="h-72" />
        <Skeleton className="h-72" />
      </div>
      <Skeleton className="h-96 w-full" />
    </div>
  )
}

export default function App() {
  const [state, setState] = useState<LoadState>({ kind: 'loading' })
  const [dateFrom, setDateFrom] = useState('')
  const [dateTo, setDateTo] = useState('')
  const [tab, setTab] = useState<Tab>('sales')
  const [receiptModalOpen, setReceiptModalOpen] = useState(false)
  const [saleModalOpen, setSaleModalOpen] = useState(false)
  const [breakdownSaleId, setBreakdownSaleId] = useState<number | null>(null)
  const [resetting, setResetting] = useState(false)

  const load = useCallback(() => {
    setState({ kind: 'loading' })
    const p = {
      date_from: dateFrom || undefined,
      date_to: dateTo || undefined,
    }
    Promise.all([
      api.getDashboard(p),
      api.getSales(p),
      api.getReceipts({ date_to: p.date_to }),
      api.getProducts(),
    ])
      .then(([dashboard, sales, receipts, products]) =>
        setState({ kind: 'ready', data: { dashboard, sales, receipts, products } }),
      )
      .catch((err) =>
        setState({
          kind: 'error',
          message: err instanceof ApiError ? err.message : 'Не удалось загрузить данные',
        }),
      )
  }, [dateFrom, dateTo])

  useEffect(load, [load])

  const handleResetDemo = async () => {
    setResetting(true)
    try {
      await api.resetDemo()
      load()
    } catch (err) {
      setState({
        kind: 'error',
        message: err instanceof ApiError ? err.message : 'Не удалось сбросить демо-данные',
      })
    } finally {
      setResetting(false)
    }
  }

  const ready = state.kind === 'ready' ? state.data : null

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <Header
        dateFrom={dateFrom}
        dateTo={dateTo}
        onPeriodChange={(from, to) => {
          setDateFrom(from)
          setDateTo(to)
        }}
        onNewReceipt={() => setReceiptModalOpen(true)}
        onNewSale={() => setSaleModalOpen(true)}
        onResetDemo={handleResetDemo}
        resetting={resetting}
      />

      {state.kind === 'loading' && <LoadingSkeleton />}

      {state.kind === 'error' && (
        <div className="mx-auto max-w-7xl px-4 py-16 sm:px-6">
          <Card className="mx-auto max-w-lg p-8 text-center">
            <AlertCircle className="mx-auto h-10 w-10 text-red-500" />
            <h2 className="mt-4 text-lg font-semibold text-slate-900">Не удалось загрузить данные</h2>
            <p className="mt-2 text-sm text-slate-500">{state.message}</p>
            <Button className="mt-5" onClick={load}>
              <RefreshCw className="h-4 w-4" />
              Повторить
            </Button>
          </Card>
        </div>
      )}

      {ready && (
        <main className="mx-auto max-w-7xl space-y-6 px-4 py-6 sm:px-6">
          <KpiCards summary={ready.dashboard.summary} />

          {/* «Эффективность по товарам» на всю ширину — таблица широкая,
              в половине колонки появлялся бы горизонтальный скролл */}
          <div className="grid gap-6">
            <ProductTable rows={ready.dashboard.by_product} />
            <MarketplacePanel rows={ready.dashboard.by_marketplace} />
          </div>

          <div>
            <div className="mb-3 flex gap-1">
              {(
                [
                  { key: 'sales', label: 'Продажи' },
                  { key: 'receipts', label: 'Поступления и остатки партий' },
                ] as const
              ).map((t) => (
                <button
                  key={t.key}
                  onClick={() => setTab(t.key)}
                  className={`rounded-lg px-4 py-2 text-sm font-medium transition-colors ${
                    tab === t.key
                      ? 'bg-white text-indigo-700 shadow-sm ring-1 ring-slate-200'
                      : 'text-slate-500 hover:text-slate-700'
                  }`}
                >
                  {t.label}
                </button>
              ))}
            </div>
            {tab === 'sales' ? (
              <SalesTable rows={ready.sales} onSelect={setBreakdownSaleId} />
            ) : (
              <ReceiptsTable rows={ready.receipts} />
            )}
          </div>
        </main>
      )}

      <SaleBreakdownDrawer saleId={breakdownSaleId} onClose={() => setBreakdownSaleId(null)} />
      <ReceiptModal
        open={receiptModalOpen}
        products={ready?.products ?? []}
        onClose={() => setReceiptModalOpen(false)}
        onCreated={load}
      />
      <SaleModal
        open={saleModalOpen}
        products={ready?.products ?? []}
        onClose={() => setSaleModalOpen(false)}
        onCreated={load}
      />
    </div>
  )
}
