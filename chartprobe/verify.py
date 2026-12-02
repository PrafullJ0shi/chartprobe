"""Independent verification: measure the chart from its pixels, answer the same question, compare.

`measure` reads only the PNG and the layout metadata (plot rectangle, visible axis range, series
colours). It never sees the data values. A task is kept only if the answer computed from the
measured values agrees with the gold answer computed from the true data.
"""
from __future__ import annotations
import numpy as np
from PIL import Image

from .questions import evaluate, answers_match

INSET = 2


class MeasureError(Exception):
    pass


def _rgb(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)])


def _mask(arr, color, tol=10):
    return (np.abs(arr.astype(int) - _rgb(color)).max(axis=2) <= tol)


def _runs(flags, min_len=3):
    runs, start = [], None
    for i, f in enumerate(list(flags) + [False]):
        if f and start is None:
            start = i
        elif not f and start is not None:
            if i - start >= min_len:
                runs.append((start, i))
            start = None
    return runs


def measure(path: str, meta: dict) -> dict:
    img = np.asarray(Image.open(path).convert("RGB"))
    x0, y0, x1, y1 = meta["plot_box"]
    sub = img[y0 + INSET:y1 - INSET, x0 + INSET:x1 - INSET]
    ct, n = meta["chart_type"], meta["n"]
    out = {}
    if ct == "pie":
        counts = []
        for s in meta["series"]:
            counts.append(int(_mask(sub, s["color"]).sum()))
        if min(counts) == 0:
            raise MeasureError("a pie wedge colour was not found")
        tot = sum(counts)
        return {"share": [100.0 * c / tot for c in counts]}
    vmin, vmax = meta["value_axis"]["min"], meta["value_axis"]["max"]
    for s in meta["series"]:
        m = _mask(sub, s["color"])
        if ct in ("bar", "grouped_bar"):
            cols = m.sum(axis=0)
            runs = _runs(cols > 0)
            if len(runs) != n:
                raise MeasureError(f"series {s['name']}: found {len(runs)} bars, expected {n}")
            scale = (vmax - vmin) / (y1 - y0)
            out[s["name"]] = [vmin + float(cols[a:b].max()) * scale for a, b in runs]
        elif ct == "hbar":
            rows = m.sum(axis=1)
            runs = _runs(rows > 0)
            if len(runs) != n:
                raise MeasureError(f"series {s['name']}: found {len(runs)} bars, expected {n}")
            scale = (vmax - vmin) / (x1 - x0)
            out[s["name"]] = [vmin + float(rows[a:b].max()) * scale for a, b in runs]
        elif ct == "line":
            vals = []
            for i in range(n):
                cx = x0 + (i + 0.5) / n * (x1 - x0)
                col = int(round(cx)) - (x0 + INSET)
                rws = np.nonzero(m[:, col])[0]
                if len(rws) == 0:
                    raise MeasureError(f"series {s['name']}: no line pixels at point {i}")
                yc = y0 + INSET + (rws.min() + rws.max()) / 2.0 + 0.5
                vals.append(vmax - (yc - y0) / (y1 - y0) * (vmax - vmin))
            out[s["name"]] = vals
        else:
            raise MeasureError(f"unknown chart type {ct}")
    return out


def verify_question(q: dict, measured: dict, cats: list) -> tuple[bool, object]:
    names = list(measured.keys())
    got = evaluate(q, measured, cats, names)
    return answers_match(q, q["gold"], got, tolerance=q["verify_tolerance"]), got
