"""Deterministic deadline lifecycles reconstructed only from bounded event history."""
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime
from zoneinfo import ZoneInfo

from app.core.clock import as_utc, seoul_day_bounds
from app.core.periods import Period
from app.schemas.task import TaskRead
from app.services.retrospective_analysis import historical_tags
from app.services.task_history import TaskHistoryService

SEOUL = ZoneInfo("Asia/Seoul")


def local_date(value: str | datetime) -> date:
    if not isinstance(value, (str, datetime)):
        raise ValueError("Completion timestamp is missing")
    return as_utc(datetime.fromisoformat(value) if isinstance(value, str) else value).astimezone(SEOUL).date()


def boundary(due: date) -> datetime | None:
    # date.max is a valid v0.3.0 input; it can never mature in a representable period.
    return None if due == date.max else seoul_day_bounds(due)[1]


@dataclass
class Occurrence:
    task_id: int
    event_id: int
    set_at: datetime
    due: date
    state: dict
    deleted: bool = False

    @property
    def closes_at(self):
        end = boundary(self.due)
        return max(end, self.set_at) if end else None

    def finish(self) -> dict:
        completed = self.state.get("completed_at") if self.state["is_completed"] else None
        on_time = completed is not None and local_date(completed) <= self.due
        # Backdated deadlines belong to the day they were actually set, never a past snapshot.
        attribution = max(self.due, local_date(self.set_at))
        return {
            "occurrence_id": f"{self.task_id}:{self.event_id}", "task_id": self.task_id,
            "set_at": self.set_at.isoformat(), "due_date": self.due.isoformat(),
            "closed_at": self.closes_at.isoformat(), "attribution_date": attribution.isoformat(),
            "result": "on_time" if on_time else "overdue", "completed_at": completed,
            "early_days": (self.due - local_date(completed)).days if on_time else None,
            "title": self.state["title"], "tags": self.state["tags"],
        }


