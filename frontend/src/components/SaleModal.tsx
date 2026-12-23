import { useState } from 'react'
import type { FormEvent } from 'react'
import { api, ApiError, type SaleCreateBody } from '../api/client'
import type { Product } from '../types/api'
import { parseRubToKop } from '../lib/formatters'
import { Modal } from './Modal'
import { Button, Input, Select } from './ui'

interface SaleModalProps {
  open: boolean
  products: Product[]
  onClose: () => void
  onCreated: () => void
}

const EXPENSE_FIELDS = [
  { key: 'commission', label: 'Комиссия, ₽' },
  { key: 'logistics', label: 'Логистика, ₽' },
  { key: 'ads', label: 'Реклама, ₽' },
] as const

export function SaleModal({ open, products, onClose, onCreated }: SaleModalProps) {
  const [productId, setProductId] = useState('')
  const [marketplace, setMarketplace] = useState<'ozon' | 'wb'>('ozon')
  const [soldAt, setSoldAt] = useState('')
  const [quantity, setQuantity] = useState('')
  const [unitPrice, setUnitPrice] = useState('')
  const [expenses, setExpenses] = useState<Record<string, string>>({
    commission: '',
    logistics: '',
    ads: '',
  })
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  const reset = () => {
    setProductId('')
    setMarketplace('ozon')
    setSoldAt('')
    setQuantity('')
    setUnitPrice('')
    setExpenses({ commission: '', logistics: '', ads: '' })
    setError('')
  }

  const handleClose = () => {
    reset()
    onClose()
  }

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault()
    setError('')

    const priceKop = parseRubToKop(unitPrice)
    const qty = Number(quantity)
    if (!productId || !soldAt || !Number.isInteger(qty) || qty <= 0) {
      setError('Заполните товар, дату и положительное целое количество')
      return
    }
    if (priceKop === null) {
      setError('Цена продажи: введите сумму в рублях, например 1500,00')
      return
    }

    const expenseKop: Record<string, number> = {}
    for (const { key } of EXPENSE_FIELDS) {
      const raw = expenses[key]?.trim() ?? ''
      if (raw === '') {
        expenseKop[key] = 0
        continue
      }
      const parsed = parseRubToKop(raw)
      if (parsed === null) {
        setError('Расходы: введите суммы в рублях, например 300,00')
        return
      }
      expenseKop[key] = parsed
    }

    const body: SaleCreateBody = {
      product_id: Number(productId),
      marketplace,
      sold_at: soldAt,
      quantity: qty,
      unit_price_kop: priceKop,
      commission_kop: expenseKop.commission,
      logistics_kop: expenseKop.logistics,
      ads_kop: expenseKop.ads,
    }

    setSubmitting(true)
    try {
      await api.createSale(body)
      handleClose()
      onCreated()
    } catch (err) {
      setError(
        err instanceof ApiError && err.status === 422
          ? 'Недостаточно остатков товара на дату продажи'
          : err instanceof ApiError
            ? err.message
            : 'Не удалось создать продажу',
      )
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <Modal open={open} onClose={handleClose} title="Новая продажа">
      <form onSubmit={handleSubmit} className="space-y-4">
        <div className="grid grid-cols-2 gap-3">
          <label className="col-span-2 block text-sm">
            <span className="mb-1 block text-xs font-medium text-slate-600">Товар</span>
            <Select value={productId} onChange={(e) => setProductId(e.target.value)} required>
              <option value="">— выберите товар —</option>
              {products.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} ({p.internal_sku})
                </option>
              ))}
            </Select>
          </label>
          <label className="block text-sm">
            <span className="mb-1 block text-xs font-medium text-slate-600">Площадка</span>
            <Select value={marketplace} onChange={(e) => setMarketplace(e.target.value as 'ozon' | 'wb')}>
              <option value="ozon">Ozon</option>
              <option value="wb">Wildberries</option>
            </Select>
          </label>
          <label className="block text-sm">
            <span className="mb-1 block text-xs font-medium text-slate-600">Дата продажи</span>
            <Input type="date" value={soldAt} onChange={(e) => setSoldAt(e.target.value)} required />
          </label>
          <label className="block text-sm">
            <span className="mb-1 block text-xs font-medium text-slate-600">Количество, шт</span>
            <Input
              type="number"
              min={1}
              step={1}
              value={quantity}
              onChange={(e) => setQuantity(e.target.value)}
              required
            />
          </label>
          <label className="block text-sm">
            <span className="mb-1 block text-xs font-medium text-slate-600">Цена продажи за шт, ₽</span>
            <Input
              inputMode="decimal"
              placeholder="1500,00"
              value={unitPrice}
              onChange={(e) => setUnitPrice(e.target.value)}
              required
            />
          </label>
        </div>

        <fieldset>
          <legend className="mb-2 text-xs font-medium text-slate-600">Расходы (необязательно)</legend>
          <div className="grid grid-cols-3 gap-3">
            {EXPENSE_FIELDS.map(({ key, label }) => (
              <label key={key} className="block text-sm">
                <span className="mb-1 block text-xs text-slate-500">{label}</span>
                <Input
                  inputMode="decimal"
                  placeholder="0,00"
                  value={expenses[key]}
                  onChange={(e) => setExpenses((prev) => ({ ...prev, [key]: e.target.value }))}
                />
              </label>
            ))}
          </div>
        </fieldset>

        {error && <p className="text-sm text-red-600">{error}</p>}

        <div className="flex justify-end gap-2 pt-1">
          <Button type="button" variant="outline" onClick={handleClose}>
            Отмена
          </Button>
          <Button type="submit" disabled={submitting}>
            {submitting ? 'Сохранение…' : 'Добавить'}
          </Button>
        </div>
      </form>
    </Modal>
  )
}
