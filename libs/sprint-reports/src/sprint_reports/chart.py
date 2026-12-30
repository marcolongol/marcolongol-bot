"""Draws a burndown as a PNG. The look follows burndown-reference.png."""

from datetime import timedelta
from io import BytesIO
from math import ceil
from pathlib import Path

from matplotlib import font_manager
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.patheffects import withStroke
from matplotlib.ticker import MaxNLocator

from .burndown import Burndown

INK, MUTED, GRID, BASELINE = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
WEEKEND, BLUE, ORANGE, SURFACE = "#f5f5f5", "#257de0", "#f47230", "#ffffff"
WIDTH, HEIGHT = 12, 7  # inches
# DejaVu ships with matplotlib and covers characters Inter lacks.
FONT = ["Inter", "DejaVu Sans"]
# The fills below the line as they look on the page, for outlines that blend in.
WASH, SLICE = "#e9f2fc", "#bdd7f5"

for _file in (Path(__file__).parent / "fonts").glob("*.ttf"):
    font_manager.fontManager.addfont(_file)


def headline(b: Burndown) -> str:
    name = _short(b.sprint)
    if not b.issues[-1]:
        return f"{name} has no open issues"
    left, unit = (b.points, "point") if any(b.points) else (b.issues, "issue")
    gap = round(left[-1] - left[0] * b.ideal_now)
    if not gap:
        return f"{name} is on the ideal line"
    side = "behind" if gap > 0 else "ahead of"
    return f"{name} is {_count(abs(gap), unit)} {side} the ideal line"


def details(b: Burndown) -> str:
    parts = [
        *(
            [f"{b.points[-1]:g} of {_count(b.total_points, 'point')} left"]
            if any(b.points)
            else []
        ),
        f"{b.issues[-1]} of {_count(b.total_issues, 'issue')} left",
        f"{_count(b.workdays_left, 'workday')} to go",
    ]
    if b.unestimated:
        verb = "has" if b.unestimated == 1 else "have"
        parts.append(f"{_count(b.unestimated, 'issue')} {verb} no estimate")
    return " · ".join(parts)


def standup(b: Burndown) -> list[tuple[str, str]]:
    """Labels and figures for the daily check, such as ("Ready for QA", "8 points")."""
    figures = [
        (_short(b.ready_status), _work(b, b.ready_points, b.ready_issues)),
        (
            "Left once those are done",
            _work(b, b.points[-1] - b.ready_points, b.issues[-1] - b.ready_issues),
        ),
    ]
    if b.closed_since:
        closed = _work(b, b.closed_points, b.closed_issues)
        figures.insert(0, (f"Closed {_closed_when(b)}", closed))
    return figures


def render(b: Burndown) -> bytes:
    # Figure instead of pyplot: pyplot keeps global state and isn't thread-safe.
    figure = Figure(figsize=(WIDTH, HEIGHT), dpi=150, facecolor=SURFACE)
    ax = figure.add_axes((0.06, 0.08, 0.84, 0.72))
    # Without estimates, issues are all there is to draw.
    if any(b.points):
        _draw(ax, b, "Story points left", b.points, b.closed_points, b.ready_points)
    else:
        _draw(ax, b, "Issues left", b.issues, b.closed_issues, b.ready_issues)

    # A "$" in a sprint name would otherwise start a formula.
    figure.text(
        0.06,
        0.925,
        headline(b),
        color=INK,
        family=FONT,
        fontsize=21,
        weight="bold",
        parse_math=False,
    )
    figure.text(0.06, 0.885, details(b), color=MUTED, family=FONT, fontsize=12.5)

    out = BytesIO()
    figure.savefig(out, format="png")
    return out.getvalue()


