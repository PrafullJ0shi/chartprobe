"""The task factory: sample a chart, render it, write questions, verify them from the pixels."""
from __future__ import annotations
import collections
import hashlib
import json
import math
import os
import random

from . import __version__
from .specs import ChartSpec, sample_spec, CHART_TYPES, DIFFICULTY
from .render import render
from .questions import make_questions
from .verify import measure, verify_question, MeasureError


def _sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def generate(n_charts: int, seed: int, out_dir: str, questions_per_chart: int = 2,
             chart_types=None, difficulty=None) -> dict:
    os.makedirs(os.path.join(out_dir, "charts"), exist_ok=True)
    tasks, rejected, charts = [], [], []
    stats = collections.Counter()
    for i in range(n_charts):
        cseed = seed * 1_000_003 + i
        rng = random.Random(cseed)
        ct = rng.choice(chart_types) if chart_types else None
        spec = sample_spec(cseed, ct, difficulty)
        rel = f"charts/{spec.id}.png"
        path = os.path.join(out_dir, rel)
        meta = render(spec, path)
        axis_range = 100.0 if spec.chart_type == "pie" else meta["value_axis"]["max"] - meta["value_axis"]["min"]
        qs = make_questions(spec, axis_range, random.Random(cseed + 17), questions_per_chart)
        stats["charts"] += 1
        if not qs:
            rejected.append({"chart": spec.id, "reason": "no unambiguous question could be written"})
            stats["no_question"] += 1
            os.remove(path)
            continue
        try:
            measured = measure(path, meta)
        except MeasureError as e:
            rejected.append({"chart": spec.id, "chart_type": spec.chart_type, "reason": f"measurement failed: {e}"})
            stats["measure_failed"] += 1
            os.remove(path)
            continue
        kept = 0
        for j, q in enumerate(qs):
            ok, got = verify_question(q, measured, spec.categories)
            stats["questions"] += 1
            if not ok:
                rejected.append({"chart": spec.id, "chart_type": spec.chart_type, "qtype": q["qtype"],
                                 "reason": "pixel measurement disagrees", "gold": q["gold"], "measured": got})
                stats["disagree"] += 1
                continue
            stats["verified"] += 1
            kept += 1
            qstruct = {k: q[k] for k in ("qtype", "series", "a", "b", "threshold") if k in q}
            tasks.append({
                "task_id": f"{spec.id}-q{j}", "image": rel, "chart_id": spec.id, "chart_type": spec.chart_type,
                "difficulty": spec.difficulty, "qtype": q["qtype"], "question": q["prompt"],
                "question_struct": qstruct, "answer_type": q["answer_type"], "choices": q["choices"],
                "gold": q["gold"], "tolerance": q["tolerance"], "verify_tolerance": q["verify_tolerance"],
                "n_categories": len(spec.categories), "value_labels": spec.style.value_labels,
                "measured": got if not isinstance(got, float) else round(got, 3),
            })
        if kept == 0:
            os.remove(path)
            continue
        with open(os.path.join(out_dir, f"charts/{spec.id}.json"), "w") as f:
            json.dump({"spec": spec.to_dict(), "meta": meta}, f, indent=1)
        charts.append({"chart_id": spec.id, "image": rel, "sha256": _sha(path)})
    with open(os.path.join(out_dir, "tasks.jsonl"), "w") as f:
        for t in tasks:
            f.write(json.dumps(t) + "\n")
    verification = {
        "charts_sampled": stats["charts"], "charts_kept": len(charts),
        "questions_written": stats["questions"], "questions_verified": stats["verified"],
        "questions_rejected_disagreement": stats["disagree"],
        "charts_rejected_measurement": stats["measure_failed"], "charts_without_question": stats["no_question"],
        "agreement_rate": round(stats["verified"] / stats["questions"], 4) if stats["questions"] else None,
        "rejected": rejected,
    }
    from .verify_report import mutation_test
    verification["mutation_test"] = mutation_test(tasks)
    with open(os.path.join(out_dir, "verification.json"), "w") as f:
        json.dump(verification, f, indent=1)
    diversity = diversity_report(tasks, out_dir)
    with open(os.path.join(out_dir, "diversity.json"), "w") as f:
        json.dump(diversity, f, indent=1)
    manifest = {"chartprobe_version": __version__, "seed": seed, "charts_requested": n_charts,
                "charts": len(charts), "tasks": len(tasks), "questions_per_chart": questions_per_chart,
                "chart_types": list(chart_types or CHART_TYPES), "difficulty": difficulty or "mixed",
                "images": charts}
    with open(os.path.join(out_dir, "manifest.json"), "w") as f:
        json.dump(manifest, f, indent=1)
    return {"manifest": manifest, "verification": verification, "diversity": diversity}


def _entropy(counter):
    tot = sum(counter.values())
    if tot == 0 or len(counter) < 2:
        return 0.0
    h = -sum(c / tot * math.log2(c / tot) for c in counter.values())
    return round(h / math.log2(len(counter)), 3)


def diversity_report(tasks: list, out_dir: str) -> dict:
    by = lambda key: dict(collections.Counter(t[key] for t in tasks))
    charts = {}
    for t in tasks:
        charts.setdefault(t["chart_id"], t)
    styles = collections.defaultdict(collections.Counter)
    sha = collections.Counter()
    for cid, t in charts.items():
        with open(os.path.join(out_dir, f"charts/{cid}.json")) as f:
            d = json.load(f)
        st = d["spec"]["style"]
        for k in ("palette", "font", "background", "grid", "value_labels", "spines", "dpi"):
            styles[k][str(st[k])] += 1
        styles["figsize"][str(tuple(st["figsize"]))] += 1
        sha[_sha(os.path.join(out_dir, t["image"]))] += 1
    ncat = collections.Counter(t["n_categories"] for t in charts.values())
    pos = collections.Counter()
    for t in tasks:
        if t["answer_type"] == "category" and t["qtype"] in ("argmax", "argmin") and t["choices"]:
            pos[t["choices"].index(t["gold"])] += 1
    yn = collections.Counter(t["gold"] for t in tasks if t["answer_type"] == "yesno")
    return {
        "tasks": len(tasks), "charts": len(charts),
        "by_chart_type": by("chart_type"), "by_difficulty": by("difficulty"),
        "by_question_type": by("qtype"), "by_answer_type": by("answer_type"),
        "categories_per_chart": {str(k): v for k, v in sorted(ncat.items())},
        "style": {k: dict(v) for k, v in styles.items()},
        "yes_no_balance": dict(yn),
        "extreme_answer_position": {str(k): v for k, v in sorted(pos.items())},
        "unique_images": len(sha), "duplicate_images": sum(c - 1 for c in sha.values()),
        "unique_questions": len({t["question"] for t in tasks}),
        "normalised_entropy": {
            "chart_type": _entropy(collections.Counter(t["chart_type"] for t in tasks)),
            "question_type": _entropy(collections.Counter(t["qtype"] for t in tasks)),
            "difficulty": _entropy(collections.Counter(t["difficulty"] for t in tasks)),
            "categories_per_chart": _entropy(ncat),
        },
    }
