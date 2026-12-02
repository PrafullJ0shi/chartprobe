"""Re-check a stored dataset: image hashes, and every gold answer against a fresh pixel measurement."""
from __future__ import annotations
import json
import os

from .generate import _sha
from .score import load_tasks
from .verify import measure, verify_question, MeasureError


def verify_dataset(data_dir: str) -> dict:
    tasks = load_tasks(data_dir)
    with open(os.path.join(data_dir, "manifest.json")) as f:
        man = json.load(f)
    hashes = {c["chart_id"]: c["sha256"] for c in man["images"]}
    cache, bad, hash_bad, errs = {}, 0, 0, 0
    for t in tasks:
        cid = t["chart_id"]
        if cid not in cache:
            with open(os.path.join(data_dir, "charts", f"{cid}.json")) as f:
                info = json.load(f)
            img = os.path.join(data_dir, t["image"])
            if _sha(img) != hashes.get(cid):
                hash_bad += 1
            try:
                cache[cid] = (measure(img, info["meta"]), info["spec"]["categories"])
            except MeasureError:
                cache[cid] = None
                errs += 1
        if cache[cid] is None:
            continue
        q = {**t["question_struct"], **{k: t[k] for k in ("answer_type", "gold", "tolerance", "verify_tolerance", "choices")}}
        ok, _ = verify_question(q, *cache[cid])
        bad += 0 if ok else 1
    return {"tasks": len(tasks), "charts": len(cache), "disagreements": bad,
            "image_hash_mismatches": hash_bad, "measurement_errors": errs}
