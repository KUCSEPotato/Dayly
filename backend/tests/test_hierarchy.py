from datetime import date, timedelta
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor
import pytest
from sqlalchemy import event, select, text
from app.models import Task, TaskEvent, HistoryCoverage
from app.schemas.task import TaskCreate, TaskUpdate
from app.services.tasks import TaskService
from app.services.growth import GrowthService
from app.services.retrospectives import RetrospectiveService
from app.core.periods import PeriodKind
from tests.test_deadline_analytics import at

DAY = date(2026,12,14)

@pytest.fixture
def write(database):
    with database() as s:
        s.get(HistoryCoverage,1).started_at=at('2026-01-01')
        s.commit()
    def run(day='2026-12-14', id=None, delete=False, postpone=False, **data):
        with database() as s, patch('app.services.tasks.utc_now',return_value=at(day)):
            service=TaskService(s,date.fromisoformat(day))
            if delete: return service.delete(id)
            if postpone: return service.postpone(id, **data)
            if id: return service.update(id,TaskUpdate(**data)).id
            return service.create(TaskCreate(title=data.pop('title','작업'),**data)).id
    return run

def rows(database):
    with database() as s: return list(s.scalars(select(TaskEvent).order_by(TaskEvent.id)))

def view(database, day, today='2026-12-20'):
    with database() as s: return TaskService(s,date.fromisoformat(today)).list_for_date(date.fromisoformat(day))

def parents(database,day=None):
    with database() as s: return TaskService(s,date(2026,12,20)).list_deadlines(date.fromisoformat(day) if day else None)

def test_persistent_exposure_completion_reopening_and_no_daily_events(write,database):
    child=write()
    assert view(database,'2026-12-13',today='2026-12-19')==[]
    for day in ['2026-12-14','2026-12-15','2026-12-16']:
        assert [t.id for t in view(database,day)]==[child]
    assert len(rows(database))==1
    write('2026-12-17',child,is_completed=True)
    assert view(database,'2026-12-17')[0].is_completed
    assert view(database,'2026-12-18')==[]
    write('2026-12-19',child,is_completed=False)
    assert not view(database,'2026-12-19')[0].is_completed
    assert len(rows(database))==3

def test_hierarchy_progress_independence_and_parent_deletion(write,database):
    parent=write(task_type='deadline',due_date='2026-12-15')
    a=write(parent_task_id=parent)
    b=write(parent_task_id=parent,scheduled_date='2026-12-15')
    assert parents(database)[0].progress_percent==0
    write(id=a,is_completed=True)
    assert parents(database)[0].progress_percent==50
    write(id=b,is_completed=True)
    assert parents(database)[0].progress_percent==100
    assert not parents(database)[0].is_completed
    write(id=a,is_completed=False)
    write(id=parent,is_completed=True)
    assert not view(database,'2026-12-20')[0].is_completed
    write(id=parent,delete=True)
    with database() as s:
        assert s.get(Task,a).parent_task_id is None and s.get(Task,b).parent_task_id is None
    assert [e.change_reason for e in rows(database)[-3:]]==['PARENT_DELETED','PARENT_DELETED',None]

@pytest.mark.parametrize('invalid',['daily','self','deadline_child','missing'])
def test_invalid_hierarchy_rejected(write,database,invalid):
    p=write(task_type='deadline',due_date='2026-12-20')
    c=write()
    before=len(rows(database))
    with pytest.raises(Exception):
        if invalid=='daily': write(id=p,parent_task_id=c)
        if invalid=='self': write(id=c,parent_task_id=c)
        if invalid=='deadline_child': write(id=p,parent_task_id=p)
        if invalid=='missing': write(id=c,parent_task_id=9999)
    assert len(rows(database))==before

