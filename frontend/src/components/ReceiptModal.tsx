import { useState } from 'react'
import type { FormEvent } from 'react'
import { api, ApiError, type ReceiptCreateBody } from '../api/client'
import type { Product } from '../types/api'
import { parseRubToKop } from '../lib/formatters'
import { Modal } from './Modal'
import { Button, Input, Select } from './ui'

interface ReceiptModalProps {
  open: boolean
  products: Product[]
  onClose: () => void
  onCreated: () => void
}

export function ReceiptModal({ open, products, onClose, onCreated }: ReceiptModalProps) {
  const [productId, setProductId] = useState('')
  const [receivedAt, setReceivedAt] = useState('')
  const [quantity, setQuantity] = useState('')
  const [unitCost, setUnitCost] = useState('')
  const [sourceDoc, setSourceDoc] = useState('')
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  const reset = () => {
    setProductId('')
    setReceivedAt('')
    setQuantity('')
    setUnitCost('')
    setSourceDoc('')
    setError('')
  }

  const handleClose = () => {
    reset()
    onClose()
  }

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault()
    setError('')

    const costKop = parseRubToKop(unitCost)
    const qty = Number(quantity)
    if (!productId || !receivedAt || !Number.isInteger(qty) || qty <= 0) {
      setError('Заполните товар, дату и положительное целое количество')
      return
    }
    if (costKop === null) {
      setError('Цена закупки: введите сумму в рублях, например 1234,56')
      return
    }

    const body: ReceiptCreateBody = {
      product_id: Number(productId),
      received_at: receivedAt,
      quantity: qty,
      unit_cost_kop: costKop,
      source_doc: sourceDoc.trim() || undefined,
    }

    setSubmitting(true)
    try {
      await api.createReceipt(body)
      handleClose()
      onCreated()
    } catch (err) {
      setError(
        err instanceof ApiError && err.status === 422
          ? 'Недостаточно остатков товара на указанную дату'
          : err instanceof ApiError
            ? err.message
            : 'Не удалось создать поступление',
      )
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <Modal open={open} onClose={handleClose} title="Новое поступление">
      <form onSubmit={handleSubmit} className="space-y-4">
        <label className="block text-sm">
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

        <div className="grid grid-cols-2 gap-3">
          <label className="block text-sm">
            <span className="mb-1 block text-xs font-medium text-slate-600">Дата поступления</span>
            <Input type="date" value={receivedAt} onChange={(e) => setReceivedAt(e.target.value)} required />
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
        </div>

        <label className="block text-sm">
          <span className="mb-1 block text-xs font-medium text-slate-600">Цена закупки за шт, ₽</span>
          <Input
            inputMode="decimal"
            placeholder="1000,00"
            value={unitCost}
            onChange={(e) => setUnitCost(e.target.value)}
            required
          />
        </label>

        <label className="block text-sm">
          <span className="mb-1 block text-xs font-medium text-slate-600">Документ (необязательно)</span>
          <Input
            placeholder="ПП-2026-004"
            value={sourceDoc}
            onChange={(e) => setSourceDoc(e.target.value)}
            maxLength={128}
          />
        </label>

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
