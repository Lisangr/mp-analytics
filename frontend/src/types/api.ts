export interface ProductListing {
  marketplace: string
  external_sku: string
  external_id: string | null
}

export interface Product {
  id: number
  internal_sku: string
  name: string
  listings: ProductListing[]
}

export interface ProductRow {
  product_id: number
  internal_sku: string
  product_name: string
  revenue_kop: number
  cogs_kop: number
  expenses_kop: number
  profit_kop: number
  margin_pct: number | null
  stock_qty: number
  stock_value_kop: number
}

export interface MarketplaceRow {
  marketplace: string
  revenue_kop: number
  cogs_kop: number
  expenses_kop: number
  profit_kop: number
  margin_pct: number | null
  expenses_by_category: Record<string, number>
}

export interface Dashboard {
  period: { date_from: string | null; date_to: string | null }
  date_bounds: { min_date: string | null; max_date: string | null }
  summary: {
    revenue_kop: number
    cogs_kop: number
    expenses_kop: number
    profit_kop: number
    margin_pct: number | null
    stock_value_kop: number
    stock_qty: number
  }
  expenses_by_category: Record<string, number>
  by_product: ProductRow[]
  by_marketplace: MarketplaceRow[]
}

export interface SaleLine {
  sale_id: number
  product_id: number
  internal_sku: string
  product_name: string
  marketplace: string
  op_type: string
  sold_at: string
  quantity: number
  unit_price_kop: number
  revenue_kop: number
  cogs_kop: number
  expenses_kop: number
  profit_kop: number
}

export interface Receipt {
  batch_id: number
  product_id: number
  internal_sku: string
  product_name: string
  received_at: string
  quantity: number
  allocated_qty: number
  remaining_qty: number
  unit_cost_kop: number
  remaining_value_kop: number
}

export interface FifoLine {
  batch_id: number
  received_at: string
  quantity: number
  unit_cost_kop: number
  line_kop: number
}

export interface ExpenseLine {
  category: string
  amount_kop: number
}

export interface SaleBreakdown {
  sale: SaleLine
  fifo: FifoLine[]
  expenses: ExpenseLine[]
  expenses_kop: number
  cogs_kop: number
  profit_kop: number
  margin_pct: number | null
}
