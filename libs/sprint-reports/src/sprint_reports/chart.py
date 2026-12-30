"""Draws a burndown as a PNG. The look follows burndown-reference.png."""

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
WEEKEND, BLUE, SURFACE = "#f5f5f5", "#257de0", "#ffffff"
# DejaVu ships with matplotlib and covers characters Inter lacks.
FONT = ["Inter", "DejaVu Sans"]
# Keeps labels readable where they cross a line.
HALO = [withStroke(linewidth=4, foreground=SURFACE)]

for _file in (Path(__file__).parent / "fonts").glob("*.ttf"):
    font_manager.fontManager.addfont(_file)


def headline(b: Burndown) -> str:
    name = b.sprint if len(b.sprint) <= 32 else b.sprint[:31] + "…"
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


def render(b: Burndown) -> bytes:
    # Figure instead of pyplot: pyplot keeps global state and isn't thread-safe.
    figure = Figure(figsize=(12, 7), dpi=150, facecolor=SURFACE)
    points = figure.add_axes((0.06, 0.37, 0.84, 0.44))
    if any(b.points):
        _panel(points, b, "Story points", b.points, large=True)
        issues = figure.add_axes((0.06, 0.09, 0.84, 0.15))
        _panel(issues, b, "Issues", b.issues, large=False)
    else:  # Nothing is estimated, so issues are all there is to show.
        points.set_position((0.06, 0.09, 0.84, 0.72))
        _panel(points, b, "Issues", b.issues, large=True)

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
    ax: Axes, b: Burndown, title: str, left: list[float] | list[int], *, large: bool
) -> None:
    for i, workday in enumerate(b.workdays):
        if not workday:
            ax.axvspan(i, i + 1, color=WEEKEND, lw=0, zorder=0)
    boundaries = range(len(b.ideal))
    ideal = [left[0] * share for share in b.ideal]
    ax.plot(boundaries, ideal, color=MUTED, lw=1.5, ls=(0, (6, 4)), zorder=2)
    ax.fill_between(b.xs, left, color=BLUE, alpha=0.1, lw=0, zorder=1)
    ax.plot(
        b.xs,
        left,
        color=BLUE,
        lw=3 if large else 2,
        solid_joinstyle="round",
        solid_capstyle="round",
        zorder=3,
    )
    ax.plot(
        b.xs[-1],
        left[-1],
        "o",
        ms=11 if large else 9,
        mfc=BLUE,
        mec=SURFACE,
        mew=2,
        zorder=5,
        clip_on=False,
    )
    # Near the right edge the label goes left of the dot, clear of "Ideal".
    at_edge = b.xs[-1] > len(b.days) * 0.93
    ax.annotate(
        f"{left[-1]:g} left",
        (b.xs[-1], left[-1]),
        xytext=(-11 if at_edge else 11, 9 if at_edge else 5),
        textcoords="offset points",
        ha="right" if at_edge else "left",
        color=INK,
        family=FONT,
        weight="bold",
        fontsize=15 if large else 12,
        zorder=6,
        path_effects=HALO,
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
    ax.set_title(
        title, loc="left", color=INK, family=FONT, fontsize=12, weight="bold", pad=9
    )
    # Headroom keeps "+N points" labels inside the panel.
    ax.set(xlim=(0, len(b.days)), ylim=(0, max(1, *left) * (1.25 if large else 1.1)))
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


def _count(number: float, noun: str) -> str:
    return f"{number:g} {noun}" + ("" if number == 1 else "s")
