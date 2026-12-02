"""Question templates. Each question is a small dict that can be evaluated against any set of values.

The gold answer is computed with `evaluate` from the true data. The independent check computes the
same question from values measured on the image pixels (see verify.py).
"""
from __future__ import annotations
import random
import re

from .specs import ChartSpec, DIFFICULTY

CATEGORICAL = ("argmax", "argmin", "second_max", "biggest_rise", "biggest_drop", "series_compare", "series_total_max")
YESNO = ("compare",)
INTEGER = ("count_above",)
NUMBER = ("value", "difference", "total")

QTYPES_BY_CHART = {
    "bar": ["argmax", "argmin", "second_max", "compare", "count_above", "value", "difference", "total"],
    "hbar": ["argmax", "argmin", "second_max", "compare", "count_above", "value", "difference", "total"],
    "grouped_bar": ["argmax", "argmin", "second_max", "compare", "count_above", "value", "difference", "series_compare", "series_total_max"],
    "pie": ["argmax", "argmin", "second_max", "compare", "count_above", "value", "difference"],
    "line": ["argmax", "argmin", "compare", "count_above", "value", "difference", "biggest_rise", "biggest_drop", "series_compare"],
}

# minimum gap that decides an answer, as a fraction of the axis range (pie: absolute percentage points)
PIE_MARGIN = {"easy": 6.0, "medium": 4.0, "hard": 3.0}
# measured values may be off by this fraction of the axis range (pie: percentage points) in verification
VERIFY_TOL = 0.025
PIE_VERIFY_TOL = 2.5


def _series(vals, q, spec_series_names):
    return vals[q.get("series") or spec_series_names[0]]


def evaluate(q: dict, vals: dict, cats: list, series_names: list):
    """Answer question q from vals = {series name: [value per category]}."""
    t = q["qtype"]
    if t == "series_total_max":
        tot = [sum(vals[s][i] for s in series_names) for i in range(len(cats))]
        return cats[max(range(len(cats)), key=lambda i: tot[i])]
    if t == "series_compare":
        i = cats.index(q["a"])
        return max(series_names, key=lambda s: vals[s][i])
    v = _series(vals, q, series_names)
    idx = {c: i for i, c in enumerate(cats)}
    if t == "argmax":
        return cats[max(range(len(v)), key=lambda i: v[i])]
    if t == "argmin":
        return cats[min(range(len(v)), key=lambda i: v[i])]
    if t == "second_max":
        order = sorted(range(len(v)), key=lambda i: -v[i])
        return cats[order[1]]
    if t == "compare":
        return "yes" if v[idx[q["a"]]] > v[idx[q["b"]]] else "no"
    if t == "count_above":
        return sum(1 for x in v if x > q["threshold"])
    if t == "value":
        return v[idx[q["a"]]]
    if t == "difference":
        return v[idx[q["a"]]] - v[idx[q["b"]]]
    if t == "total":
        return sum(v)
    if t in ("biggest_rise", "biggest_drop"):
        d = [v[i + 1] - v[i] for i in range(len(v) - 1)]
        j = max(range(len(d)), key=lambda i: d[i]) if t == "biggest_rise" else min(range(len(d)), key=lambda i: d[i])
        return f"{cats[j]} to {cats[j + 1]}"
    raise ValueError(t)


def answers_match(q: dict, gold, other, tolerance: float | None = None) -> bool:
    kind = q["answer_type"]
    if kind in ("category", "yesno", "integer"):
        return str(gold) == str(other)
    tol = q["tolerance"] if tolerance is None else tolerance
    try:
        return abs(float(gold) - float(other)) <= tol + 1e-9
    except (TypeError, ValueError):
        return False


def _margin(spec: ChartSpec, rng_axis: float) -> float:
    if spec.chart_type == "pie":
        return PIE_MARGIN[spec.difficulty]
    return DIFFICULTY[spec.difficulty]["margin"] * rng_axis


def _num(v, decimals):
    return int(v) if decimals == 0 else round(v, decimals)


