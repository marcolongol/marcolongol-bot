"""Draws a burndown as a PNG. The look follows burndown-reference.png."""

from collections.abc import Sequence

from matplotlib.axes import Axes

from .burndown import Burndown
from .style import (
    BLUE,
    FONT,
    INK,
    MUTED,
    ORANGE,
    SURFACE,
    day_axes,
    label,
    page,
    png,
    scale,
)
from .text import amount, closed_when, details, headline, short

# The fills below the line as they look on the page, for outlines that blend in.
WASH, SLICE = "#e9f2fc", "#bdd7f5"


def render(b: Burndown) -> bytes:
    figure, ax = page(headline(b), details(b))
    # Without estimates, issues are all there is to draw.
    left = b.points if b.estimated else b.issues
    title = "Story points left" if b.estimated else "Issues left"
    # Headroom keeps "+N added" labels inside the chart.
    day_axes(ax, title, b.days, b.workdays, top=max(1, *left) * 1.25)
    _history(ax, b, left)
    # Each part draws itself and returns the lines it wants next to today's dot.
    notes = [*_ready(ax, b, left), *_closed(ax, b, left)]
    _today(ax, b, left, notes)
    return png(figure)


def _history(ax: Axes, b: Burndown, left: Sequence[float]) -> None:
    ideal = [left[0] * share for share in b.ideal]
    dashes = (0, (6, 4))
    ax.plot(range(len(ideal)), ideal, color=MUTED, lw=1.5, ls=dashes, zorder=2)
    ax.fill_between(b.xs, left, color=BLUE, alpha=0.1, lw=0, zorder=1)
    ax.plot(
        b.xs,
        left,
        color=BLUE,
        lw=3,
        solid_joinstyle="round",
        solid_capstyle="round",
        zorder=3,
    )
    for n, growth in b.added.items():
        ax.annotate(
            f"+{growth:g} added",
            (b.xs[n], left[n]),
            xytext=(0, 24),
            textcoords="offset points",
            ha="center",
            color=INK,
            family=FONT,
            fontsize=11,
            arrowprops={"arrowstyle": "-", "color": MUTED, "lw": 1, "shrinkB": 5},
        )
    ax.annotate(
        "Ideal",
        (len(b.days), ideal[-1]),
        xytext=(8, 2),
        textcoords="offset points",
        color=MUTED,
        family=FONT,
        fontsize=11,
        annotation_clip=False,
    )


def _ready(ax: Axes, b: Burndown, left: Sequence[float]) -> list[str]:
    """The drop from today's dot to where the line lands if this work passes."""
    if not b.ready.issues:
        return []
    now, today = b.xs[-1], left[-1]
    landing = today - (b.ready.points if b.estimated else b.ready.issues)
    ax.plot([now, now], [today, landing], color=ORANGE, lw=4, zorder=4)
    ax.plot(
        now,
        landing,
        "o",
        ms=10,
        mfc=SURFACE,
        mec=ORANGE,
        mew=2.5,
        zorder=5,
        clip_on=False,
    )
    return [
        f"{short(b.ready_status)}: {amount(b, b.ready)}",
        f"{amount(b, b.left - b.ready)} left if they pass",
    ]


def _closed(ax: Axes, b: Burndown, left: Sequence[float]) -> list[str]:
    """The darker slice under the days that "closed yesterday" covers."""
    if not b.closed_since:
        return []
    day, unit = scale(ax)
    first, last = (b.closed_since - b.days[0]).days, int(b.xs[-1])
    span = slice(first, last + 1)
    ax.fill_between(b.xs[span], left[span], color=BLUE, alpha=0.22, lw=0, zorder=1)
    when, work = closed_when(b), amount(b, b.closed)
    text = f"Closed\n{when}\n" + work.replace(" · ", "\n")
    if min(left[span]) * unit < 90:  # No room below the line.
        return [f"Closed {when}: {work}"]
    if (last - first) * day > 58:
        middle = ((first + last) / 2, 0)
        label(ax, text, middle, (0, 14), 11, ha="center", halo=SLICE)
    else:  # The slice is too narrow, so the text goes beside it.
        label(ax, text, (first, 0), (-6, 14), 11, ha="right", halo=WASH)
    return []


def _today(ax: Axes, b: Burndown, left: Sequence[float], notes: list[str]) -> None:
    """The dot, what's left, and the notes below it."""
    day, unit = scale(ax)
    now, today = b.xs[-1], left[-1]
    ax.plot(
        now, today, "o", ms=11, mfc=BLUE, mec=SURFACE, mew=2, zorder=6, clip_on=False
    )
    # Today's figures go right of the dot, or left of it near the end of the sprint.
    line = 16
    if (len(b.days) - now) * day > 190:
        x, ha = 13, "left"
        # Lift the text when it would run into the axis.
        y = max(5, 8 + line * len(notes) - today * unit)
    else:
        x, ha = -13, "right"
        # Stay above the part of the line that the text covers.
        covered = [v for at, v in zip(b.xs, left, strict=True) if at > now - 260 / day]
        y = (max(covered) - today) * unit + 14 + line * len(notes)
    total = f"{amount(b, b.left)} left"
    label(ax, total, (now, today), (x, y), 15, ha=ha)
    for n, note in enumerate(notes, 1):
        label(ax, note, (now, today), (x, y - line * n), 11.5, ha=ha, weight="normal")
