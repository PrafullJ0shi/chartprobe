"""Mutation test for the verifier: a deliberately wrong gold answer must always be rejected."""
from __future__ import annotations
from .questions import answers_match


def _wrong(t):
    kind = t["answer_type"]
    if kind == "yesno":
        return "no" if t["gold"] == "yes" else "yes"
    if kind == "integer":
        return int(t["gold"]) + 1
    if kind == "category":
        others = [c for c in t["choices"] if c != t["gold"]]
        return others[0] if others else None
    # numbers: shift by much more than the verification tolerance
    return float(t["gold"]) + max(10 * t["verify_tolerance"], 5 * t["tolerance"], 1.0)


def mutation_test(tasks: list) -> dict:
    """Check that the measured value of each task matches its gold and not a corrupted gold.

    Each task stores the answer computed from pixel measurements (`measured`). A corrupted gold must
    not match it, and the true gold must.
    """
    caught = missed = true_ok = true_bad = 0
    for t in tasks:
        q = {"answer_type": t["answer_type"], "tolerance": t["tolerance"]}
        if answers_match(q, t["gold"], t["measured"], tolerance=t["verify_tolerance"]):
            true_ok += 1
        else:
            true_bad += 1
        w = _wrong(t)
        if w is None:
            continue
        if answers_match(q, w, t["measured"], tolerance=t["verify_tolerance"]):
            missed += 1
        else:
            caught += 1
    total = caught + missed
    return {"corrupted_answers_tested": total, "rejected": caught, "wrongly_accepted": missed,
            "true_answers_accepted": true_ok, "true_answers_rejected": true_bad,
            "catch_rate": round(caught / total, 4) if total else None}
