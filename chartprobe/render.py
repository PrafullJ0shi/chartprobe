"""Render a ChartSpec to a PNG with matplotlib (Agg) and return the layout metadata.

The metadata holds only what a reader can see on the image: the plot rectangle, the axis range,
and the colour of each series. It never holds the data values.
"""
from __future__ import annotations
import random
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator

from .specs import ChartSpec


def _fmt(v, decimals):
    return f"{v:.{decimals}f}"


def _axis_ticks(lo, hi):
    return MaxNLocator(nbins=6, steps=[1, 2, 2.5, 5, 10]).tick_values(lo, hi)


def render(spec: ChartSpec, path: str) -> dict:
    st = spec.style
    n = len(spec.categories)
    k = len(spec.series)
    ct = spec.chart_type
    rng = random.Random(spec.seed * 7 + 1)
    rot = 0
    if ct in ("bar", "grouped_bar", "line") and (n > 8 or max(len(c) for c in spec.categories) * n > 62):
        rot = 40
    legend = ct in ("grouped_bar",) or (ct == "line" and k > 1)
    rc = {"font.family": st.font, "font.size": st.font_size, "axes.facecolor": st.background,
          "figure.facecolor": st.background, "axes.edgecolor": "#333333", "text.color": "#1B1D22",
          "axes.labelcolor": "#1B1D22", "xtick.color": "#1B1D22", "ytick.color": "#1B1D22"}
    meta = {"chart_type": ct, "n": n, "series": [], "orientation": "none"}
    with plt.rc_context(rc):
        fig = plt.figure(figsize=st.figsize, dpi=st.dpi)
        left = 0.20 if ct == "hbar" else 0.11
        bottom = (0.30 if rot else 0.17) + (0.08 if legend else 0.0)
        if ct == "pie":
            left, bottom = 0.05, 0.05
        fig.subplots_adjust(left=left, right=0.97, top=0.88, bottom=bottom)
        ax = fig.add_subplot(111)
        ax.set_facecolor(st.background)
        colors = st.colors
        if ct in ("bar", "hbar", "grouped_bar"):
            vmax = max(max(s["values"]) for s in spec.series)
            ticks = _axis_ticks(0, vmax * 1.12)
            lim = (0, float(ticks[-1]))
            width = 0.62 if k == 1 else 0.8 / k
            pos = list(range(n))
            containers = []
            for j, s in enumerate(spec.series):
                offs = [p + (j - (k - 1) / 2) * width for p in pos]
                kw = dict(color=colors[j], linewidth=0, antialiased=False, label=s["name"])
                c = ax.barh(offs, s["values"], height=width, **kw) if ct == "hbar" else ax.bar(offs, s["values"], width=width, **kw)
                containers.append(c)
                if st.value_labels:
                    ax.bar_label(c, labels=[_fmt(v, spec.decimals) for v in s["values"]], padding=2, fontsize=max(st.font_size - 2, 7))
            ax.set_axisbelow(True)
            if ct == "hbar":
                ax.set_xlim(*lim); ax.set_xticks(ticks)
                ax.set_ylim(n - 0.5, -0.5)
                ax.set_yticks(pos); ax.set_yticklabels(spec.categories)
                ax.set_xlabel(spec.unit)
                if st.grid: ax.grid(axis="x", color="#C9CCD3", linewidth=0.8)
                meta["orientation"] = "horizontal"
            else:
                ax.set_ylim(*lim); ax.set_yticks(ticks)
                ax.set_xlim(-0.5, n - 0.5)
                ax.set_xticks(pos); ax.set_xticklabels(spec.categories, rotation=rot, ha="right" if rot else "center")
                ax.set_ylabel(spec.unit)
                if st.grid: ax.grid(axis="y", color="#C9CCD3", linewidth=0.8)
                meta["orientation"] = "vertical"
            meta["value_axis"] = {"min": lim[0], "max": lim[1]}
            meta["series"] = [{"name": s["name"], "color": colors[j]} for j, s in enumerate(spec.series)]
        elif ct == "line":
            allv = [v for s in spec.series for v in s["values"]]
            ticks = _axis_ticks(min(allv) * 0.85, max(allv) * 1.1)
            lim = (float(ticks[0]), float(ticks[-1]))
            for j, s in enumerate(spec.series):
                ax.plot(range(n), s["values"], color=colors[j], linewidth=2.4, marker="o", markersize=6,
                        antialiased=False, label=s["name"], solid_capstyle="butt")
                if st.value_labels:
                    for i, v in enumerate(s["values"]):
                        ax.annotate(_fmt(v, spec.decimals), (i, v), textcoords="offset points",
                                    xytext=(0, 8 if j == 0 else -14), ha="center", fontsize=max(st.font_size - 2, 7))
            ax.set_ylim(*lim); ax.set_yticks(ticks); ax.set_xlim(-0.5, n - 0.5)
            ax.set_xticks(range(n)); ax.set_xticklabels(spec.categories, rotation=rot, ha="right" if rot else "center")
            ax.set_axisbelow(True)
            if st.grid: ax.grid(axis="y", color="#C9CCD3", linewidth=0.8)
            ax.set_ylabel(spec.unit)
            meta["orientation"] = "vertical"
            meta["value_axis"] = {"min": lim[0], "max": lim[1]}
            meta["series"] = [{"name": s["name"], "color": colors[j]} for j, s in enumerate(spec.series)]
        elif ct == "pie":
            vals = spec.series[0]["values"]
            wedges, _t, *autot = ax.pie(
                vals, labels=spec.categories, colors=colors[:n], startangle=rng.randrange(0, 360),
                counterclock=rng.random() < 0.5, radius=0.8,
                autopct=(lambda p: f"{p:.0f}%") if st.value_labels else None, pctdistance=0.72,
                wedgeprops={"linewidth": 0, "antialiased": False},
                textprops={"fontsize": max(st.font_size - 1, 8)})
            for t in autot[0] if autot else []:
                t.set_color("#FFFFFF"); t.set_fontsize(max(st.font_size - 2, 7))
            ax.set_aspect("equal")
            meta["category_colors"] = {c: colors[i] for i, c in enumerate(spec.categories)}
            meta["series"] = [{"name": c, "color": colors[i]} for i, c in enumerate(spec.categories)]
        if ct != "pie":
            if not st.spines:
                for sp in ("top", "right"): ax.spines[sp].set_visible(False)
            if legend:
                fig.legend(loc="lower center", ncol=k, frameon=False, fontsize=max(st.font_size - 1, 8))
        if ct == "pie":
            fig.suptitle(spec.title, x=0.5, y=0.97, fontsize=st.font_size + 2, fontweight="bold")
        else:
            ax.set_title(spec.title, fontsize=st.font_size + 2, fontweight="bold", loc="left")
        fig.canvas.draw()
        W, H = fig.canvas.get_width_height()
        bb = ax.get_window_extent()
        meta.update({"width": int(W), "height": int(H),
                     "plot_box": [round(bb.x0), round(H - bb.y1), round(bb.x1), round(H - bb.y0)]})
        fig.savefig(path, dpi=st.dpi, facecolor=st.background)
        plt.close(fig)
    return meta
