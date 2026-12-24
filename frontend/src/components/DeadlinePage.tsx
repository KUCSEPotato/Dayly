import { Subtasks } from './Subtasks'
import { Fragment, useEffect, useState } from 'react'
import { Plus, RefreshCw } from 'lucide-react'
import { api } from '../lib/api'
import type { Task } from '../types'
import { TaskItem } from './TaskItem'

interface Props {
  today: string
  revision: number
  busy: boolean
  onChange: () => void
  onAdd: () => void
  onEdit: (task: Task) => void
  onToggle: (task: Task) => void
  onDelete: (task: Task) => void
}

export function DeadlinePage({ today, revision, busy, onChange, onAdd, onEdit, onToggle, onDelete }: Props) {
  const [tasks, setTasks] = useState<Task[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [retry, setRetry] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    if (!tasks.length) setLoading(true)
    setError(null)
    api.deadlines(undefined, controller.signal).then(result => {
      if (!controller.signal.aborted) setTasks(result)
    }).catch((cause: unknown) => {
      if (!controller.signal.aborted) setError(cause instanceof Error ? cause.message : '데드라인을 불러오지 못했어요.')
    }).finally(() => {
      if (!controller.signal.aborted) setLoading(false)
    })
    return () => controller.abort()
  }, [revision, retry])

  const overdue = tasks.filter(task => !task.is_completed && task.due_date! < today)
  const active = tasks.filter(task => !task.is_completed && task.due_date! >= today)
  const completed = tasks.filter(task => task.is_completed)
  const renderItems = (items: Task[]) => <ul>{items.map(task =>
    <Fragment key={task.id}><TaskItem task={task} deadlineDay={today} busy={busy || loading} onEdit={onEdit} onToggle={onToggle} onDelete={onDelete} /><Subtasks parent={task} today={today} refresh={() => { setRetry(value => value + 1); onChange() }} /></Fragment>)}</ul>

  return <div className="deadline-page">
    <header className="section-heading deadline-header">
      <h1>데드라인</h1>
      <button className="button button-primary" disabled={busy} onClick={onAdd}><Plus size={16} />데드라인 추가</button>
    </header>
    {loading ? <p className="panel statistics-loading" role="status">데드라인을 불러오는 중이에요.</p> : error ?
      <div className="error-banner" role="alert"><p>{error}</p><button className="button button-quiet" onClick={() => setRetry(value => value + 1)}><RefreshCw size={15} />다시 시도</button></div> : <>
        <dl className="deadline-counts" aria-label="데드라인 현황">
          <div className="panel"><dt>진행 중</dt><dd>{active.length}</dd></div>
          <div className="panel"><dt>기한 초과</dt><dd className="deadline-overdue-text">{overdue.length}</dd></div>
          <div className="panel"><dt>완료</dt><dd>{completed.length}</dd></div>
        </dl>
        <div className="panel deadline-list task-groups">
          {tasks.length === 0 && <p className="quiet-empty">등록한 데드라인이 없어요.</p>}
          {overdue.length > 0 && <section aria-labelledby="deadline-overdue"><h2 id="deadline-overdue" className="task-group-title">기한 초과<span>{overdue.length}</span></h2>{renderItems(overdue)}</section>}
          {active.length > 0 && <section aria-labelledby="deadline-active"><h2 id="deadline-active" className="task-group-title">진행 중<span>{active.length}</span></h2>{renderItems(active)}</section>}
          {completed.length > 0 && <details className="deadline-completed"><summary>완료한 데드라인 <span>{completed.length}</span></summary>{renderItems(completed)}</details>}
        </div>
      </>}
  </div>
}
