from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from sprint_reports import details, headline, render, standup
from sprint_reports.burndown import Issue, Sprint, burndown

TZ = ZoneInfo("UTC")
START = datetime(2026, 1, 5, tzinfo=TZ)


def make(points=(10,), status="1", name="Sprint 42", days=12, now=2.5):
    issues = [Issue(str(i), START, status, p) for i, p in enumerate(points)]
    sprint = Sprint(7, name, START, START + timedelta(days))
    return burndown(sprint, issues, {"5"}, START + timedelta(now))


def test_headline():
    # A quarter of the workdays are gone at 2.5 days, so 7.5 points should be left.
    assert headline(make()) == "Sprint 42 is 2 points behind the ideal line"
    assert headline(make(now=0)) == "Sprint 42 is on the ideal line"
    assert headline(make([None] * 4)) == "Sprint 42 is 1 issue behind the ideal line"
    assert headline(make([])) == "Sprint 42 has no open issues"


def test_board_without_estimates_shows_issues_only():
    b = make([None] * 4)
    assert details(b) == (
        "4 of 4 issues left · 8 workdays to go · 4 issues have no estimate"
    )


def test_standup():
    assert standup(make([5, 3])) == [
        ("Closed yesterday", "0 points · 0 issues"),
        ("Ready for QA", "0 points · 0 issues"),
        ("Left once those are done", "8 points · 2 issues"),
    ]
    assert standup(make(now=7.4))[0][0] == "Closed since Friday"
    assert len(standup(make(now=0))) == 2


def test_details():
    assert details(make([2.5, None])) == (
        "2.5 of 2.5 points left · 2 of 2 issues left · 8 workdays to go"
        " · 1 issue has no estimate"
    )


@pytest.mark.parametrize(
    "b",
    [
        make(),
        make([]),
        make([None] * 4),
        make(name="Cost $5 or $6? " + "long " * 20),
        make(days=60, now=30),
        make(now=0),
        make(now=20),
    ],
    ids=[
        "normal",
        "empty",
        "no estimates",
        "odd name",
        "long",
        "just started",
        "overdue",
    ],
)
def test_renders_a_png(b):
    assert render(b).startswith(b"\x89PNG")


@pytest.mark.parametrize("left", [1, 40])
@pytest.mark.parametrize("now", [2.5, 11.9])
def test_renders_ready_work_anywhere_on_the_chart(left, now):
    ready = Issue("A", START, "2", left, status_name="Ready for QA")
    sprint = Sprint(7, "S", START, START + timedelta(12))
    b = burndown(sprint, [ready], {"5"}, START + timedelta(now))
    assert b.ready_points == left
    assert render(b).startswith(b"\x89PNG")
