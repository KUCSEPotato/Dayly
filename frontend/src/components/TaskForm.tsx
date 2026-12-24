import { useEffect, useRef, useState } from 'react'
import { LoaderCircle, X } from 'lucide-react'
import { api } from '../lib/api'
import { addDays } from '../lib/dates'
import { TagPicker } from './TagPicker'
import type { Task, TaskInput } from '../types'

interface Props {
  task?: Task
  deadline?: boolean
  parentId?: number
  date: string
  today: string
  onSave: (data: TaskInput) => Promise<boolean>
  onClose: () => void
}

export function TaskForm({ task, deadline, parentId, date, today, onSave, onClose }: Props) {
  const dialogRef = useRef<HTMLDialogElement>(null)
  const [title, setTitle] = useState(task?.title ?? '')
  const [description, setDescription] = useState(task?.description ?? '')
  const isDeadline = deadline || task?.task_type === 'deadline'
  const [scheduledDate, setScheduledDate] = useState(isDeadline ? task?.due_date ?? today : task ? task.scheduled_date ?? '' : date)
  const [parent, setParent] = useState(task?.parent_task_id ?? parentId ?? null)
  const [parents, setParents] = useState<Task[]>([])
  useEffect(() => { const controller = new AbortController(); api.deadlines(undefined, controller.signal).then(setParents).catch(() => {}); return () => controller.abort() }, [])
  const [completed, setCompleted] = useState(task?.is_completed ?? false)
  const [saving, setSaving] = useState(false)
  const [tags, setTags] = useState(task?.tags ?? [])
  const [creatingTag, setCreatingTag] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    const dialog = dialogRef.current!
    dialog.showModal()
    return () => dialog.close()
  }, [])

  async function submit(event: React.FormEvent) {
    event.preventDefault()
    if (saving || creatingTag) return
    if (!title.trim()) { setError('할 일 제목을 입력해 주세요.'); return }
    setSaving(true)
    setError(null)
    try {
      const fields = { title: title.trim(), description: description.trim() || null, tag_ids: tags.map(tag => tag.id) }
      const dates = isDeadline ? { due_date: scheduledDate } : { scheduled_date: scheduledDate || null, parent_task_id: parent }
      const completion = isDeadline && task ? { is_completed: completed } : {}
      if (await onSave({ ...fields, ...dates, ...completion })) onClose()
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : '저장하지 못했습니다.')
    } finally { setSaving(false) }
  }

  return <dialog ref={dialogRef} className="task-dialog" aria-labelledby="form-title" onCancel={event => {
    event.preventDefault(); if (!saving && !creatingTag) onClose()
  }}>
    <div className="section-heading"><div><span className="eyebrow">ONE SMALL STEP</span><h2 id="form-title">{isDeadline ? (task ? '데드라인 수정' : '새 데드라인') : (task ? '할 일 수정' : '새로운 할 일')}</h2></div>
      <button className="icon-button" aria-label="닫기" onClick={onClose} disabled={saving || creatingTag}><X size={20} /></button></div>
    <form onSubmit={submit} className="task-form">
      <label>할 일 제목 <span className="required">*</span><input autoFocus required maxLength={200} value={title} onChange={e => setTitle(e.target.value)} placeholder="어떤 하루를 만들고 싶나요?" disabled={saving} /></label>
      <label>상세 설명 <span className="optional">선택</span><textarea maxLength={5000} rows={3} value={description} onChange={e => setDescription(e.target.value)} placeholder="기억해 두고 싶은 내용을 적어 주세요." disabled={saving} /></label>
      <label>{isDeadline ? '완료 기한' : '예정 날짜'}<input type="date" required={Boolean(isDeadline)} min={isDeadline ? undefined : addDays(today, -6)} max="9999-12-31" value={scheduledDate} onChange={e => setScheduledDate(e.target.value)} disabled={saving} /></label>
      {!isDeadline && <><p className="postpone-hint">날짜를 비우면 완료할 때까지 표시되는 지속형 작업입니다.</p><label>부모 데드라인<select value={parent ?? ''} disabled={saving} onChange={event => setParent(event.target.value ? Number(event.target.value) : null)}><option value="">연결 없음</option>{parents.map(item => <option value={item.id} key={item.id}>{item.title}</option>)}</select></label></>}
      {isDeadline && task && <label className="deadline-completion-field"><input type="checkbox" checked={completed} disabled={saving} onChange={event => setCompleted(event.target.checked)} />완료</label>}
      <TagPicker selected={tags} onChange={setTags} disabled={saving} onCreating={setCreatingTag} />
      {error && <p role="alert" className="form-error">{error}</p>}
      <div className="form-actions"><button className="button button-quiet" type="button" disabled={saving || creatingTag} onClick={onClose}>취소</button>
        <button className="button button-primary" disabled={saving || creatingTag || !title.trim()} type="submit">{saving && <LoaderCircle size={16} className="spin" />}{saving ? '저장 중…' : task ? '변경 저장' : isDeadline ? '데드라인 추가' : '할 일 추가'}</button></div>
    </form>
  </dialog>
}
