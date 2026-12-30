"""Burndown calculation. Pure: no network and no clock."""

from collections.abc import Collection, Iterable
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Any, Literal


@dataclass(frozen=True)
class Change:
    at: datetime
    field: Literal["status", "points", "in_sprint"]
    before: Any


@dataclass(frozen=True)
class Issue:
    """An issue as it is now, plus the changes that led there, oldest first."""

    key: str
    created: datetime
    status: str
    points: float | None
    in_sprint: bool = True
    changes: tuple[Change, ...] = ()
    status_name: str = ""

    def at(self, field: str, when: datetime) -> Any:
        """The field's value back then: what the next change replaced."""
        later = (c.before for c in self.changes if c.field == field and c.at > when)
        return next(later, getattr(self, field))


@dataclass(frozen=True)
class Sprint:
    id: int
    name: str
    start: datetime
    end: datetime


@dataclass(frozen=True)
class Burndown:
    """Chart data. On the x axis, day i spans i to i + 1."""

    sprint: str
    days: list[date]
    workdays: list[bool]
    # Share of the committed work left on the ideal line, at each day boundary.
    ideal: list[float]
    # Position of each measurement below: sprint start, each midnight, now.
    xs: list[float]
    points: list[float]
    issues: list[int]
    # Points added since the previous measurement, by measurement index.
    added: dict[int, float]
    total_points: float
    total_issues: int
    unestimated: int
    workdays_left: int
    # Work closed from this day until last midnight. None on the sprint's first day.
    closed_since: date | None
    closed_points: float
    closed_issues: int
    # Open work now in the status that comes right before done.
    ready_status: str
    ready_points: float
    ready_issues: int

    @property
    def ideal_now(self) -> float:
        day = min(int(self.xs[-1]), len(self.days) - 1)
        left, right = self.ideal[day], self.ideal[day + 1]
        return left + (right - left) * (self.xs[-1] - day)


def burndown(
    sprint: Sprint,
    issues: Iterable[Issue],
    done: Collection[str],
    now: datetime,
    ready_status: str = "Ready for QA",
) -> Burndown:
    """Rebuild the sprint's history up to now. Days are cut in now's time zone."""
    if now.tzinfo is None:
        raise ValueError("now needs a time zone")
    start = sprint.start.astimezone(now.tzinfo)
    # A sprint that ends at midnight doesn't include the next day.
    last_day = (sprint.end.astimezone(now.tzinfo) - timedelta(microseconds=1)).date()
    now = max(now, start)
    today = now.date()

    length = (max(last_day, today) - start.date()).days + 1
    days = [start.date() + timedelta(i) for i in range(length)]
    workdays = [d.weekday() < 5 for d in days]
    planned = [w and d <= last_day for d, w in zip(days, workdays, strict=True)]
    if not any(planned):
        planned = [d <= last_day for d in days]
    ideal = [1 - sum(planned[:i]) / sum(planned) for i in range(length + 1)]

    past = (today - start.date()).days
    midnights = [
        datetime.combine(d + timedelta(1), time.min, now.tzinfo) for d in days[:past]
    ]
    moments = [start, *midnights, now]
    xs = [*map(float, range(past + 1)), past + (now.hour * 60 + now.minute) / 1440]

    def in_scope(issue: Issue, when: datetime) -> bool:
        return issue.created <= when and issue.at("in_sprint", when)

    def is_open(issue: Issue, when: datetime) -> bool:
        return in_scope(issue, when) and issue.at("status", when) not in done

    def points(issue: Issue, when: datetime) -> float:
        return issue.at("points", when) or 0

    # Work finished before the sprint started isn't part of it.
    scope = [i for i in issues if not in_scope(i, start) or is_open(i, start)]
    added = {}
    for n, (before, when) in enumerate(zip(moments, moments[1:], strict=False), 1):
        growth = sum(
            max(0, points(i, when) - (points(i, before) if in_scope(i, before) else 0))
            for i in scope
            if is_open(i, when)
        )
        if growth:
            added[n] = growth

    # From the last workday, so Monday's report covers Friday and the weekend.
    since = today - timedelta(1)
    while since.weekday() >= 5:
        since -= timedelta(1)
    since = max(since, start.date())
    since_time = max(start, datetime.combine(since, time.min, now.tzinfo))
    midnight = datetime.combine(today, time.min, now.tzinfo)
    closed = [
        i
        for i in scope
        if past
        and in_scope(i, midnight)
        and i.at("status", midnight) in done
        and (i.created > since_time or i.at("status", since_time) not in done)
    ]

    current = [i for i in scope if in_scope(i, now)]
    ready = [
        i
        for i in current
        if is_open(i, now) and i.status_name.casefold() == ready_status.casefold()
    ]
    return Burndown(
        sprint=sprint.name,
        days=days,
        workdays=workdays,
        ideal=ideal,
        xs=xs,
        points=[sum(points(i, m) for i in scope if is_open(i, m)) for m in moments],
        issues=[sum(is_open(i, m) for i in scope) for m in moments],
        added=added,
        total_points=sum(points(i, now) for i in current),
        total_issues=len(current),
        closed_since=since if past else None,
        closed_points=sum(points(i, midnight) for i in closed),
        closed_issues=len(closed),
        ready_status=ready_status,
        ready_points=sum(points(i, now) for i in ready),
        ready_issues=len(ready),
        unestimated=sum(i.points is None for i in current),
        workdays_left=sum(p and d >= today for d, p in zip(days, planned, strict=True)),
    )
