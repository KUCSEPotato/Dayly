import { useEffect, useState } from 'react'
import { Check, LoaderCircle, Pencil, Trash2 } from 'lucide-react'
import type { Task } from '../types'
import { formatDay, asDate, seoulDate } from '../lib/dates'
import { TaskTags } from './TaskTags'
import { PostponeMenu } from './PostponeMenu'

interface Props {
  task: Task
  busy: boolean
  onToggle: (task: Task) => void
  onEdit: (task: Task) => void
  onDelete: (task: Task) => void
  deadlineDay?: string
  readOnly?: boolean
  onPostpone?: (task: Task, targetDate?: string) => Promise<boolean>
}

export function TaskItem({ task, busy, onToggle, onEdit, onDelete, onPostpone, deadlineDay, readOnly }: Props) {
  const [dismissed, setDismissed] = useState(false)
  useEffect(() => { if (task.progress_percent !== 100) setDismissed(false) }, [task.progress_percent])
  const [confirming, setConfirming] = useState(false)
  const due = task.due_date
  const days = due && deadlineDay ? Math.round((asDate(due).getTime() - asDate(deadlineDay).getTime()) / 86_400_000) : 0
  const urgency = days < 0 ? 'overdue' : days === 0 ? 'today' : days <= 3 ? 'soon' : 'normal'
  const relative = days < 0 ? `D+${-days}` : days === 0 ? 'D-Day' : `D-${days}`
  return <li className={`task-item ${task.is_completed ? 'completed' : ''}`}>
    <button className="task-checkbox" role="checkbox" aria-checked={task.is_completed}
      aria-label={`${task.title} 완료`} onClick={() => onToggle(task)} disabled={busy || readOnly}>
      {busy ? <LoaderCircle size={15} className="spin" /> : task.is_completed ? <Check size={16} strokeWidth={3} /> : null}
    </button>
    <div className="task-content"><div className="task-title-line"><TaskTags tags={task.tags} /><span className="task-title">{task.title}</span></div>{task.description && <p>{task.description}</p>}
      {!due && !task.scheduled_date && <span className="today-pill">지속형</span>}
      {task.parent_title && <p><a href={`#deadlines/${task.parent_task_id}`}>{task.parent_title}</a>{task.scheduled_date && task.parent_due_date && task.scheduled_date > task.parent_due_date && <span className="deadline-overdue-text"> · 부모 기한 초과</span>}</p>}
      {Boolean(task.total_subtasks) && <div><small>하위 작업 {task.completed_subtasks}/{task.total_subtasks} · {task.progress_percent}%</small><div className="progress-track" role="progressbar" aria-label={`${task.title} 하위 작업 진행률`} aria-valuenow={task.progress_percent ?? 0} aria-valuemin={0} aria-valuemax={100}><div className="progress-fill" style={{width: `${task.progress_percent}%`}} /></div>
        {task.progress_percent === 100 && !task.is_completed && !dismissed && !readOnly && <div className="delete-confirm"><span>모든 하위 작업을 완료했어요. 데드라인도 완료 처리하시겠어요?</span><button disabled={busy} onClick={() => setDismissed(true)}>나중에</button><button disabled={busy} onClick={() => onToggle(task)}>완료하기</button></div>}</div>}
      {due && <div className="deadline-task-dates">
        <span>{formatDay(due, { year: 'numeric', month: 'long', day: 'numeric' })}까지</span>
        {!task.is_completed && <span className={`deadline-badge ${urgency}`}>{relative}</span>}
        {task.completed_at && <span>{formatDay(seoulDate(new Date(task.completed_at)), { month: 'long', day: 'numeric' })} 완료</span>}
      </div>}
      {confirming && <div className="delete-confirm"><span>이 할 일을 삭제할까요?</span><button disabled={busy} onClick={() => onDelete(task)}>삭제</button><button disabled={busy} onClick={() => setConfirming(false)}>취소</button></div>}
    </div>
    {!readOnly && <div className="task-actions"><button className="icon-button" aria-label={`${task.title} 수정`} disabled={busy} onClick={() => onEdit(task)}><Pencil size={15} /></button>
      {!due && !task.scheduled_date && <button className="text-button" aria-label={`${task.title} 날짜 지정`} disabled={busy} onClick={() => onEdit(task)}>날짜 지정</button>}
      {!due && task.scheduled_date && onPostpone && <PostponeMenu task={task} busy={busy} onPostpone={targetDate => onPostpone(task, targetDate)} />}
      <button className="icon-button delete-button" aria-label={`${task.title} 삭제`} disabled={busy} onClick={() => setConfirming(value => !value)}><Trash2 size={15} /></button></div>}
  </li>
}
