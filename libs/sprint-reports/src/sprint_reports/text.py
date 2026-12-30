"""The words and figures of a report."""

from datetime import timedelta

from .burndown import Burndown
from .sprint import Work


def headline(b: Burndown) -> str:
    name = short(b.sprint)
    if not b.issues[-1]:
        return f"{name} has no open issues"
    left, unit = (b.points, "point") if b.estimated else (b.issues, "issue")
    gap = round(left[-1] - left[0] * b.ideal_now)
    if not gap:
        return f"{name} is on the ideal line"
    side = "behind" if gap > 0 else "ahead of"
    return f"{name} is {_count(abs(gap), unit)} {side} the ideal line"


def details(b: Burndown) -> str:
    parts = [
        *(
            [f"{b.points[-1]:g} of {_count(b.total.points, 'point')} left"]
            if b.estimated
            else []
        ),
        f"{b.issues[-1]} of {_count(b.total.issues, 'issue')} left",
        f"{_count(b.workdays_left, 'workday')} to go",
    ]
    if b.unestimated:
        verb = "has" if b.unestimated == 1 else "have"
        parts.append(f"{_count(b.unestimated, 'issue')} {verb} no estimate")
    return " · ".join(parts)


def standup(b: Burndown) -> list[tuple[str, str]]:
    """Labels and figures for the daily check, such as ("Ready for QA", "8 points")."""
    figures = [
        (short(b.ready_status), amount(b, b.ready)),
        ("Left once those are done", amount(b, b.left - b.ready)),
    ]
    if b.closed_since:
        figures.insert(0, (f"Closed {closed_when(b)}", amount(b, b.closed)))
    return figures


def closed_when(b: Burndown) -> str:
    assert b.closed_since
    # Monday looks back to Friday, so "yesterday" would be wrong.
    one_day = b.closed_since == b.days[int(b.xs[-1])] - timedelta(1)
    return "yesterday" if one_day else f"since {b.closed_since:%A}"


def short(name: str) -> str:
    return name if len(name) <= 32 else name[:31] + "…"


def amount(b: Burndown, work: Work) -> str:
    """Such as "8 points · 2 issues", or only issues when nothing is estimated."""
    issues = _count(work.issues, "issue")
    return f"{_count(work.points, 'point')} · {issues}" if b.estimated else issues


def _count(number: float, noun: str) -> str:
    return f"{number:g} {noun}" + ("" if number == 1 else "s")
