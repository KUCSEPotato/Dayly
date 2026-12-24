import { useEffect, useRef, useState } from 'react'
import { api } from '../lib/api'
import { TaskItem } from './TaskItem'
import { TaskForm } from './TaskForm'
import type { Task, Tag } from '../types'

export function Subtasks({ parent, today, refresh }: { parent: Task; today: string; refresh: () => void }) {
  const [open, setOpen] = useState(window.location.hash === `#deadlines/${parent.id}`)
  const [items, setItems] = useState<Task[]>([])
  const [form, setForm] = useState<{task?: Task} | null>(null)
  const [link, setLink] = useState(false)
  const [query, setQuery] = useState('')
  const [date, setDate] = useState('')
  const [tag, setTag] = useState('')
  const [tags, setTags] = useState<Tag[]>([])
  const [candidates, setCandidates] = useState<Task[]>([])
  const [busy, setBusy] = useState(false)
  const lock = useRef(false)
  const [error, setError] = useState<string | null>(null)
  const [revision, setRevision] = useState(0)
  useEffect(() => {
    if (!open) return
    const controller = new AbortController()
    api.subtasks(parent.id, controller.signal).then(setItems).catch(error => { if (!controller.signal.aborted) setError(String(error)) })
    return () => controller.abort()
  }, [open, parent.id, parent.total_subtasks, parent.completed_subtasks, revision])
  useEffect(() => {
    if (!link) return
    const controller = new AbortController()
    api.candidates(query, date, tag, controller.signal).then(setCandidates).catch(error => { if (!controller.signal.aborted) setError(String(error)) })
    api.tags(controller.signal).then(setTags).catch(() => {})
    return () => controller.abort()
  }, [link, query, date, tag, revision])
  async function change(action: () => Promise<unknown>) {
    if (lock.current) return false
    lock.current = true; setBusy(true); setError(null)
    try { await action(); setRevision(value => value + 1); refresh(); return true }
    catch (error) { setError(error instanceof Error ? error.message : '저장 실패'); return false }
    finally { setBusy(false); lock.current = false }
  }
  return <li className="subtask-panel"><button className="text-button" aria-expanded={open} onClick={() => setOpen(!open)}>{open ? '하위 작업 접기' : '하위 작업 펼치기'} · {parent.title}</button>
    {open && <><div className="form-actions"><button className="button button-small" disabled={busy} onClick={() => setForm({})}>하위 작업 추가</button><button className="button button-small" disabled={busy} onClick={() => setLink(!link)}>기존 작업 연결</button></div>
      {error && <p role="alert">{error}</p>}
      <ul>{items.map(task => <li key={task.id}><ul><TaskItem task={task} busy={busy} onToggle={() => void change(() => api.update(task.id, {is_completed: !task.is_completed}))} onEdit={() => setForm({task})} onDelete={() => void change(() => api.delete(task.id))} onPostpone={(_, target) => change(() => api.postpone(task.id, target))} /></ul><small>{task.scheduled_date ?? '날짜 미정'}</small><button className="text-button" disabled={busy} onClick={() => void change(() => api.update(task.id, {parent_task_id: null, confirm_parent_change: true}))}>연결 해제</button></li>)}</ul>
      {link && <div className="task-form"><label>기존 작업 제목 검색<input value={query} onChange={event => setQuery(event.target.value)} /></label><label>날짜 필터<input type="date" value={date} onChange={event => setDate(event.target.value)} /></label><label>태그 필터<select value={tag} onChange={event => setTag(event.target.value)}><option value="">모든 태그</option>{tags.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
        <ul>{candidates.map(task => <li key={task.id}>{task.title} · {task.is_completed ? '완료' : '미완료'} · {task.scheduled_date ?? '날짜 미정'} · {task.parent_title ?? '연결 없음'} <button className="text-button" disabled={busy || task.parent_task_id === parent.id} onClick={() => void change(() => api.update(task.id, {parent_task_id: parent.id}))}>{task.parent_task_id === parent.id ? '연결됨' : '연결'}</button></li>)}</ul><small>최대 100개 표시. 검색·날짜·태그로 범위를 좁힐 수 있어요.</small></div>}
      {form && <TaskForm task={form.task} parentId={parent.id} date="" today={today} onClose={() => setForm(null)} onSave={data => change(() => form.task ? api.update(form.task.id, data) : api.create(data))} />}
    </>}
  </li>
}
