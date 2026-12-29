import { expect, test } from '@playwright/test'
import { addDays, seoulToday } from '../src/lib/dates'

test('recent past daily supports creation, completion, editing, postponement and deletion', async ({ page }) => {
  const yesterday = addDays(seoulToday(), -1)
  const title = 'Past daily regression'
  const response = await page.request.post('/api/tasks', { data: { title, scheduled_date: yesterday } })
  expect(response.status()).toBe(201)
  const { id } = await response.json()
  try {
    await page.goto('/')
    const calendar = page.getByRole('group', { name: '날짜 선택' })
    const selected = calendar.getByRole('button', { name: new RegExp(`^${yesterday}`) })
    if (!await selected.count()) await page.getByRole('button', { name: '이전 달', exact: true }).click()
    await selected.click()
    const checkbox = page.getByRole('checkbox', { name: `${title} 완료`, exact: true })
    await expect(checkbox).toHaveAttribute('aria-checked', 'false')
    await checkbox.click()
    await expect(checkbox).toHaveAttribute('aria-checked', 'true')
    await page.reload()
    if (!await selected.count()) await page.getByRole('button', { name: '이전 달', exact: true }).click()
    await selected.click()
    await expect(checkbox).toHaveAttribute('aria-checked', 'true')
    await checkbox.click()
    await expect(checkbox).toHaveAttribute('aria-checked', 'false')
    await page.getByRole('button', { name: `${title} 수정`, exact: true }).click()
    await page.getByLabel('할 일 제목').fill(`${title} edited`)
    await page.getByRole('button', { name: '변경 저장', exact: true }).click()
    await expect(page.getByRole('checkbox', { name: `${title} edited 완료`, exact: true })).toBeVisible()
    await page.getByRole('button', { name: `${title} edited 미루기`, exact: true }).click()
    await page.getByRole('button', { name: '다음 날로 미루기', exact: true }).click()
    await expect(page.getByRole('checkbox', { name: `${title} edited 완료`, exact: true })).toHaveCount(0)
    await expect(selected).toHaveAttribute('aria-pressed', 'true')
    expect((await page.request.patch(`/api/tasks/${id}`, { data: { scheduled_date: yesterday } })).ok()).toBeTruthy()
    await page.reload()
    if (!await selected.count()) await page.getByRole('button', { name: '이전 달', exact: true }).click()
    await selected.click()
    await page.getByRole('button', { name: `${title} edited 삭제`, exact: true }).click()
    await page.getByRole('button', { name: '삭제', exact: true }).click()
    await expect(page.getByRole('checkbox', { name: `${title} edited 완료`, exact: true })).toHaveCount(0)
  } finally {
    await page.request.delete(`/api/tasks/${id}`)
  }
})