def test_atomic_extension_and_rollback(write,database):
    p=write(task_type='deadline',due_date='2026-12-15')
    with pytest.raises(Exception): write(parent_task_id=p,scheduled_date='2026-12-18')
    assert len(rows(database))==1
    c=write(parent_task_id=p,scheduled_date='2026-12-18',deadline_action='extend')
    assert parents(database)[0].due_date==date(2026,12,18)
    assert rows(database)[1].change_reason=='DEADLINE_CHANGE'
    def fail(mapper,conn,target):
        if target.task_id==c: raise RuntimeError('child failed')
    event.listen(TaskEvent,'before_insert',fail)
    try:
        with pytest.raises(RuntimeError): write(id=c,postpone=True,target_date=date(2026,12,22),deadline_action='extend')
    finally: event.remove(TaskEvent,'before_insert',fail)
    assert parents(database)[0].due_date==date(2026,12,18)
    with database() as s: assert s.get(Task,c).scheduled_date==date(2026,12,18)

def test_parent_delete_failure_rolls_back_all_children(write,database):
    p=write(task_type='deadline',due_date='2026-12-20')
    children=[write(parent_task_id=p) for _ in range(3)]
    def fail(mapper,conn,target):
        if target.task_id==children[1]: raise RuntimeError('unlink failed')
    event.listen(TaskEvent,'before_insert',fail)
    try:
        with pytest.raises(RuntimeError): write(id=p,delete=True)
    finally: event.remove(TaskEvent,'before_insert',fail)
    assert parents(database)[0].total_subtasks==3
    assert len(rows(database))==4

def test_move_unlink_completed_connect_and_history(write,database):
    p=write(task_type='deadline',due_date='2026-12-20',title='old')
    q=write(task_type='deadline',due_date='2026-12-21',title='new')
    c=write(parent_task_id=p)
    write('2026-12-15',c,is_completed=True)
    with pytest.raises(Exception): write('2026-12-16',c,parent_task_id=q)
    write('2026-12-16',c,parent_task_id=q,confirm_parent_change=True)
    assert parents(database,'2026-12-15')[0].progress_percent==100
    assert view(database,'2026-12-15')[0].parent_title=='old'
    assert parents(database)[1].progress_percent==100
    write('2026-12-17',c,parent_task_id=None,confirm_parent_change=True)
    assert parents(database)[1].progress_percent is None
    with database() as s: assert s.get(Task,c).is_completed

def test_date_assignment_clearing_and_historical_metrics(write,database):
    c=write()
    with pytest.raises(Exception): write(id=c,postpone=True)
    write('2026-12-15',c,scheduled_date='2026-12-17')
    assert view(database,'2026-12-14')[0].scheduled_date is None
    assert view(database,'2026-12-16')==[]
    write('2026-12-18',c,scheduled_date=None)
    assert view(database,'2026-12-17') == []
    from app.services.task_history import TaskHistoryService
    with database() as session:
        historical = TaskHistoryService(session).reconstruct(at('2026-12-18'))
        assert historical[0].scheduled_date == date(2026,12,17)
    assert view(database,'2026-12-18')[0].scheduled_date is None
    assert [e.change_reason for e in rows(database)]==[None,'DATE_ASSIGNED','DATE_CLEARED']

def test_persistent_completion_xp_and_retrospective_are_separate(write,database):
    p=write()
    d=write(scheduled_date='2026-12-14')
    write(id=d,is_completed=True)
    write(id=p,is_completed=True)
    with database() as s:
        snap=RetrospectiveService(s,at('2026-12-15')).list(PeriodKind.DAILY,DAY).items[0]
        assert snap.total==snap.completed==1 and snap.completion_rate==100
        assert [t.id for t in snap.data.persistent_completed_tasks]==[p]
        assert snap.xp_total==40
    write('2026-12-15',p,is_completed=False)
    write('2026-12-16',p,is_completed=True)
    with database() as s: assert GrowthService(s,at('2026-12-20')).summary().total_xp==40

def test_noop_and_concurrent_links_are_single_relation(write,database):
    p=write(task_type='deadline',due_date='2026-12-20')
    c=write()
    def link(_): write(id=c,parent_task_id=p)
    with ThreadPoolExecutor(max_workers=2) as pool: list(pool.map(link,range(2)))
    assert len(rows(database))==3 and parents(database)[0].total_subtasks==1

def test_expired_dated_task_can_be_linked_without_rewriting_completion(write,database):
    c=write(scheduled_date='2026-12-14')
    write(id=c,is_completed=True)
    p=write('2026-12-24',task_type='deadline',due_date='2026-12-30')
    write('2026-12-24',c,parent_task_id=p)
    with database() as s: assert s.get(Task,c).completed_at==at('2026-12-14')

