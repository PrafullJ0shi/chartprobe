"""Run a model over a dataset and report where it succeeds and fails."""
from __future__ import annotations
import collections
import json
import math
import os

from .models import get_model
from .questions import parse_response, answers_match


def load_tasks(data_dir):
    with open(os.path.join(data_dir, "tasks.jsonl")) as f:
        return [json.loads(l) for l in f if l.strip()]


def wilson(k, n, z=1.96):
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    r = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (round((c - r) / d, 3), round((c + r) / d, 3))


def is_correct(task: dict, raw: str) -> tuple[bool, object]:
    parsed = parse_response(task, raw)
    if parsed is None:
        return False, None
    q = {"answer_type": task["answer_type"], "tolerance": task["tolerance"], "choices": task["choices"]}
    return answers_match(q, task["gold"], parsed), parsed


def _bucket(task):
    n = task["n_categories"]
    return "4-5" if n <= 5 else ("6-8" if n <= 8 else "9-12")


def aggregate(rows: list) -> dict:
    def table(key):
        d = collections.defaultdict(lambda: [0, 0])
        for r in rows:
            k = str(key(r))
            d[k][1] += 1
            d[k][0] += int(r["correct"])
        return {k: {"correct": c, "total": t, "accuracy": round(c / t, 3)} for k, (c, t) in sorted(d.items())}
    k = sum(r["correct"] for r in rows)
    return {
        "overall": {"correct": k, "total": len(rows), "accuracy": round(k / len(rows), 3) if rows else None,
                    "ci95": wilson(k, len(rows))},
        "unparsable": sum(1 for r in rows if r["parsed"] is None),
        "by_chart_type": table(lambda r: r["chart_type"]),
        "by_question_type": table(lambda r: r["qtype"]),
        "by_answer_type": table(lambda r: r["answer_type"]),
        "by_difficulty": table(lambda r: r["difficulty"]),
        "by_categories": table(lambda r: _bucket(r)),
        "by_value_labels": table(lambda r: "labels shown" if r["value_labels"] else "no labels"),
    }


def run(data_dir: str, model_name: str, limit: int | None = None, out_dir: str | None = None) -> dict:
    tasks = load_tasks(data_dir)
    if limit:
        tasks = tasks[:limit]
    model = get_model(model_name)
    rows = []
    for t in tasks:
        cid = t["chart_id"]
        with open(os.path.join(data_dir, "charts", f"{cid}.json")) as f:
            info = json.load(f)
        img = os.path.join(data_dir, t["image"])
        try:
            raw = model.answer(t, img, info)
        except Exception as e:  # a failed call counts as a wrong answer and is recorded
            raw = f"[error: {e}]"
        ok, parsed = is_correct(t, raw)
        rows.append({"task_id": t["task_id"], "chart_type": t["chart_type"], "qtype": t["qtype"],
                     "difficulty": t["difficulty"], "answer_type": t["answer_type"],
                     "n_categories": t["n_categories"], "value_labels": t["value_labels"],
                     "question": t["question"], "gold": t["gold"], "response": raw, "parsed": parsed, "correct": ok})
    res = {"model": model.name, "data": data_dir.replace("\\", "/"), "n_tasks": len(rows), **aggregate(rows)}
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
        with open(os.path.join(out_dir, "predictions.jsonl"), "w") as f:
            for r in rows:
                f.write(json.dumps(r) + "\n")
        with open(os.path.join(out_dir, "results.json"), "w") as f:
            json.dump(res, f, indent=1)
        with open(os.path.join(out_dir, "report.md"), "w") as f:
            f.write(render_report(res, rows))
    return res


def _tbl(title, d):
    lines = [f"### {title}", "", "| Group | Correct | Total | Accuracy |", "|---|---:|---:|---:|"]
    for k, v in d.items():
        lines.append(f"| {k} | {v['correct']} | {v['total']} | {v['accuracy'] * 100:.1f}% |")
    return "\n".join(lines) + "\n"


def render_report(res, rows) -> str:
    o = res["overall"]
    out = [f"# chartprobe report: {res['model']}", "",
           f"Overall: **{o['correct']}/{o['total']} = {o['accuracy'] * 100:.1f}%** (95% interval {o['ci95'][0] * 100:.1f}% to {o['ci95'][1] * 100:.1f}%). "
           f"Unparsable replies: {res['unparsable']}.", ""]
    for key, title in (("by_chart_type", "By chart type"), ("by_question_type", "By question type"),
                       ("by_answer_type", "By answer type"), ("by_difficulty", "By difficulty"),
                       ("by_categories", "By number of categories"), ("by_value_labels", "By value labels")):
        out.append(_tbl(title, res[key]))
    wrong = [r for r in rows if not r["correct"]][:15]
    if wrong:
        out += ["### First wrong answers", "", "| Task | Question | Gold | Reply |", "|---|---|---|---|"]
        for r in wrong:
            out.append(f"| {r['task_id']} | {r['question'][:70]} | {r['gold']} | {str(r['response'])[:30]} |")
    return "\n".join(out) + "\n"


def compare(data_dir: str, models: list, out_dir: str, limit=None) -> str:
    results = [run(data_dir, m, limit, os.path.join(out_dir, m.replace(":", "_").replace("/", "_"))) for m in models]
    qtypes = sorted({k for r in results for k in r["by_question_type"]})
    lines = ["# chartprobe comparison", "", f"Dataset: {len(load_tasks(data_dir)) if not limit else limit} tasks.", "",
             "| Model | Overall | " + " | ".join(["bar/hbar/grouped_bar", "line", "pie"]) + " |", "|---|---:|---:|---:|---:|"]
    def grp(r, types):
        c = sum(r["by_chart_type"].get(t, {"correct": 0})["correct"] for t in types)
        n = sum(r["by_chart_type"].get(t, {"total": 0})["total"] for t in types)
        return f"{100 * c / n:.1f}%" if n else "-"
    for r in results:
        lines.append(f"| {r['model']} | {r['overall']['accuracy'] * 100:.1f}% | {grp(r, ['bar', 'hbar', 'grouped_bar'])} | {grp(r, ['line'])} | {grp(r, ['pie'])} |")
    lines += ["", "| Model | " + " | ".join(qtypes) + " |", "|---|" + "---:|" * len(qtypes)]
    for r in results:
        lines.append(f"| {r['model']} | " + " | ".join(
            f"{r['by_question_type'][q]['accuracy'] * 100:.0f}%" if q in r["by_question_type"] else "-" for q in qtypes) + " |")
    text = "\n".join(lines) + "\n"
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "summary.md"), "w") as f:
        f.write(text)
    return text
