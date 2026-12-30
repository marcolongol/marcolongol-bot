"""When a space gets its report. Pure: no clock."""

import re
from dataclasses import dataclass
from datetime import datetime, time

DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")


@dataclass(frozen=True)
class Schedule:
    days: frozenset[int]
    at: time

    @classmethod
    def parse(cls, text: str) -> "Schedule":
        """Reads "mon-fri 09:00" or "mon,wed 9:30". Raises ValueError."""
        match = re.fullmatch(r"(\S+)\s+(\d{1,2}:\d\d)", text.strip().lower())
        if not match:
            raise ValueError(f"not a schedule: {text}")
        days: set[int] = set()
        for part in match[1].split(","):
            first, _, last = part.partition("-")
            start, end = DAYS.index(first), DAYS.index(last or first)
            if start > end:
                raise ValueError(f"days out of order: {part}")
            days.update(range(start, end + 1))
        return cls(frozenset(days), time.fromisoformat(match[2].zfill(5)))

    def due(self, last: datetime, now: datetime) -> bool:
        """Whether the time to post came after the last check."""
        # Both dates, in case midnight passed in between.
        moments = (
            datetime.combine(day, self.at, now.tzinfo)
            for day in {last.date(), now.date()}
            if day.weekday() in self.days
        )
        return any(last < moment <= now for moment in moments)
