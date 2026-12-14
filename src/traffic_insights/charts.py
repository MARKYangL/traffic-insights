"""Speed and volume by hour of day, as SVG (matplotlib). No words in the charts: the page labels them."""

import io
from typing import Any, Literal

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ACCENT = "#0066CC"
VOLUME = "#5E8FC7"
AXIS = "#8A8A8E"

plt.rcParams.update(
    {
        "svg.hashsalt": "traffic-insights",  # stable ids, so the same report renders the same file
        "svg.fonttype": "none",  # text stays text and uses the page's font
        "font.family": "sans-serif",
        "font.size": 9,
    }
)


def by_hour_svg(report: dict[str, Any], kind: Literal["speed", "volume"]) -> str:
    hours = report["byHour"]
    values = [h[kind]["value"] for h in hours]
    xs = [h["hour"] for h, v in zip(hours, values, strict=True) if v is not None]
    ys = [v for v in values if v is not None]

    fig, ax = plt.subplots(figsize=(6.4, 2.4), dpi=100)
    fig.patch.set_alpha(0)
    ax.set_facecolor("none")
    ax.bar(xs, ys, width=0.72, color=ACCENT if kind == "speed" else VOLUME)
    if kind == "speed":
        posted = report["camera"].get("postedMph")
        if posted:
            ax.axhline(posted, color=AXIS, linewidth=1, linestyle=(0, (4, 3)))
        top = max([*ys, posted or 0, 10])
        ax.set_ylim(0, top * 1.12)
    else:
        ax.set_ylim(0, max([*ys, 10]) * 1.12)
    ax.set_xlim(-0.6, 23.6)
    ax.set_xticks(range(0, 24, 3))
    ax.set_xticklabels([f"{h:02d}" for h in range(0, 24, 3)])
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(AXIS)
    ax.tick_params(colors=AXIS, length=0)
    ax.yaxis.grid(True, color=AXIS, alpha=0.25, linewidth=0.8)
    ax.set_axisbelow(True)
    fig.tight_layout(pad=0.4)

    buf = io.StringIO()
    fig.savefig(buf, format="svg", metadata={"Date": None, "Creator": None})
    plt.close(fig)
    svg = buf.getvalue()
    return svg[svg.index("<svg") :]  # drop the XML prolog and doctype: it goes inline in the page
