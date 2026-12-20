import { expect, test } from '@playwright/test'
import { addDays, seoulToday } from '../src/lib/dates'

test('deadline workspace preserves one task across dates, editing, completion and reload', async ({ page }) => {
  const today = seoulToday()
  const due = addDays(today, 2)
  const title = 'v030 보고서'
  await page.goto('/')
  await page.getByRole('button', { name: '데드라인', exact: true }).click()
  await expect(page.getByRole('heading', { name: '데드라인', exact: true })).toBeVisible()
  await page.getByRole('button', { name: '데드라인 추가', exact: true }).click()
  const dialog = page.getByRole('dialog')
  await dialog.getByLabel('할 일 제목').fill(title)
  await dialog.getByLabel('완료 기한').fill(due)
  await dialog.getByLabel('태그 검색 또는 새 이름').fill('v030-Research')
  await dialog.getByRole('button', { name: /v030-Research.*태그 만들기/ }).click()
  await expect(dialog.getByRole('button', { name: 'v030-Research 태그 지정 해제' })).toBeVisible()
  await dialog.getByRole('button', { name: '데드라인 추가', exact: true }).click()
  const row = page.locator('.task-item').filter({ has: page.getByText(title, { exact: true }) })
  await expect(row.getByText('D-2', { exact: true })).toBeVisible()
  await expect(row.getByRole('button', { name: /미루기$/ })).toHaveCount(0)

  const response = await page.request.get('/api/tasks/deadlines')
  const deadlines: { id: number; title: string }[] = await response.json()
  const task = deadlines.find(item => item.title === title)!
  try {
    await page.getByRole('button', { name: '나의 하루', exact: true }).click()
    await expect(page.getByRole('heading', { name: /기한까지 해야 할 일/ })).toBeVisible()
    await expect(row.getByText('D-2', { exact: true })).toBeVisible()
    const calendar = page.getByRole('group', { name: '날짜 선택' })
    await calendar.getByRole('button', { name: addDays(today, 1), exact: true }).click()
    await expect(row.getByText('D-1', { exact: true })).toBeVisible()
    await expect(row).toHaveCount(1)
    await page.getByRole('button', { name: '오늘로' }).click()

    await row.getByRole('button', { name: title + ' 수정' }).click()
    await dialog.getByLabel('완료 기한').fill(addDays(today, -1))
    await dialog.getByRole('button', { name: '변경 저장' }).click()
    await expect(row.getByText('D+1', { exact: true })).toBeVisible()
    await page.getByRole('button', { name: '데드라인', exact: true }).click()
    await expect(page.getByRole('region', { name: /기한 초과/ }).getByText(title, { exact: true })).toBeVisible()

    await row.getByRole('checkbox', { name: title + ' 완료' }).click()
    await page.getByText(/완료한 데드라인/).click()
    await expect(row.getByRole('checkbox')).toHaveAttribute('aria-checked', 'true')
    await page.getByRole('button', { name: '나의 하루', exact: true }).click()
    await expect(page.getByRole('heading', { name: /완료한 일/ })).toBeVisible()
    await expect(row.locator('.deadline-task-dates')).toContainText(/월 .*일 완료/)
    await expect(page.getByRole('heading', { name: /기한까지 해야 할 일/ })).toHaveCount(0)
    await page.reload()
    await expect(row.getByRole('checkbox')).toHaveAttribute('aria-checked', 'true')
    await page.setViewportSize({ width: 390, height: 844 })
    await page.getByRole('button', { name: '데드라인', exact: true }).click()
    await page.getByText(/완료한 데드라인/).click()
    await row.getByRole('button', { name: title + ' 수정' }).click()
    await dialog.getByRole('checkbox', { name: '완료', exact: true }).uncheck()
    await dialog.getByRole('button', { name: '변경 저장' }).click()
    await expect(row.getByText('D+1', { exact: true })).toBeVisible()
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true)
  } finally {
    await page.request.delete(`/api/tasks/${task.id}`)
  }
})
