import { choose } from './planning'
import type { CalendarSummary, DailyStatistics, GrowthHistory, GrowthSummary, RetrospectiveKind, RetrospectiveList, Tag, Task, TaskInput, WeeklyStatistics } from '../types'

const baseUrl = (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/$/, '')

export class ApiError extends Error {
  constructor(public status: number, message: string, public code?: string) {
    super(message)
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response
  try {
    response = await fetch(`${baseUrl}/api${path}`, {
      ...init,
      headers: { 'Content-Type': 'application/json', ...init?.headers },
    })
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') throw error
    throw new Error('서버에 연결하지 못했습니다. 백엔드 실행 상태를 확인해 주세요.')
  }
  if (!response.ok) {
    const body = await response.json().catch(() => null)
    const detail = body?.detail
    throw new ApiError(response.status, typeof detail === 'string' ? detail :
      response.status === 422 ? '입력 내용을 확인해 주세요. 제목은 1~200자, 설명은 5,000자까지 입력할 수 있습니다.' :
      '요청을 처리하지 못했습니다. 다시 시도해 주세요.', body?.code)
  }
  return response.status === 204 ? undefined as T : response.json() as Promise<T>
}

async function writeTask(path: string, method: string, data: Record<string, unknown>): Promise<Task> {
  if (method === 'PATCH' && (data.is_completed === true || typeof data.due_date === 'string')) {
    const parents = await request<Task[]>('/tasks/deadlines')
    const parent = parents.find(task => `/tasks/${task.id}` === path)
    if (parent) {
      const children = await request<Task[]>(path + '/subtasks')
      const remaining = children.filter(task => !task.is_completed).length
      if (data.is_completed === true && !parent.is_completed && remaining &&
          await choose(`아직 완료하지 않은 하위 작업이 ${remaining}개 있어요.`, ['취소', '데드라인만 완료']) === 0) throw new Error('완료를 취소했습니다.')
      if (typeof data.due_date === 'string' && children.some(task => task.scheduled_date && task.scheduled_date > (data.due_date as string)) &&
          await choose('새 부모 기한을 초과하는 하위 작업이 있어요. 자식 날짜는 유지됩니다.', ['취소', '기한 변경']) === 0) throw new Error('기한 변경을 취소했습니다.')
    }
  }
  try { return await request<Task>(path, { method, body: JSON.stringify(data) }) }
  catch (error) {
    if (error instanceof ApiError && error.code === 'parent_confirmation') {
      if (await choose('기존 부모 연결을 변경하시겠어요?', ['취소', '연결 변경']) === 0) throw new Error('연결 변경을 취소했습니다.')
      return writeTask(path, method, { ...data, confirm_parent_change: true })
    }
    if (error instanceof ApiError && error.code === 'parent_deadline') {
      const action = await choose(error.message, ['취소', '해당 날짜로 변경', '부모 기한도 함께 연장'])
      if (!action) throw new Error('날짜 변경을 취소했습니다.')
      return writeTask(path, method, { ...data, deadline_action: action === 1 ? 'allow' : 'extend' })
    }
    throw error
  }
}

export const api = {
  tags: (signal?: AbortSignal) => request<Tag[]>('/tags', { signal }),
  createTag: (name: string, color: string) => request<Tag>('/tags', { method: 'POST', body: JSON.stringify({ name, color }) }),
  tasks: (date: string, signal?: AbortSignal) => request<Task[]>(`/tasks?date=${date}`, { signal }),
  deadlines: (date?: string, signal?: AbortSignal) => request<Task[]>(`/tasks/deadlines${date ? `?date=${date}` : ''}`, { signal }),
  create: (data: Omit<TaskInput, 'is_completed'>) => writeTask('/tasks', 'POST', data),
  update: (id: number, data: Partial<Omit<TaskInput, 'task_type'>>) =>
    writeTask(`/tasks/${id}`, 'PATCH', data),
  delete: (id: number) => request<void>(`/tasks/${id}`, { method: 'DELETE' }),
  subtasks: (id: number, signal?: AbortSignal) => request<Task[]>(`/tasks/${id}/subtasks`, { signal }),
  candidates: (q: string, day: string, tag: string, signal?: AbortSignal) => request<Task[]>(`/tasks/candidates?${new URLSearchParams({q, ...(day ? {day} : {}), ...(tag ? {tag_id: tag} : {})})}`, { signal }),
  postpone: (id: number, targetDate?: string) => writeTask(`/tasks/${id}/postpone`, 'POST', targetDate ? {target_date: targetDate} : {}),
  calendar: (month: string, signal?: AbortSignal) => {
    const [year, value] = month.split('-')
    return request<CalendarSummary>(`/calendar?year=${year}&month=${Number(value)}`, { signal })
  },
  daily: (date: string, signal?: AbortSignal) => request<DailyStatistics>(`/stats/daily?date=${date}`, { signal }),
  weekly: (signal?: AbortSignal) => request<WeeklyStatistics>('/stats/weekly', { signal }),
  retrospectives: (kind: RetrospectiveKind, date?: string, signal?: AbortSignal) =>
    request<RetrospectiveList>(`/retrospectives?kind=${kind}${date ? `&date=${date}` : ''}`, { signal }),
  growth: (signal?: AbortSignal) => request<GrowthSummary>('/growth/summary', { signal }),
  growthHistory: (offset = 0, signal?: AbortSignal) => request<GrowthHistory>(`/growth/history?limit=20&offset=${offset}`, { signal }),
}
