const currencyFormatters = new Map<string, Intl.NumberFormat>()

export function formatCurrency(value: number, currency = 'RUB'): string {
  let fmt = currencyFormatters.get(currency)
  if (!fmt) {
    try {
      fmt = new Intl.NumberFormat('ru-RU', {
        style: 'currency',
        currency,
        minimumFractionDigits: 2,
        maximumFractionDigits: 2,
      })
    } catch {
      fmt = new Intl.NumberFormat('ru-RU', {
        minimumFractionDigits: 2,
        maximumFractionDigits: 2,
      })
    }
    currencyFormatters.set(currency, fmt)
  }
  return fmt.format(value)
}

export function formatNumber(value: number): string {
  return new Intl.NumberFormat('ru-RU', {
    maximumFractionDigits: 3,
  }).format(value)
}

export function formatDate(value: string): string {
  if (!value) return '—'
  const d = new Date(value)
  if (!Number.isNaN(d.getTime()) && /[-T:]/.test(value)) {
    return d.toLocaleDateString('ru-RU')
  }
  return value
}

export function formatDateTime(value: string): string {
  if (!value) return '—'
  const d = new Date(value)
  if (Number.isNaN(d.getTime())) return value
  return d.toLocaleString('ru-RU', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

const KOPECKS_PER_RUB = 100

/**
 * «12 345,67» / «1234.5» → копейки (1234567 / 123450) без float-ошибок:
 * целая часть × 100 + дробная часть, дополненная нулями до 2 знаков.
 * Возвращает null при невалидном вводе.
 */
export function parseRubToKop(raw: string): number | null {
  const normalized = raw.trim().replace(/\s/g, '').replace(',', '.')
  if (!/^\d+(\.\d{1,2})?$/.test(normalized)) return null
  const [intPart, fracPart = ''] = normalized.split('.')
  const frac = Number((fracPart + '00').slice(0, 2))
  const rub = Number(intPart)
  if (!Number.isSafeInteger(rub) || !Number.isSafeInteger(rub * KOPECKS_PER_RUB + frac)) {
    return null
  }
  return rub * KOPECKS_PER_RUB + frac
}

/** Сумма в копейках → «1 234,56 ₽»; целые рубли без копеек — «6 900 ₽» (точно, без float). */
export function formatRub(kop: number): string {
  const sign = kop < 0 ? '−' : ''
  const abs = Math.abs(Math.trunc(kop))
  const rub = Math.trunc(abs / KOPECKS_PER_RUB)
  const rem = abs % KOPECKS_PER_RUB
  const rubFormatted = new Intl.NumberFormat('ru-RU').format(rub)
  if (rem === 0) return `${sign}${rubFormatted} ₽`
  return `${sign}${rubFormatted},${String(rem).padStart(2, '0')} ₽`
}

/** Маржинальность в % → «23,33 %»; '—' при null (нулевая выручка). */
export function formatMargin(marginPct: number | null): string {
  if (marginPct === null) return '—'
  return `${marginPct.toFixed(2).replace('.', ',')} %`
}

/** 'YYYY-MM-DD' → 'DD.MM.YYYY' напрямую по строке, без new Date (без сдвига TZ). */
export function formatIsoDate(iso: string): string {
  const [y, m, d] = iso.split('-')
  return y && m && d ? `${d}.${m}.${y}` : iso
}
