import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import App from './App'
import { api } from './api/client'
import type { Dashboard, SaleBreakdown, SaleLine } from './types/api'

vi.mock('./api/client', async (importOriginal) => {
  const actual = await importOriginal<typeof import('./api/client')>()
  return {
    ...actual,
    api: {
      ...actual.api,
      getDashboard: vi.fn(),
      getSales: vi.fn(),
      getReceipts: vi.fn(),
      getProducts: vi.fn(),
      getSaleBreakdown: vi.fn(),
    },
  }
})

const dashboard: Dashboard = {
  period: { date_from: null, date_to: null },
  date_bounds: { min_date: '2026-12-01', max_date: '2026-12-07' },
  summary: {
    revenue_kop: 690000,
    cogs_kop: 400000,
    expenses_kop: 129000,
    profit_kop: 161000,
    margin_pct: 23.33,
    stock_value_kop: 280000,
    stock_qty: 4,
  },
  expenses_by_category: { commission: 69000, logistics: 27000, ads: 33000 },
  by_product: [
    {
      product_id: 1,
      internal_sku: 'SKU-A',
      product_name: 'Товар А',
      revenue_kop: 450000,
      cogs_kop: 280000,
      expenses_kop: 85000,
      profit_kop: 85000,
      margin_pct: 18.89,
      stock_qty: 1,
      stock_value_kop: 100000,
    },
  ],
  by_marketplace: [
    {
      marketplace: 'ozon',
      revenue_kop: 540000,
      cogs_kop: 280000,
      expenses_kop: 119000,
      profit_kop: 141000,
      margin_pct: 26.11,
      expenses_by_category: { commission: 54000, logistics: 22000, ads: 23000 },
    },
  ],
}

const sales: SaleLine[] = [
  {
    sale_id: 1,
    product_id: 1,
    internal_sku: 'SKU-A',
    product_name: 'Товар А',
    marketplace: 'ozon',
    op_type: 'sale',
    sold_at: '2026-12-05',
    quantity: 2,
    unit_price_kop: 150000,
    revenue_kop: 300000,
    cogs_kop: 180000,
    expenses_kop: 55000,
    profit_kop: 65000,
  },
]

const breakdown: SaleBreakdown = {
  sale: sales[0],
  fifo: [
    { batch_id: 1, received_at: '2026-12-01', quantity: 1, unit_cost_kop: 80000, line_kop: 80000 },
    { batch_id: 2, received_at: '2026-12-03', quantity: 1, unit_cost_kop: 100000, line_kop: 100000 },
  ],
  expenses: [
    { category: 'commission', amount_kop: 30000 },
    { category: 'logistics', amount_kop: 10000 },
    { category: 'ads', amount_kop: 15000 },
  ],
  expenses_kop: 55000,
  cogs_kop: 180000,
  profit_kop: 65000,
  margin_pct: 21.67,
}

describe('App dashboard', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    vi.mocked(api.getDashboard).mockResolvedValue(dashboard)
    vi.mocked(api.getSales).mockResolvedValue(sales)
    vi.mocked(api.getReceipts).mockResolvedValue([])
    vi.mocked(api.getProducts).mockResolvedValue([])
    vi.mocked(api.getSaleBreakdown).mockResolvedValue(breakdown)
  })

  it('отображает эталонные KPI и детализацию FIFO-партий в drawer', async () => {
    const user = userEvent.setup()
    render(<App />)

    // KPI: выручка 6 900 ₽, прибыль 1 610 ₽, маржа 23,33 %, остатки 2 800 ₽
    expect((await screen.findAllByText(/6\s*900/)).length).toBeGreaterThan(0)
    expect((await screen.findAllByText(/1\s*610/)).length).toBeGreaterThan(0)
    expect((await screen.findAllByText(/23,33/)).length).toBeGreaterThan(0)
    expect((await screen.findAllByText(/2\s*800/)).length).toBeGreaterThan(0)

    // Клик по продаже 05.12 → drawer с FIFO-партиями 800 ₽ и 1 000 ₽
    await user.click(screen.getByText('05.12.2026'))
    expect(await screen.findByText('Детализация продажи')).toBeInTheDocument()
    expect((await screen.findAllByText(/^800\s*₽$/)).length).toBeGreaterThan(0)
    expect((await screen.findAllByText(/^1\s*000\s*₽$/)).length).toBeGreaterThan(0)
    expect(api.getSaleBreakdown).toHaveBeenCalledWith(1)
  })
})
