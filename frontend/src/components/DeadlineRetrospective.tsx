import { TaskTags } from './TaskTags'
import { tagStyle } from '../lib/tags'
import { formatDay } from '../lib/dates'
import type { DeadlineAnalytics, RetrospectiveAnalysis } from '../types'

const rate = (value: number | null | undefined) => value == null ? '집계 대상 없음' : `${value.toFixed(1)}%`
const completedDay = (value: string) => new Intl.DateTimeFormat('ko-KR', {
  timeZone: 'Asia/Seoul', year: 'numeric', month: 'numeric', day: 'numeric',
}).format(new Date(value))
const dateLabel = (value: string) => formatDay(value, { year: 'numeric', month: 'numeric', day: 'numeric' })

export function DeadlineRetrospective({ analysis, daily }: { analysis?: DeadlineAnalytics | null; daily?: RetrospectiveAnalysis | null }) {
  if (!analysis) return <section className="panel analysis-legacy" aria-label="데드라인 회고">
    <h2>Deadline Task 회고</h2><p>해당 기간에는 데드라인 분석 기능이 제공되지 않았습니다.</p>
  </section>
  const summary = analysis.summary
  const available = analysis.data_status === 'FULL'
  const dailyAvailable = daily?.coverage.status === 'complete'
  const tagIds = [...new Set([...(dailyAvailable ? daily!.tag_activity.map(row => row.tag_id) : []), ...analysis.tag_statistics.map(row => row.tag_id)])]
  return <div className="deadline-retrospective">
    <section className="panel analysis-panel" aria-labelledby="deadline-retrospective-title">
      <div className="section-heading"><div><span className="eyebrow">DEADLINE REVIEW</span><h2 id="deadline-retrospective-title">Deadline Task 회고</h2></div></div>
      {!available ? <div className="coverage-notice" role="status"><div><strong>{analysis.data_status === 'PARTIAL' ? '일부 데이터 부족' : '데드라인 이력 복원 불가'}</strong>
        <p>필요한 이벤트 이력이 부족해 전체 기간의 수치를 제공하지 않아요. 실제 기록이 0개라는 의미는 아니에요.</p></div></div> : <>
        <dl className="deadline-review-primary">
          <div><dt title="이 기간에 도래한 유효 기한 중 기한 내 완료 비율">기한 내 달성률</dt><dd>{rate(summary.on_time_rate)}</dd><small>기한 내 {summary.on_time} / 기한 도래 {summary.due_occurrences}건</small></div>
          <div><dt title="기간 내 완료 이벤트가 있는 고유 작업 수. 완료 취소와 삭제 후에도 보존">완료한 데드라인</dt><dd>{summary.completed}<small>개</small></dd></div>
          <div><dt title="이 기간에 확정된 기한 초과 기록. 기한을 연장해도 보존">신규 기한 초과</dt><dd>{summary.new_overdue}<small>건</small></dd></div>
        </dl>
        <dl className="deadline-review-secondary">
          <div><dt>등록한 데드라인</dt><dd>{summary.registered}개</dd></div>
          <div><dt>미해결 기한 초과</dt><dd>{summary.unresolved_overdue}개</dd></div>
          <div><dt title="기한 내 완료한 도래 기록만의 평균. 당일 완료는 0일">평균 조기 완료일</dt><dd>{summary.average_early_days == null ? 'N/A' : `${summary.average_early_days.toFixed(1)}일`}</dd></div>
          <div><dt>기한 연장 횟수</dt><dd>{summary.extension_count}회</dd></div>
          <div><dt>누적 연장 일수</dt><dd>{summary.extension_days}일</dd></div>
        </dl>
        <p className="analysis-footnote">Daily 달성률과 별도로 계산해요. 기한 당일까지 완료하면 기한 내 완료이며, 주간·월간 비율은 기한 도래 건수로 가중 집계해요. 과거 날짜를 새 기한으로 지정한 기록은 실제 설정일에 반영해요.</p>
      </>}
    </section>
    {available && <>
      <section className="panel retrospective-tasks deadline-review-list" aria-label="완료한 데드라인 목록"><h2>완료한 데드라인 <span>{summary.completed}</span></h2>
        {analysis.completed_tasks.length ? <ul>{analysis.completed_tasks.map(task => <li key={task.task_id}><div><TaskTags tags={task.tags} /><strong>{task.title}</strong>
          <p>적용 기한 {dateLabel(task.due_date)} · 완료일 {completedDay(task.completed_at)}</p>
          <span className={task.result === 'late' ? 'deadline-result-late' : 'deadline-result-on-time'}>{task.early_days > 0 ? `${task.early_days}일 일찍 완료` : task.early_days === 0 ? '기한 당일 완료' : `${-task.early_days}일 늦게 완료`}</span>
          {task.final_state !== 'completed' && <small> · 기간 종료 상태 {task.final_state === 'deleted' ? '삭제됨' : '완료 취소됨'}</small>}
        </div></li>)}</ul> : <p className="quiet-empty">이 기간에 완료한 데드라인이 없어요.</p>}
        <p className="analysis-footnote">기간 내 첫 완료 당시의 기한·태그와 판정을 보여 줘요. 기한 내 달성률은 기한 종료 시점의 상태를 사용하므로 이후 완료 취소에 따라 다를 수 있어요.</p>
      </section>
      <div className="snapshot-task-grid">
        <section className="panel retrospective-tasks deadline-review-list" aria-label="신규 기한 초과 목록"><h2>신규 기한 초과</h2>
          {analysis.overdue_occurrences.length ? <ul>{analysis.overdue_occurrences.map(item => <li key={item.occurrence_id}><div><TaskTags tags={item.tags} /><strong>{item.title}</strong><p>기한 {dateLabel(item.due_date)}</p>
            {item.attribution_date !== item.due_date && <small>과거 기한 설정일 {dateLabel(item.attribution_date)}에 반영</small>}
          </div></li>)}</ul> : <p className="quiet-empty">새롭게 기한을 초과한 기록이 없어요.</p>}
          <p className="analysis-footnote">같은 작업도 서로 다른 기한을 초과하면 여러 건일 수 있어요. 이후 연장·완료·삭제로 지워지지 않아요.</p>
        </section>
        <section className="panel retrospective-tasks deadline-review-list" aria-label="미해결 기한 초과 목록"><h2>미해결 기한 초과</h2>
          {analysis.unresolved_overdue_tasks.length ? <ul>{analysis.unresolved_overdue_tasks.map(task => <li key={task.id}><div><TaskTags tags={task.tags} /><strong>{task.title}</strong><p>기한 {dateLabel(task.due_date!)}</p></div></li>)}</ul> : <p className="quiet-empty">기간 종료 시점에 미해결 기한 초과가 없어요.</p>}
          <p className="analysis-footnote">기간 종료 시점에 삭제되지 않은 미완료 작업의 당시 기한을 기준으로 해요.</p>
        </section>
      </div>
    </>}
    <section className="panel analysis-panel" aria-label="태그별 종합 분석"><h2>태그별 종합 분석</h2>
      {tagIds.length ? <div className="deadline-table-scroll"><table className="deadline-tag-table"><caption>Daily 달성률과 Deadline 기한 내 달성률 비교</caption>
        <thead><tr><th scope="col">태그</th><th scope="col">Daily 달성률</th><th scope="col">Deadline 기한 내 달성률</th><th scope="col">등록 / 완료</th><th scope="col">기한 내 / 도래</th><th scope="col">신규 초과</th><th scope="col">연장 횟수 / 일수</th><th scope="col">평균 조기 완료</th></tr></thead>
        <tbody>{tagIds.map(id => {
          const d = dailyAvailable ? daily!.tag_activity.find(row => row.tag_id === id) : undefined
          const row = analysis.tag_statistics.find(item => item.tag_id === id)
          const tag = row ?? d!
          return <tr key={id ?? 'untagged'}><th scope="row"><span className="tag-chip" style={tagStyle(tag.color ?? '#8d9487')}>{tag.name}</span></th>
            <td>{dailyAvailable ? rate(d?.completion_rate) : '데이터 부족'}</td><td>{available ? rate(row?.on_time_rate) : '데이터 부족'}</td>
            <td>{available ? `${row?.registered ?? 0} / ${row?.completed ?? 0}` : '—'}</td><td>{available ? `${row?.on_time ?? 0} / ${row?.due_occurrences ?? 0}` : '—'}</td>
            <td>{available ? row?.new_overdue ?? 0 : '—'}</td><td>{available ? `${row?.extension_count ?? 0}회 / ${row?.extension_days ?? 0}일` : '—'}</td>
            <td>{row?.average_early_days == null ? 'N/A' : `${row.average_early_days.toFixed(1)}일`}</td></tr>
        })}</tbody></table></div> : <p className="quiet-empty">{available && dailyAvailable ? '집계 대상 없음' : '태그 분석에 필요한 기록이 부족해요.'}</p>}
      <p className="analysis-footnote">등록·완료·연장 시점과 기한 종료 시점의 역사적 태그를 각각 사용해요. 다중 태그는 각 태그에 포함되므로 합계가 전체와 다를 수 있어요.</p>
    </section>
    {analysis.insights.length > 0 && <section className="panel analysis-panel" aria-label="회고 인사이트"><h2>회고 인사이트</h2><ul className="deadline-insights">{analysis.insights.map(text => <li key={text}>{text}</li>)}</ul><p className="analysis-footnote">저장된 통계를 바탕으로 만든 최대 3개의 문구예요.</p></section>}
  </div>
}