@pytest.mark.parametrize('operation',['create','link','assign','postpone','move'])
def test_all_scheduling_paths_require_explicit_overrun_choice(write,database,operation):
    p=write(task_type='deadline',due_date='2026-12-15')
    q=write(task_type='deadline',due_date='2026-12-20')
    if operation=='create':
        with pytest.raises(Exception): write(parent_task_id=p,scheduled_date='2026-12-18')
        c=write(parent_task_id=p,scheduled_date='2026-12-18',deadline_action='allow')
    else:
        c=write(parent_task_id=q if operation=='move' else p if operation in ['assign','postpone'] else None,
                scheduled_date=None if operation=='assign' else '2026-12-15' if operation=='postpone' else '2026-12-18')
        fields={'parent_task_id':p,'confirm_parent_change':True} if operation in ['link','move'] else {'scheduled_date':'2026-12-18'}
        if operation=='postpone': fields={'postpone':True,'target_date':date(2026,12,18)}
        with pytest.raises(Exception): write(id=c,**fields)
        write(id=c,deadline_action='allow',**fields)
    assert parents(database)[0].due_date==date(2026,12,15)
    with database() as s: assert s.get(Task,c).scheduled_date==date(2026,12,18)


def test_parent_shortening_does_not_rewrite_children_or_persistent_xp(write,database):
    p=write(task_type='deadline',due_date='2026-12-20')
    c=write(parent_task_id=p,scheduled_date='2026-12-19')
    persistent=write(parent_task_id=p)
    write(id=p,due_date='2026-12-15')
    with database() as s:
        assert s.get(Task,c).scheduled_date==date(2026,12,19)
        s.rollback()
        assert GrowthService(s,at('2026-12-20')).summary().total_xp==0
    assert persistent in [t.id for t in view(database,'2026-12-20')]


@pytest.mark.parametrize('operation', ['complete', 'reopen', 'edit', 'delete', 'postpone', 'reschedule', 'create'])
def test_past_dated_list_reflects_successful_writes(write, database, operation):
    task_id = write(scheduled_date='2026-12-14')
    if operation == 'reopen':
        write(id=task_id, is_completed=True)
    before_events = [(e.id, e.before_state, e.after_state) for e in rows(database)]
    if operation in ('complete', 'reopen'):
        write('2026-12-16', task_id, is_completed=operation == 'complete')
    elif operation == 'edit':
        write('2026-12-16', task_id, title='updated')
    elif operation == 'delete':
        write('2026-12-16', task_id, delete=True)
    elif operation == 'postpone':
        write('2026-12-16', task_id, postpone=True, target_date=date(2026,12,17))
    elif operation == 'reschedule':
        write('2026-12-16', task_id, scheduled_date='2026-12-17')
    else:
        task_id = write('2026-12-16', scheduled_date='2026-12-14')
    tasks = view(database, '2026-12-14', today='2026-12-16')
    result = next((task for task in tasks if task.id == task_id), None)
    if operation in ('delete', 'postpone', 'reschedule'):
        assert result is None
    else:
        assert result is not None
        if operation in ('complete', 'reopen'):
            assert result.is_completed == (operation == 'complete')
        elif operation == 'edit':
            assert result.title == 'updated'
    from app.services.statistics import StatisticsService
    with database() as session:
        stats = StatisticsService(session, date(2026,12,16)).daily(date(2026,12,14))
        assert stats.total == len(tasks)
        assert stats.completed == sum(task.is_completed for task in tasks)
    assert [(e.id, e.before_state, e.after_state) for e in rows(database)[:len(before_events)]] == before_events


def test_historical_persistent_and_current_dated_identity_is_not_duplicated(write, database):
    task_id = write()
    write('2026-12-16', task_id, scheduled_date='2026-12-14', is_completed=True)
    tasks = view(database, '2026-12-14', today='2026-12-16')
    assert len(tasks) == 1
    assert tasks[0].id == task_id and tasks[0].is_completed
    assert tasks[0].scheduled_date == date(2026,12,14)
