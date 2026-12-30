"""The look every chart shares: page, day axis, labels and PNG export."""

from collections.abc import Sequence
from datetime import date
from io import BytesIO
from math import ceil
from pathlib import Path

from matplotlib import font_manager
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.patheffects import withStroke
from matplotlib.ticker import MaxNLocator

INK, MUTED, GRID, BASELINE = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
WEEKEND, BLUE, ORANGE, SURFACE = "#f5f5f5", "#257de0", "#f47230", "#ffffff"
WIDTH, HEIGHT = 12, 7  # inches
# DejaVu ships with matplotlib and covers characters Inter lacks.
FONT = ["Inter", "DejaVu Sans"]

for _file in (Path(__file__).parent / "fonts").glob("*.ttf"):
    font_manager.fontManager.addfont(_file)


def page(title: str, subtitle: str) -> tuple[Figure, Axes]:
    # Figure instead of pyplot: pyplot keeps global state and isn't thread-safe.
    figure = Figure(figsize=(WIDTH, HEIGHT), dpi=150, facecolor=SURFACE)
    ax = figure.add_axes((0.06, 0.08, 0.84, 0.72))
    # A "$" in a sprint name would otherwise start a formula.
    figure.text(
        0.06,
        0.925,
        title,
        color=INK,
        family=FONT,
        fontsize=21,
        weight="bold",
        parse_math=False,
    )
    figure.text(0.06, 0.885, subtitle, color=MUTED, family=FONT, fontsize=12.5)
    return figure, ax


def day_axes(
    ax: Axes, title: str, days: Sequence[date], workdays: Sequence[bool], top: float
) -> None:
    """Days along the bottom with weekends shaded. The y axis runs from 0 to top."""
    ax.set(xlim=(0, len(days)), ylim=(0, top))
    for i, workday in enumerate(workdays):
        if not workday:
            ax.axvspan(i, i + 1, color=WEEKEND, lw=0, zorder=0)
    ax.set_title(
        title, loc="left", color=INK, family=FONT, fontsize=12, weight="bold", pad=9
    )
    ax.yaxis.set_major_locator(MaxNLocator(nbins=5, integer=True))
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.spines["bottom"].set(visible=True, color=BASELINE)
    step = ceil(len(days) / 14)
    labels = [f"{d:%a} {d.day}" if i % step == 0 else "" for i, d in enumerate(days)]
    ax.set_xticks([i + 0.5 for i in range(len(days))], labels)
    ax.tick_params(
        length=0, labelcolor=MUTED, labelsize=11, labelfontfamily=FONT, pad=7
    )


def scale(ax: Axes) -> tuple[float, float]:
    """Size of one x and one y unit, in the points that text is measured in."""
    box = ax.get_position()
    return (
        box.width * WIDTH * 72 / ax.get_xlim()[1],
        box.height * HEIGHT * 72 / ax.get_ylim()[1],
    )


def label(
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


def png(figure: Figure) -> bytes:
    out = BytesIO()
    figure.savefig(out, format="png")
    return out.getvalue()