class DeadlineAnalyticsService:
    def __init__(self, history: TaskHistoryService, history_started_at: datetime):
        self.history = history
        self.history_started_at = history_started_at

    def build(self, period: Period, events=None) -> dict:
        events = self.history.events_before(period.end_at) if events is None else [
            event for event in events if event.occurred_at < period.end_at]
        grouped = defaultdict(list)
        for event in events:
            if any(state and state.get("task_type") == "deadline"
                   for state in (event.before_state, event.after_state)):
                grouped[event.task_id].append(event)
        invalid = []
        valid = {}
        # Require a complete chain from CREATED. Never fill gaps from the tasks table.
        for task_id, chain in grouped.items():
            previous = None
            good = chain[0].event_type == "CREATED"
            for index, event in enumerate(chain):
                if index > 0 and (event.event_type == "CREATED" or previous is None):
                    good = False
                if ({"parent_task_id": None, **event.before_state} if event.before_state else None) != ({"parent_task_id": None, **previous} if previous else None):
                    good = False
                for state in (event.before_state, event.after_state):
                    if state is not None:
                        try:
                            TaskRead.model_validate(state)
                            date.fromisoformat(state["due_date"])
                            good &= state["task_type"] == "deadline" and isinstance(state["tags"], list)
                            good &= isinstance(state["is_completed"], bool) and isinstance(state["title"], str)
                            if state["is_completed"]:
                                local_date(state["completed_at"])
                            historical_tags(state)
                        except (ValueError, KeyError, TypeError):
                            good = False
                previous = event.after_state
            if good:
                valid[task_id] = chain
            else:
                invalid.append(task_id)
        status = ("UNAVAILABLE" if period.end_at <= self.history_started_at else
                  "PARTIAL" if period.start_at < self.history_started_at or invalid else "FULL")
        occurrences, completions, creations, extensions, unresolved = [], [], [], [], []
        final_states = {}
        for task_id, chain in sorted(valid.items()):
            active = None
            finalized_dates = set()
            state = None

            def settle(cutoff):
                nonlocal active
                if active and active.closes_at and active.closes_at <= cutoff:
                    if active.due not in finalized_dates:
                        occurrences.append(active.finish())
                        finalized_dates.add(active.due)
                    active = None

            for event in chain:
                settle(event.occurred_at)  # Midnight changes happen AFTER the previous day's result.
                before, after = event.before_state, event.after_state
                in_period = period.start_at <= event.occurred_at
                changed = before and after and before["due_date"] != after["due_date"]
                if event.event_type == "CREATED" and in_period:
                    creations.append(after)
                if event.event_type == "COMPLETED" and in_period:
                    due = date.fromisoformat(after["due_date"])
                    delta = (due - local_date(event.occurred_at)).days
                    completions.append({"task_id": task_id, "event_id": event.id, "title": after["title"],
                        "tags": after["tags"], "due_date": after["due_date"],
                        "completed_at": event.occurred_at.isoformat(), "early_days": delta,
                        "result": "on_time" if delta >= 0 else "late"})
                if changed and in_period:
                    days = (date.fromisoformat(after["due_date"]) - date.fromisoformat(before["due_date"])).days
                    if days > 0:
                        extensions.append({"task_id": task_id, "event_id": event.id,
                            "occurred_at": event.occurred_at.isoformat(), "before_date": before["due_date"],
                            "after_date": after["due_date"], "days": days, "tags": after["tags"]})
                if after is None:
                    if active and before["is_completed"]:
                        active.state, active.deleted = before, True
                    else:
                        active = None
                elif event.event_type == "CREATED" or changed:
                    # A pre-boundary change replaces the pending occurrence. A settled date
                    # is never counted twice, even when the task returns to that date.
                    due = date.fromisoformat(after["due_date"])
                    active = None if due in finalized_dates else Occurrence(task_id, event.id, event.occurred_at, due, after)
                    settle(event.occurred_at)  # Past-date assignment settles now, not retroactively.
                elif active:
                    active.state = after
                state = after
            settle(period.end_at)
            final_states[task_id] = "deleted" if state is None else "completed" if state["is_completed"] else "incomplete"
            if state and not state["is_completed"]:
                end = boundary(date.fromisoformat(state["due_date"]))
                if end and end <= period.end_at:
                    unresolved.append(state)
        occurrences = sorted((row for row in occurrences if period.start.isoformat() <= row["attribution_date"] < period.end.isoformat()),
                             key=lambda row: (row["attribution_date"], row["task_id"], row["occurrence_id"]))
        # Completion volume is unique by task, independently from its final state.
        completed = {}
        for row in sorted(completions, key=lambda row: (row["completed_at"], row["event_id"])):
            completed.setdefault(row["task_id"], {**row, "final_state": final_states[row["task_id"]]})
        tags = {}

        def tag_row(tag):
            row = tags.setdefault(tag["tag_id"], {**tag, "registered_ids": set(), "completed_ids": set(),
                "due_occurrences": 0, "on_time": 0, "new_overdue": 0, "early": [],
                "extension_count": 0, "extension_days": 0})
            row.update(tag)
            return row

        for state in creations:
            for tag in historical_tags(state):
                tag_row(tag)["registered_ids"].add(state["id"])
        for completed_event in completions:
            for tag in historical_tags(completed_event):
                tag_row(tag)["completed_ids"].add(completed_event["task_id"])
        for occurrence in occurrences:
            for tag in historical_tags(occurrence):
                row = tag_row(tag)
                row["due_occurrences"] += 1
                row["on_time"] += occurrence["result"] == "on_time"
                row["new_overdue"] += occurrence["result"] == "overdue"
                if occurrence["early_days"] is not None:
                    row["early"].append(occurrence["early_days"])
        for extension in extensions:
            for tag in historical_tags(extension):
                row = tag_row(tag)
                row["extension_count"] += 1
                row["extension_days"] += extension["days"]
        tag_statistics = []
        for row in sorted(tags.values(), key=lambda row: (row["tag_id"] is None, row["tag_id"] or 0)):
            early = row.pop("early")
            row["registered"] = len(row.pop("registered_ids"))
            row["completed"] = len(row.pop("completed_ids"))
            row["on_time_rate"] = round(100 * row["on_time"] / row["due_occurrences"], 1) if row["due_occurrences"] else None
            row["average_early_days"] = round(sum(early) / len(early), 1) if early else None
            tag_statistics.append(row)
        early = [row["early_days"] for row in occurrences if row["early_days"] is not None]
        overdue = [row for row in occurrences if row["result"] == "overdue"]
        summary = {"registered": len(creations), "completed": len(completed), "due_occurrences": len(occurrences),
            "on_time": len(early), "on_time_rate": round(100 * len(early) / len(occurrences), 1) if occurrences else None,
            "new_overdue": len(overdue), "unresolved_overdue": len(unresolved),
            "average_early_days": round(sum(early) / len(early), 1) if early else None,
            "extension_count": len(extensions), "extension_days": sum(row["days"] for row in extensions)}
        # Incomplete evidence is not advertised as exact full-period numeric statistics.
        return {"schema_version": "v0.3.1", "data_status": status,
            "coverage": {"recording_started_at": self.history_started_at.isoformat(), "incomplete_task_ids": sorted(invalid)},
            "summary": summary if status == "FULL" else {key: None for key in summary},
            "completed_tasks": list(completed.values()) if status == "FULL" else [],
            "occurrences": occurrences if status == "FULL" else [],
            "overdue_occurrences": overdue if status == "FULL" else [],
            "unresolved_overdue_tasks": unresolved if status == "FULL" else [],
            "extension_summary": extensions if status == "FULL" else [],
            "tag_statistics": tag_statistics if status == "FULL" else [],
            "insights": self.insights(summary, tag_statistics) if status == "FULL" else []}

    @staticmethod
    def insights(summary: dict, tags: list[dict]) -> list[str]:
        result = []
        if summary["due_occurrences"]:
            result.append(f'이 기간에는 {summary["due_occurrences"]}건 중 {summary["on_time"]}건의 데드라인을 기한 내에 완료했어요.')
        if summary["unresolved_overdue"]:
            result.append(f'기간 종료 시점에 완료하지 못한 기한 초과 작업이 {summary["unresolved_overdue"]}개 있어요.')
        if summary["extension_count"]:
            result.append(f'이 기간에는 기한을 {summary["extension_count"]}회 연장했으며, 총 {summary["extension_days"]}일의 일정 조정이 있었어요.')
        if summary["average_early_days"] is not None:
            result.append(f'기한 내 완료한 작업은 평균 {summary["average_early_days"]:.1f}일의 여유가 있었어요.')
        perfect = [row["name"] for row in tags if row["tag_id"] is not None and row["due_occurrences"] and row["on_time_rate"] == 100]
        if perfect:
            result.append(f'{", ".join(perfect)} 태그의 데드라인을 모두 기한 내에 완료했어요.')
        return result[:3]
