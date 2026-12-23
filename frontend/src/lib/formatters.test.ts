import { describe, expect, it } from 'vitest'
import {
  formatCurrency,
  formatDate,
  formatIsoDate,
  formatRub,
  formatNumber,
  formatMargin,
  parseRubToKop,
} from './formatters'

const normalize = (s: string) => s.replace(/\s/g, ' ')

describe('formatCurrency', () => {
  it('форматирует рубли с копейками и символом ₽', () => {
    expect(normalize(formatCurrency(131786, 'RUB'))).toBe('131 786,00 ₽')
  })

  it('форматирует дробные значения', () => {
    expect(normalize(formatCurrency(1234.5, 'RUB'))).toBe('1 234,50 ₽')
  })

  it('не падает на неизвестной валюте', () => {
    expect(normalize(formatCurrency(10, 'XXX'))).toContain('10,00')
  })
})

describe('formatNumber', () => {
  it('форматирует количество без лишних нулей', () => {
    expect(normalize(formatNumber(2.5))).toBe('2,5')
  })
})

describe('formatDate', () => {
  it('возвращает прочерк для пустой строки', () => {
    expect(formatDate('')).toBe('—')
  })

  it('возвращает дату как есть для не-ISO строк', () => {
    expect(formatDate('21.12.2026')).toBe('21.12.2026')
  })
})

describe('parseRubToKop', () => {
  it('конвертирует рубли в копейки без float-ошибок', () => {
    expect(parseRubToKop('1500')).toBe(150000)
    expect(parseRubToKop('1500,00')).toBe(150000)
    expect(parseRubToKop('1234,56')).toBe(123456)
    expect(parseRubToKop('1234.5')).toBe(123450)
    expect(parseRubToKop('0,05')).toBe(5)
    expect(parseRubToKop('1 234 567,89')).toBe(123456789)
    expect(parseRubToKop('800')).toBe(80000)
    expect(parseRubToKop('1 500,50')).toBe(150050)
  })

  it('возвращает null на невалидном вводе', () => {
    expect(parseRubToKop('')).toBeNull()
    expect(parseRubToKop('abc')).toBeNull()
    expect(parseRubToKop('12,345')).toBeNull()
    expect(parseRubToKop('-5')).toBeNull()
    expect(parseRubToKop('1.2.3')).toBeNull()
  })
})

describe('formatRub', () => {
  it('форматирует копейки в рубли, целые суммы — без копеек', () => {
    expect(normalize(formatRub(161000))).toBe('1 610 ₽')
    expect(normalize(formatRub(690000))).toBe('6 900 ₽')
    expect(normalize(formatRub(123456))).toBe('1 234,56 ₽')
    expect(normalize(formatRub(5))).toBe('0,05 ₽')
    expect(normalize(formatRub(-161000))).toBe('−1 610 ₽')
  })
})

describe('formatMargin', () => {
  it('возвращает прочерк при null', () => {
    expect(formatMargin(null)).toBe('—')
  })

  it('форматирует процент с двумя знаками', () => {
    expect(formatMargin(23.33)).toBe('23,33 %')
    expect(formatMargin(13.3)).toBe('13,30 %')
  })
})

describe('formatIsoDate', () => {
  it('форматирует YYYY-MM-DD в DD.MM.YYYY без сдвига TZ', () => {
    expect(formatIsoDate('2026-12-05')).toBe('05.12.2026')
  })

  it('возвращает строку как есть при неожиданном формате', () => {
    expect(formatIsoDate('05.12.2026')).toBe('05.12.2026')
  })
})
