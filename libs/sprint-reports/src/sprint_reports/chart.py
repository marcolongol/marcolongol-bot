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
    points = figure.add_axes((0.06, 0.37, 0.84, 0.44))
    if any(b.points):
        _panel(
            points,
            b,
            "Story points",
            b.points,
            b.closed_points,
            b.ready_points,
            large=True,
        )
        issues = figure.add_axes((0.06, 0.09, 0.84, 0.15))
        _panel(
            issues, b, "Issues", b.issues, b.closed_issues, b.ready_issues, large=False
        )
    else:  # Nothing is estimated, so issues are all there is to show.
        points.set_position((0.06, 0.09, 0.84, 0.72))
        _panel(
            points, b, "Issues", b.issues, b.closed_issues, b.ready_issues, large=True
        )

    for n, growth in b.added.items():
        points.annotate(
            f"+{growth:g} added",
            (b.xs[n], b.points[n]),
            xytext=(0, 24),
            textcoords="offset points",
            ha="center",
            color=INK,
            family=FONT,
            fontsize=11,
            arrowprops={"arrowstyle": "-", "color": MUTED, "lw": 1, "shrinkB": 5},
        )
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


def _panel(
    ax: Axes,
    b: Burndown,
    title: str,
    left: list[float] | list[int],
    closed: float,
    ready: float,
    *,
    large: bool,
) -> None:
    # Headroom keeps "+N added" labels inside the panel.
    top = max(1, *left) * (1.25 if large else 1.1)
    ax.set(xlim=(0, len(b.days)), ylim=(0, top))
    height = ax.get_position().height * HEIGHT * 72  # in points
    now, today = b.xs[-1], left[-1]

    for i, workday in enumerate(b.workdays):
        if not workday:
            ax.axvspan(i, i + 1, color=WEEKEND, lw=0, zorder=0)
    boundaries = range(len(b.ideal))
    ideal = [left[0] * share for share in b.ideal]
    ax.plot(boundaries, ideal, color=MUTED, lw=1.5, ls=(0, (6, 4)), zorder=2)
    ax.fill_between(b.xs, left, color=BLUE, alpha=0.1, lw=0, zorder=1)
    if b.closed_since:
        _closed(ax, b, left, closed, height / top, large=large)
    ax.plot(
        b.xs,
        left,
        color=BLUE,
        lw=3 if large else 2,
        solid_joinstyle="round",
        solid_capstyle="round",
        zorder=3,
    )
    if ready:
        # Where the line lands today if all of this work passes.
        ax.plot([now, now], [today, today - ready], color=ORANGE, lw=4, zorder=4)
        ax.plot(
            now,
            today - ready,
            "o",
            ms=10 if large else 7,
            mfc=SURFACE,
            mec=ORANGE,
            mew=2.5 if large else 2,
            zorder=5,
            clip_on=False,
        )
    ax.plot(
        now,
        today,
        "o",
        ms=11 if large else 9,
        mfc=BLUE,
        mec=SURFACE,
        mew=2,
        zorder=6,
        clip_on=False,
    )
    # Near the right edge the labels go left of the dot, clear of "Ideal".
    at_edge = now > len(b.days) * (0.8 if ready else 0.93)
    side = {"ha": "right" if at_edge else "left"}
    x = -13 if at_edge else 13
    # Two lines need room above the axis, and above the line when left of the dot.
    y = max(24 if at_edge else 5, 22 - today * height / top if ready else 0)
    _label(ax, f"{today:g} left", (now, today), (x, y), 15 if large else 12, **side)
    if ready:
        text = f"{ready:g} in {_short(b.ready_status)} → {today - ready:g} left"
        size = 11.5 if large else 10
        _label(ax, text, (now, today), (x, y - 16), size, weight="normal", **side)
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
    ax.yaxis.set_major_locator(MaxNLocator(nbins=4 if large else 3, integer=True))
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.spines["bottom"].set(visible=True, color=BASELINE)
    step = ceil(len(b.days) / 14)
    labels = [
        f"{d:%a} {d.day}" if large and i % step == 0 else ""
        for i, d in enumerate(b.days)
    ]
    ax.set_xticks([i + 0.5 for i in range(len(b.days))], labels)
    ax.tick_params(
        length=0, labelcolor=MUTED, labelsize=11, labelfontfamily=FONT, pad=7
    )


def _closed(
    ax: Axes,
    b: Burndown,
    left: list[float] | list[int],
    closed: float,
    scale: float,
    *,
    large: bool,
) -> None:
    """Highlights the days that "closed yesterday" covers."""
    assert b.closed_since
    first, last = (b.closed_since - b.days[0]).days, int(b.xs[-1])
    span = slice(first, last + 1)
    ax.fill_between(b.xs[span], left[span], color=BLUE, alpha=0.22, lw=0, zorder=1)
    middle = (first + last) / 2
    low = min(left[span])
    text = f"{closed:g} closed\n{_closed_when(b)}" if large else f"{closed:g} closed"
    y = 12 if large else 8
    day_width = ax.get_position().width * WIDTH * 72 / len(b.days)
    if low * scale < (70 if large else 30):  # Too low: above the line instead.
        _label(ax, text, (middle, max(left[span])), (0, 14), 11, ha="center")
    elif (last - first) * day_width > 58:
        _label(ax, text, (middle, 0), (0, y), 11, ha="center", halo=SLICE)
    else:  # Too narrow: beside the slice.
        _label(ax, text, (first, 0), (-6, y), 11, ha="right", halo=WASH)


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