def _draw(
    ax: Axes,
    b: Burndown,
    title: str,
    left: list[float] | list[int],
    closed: float,
    ready: float,
) -> None:
    # Headroom keeps "+N added" labels inside the chart.
    top = max(1, *left) * 1.25
    ax.set(xlim=(0, len(b.days)), ylim=(0, top))
    # Size of one day and one unit of work, in the points that text is measured in.
    day = ax.get_position().width * WIDTH * 72 / len(b.days)
    unit = ax.get_position().height * HEIGHT * 72 / top
    now, today = b.xs[-1], left[-1]

    for i, workday in enumerate(b.workdays):
        if not workday:
            ax.axvspan(i, i + 1, color=WEEKEND, lw=0, zorder=0)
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

    notes = []
    if b.ready_issues:
        # Where the line lands today if all of this work passes.
        landing = today - ready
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
        waiting = _work(b, b.ready_points, b.ready_issues)
        after = _work(b, b.points[-1] - b.ready_points, b.issues[-1] - b.ready_issues)
        notes += [f"{_short(b.ready_status)}: {waiting}", f"{after} left if they pass"]
    ax.plot(
        now, today, "o", ms=11, mfc=BLUE, mec=SURFACE, mew=2, zorder=6, clip_on=False
    )

    if b.closed_since:
        first, last = (b.closed_since - b.days[0]).days, int(now)
        span = slice(first, last + 1)
        ax.fill_between(b.xs[span], left[span], color=BLUE, alpha=0.22, lw=0, zorder=1)
        when, work = _closed_when(b), _work(b, b.closed_points, b.closed_issues)
        text = f"Closed\n{when}\n" + work.replace(" · ", "\n")
        if min(left[span]) * unit < 90:  # No room below the line.
            notes.append(f"Closed {when}: {work}")
        elif (last - first) * day > 58:
            middle = ((first + last) / 2, 0)
            _label(ax, text, middle, (0, 14), 11, ha="center", halo=SLICE)
        else:  # The slice is too narrow, so the text goes beside it.
            _label(ax, text, (first, 0), (-6, 14), 11, ha="right", halo=WASH)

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
    total = f"{_work(b, today if any(b.points) else 0, b.issues[-1])} left"
    _label(ax, total, (now, today), (x, y), 15, ha=ha)
    for n, note in enumerate(notes, 1):
        _label(ax, note, (now, today), (x, y - line * n), 11.5, ha=ha, weight="normal")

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
    ax.set_title(
        title, loc="left", color=INK, family=FONT, fontsize=12, weight="bold", pad=9
    )
    ax.yaxis.set_major_locator(MaxNLocator(nbins=5, integer=True))
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.spines["bottom"].set(visible=True, color=BASELINE)
    step = ceil(len(b.days) / 14)
    labels = [f"{d:%a} {d.day}" if i % step == 0 else "" for i, d in enumerate(b.days)]
    ax.set_xticks([i + 0.5 for i in range(len(b.days))], labels)
    ax.tick_params(
        length=0, labelcolor=MUTED, labelsize=11, labelfontfamily=FONT, pad=7
    )


def _closed_when(b: Burndown) -> str:
    assert b.closed_since
    # Monday looks back to Friday, so "yesterday" would be wrong.
    one_day = b.closed_since == b.days[int(b.xs[-1])] - timedelta(1)
    return "yesterday" if one_day else f"since {b.closed_since:%A}"


def _label(
    ax: Axes,
    text: str,
    at: tuple[float, float],
    offset: tuple[float, float],
    size: float,
    *,
    ha: str,
    weight: str = "bold",
    halo: str = SURFACE,
) -> None:
    ax.annotate(
        text,
        at,
        xytext=offset,
        textcoords="offset points",
        ha=ha,
        color=INK,
        family=FONT,
        weight=weight,
        fontsize=size,
        zorder=7,
        # Keeps labels readable where they cross a line.
        path_effects=[withStroke(linewidth=4, foreground=halo)],
        parse_math=False,
        annotation_clip=False,
    )


def _short(name: str) -> str:
    return name if len(name) <= 32 else name[:31] + "…"


def _work(b: Burndown, points: float, issues: int) -> str:
    count = _count(issues, "issue")
    return f"{_count(points, 'point')} · {count}" if any(b.points) else count


def _count(number: float, noun: str) -> str:
    return f"{number:g} {noun}" + ("" if number == 1 else "s")
