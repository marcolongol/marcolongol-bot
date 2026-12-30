"""All data is made up. The sprint runs Monday 5 to Friday 16 January 2026."""

from dataclasses import replace
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from sprint_reports import burndown
from sprint_reports.sprint import Change, Issue, Sprint

TZ = ZoneInfo("America/New_York")
TODO, DONE = "1", "5"


def at(day: int, hour: int = 12, month: int = 1) -> datetime:
    return datetime(2026, month, day, hour, tzinfo=TZ)


SPRINT = Sprint("Sprint 42", at(5, 9), at(16, 17), (), frozenset({DONE}))
OLD = at(1)


def run(*issues, now, sprint=SPRINT):
    return burndown(replace(sprint, issues=issues), now)


def done_on(key, points, day):
    return Issue(key, OLD, DONE, points, changes=(Change(at(day), "status", TODO),))


def test_finished_work_leaves_on_the_day_it_was_done():
    b = run(done_on("A", 3, 6), Issue("B", OLD, TODO, 5), now=at(7))
    # Sprint start, end of Monday, end of Tuesday, now.
    assert b.xs == [0, 1, 2, 2.5]
    assert b.points == [8, 8, 5, 5]
    assert b.issues == [2, 2, 1, 1]
    assert (b.total.points, b.total.issues, b.added) == (8, 2, {})


def test_reopened_issue_comes_back():
    issue = Issue(
        "A",
        OLD,
        TODO,
        3,
        changes=(Change(at(5), "status", TODO), Change(at(6), "status", DONE)),
    )
    b = run(issue, now=at(7))
    assert b.points == [3, 0, 3, 3]
    assert b.added == {}


def test_scope_added_during_the_sprint_is_marked():
    joined = Issue("B", OLD, TODO, 5, changes=(Change(at(6), "in_sprint", False),))
    created = Issue("C", at(6), TODO, 2)
    b = run(Issue("A", OLD, TODO, 3), joined, created, now=at(7))
    assert b.points == [3, 3, 10, 10]
    assert b.added == {2: 7}
    # The ideal line still starts from the committed points.
    assert b.points[0] * b.ideal[0] == 3


def test_changed_estimate():
    up = Issue("A", OLD, TODO, 5, changes=(Change(at(6), "points", None),))
    down = Issue("B", OLD, TODO, 1, changes=(Change(at(6), "points", 4),))
    b = run(up, down, now=at(7))
    assert b.points == [4, 4, 6, 6]
    assert b.added == {2: 5}


def test_removed_issue_stays_in_past_days():
    gone = Issue("A", OLD, TODO, 3, False, (Change(at(6), "in_sprint", True),))
    b = run(gone, Issue("B", OLD, TODO, 1), now=at(7))
    assert b.points == [4, 4, 1, 1]
    assert b.total.points == 1


def test_work_done_before_the_sprint_is_ignored():
    b = run(done_on("A", 3, 2), Issue("B", OLD, TODO, 1), now=at(5))
    assert b.points == [1, 1]
    assert (b.total.points, b.total.issues) == (1, 1)


def test_unestimated_issues_count_as_zero_points():
    b = run(Issue("A", OLD, TODO, None), Issue("B", OLD, TODO, 2), now=at(5))
    assert (b.points[-1], b.issues[-1], b.unestimated) == (2, 2, 1)


def test_ideal_line_is_flat_on_weekends():
    b = run(Issue("A", OLD, TODO, 10), now=at(5))
    assert len(b.days) == 12
    assert b.ideal[5] == b.ideal[6] == b.ideal[7] == 0.5
    assert (b.ideal[0], b.ideal[-1]) == (1, 0)
    assert b.workdays_left == 10


def test_ideal_now_falls_during_the_day():
    b = run(Issue("A", OLD, TODO, 10), now=at(6))
    assert b.ideal_now == pytest.approx(0.85)


def test_overdue_sprint_keeps_going_at_zero_ideal():
    b = run(Issue("A", OLD, TODO, 10), now=at(19))
    assert b.days[-1].day == 19
    assert (b.ideal[12], b.ideal[-1], b.workdays_left) == (0, 0, 0)


def test_weekend_only_sprint_and_midnight_end():
    b = run(
        Issue("A", OLD, TODO, 2),
        sprint=replace(SPRINT, start=at(10, 0), end=at(12, 0)),
        now=at(10),
    )
    assert [d.day for d in b.days] == [10, 11]
    assert b.ideal == [1, 0.5, 0]


def test_days_are_cut_in_the_given_time_zone():
    # 23:30 on Tuesday in New York is already Wednesday in UTC.
    late = Change(at(6, 23), "status", TODO)
    b = run(Issue("A", OLD, DONE, 3, changes=(late,)), now=at(7))
    assert b.points == [3, 3, 0, 0]


def test_daylight_saving_change_keeps_one_step_per_day():
    b = run(
        Issue("A", OLD, TODO, 3),
        sprint=replace(SPRINT, start=at(2, 9, 3), end=at(13, 17, 3)),
        now=at(10, 12, 3),
    )
    assert b.xs == [0, 1, 2, 3, 4, 5, 6, 7, 8, 8.5]


def test_empty_sprint():
    b = run(now=at(6))
    assert b.points == [0, 0, 0]


def test_now_needs_a_time_zone():
    with pytest.raises(ValueError, match="time zone"):
        run(now=datetime(2026, 1, 6))


def closed(b):
    return b.closed_since and (b.closed_since.day, b.closed.points, b.closed.issues)


def test_closed_yesterday_leaves_out_today_and_older_work():
    work = [done_on("A", 1, 6), done_on("B", 2, 7), done_on("C", 4, 8)]
    assert closed(run(*work, now=at(8, 13))) == (7, 2, 1)


def test_monday_covers_friday_and_the_weekend():
    work = [done_on("A", 1, 8), done_on("B", 2, 9), done_on("C", 4, 11)]
    assert closed(run(*work, now=at(12))) == (9, 6, 2)


def test_first_sprint_day_has_no_previous_day():
    assert closed(run(done_on("A", 1, 5), now=at(5, 13))) is None


def test_reopened_work_is_not_closed():
    changes = (Change(at(6), "status", TODO), Change(at(6, 15), "status", DONE))
    assert closed(run(Issue("A", OLD, TODO, 3, changes=changes), now=at(7))) == (
        6,
        0,
        0,
    )


def test_ready_work():
    b = run(
        Issue("A", OLD, "4", 3, status_name="Ready for QA"),
        Issue("B", OLD, "4", None, status_name="READY FOR QA"),
        Issue("C", OLD, TODO, 5, status_name="To do"),
        now=at(6),
    )
    assert (b.ready.points, b.ready.issues) == (3, 2)
