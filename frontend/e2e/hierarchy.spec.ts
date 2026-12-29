import { expect, test } from '@playwright/test'
import { addDays, seoulToday } from '../src/lib/dates'
import type { Task } from '../src/types'

test('persistent child creation, progress, parent completion confirmation and survival after deletion', async ({page}, testInfo) => {
  const parent = await (await page.request.post('/api/tasks',{data:{title:'Hierarchy parent',task_type:'deadline',due_date:addDays(seoulToday(),2)}})).json() as Task
  let child: Task | undefined
  try {
    await page.goto('/#deadlines')
    await page.getByRole('button',{name:'하위 작업 펼치기 · Hierarchy parent',exact:true}).click()
    await page.getByRole('button',{name:'하위 작업 추가',exact:true}).click()
    await page.getByLabel('할 일 제목').fill('Persistent child')
    await page.getByRole('button',{name:'할 일 추가',exact:true}).click()
    await expect(page.getByText('Persistent child',{exact:true})).toBeVisible()
    child=(await (await page.request.get(`/api/tasks/${parent.id}/subtasks`)).json() as Task[])[0]
    expect(child.scheduled_date).toBeNull()
    await expect(page.getByRole('progressbar',{name:'Hierarchy parent 하위 작업 진행률'})).toHaveAttribute('aria-valuenow','0')
    await page.getByRole('checkbox',{name:'Hierarchy parent 완료',exact:true}).click()
    await expect(page.getByRole('button',{name:'데드라인만 완료',exact:true})).toBeVisible()
    await page.getByRole('button',{name:'취소',exact:true}).click()
    await page.getByRole('checkbox',{name:'Persistent child 완료',exact:true}).click()
    await expect(page.getByRole('progressbar',{name:'Hierarchy parent 하위 작업 진행률'})).toHaveAttribute('aria-valuenow','100')
    await expect(page.getByRole('button',{name:'완료하기',exact:true})).toBeVisible()
    await expect(page.getByRole('checkbox',{name:'Hierarchy parent 완료',exact:true})).toHaveAttribute('aria-checked','false')
    await page.getByRole('checkbox',{name:'Persistent child 완료',exact:true}).click()
    await page.getByRole('button',{name:'나의 하루',exact:true}).click()
    await expect(page.getByRole('checkbox',{name:'Persistent child 완료',exact:true})).toBeVisible()
    await expect(page.getByRole('button',{name:'Persistent child 미루기',exact:true})).toHaveCount(0)
    await page.getByRole('group',{name:'날짜 선택'}).getByRole('button',{name:addDays(seoulToday(),1),exact:true}).click()
    await expect(page.getByRole('checkbox',{name:'Persistent child 완료',exact:true})).toBeVisible()
    await page.getByRole('group',{name:'날짜 선택'}).getByRole('button',{name:seoulToday(),exact:true}).click()
    await page.getByRole('checkbox',{name:'Persistent child 완료',exact:true}).click()
    await page.getByRole('group',{name:'날짜 선택'}).getByRole('button',{name:addDays(seoulToday(),1),exact:true}).click()
    await expect(page.getByRole('checkbox',{name:'Persistent child 완료',exact:true})).toHaveCount(0)
    await page.request.patch(`/api/tasks/${child.id}`,{data:{is_completed:false}})
    await page.reload()
    await page.getByRole('link',{name:'Hierarchy parent',exact:true}).click()
    await expect(page.getByRole('button',{name:'하위 작업 접기 · Hierarchy parent',exact:true})).toBeVisible()
    await page.request.delete(`/api/tasks/${parent.id}`)
    await page.goto('/#dashboard')
    await page.reload()
    await expect(page.getByRole('checkbox',{name:'Persistent child 완료',exact:true})).toBeVisible()
    await expect(page.getByRole('link',{name:'Hierarchy parent',exact:true})).toHaveCount(0)
    await page.setViewportSize({width:390,height:844})
    expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true)
    await page.screenshot({path:testInfo.outputPath('persistent-mobile.png'),fullPage:true})
  } finally {
    if(child) await page.request.delete(`/api/tasks/${child.id}`)
    await page.request.delete(`/api/tasks/${parent.id}`)
  }
})

test('existing task search connects identity and atomically extends parent deadline',async({page})=>{
  const parent=await(await page.request.post('/api/tasks',{data:{title:'Link parent',task_type:'deadline',due_date:seoulToday()}})).json() as Task
  const child=await(await page.request.post('/api/tasks',{data:{title:'Existing candidate',scheduled_date:addDays(seoulToday(),3)}})).json() as Task
  try {
    await page.goto('/#deadlines')
    await page.getByRole('button',{name:'하위 작업 펼치기 · Link parent',exact:true}).click()
    await page.getByRole('button',{name:'기존 작업 연결',exact:true}).click()
    await page.getByLabel('기존 작업 제목 검색').fill('Existing candidate')
    await expect(page.getByRole('button',{name:'연결',exact:true})).toHaveCount(1)
    await page.getByRole('button',{name:'연결',exact:true}).click()
    await page.getByRole('button',{name:'부모 기한도 함께 연장',exact:true}).click()
    await expect(page.getByRole('button',{name:'연결됨',exact:true})).toBeDisabled()
    const linked=await(await page.request.get(`/api/tasks/${parent.id}/subtasks`)).json() as Task[]
    expect(linked[0].id).toBe(child.id)
    const parents=await(await page.request.get('/api/tasks/deadlines')).json() as Task[]
    expect(parents.find(t=>t.id===parent.id)?.due_date).toBe(child.scheduled_date)
    await page.getByRole('button',{name:'연결 해제',exact:true}).click()
    await expect(page.getByRole('progressbar',{name:'Link parent 하위 작업 진행률'})).toHaveCount(0)
  } finally { await page.request.delete(`/api/tasks/${child.id}`); await page.request.delete(`/api/tasks/${parent.id}`) }
})
