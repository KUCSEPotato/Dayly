export interface Tag { id: number; name: string; color: string }

export type TaskType = "daily" | "deadline"

export interface Task {
  parent_task_id?: number | null
  parent_title?: string | null
  parent_due_date?: string | null
  total_subtasks?: number
  completed_subtasks?: number
  progress_percent?: number | null
  id: number
  title: string
  description: string | null
  task_type?: TaskType // Older snapshots predate task types.
  scheduled_date: string | null
  due_date?: string | null
  is_completed: boolean
  created_at: string
  updated_at: string
  completed_at: string | null
  tags?: Tag[] // Snapshots written before v0.2.2 have no tags field.
}

export interface TaskInput {
  parent_task_id?: number | null
  confirm_parent_change?: boolean
  deadline_action?: 'allow' | 'extend'
  title: string
  description: string | null
  task_type?: TaskType
  scheduled_date?: string | null
  due_date?: string
  is_completed?: boolean
  tag_ids?: number[]
}

export interface DailyStatistics {
  date: string
  total: number
  completed: number
  incomplete: number
  completion_rate: number | null
}

export interface WeeklyStatistics {
  start_date: string
  end_date: string
  total: number
  completed: number
  incomplete: number
  completion_rate: number | null
  days: DailyStatistics[]
}

export interface CalendarSummary {
  year: number
  month: number
  days: DailyStatistics[]
}

export type RetrospectiveKind = 'daily' | 'weekly' | 'monthly'
export interface RetrospectiveDay extends Omit<DailyStatistics, 'total' | 'completed' | 'incomplete'> {
  total: number | null
  completed: number | null
  incomplete: number | null
  coverage: 'complete' | 'partial' | 'unavailable'
}
export interface AnalysisTag { tag_id: number | null; name: string; color: string | null }
export interface TagActivity extends AnalysisTag {
  total: number; completed: number; incomplete: number; completion_rate: number | null
}
export interface TagPostponements extends AnalysisTag {
  postponed_tasks: number; total_postponements: number; postponed_days: number
}
export interface RetrospectiveAnalysis {
  version: 'v0.2.3'
  coverage: { status: 'complete' | 'partial' | 'unavailable'; recording_started_at: string | null }
  tag_activity: TagActivity[]
  postponements: {
    postponed_tasks: number | null; total_postponements: number | null; postponed_days: number | null
    by_tag: TagPostponements[]
  }
}
export interface Retrospective {
  id: number
  kind: RetrospectiveKind
  period_start: string
  period_end: string
  created_at: string
  status: 'ready' | 'no_activity' | 'partial' | 'unavailable'
  total: number | null
  completed: number | null
  incomplete: number | null
  completion_rate: number | null
  xp_total: number
  data: {
    persistent_completed_tasks?: Task[] | null
    completed_tasks: Task[]
    incomplete_tasks: Task[]
    days: RetrospectiveDay[]
    weeks: { start: string; end: string; completed: number; total: number; completion_rate: number | null }[]
    best_day: string | null
    best_week: string | null
    activity: { unique_completed_tasks: number; task_ids: number[] }
    recording_started_at: string
    xp_policy: Record<string, unknown>
    analysis?: RetrospectiveAnalysis | null
    deadline_analytics?: DeadlineAnalytics | null
  }
}
export interface RetrospectiveList {
  items: Retrospective[]
  total: number
  requested_period: { kind: RetrospectiveKind; start: string; end: string } | null
  status: Retrospective['status'] | 'not_ended' | null
}
export interface GrowthSummary {
  total_xp: number
  level: number
  xp_into_level: number
  next_level_xp: number
  xp_to_next_level: number
  policy: { task_points: number; daily_cap: number; bonus_half: number; bonus_full: number; level_step: number }
}
export interface ExperienceGrant {
  id: number
  reason: string
  task_id: number | null
  event_id: number | null
  amount: number
  earned_date: string
  occurred_at: string
  created_at: string
  policy_version: string
}
export interface GrowthHistory { items: ExperienceGrant[]; total: number }


export interface DeadlineSummary {
  registered: number | null; completed: number | null; due_occurrences: number | null
  on_time: number | null; on_time_rate: number | null; new_overdue: number | null
  unresolved_overdue: number | null; average_early_days: number | null
  extension_count: number | null; extension_days: number | null
}
export interface DeadlineOccurrence {
  occurrence_id: string; task_id: number; set_at: string; due_date: string; closed_at: string
  attribution_date: string; result: 'on_time' | 'overdue'; completed_at: string | null
  early_days: number | null; title: string; tags: Tag[]
}
export interface DeadlineTagStatistics extends AnalysisTag {
  registered: number; completed: number; due_occurrences: number; on_time: number
  on_time_rate: number | null; new_overdue: number; average_early_days: number | null
  extension_count: number; extension_days: number
}
export interface DeadlineAnalytics {
  schema_version: 'v0.3.1'
  data_status: 'FULL' | 'PARTIAL' | 'UNAVAILABLE'
  coverage: { recording_started_at: string; incomplete_task_ids: number[] }
  summary: DeadlineSummary
  completed_tasks: { task_id: number; event_id: number; title: string; tags: Tag[]; due_date: string
    completed_at: string; early_days: number; result: 'on_time' | 'late'; final_state: 'completed' | 'incomplete' | 'deleted' }[]
  occurrences: DeadlineOccurrence[]
  overdue_occurrences: DeadlineOccurrence[]
  unresolved_overdue_tasks: Task[]
  extension_summary: { task_id: number; event_id: number; occurred_at: string; before_date: string; after_date: string; days: number; tags: Tag[] }[]
  tag_statistics: DeadlineTagStatistics[]
  insights: string[]
}
