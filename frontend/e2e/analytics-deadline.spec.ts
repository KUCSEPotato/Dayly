import { expect, test } from '@playwright/test'
import { addDays, seoulToday } from '../src/lib/dates'
import type { GrowthSummary, RetrospectiveList, Task } from '../src/types'

test('deadline weekly results, historical tags, lists and insights are frozen and fit mobile', async ({ page }, testInfo) => {
  await page.goto('/#retrospectives/weekly')
  await expect(page.getByRole('button', { name: '이전 회고' })).toBeEnabled()
  await page.getByRole('button', { name: '이전 회고' }).click()
  const review = page.getByRole('region', { name: 'Deadline Task 회고' })
  await expect(review).toContainText('50.0%')
  await expect(review.locator('.deadline-review-primary')).toContainText('기한 내 2 / 기한 도래 4건')
  await expect(review.locator('.deadline-review-secondary')).toContainText('누적 연장 일수3일')
  await expect(page.getByRole('region', { name: '완료한 데드라인 목록' })).toContainText('1일 일찍 완료')
  await expect(page.getByRole('region', { name: '신규 기한 초과 목록' }).locator('li')).toHaveCount(2)
  await expect(page.getByRole('region', { name: '미해결 기한 초과 목록' }).locator('li')).toHaveCount(1)
  const tags = page.getByRole('region', { name: '태그별 종합 분석' })
  await expect(tags).toContainText('Daily 달성률')
  await expect(tags).toContainText('Deadline 기한 내 달성률')
  await expect(tags).toContainText('회고 태그')
  const insights = page.getByRole('region', { name: '회고 인사이트' })
  await expect(insights.locator('li')).toHaveCount(3)
  await expect(insights).toContainText('4건 중 2건')
  await expect(insights).toContainText('총 3일')
  await page.screenshot({ path: testInfo.outputPath('deadline-review-desktop.png'), fullPage: true })
  await page.setViewportSize({ width: 390, height: 844 })
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true)
  await page.screenshot({ path: testInfo.outputPath('deadline-review-mobile.png'), fullPage: true })
  await page.reload()
  await expect(page.getByRole('button', { name: '이전 회고' })).toBeEnabled()
  await page.getByRole('button', { name: '이전 회고' }).click()
  await expect(review).toContainText('50.0%')
})

test('daily weekly monthly rates match stored API data, and empty is not zero percent', async ({ page }) => {
  for (const kind of ['daily', 'weekly', 'monthly'] as const) {
    await page.goto('/#retrospectives/' + kind)
    const data = await (await page.request.get('/api/retrospectives?kind=' + kind)).json() as RetrospectiveList
    const snapshot = data.items.find(item => item.period_start === data.requested_period?.start)!
    const analysis = snapshot.data.deadline_analytics!
    const section = page.getByRole('region', { name: 'Deadline Task 회고' })
    if (analysis.data_status === 'FULL') {
      await expect(section).toContainText(analysis.summary.on_time_rate === null ? '집계 대상 없음' : `${analysis.summary.on_time_rate.toFixed(1)}%`)
      if (kind === 'daily') {
        expect(analysis.summary.due_occurrences).toBe(0)
        await expect(section).toContainText('N/A')
        await expect(section.getByRole('progressbar')).toHaveCount(0)
      }
    } else await expect(section).toContainText('필요한 이벤트 이력이 부족해')
  }
})

test('legacy snapshots, partial coverage, loading and API failure have distinct states', async ({ page }) => {
  await page.route('**/api/retrospectives?**', async route => {
    const response = await route.fetch()
    const data = await response.json() as RetrospectiveList
    for (const item of data.items) delete item.data.deadline_analytics
    await route.fulfill({ response, json: data })
  })
  await page.goto('/#retrospectives/daily')
  await expect(page.getByText('해당 기간에는 데드라인 분석 기능이 제공되지 않았습니다.')).toBeVisible()
  await expect(page.locator('.deadline-review-primary')).toHaveCount(0)
  await page.unroute('**/api/retrospectives?**')
  await page.route('**/api/retrospectives?**', async route => {
    const response = await route.fetch()
    const data = await response.json() as RetrospectiveList
    for (const item of data.items) {
      const analysis = item.data.deadline_analytics!
      analysis.data_status = 'PARTIAL'
      for (const key of Object.keys(analysis.summary) as (keyof typeof analysis.summary)[]) analysis.summary[key] = null
      analysis.completed_tasks = []; analysis.occurrences = []; analysis.overdue_occurrences = []
      analysis.unresolved_overdue_tasks = []; analysis.tag_statistics = []; analysis.insights = []
    }
    await route.fulfill({ response, json: data })
  })
  await page.reload()
  await expect(page.getByText('일부 데이터 부족', { exact: true })).toBeVisible()
  await expect(page.locator('.deadline-review-primary')).toHaveCount(0)
  await page.unroute('**/api/retrospectives?**')
  let release!: () => void
  const pending = new Promise<void>(resolve => { release = resolve })
  await page.route('**/api/retrospectives?**', async route => { await pending; await route.abort() })
  await page.reload()
  await expect(page.getByText('확정된 기록을 불러오는 중이에요.')).toBeVisible()
  release()
  await expect(page.getByRole('alert')).toBeVisible()
  await page.unroute('**/api/retrospectives?**')
  await page.getByRole('button', { name: '다시 시도' }).click()
  await expect(page.getByRole('region', { name: 'Deadline Task 회고' })).toBeVisible()
})

test('deadline completion earns base XP once, visible in growth across reload', async ({ page }) => {
  const before = await (await page.request.get('/api/growth/summary')).json() as GrowthSummary
  const response = await page.request.post('/api/tasks', { data: { task_type: 'deadline', title: 'v031 XP 검증', due_date: addDays(seoulToday(), 2) } })
  expect(response.status()).toBe(201)
  const task = await response.json() as Task
  try {
    await page.goto('/#deadlines')
    await Promise.all([
      page.waitForResponse(response => response.url().endsWith(`/api/tasks/${task.id}`) && response.request().method() === 'PATCH' && response.ok()),
      page.getByRole('checkbox', { name: 'v031 XP 검증 완료', exact: true }).click(),
    ])
    await page.getByRole('button', { name: '나만의 세계', exact: true }).click()
    const after = await (await page.request.get('/api/growth/summary')).json() as GrowthSummary
    expect(after.total_xp - before.total_xp).toBe(before.policy.task_points)
    await expect(page.locator('.growth-progress strong')).toHaveText(`${after.total_xp} XP`)
    await page.request.patch(`/api/tasks/${task.id}`, { data: { is_completed: false } })
    await page.request.patch(`/api/tasks/${task.id}`, { data: { is_completed: true } })
    await page.reload()
    await expect(page.locator('.growth-progress strong')).toHaveText(`${after.total_xp} XP`)
  } finally { await page.request.delete(`/api/tasks/${task.id}`) }
})