def _prompt(spec: ChartSpec, q: dict, multi: bool) -> str:
    x, unit, t = spec.x_name, spec.unit, q["qtype"]
    pie = spec.chart_type == "pie"
    line = spec.chart_type == "line"
    sq = f" in series '{q['series']}'" if q.get("series") else ""
    big = "largest share" if pie else "highest value"
    small = "smallest share" if pie else "lowest value"
    if t == "argmax":
        return (f"At which {x} is the value{sq} highest?" if line else f"Which {x} has the {big}{sq}?") + f" Answer with the {x} name only."
    if t == "argmin":
        return (f"At which {x} is the value{sq} lowest?" if line else f"Which {x} has the {small}{sq}?") + f" Answer with the {x} name only."
    if t == "second_max":
        return f"Which {x} has the second-{'largest share' if pie else 'highest value'}{sq}? Answer with the {x} name only."
    if t == "compare":
        w = "share" if pie else "value"
        return f"Is the {w} for {q['a']} higher than the {w} for {q['b']}{sq}? Answer yes or no."
    if t == "count_above":
        u = "percent" if pie else unit
        return f"How many {x}s have a {'share' if pie else 'value'}{sq} above {q['threshold']} {u}? Answer with a whole number."
    if t == "value":
        if pie:
            return f"What percent is the share for {q['a']}? Answer with a number only."
        return f"What is the value for {q['a']}{sq}, in {unit}? Answer with a number only."
    if t == "difference":
        u = "percentage points" if pie else unit
        return f"By how many {u} is the {'share' if pie else 'value'} for {q['a']} higher than for {q['b']}{sq}? Answer with a number only."
    if t == "total":
        return f"What is the total of all values{sq}, in {unit}? Answer with a number only."
    if t == "biggest_rise":
        return f"Between which two consecutive {x}s does the value{sq} rise the most? Answer in the form 'A to B'."
    if t == "biggest_drop":
        return f"Between which two consecutive {x}s does the value{sq} fall the most? Answer in the form 'A to B'."
    if t == "series_compare":
        return f"For {q['a']}, which series is higher? Answer with the series name only."
    if t == "series_total_max":
        return f"Which {x} has the highest combined total of both series? Answer with the {x} name only."
    raise ValueError(t)


