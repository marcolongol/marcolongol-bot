"""A sprint's data, whatever report it ends up in."""

from dataclasses import dataclass
from datetime import datetime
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
    name: str
    start: datetime
    end: datetime
    issues: tuple[Issue, ...]
    # IDs of the statuses that count as done.
    done: frozenset[str]


@dataclass(frozen=True)
class Work:
    points: float
    issues: int

    def __sub__(self, other: "Work") -> "Work":
        return Work(self.points - other.points, self.issues - other.issues)
