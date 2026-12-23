import type {
  Dashboard,
  Product,
  Receipt,
  SaleBreakdown,
  SaleLine,
} from '../types/api'

export class ApiError extends Error {
  constructor(
    message: string,
    public status?: number,
  ) {
    super(message)
    this.name = 'ApiError'
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response
  try {
    res = await fetch(path, {
      headers: init?.body ? { 'Content-Type': 'application/json' } : undefined,
      ...init,
    })
  } catch {
    throw new ApiError('Сервер недоступен. Проверьте подключение и повторите попытку.')
  }
  if (!res.ok) {
    let detail = `Ошибка ${res.status}`
    try {
      const body = await res.json()
      if (body?.detail) detail = String(body.detail)
    } catch {
      // ignore
    }
    throw new ApiError(detail, res.status)
  }
  return res.json() as Promise<T>
}

export interface PeriodParams {
  date_from?: string
  date_to?: string
}

function qs(params: PeriodParams): string {
  const search = new URLSearchParams()
  if (params.date_from) search.set('date_from', params.date_from)
  if (params.date_to) search.set('date_to', params.date_to)
  const s = search.toString()
  return s ? `?${s}` : ''
}

export interface ReceiptCreateBody {
  product_id: number
  received_at: string
  quantity: number
  unit_cost_kop: number
  source_doc?: string
}

export interface SaleCreateBody {
  product_id: number
  marketplace: 'ozon' | 'wb'
  sold_at: string
  quantity: number
  unit_price_kop: number
  commission_kop?: number
  logistics_kop?: number
  ads_kop?: number
}

export const api = {
  getHealth: () => request<{ status: string }>('/api/health'),

  getDashboard: (params: PeriodParams = {}) =>
    request<Dashboard>(`/api/dashboard${qs(params)}`),

  getProducts: () => request<Product[]>('/api/products'),

  getSales: (params: PeriodParams = {}) => request<SaleLine[]>(`/api/sales${qs(params)}`),

  getSaleBreakdown: (id: number) => request<SaleBreakdown>(`/api/sales/${id}/breakdown`),

  getReceipts: (params: { date_to?: string } = {}) =>
    request<Receipt[]>(`/api/receipts${qs(params)}`),

  createReceipt: (body: ReceiptCreateBody) =>
    request<Receipt>('/api/receipts', { method: 'POST', body: JSON.stringify(body) }),

  createSale: (body: SaleCreateBody) =>
    request<SaleBreakdown>('/api/sales', { method: 'POST', body: JSON.stringify(body) }),

  resetDemo: () => request<{ ok: boolean }>('/api/demo/reset', { method: 'POST' }),
}
