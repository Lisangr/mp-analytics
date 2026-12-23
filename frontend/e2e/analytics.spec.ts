import { expect, test } from '@playwright/test'

// E2E аналитики: требует поднятый стек (make up / docker compose up -d --build).
// Тесты последовательны (workers: 1) и разделяют демо-стенд: последний тест
// возвращает эталонные данные через «Сбросить демо».

test('дашборд загружается с эталонными KPI', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByRole('heading', { name: 'MP Analytics' })).toBeVisible()
  await expect(page.getByText('Выручка').first()).toBeVisible({ timeout: 20_000 })
  await expect(page.getByText(/^1\s*610\s*₽$/).first()).toBeVisible()
  await expect(page.getByText(/^2\s*800\s*₽$/).first()).toBeVisible()
})

test('детализация продажи 05.12 показывает FIFO-партии', async ({ page }) => {
  await page.goto('/')
  await page.getByText('05.12.2026').click()
  await expect(page.getByText('Детализация продажи')).toBeVisible()
  await expect(page.getByText(/^800\s*₽$/).first()).toBeVisible()
  await expect(page.getByText(/^1\s*000\s*₽$/).first()).toBeVisible()
})

test('фильтр периода 06.12–07.12 и сброс через «Весь период»', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByText(/^1\s*610\s*₽$/).first()).toBeVisible({ timeout: 20_000 })

  await page.getByLabel('Период с').fill('2026-12-06')
  await page.getByLabel('Период по').fill('2026-12-07')
  // Прибыль за 06–07.12: 20 000 + 76 000 = 96 000 коп
  await expect(page.getByText(/^960\s*₽$/).first()).toBeVisible({ timeout: 20_000 })

  await page.getByRole('button', { name: 'Весь период' }).click()
  await expect(page.getByText(/^1\s*610\s*₽$/).first()).toBeVisible({ timeout: 20_000 })
})

test('добавление поступления Товар А 02.12 пересчитывает FIFO', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByText(/^1\s*610\s*₽$/).first()).toBeVisible({ timeout: 20_000 })

  await page.getByRole('button', { name: 'Поступление' }).click()
  await page.getByRole('combobox').selectOption({ label: 'Товар А (SKU-A)' })
  await page.getByLabel('Дата поступления').fill('2026-12-02')
  await page.getByLabel('Количество, шт').fill('1')
  await page.getByLabel('Цена закупки за шт, ₽').fill('500')
  await page.getByRole('button', { name: 'Добавить' }).click()

  // Прибыль становится 211 000 коп (115 000 + 20 000 + 76 000)
  await expect(page.getByText(/^2\s*110\s*₽$/).first()).toBeVisible({ timeout: 20_000 })
})

test('«Сбросить демо» возвращает эталонные данные', async ({ page }) => {
  await page.goto('/')
  await page.getByRole('button', { name: 'Сбросить демо' }).click()
  await page.getByRole('button', { name: 'Подтвердить сброс' }).click()
  await expect(page.getByText(/^1\s*610\s*₽$/).first()).toBeVisible({ timeout: 20_000 })
})