def _try(spec: ChartSpec, qtype: str, rng: random.Random, axis_range: float) -> dict | None:
    cats = spec.categories
    names = [s["name"] for s in spec.series]
    vals = {s["name"]: s["values"] for s in spec.series}
    n = len(cats)
    m = _margin(spec, axis_range)
    labelled = spec.style.value_labels
    sname = rng.choice(names) if len(names) > 1 and qtype not in ("series_compare", "series_total_max") else None
    v = vals[sname or names[0]]
    q = {"qtype": qtype}
    if sname:
        q["series"] = sname
    order = sorted(range(n), key=lambda i: -v[i])
    if qtype in ("argmax", "argmin", "second_max"):
        s = [v[i] for i in order]
        if qtype == "argmax" and not s[0] - s[1] >= m: return None
        if qtype == "argmin" and not s[-2] - s[-1] >= m: return None
        if qtype == "second_max" and not (n >= 3 and s[0] - s[1] >= m and s[1] - s[2] >= m): return None
    elif qtype in ("compare", "difference"):
        pairs = [(i, j) for i in range(n) for j in range(n) if i != j and (v[i] - v[j] >= m)]
        if qtype == "difference" and not (labelled or spec.chart_type == "pie" and labelled): return None
        if not pairs: return None
        i, j = rng.choice(pairs)
        if qtype == "compare" and rng.random() < 0.5:
            i, j = j, i
        q["a"], q["b"] = cats[i], cats[j]
    elif qtype == "count_above":
        s = sorted(v)
        gaps = [(s[k + 1] - s[k], k) for k in range(n - 1) if s[k + 1] - s[k] >= 2 * m]
        if not gaps: return None
        _g, k = rng.choice(gaps)
        T = _num((s[k] + s[k + 1]) / 2, spec.decimals if spec.chart_type != "pie" else 0)
        if min(abs(T - x) for x in v) < m: return None
        q["threshold"] = T
    elif qtype == "value":
        q["a"] = rng.choice(cats)
    elif qtype == "total":
        if not labelled or spec.chart_type == "pie": return None
    elif qtype in ("biggest_rise", "biggest_drop"):
        d = [v[i + 1] - v[i] for i in range(n - 1)]
        sd = sorted(d, reverse=(qtype == "biggest_rise"))
        if len(sd) < 2 or abs(sd[0] - sd[1]) < m or abs(sd[0]) < m: return None
    elif qtype == "series_compare":
        if len(names) < 2: return None
        ok = [i for i in range(n) if abs(vals[names[0]][i] - vals[names[1]][i]) >= m]
        if not ok: return None
        q["a"] = cats[rng.choice(ok)]
    elif qtype == "series_total_max":
        if len(names) < 2: return None
        tot = sorted((sum(vals[s][i] for s in names) for i in range(n)), reverse=True)
        if tot[0] - tot[1] < m: return None
    gold = evaluate(q, vals, cats, names)
    if qtype in ("value", "difference", "total") and not isinstance(gold, str):
        gold = _num(gold, spec.decimals)
    # answer typing and tolerances
    if qtype in CATEGORICAL: kind = "category"
    elif qtype in YESNO: kind = "yesno"
    elif qtype in INTEGER: kind = "integer"
    else: kind = "number"
    if kind == "number":
        exact = 0.5 * 10 ** (-spec.decimals)
        if qtype == "value" and not labelled:
            tol = 3.0 if spec.chart_type == "pie" else 0.04 * axis_range
        else:
            tol = exact
        vtol = (PIE_VERIFY_TOL if spec.chart_type == "pie" else VERIFY_TOL * axis_range) * (1 if qtype == "value" else (len(cats) if qtype == "total" else 2))
    else:
        tol = vtol = 0.0
    if kind == "category":
        choices = [f"{cats[i]} to {cats[i + 1]}" for i in range(n - 1)] if qtype in ("biggest_rise", "biggest_drop") else (names if qtype == "series_compare" else list(cats))
    elif kind == "yesno":
        choices = ["yes", "no"]
    else:
        choices = None
    q.update({"answer_type": kind, "gold": gold, "choices": choices, "tolerance": round(tol, 6), "verify_tolerance": round(vtol, 6)})
    q["prompt"] = _prompt(spec, q, len(names) > 1)
    return q


def make_questions(spec: ChartSpec, axis_range: float, rng: random.Random, count: int = 2) -> list:
    allowed = list(QTYPES_BY_CHART[spec.chart_type])
    rng.shuffle(allowed)
    out = []
    for qt in allowed:
        for _ in range(6):
            q = _try(spec, qt, rng, axis_range)
            if q:
                out.append(q)
                break
        if len(out) >= count:
            break
    return out


# ----- answer normalisation for scoring -------------------------------------------------------

def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9 ]+", "", str(s).lower()).strip()


def parse_response(q: dict, text: str):
    """Turn a model's free-text reply into a comparable answer; returns None if nothing usable."""
    text = (text or "").strip()
    kind = q["answer_type"]
    if kind == "yesno":
        w = re.findall(r"\b(yes|no)\b", text.lower())
        return w[0] if w and len(set(w)) == 1 else (w[0] if w else None)
    if kind in ("integer", "number"):
        m = re.search(r"-?\d[\d,]*\.?\d*|-?\.\d+", text)
        if not m:
            return None
        val = float(m.group(0).replace(",", ""))
        return int(val) if kind == "integer" and val == int(val) else val
    # category
    n = _norm(text)
    ch = {_norm(c): c for c in q["choices"]}
    if n in ch:
        return ch[n]
    hits = [c for k, c in ch.items() if re.search(rf"\b{re.escape(k)}\b", n)]
    if len(hits) > 1 and q["qtype"] in ("biggest_rise", "biggest_drop"):
        hits = [c for c in hits if _norm(c) == n] or hits
    return hits[0] if len(hits) == 1 else None
