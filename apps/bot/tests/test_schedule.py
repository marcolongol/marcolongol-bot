from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from marcolongol_bot.schedule import Schedule

TZ = ZoneInfo("America/New_York")
MONDAY = datetime(2026, 1, 5, 9, tzinfo=TZ)


def test_parse():
    assert Schedule.parse("Mon-Fri 9:00").days == {0, 1, 2, 3, 4}
    assert Schedule.parse(" mon,wed,sat-sun 14:30 ").days == {0, 2, 5, 6}


@pytest.mark.parametrize(
    "text", ["", "mon", "09:00", "fri-mon 09:00", "day 09:00", "mon- 9", "mon 25:00"]
)
def test_parse_rejects(text):
    with pytest.raises(ValueError):
        Schedule.parse(text)


def test_due_once_and_only_on_its_days():
    schedule = Schedule.parse("mon-fri 09:00")
    second = timedelta(seconds=1)
    assert schedule.due(MONDAY - second, MONDAY)
    assert not schedule.due(MONDAY, MONDAY + second)
    assert not schedule.due(MONDAY - 2 * second, MONDAY - second)
    sunday = MONDAY - timedelta(1)
    assert not schedule.due(sunday - second, sunday)


def test_due_when_midnight_passed_since_the_last_check():
    schedule = Schedule.parse("mon 23:59")
    before = MONDAY.replace(hour=23, minute=58)
    assert schedule.due(before, before + timedelta(minutes=5))
