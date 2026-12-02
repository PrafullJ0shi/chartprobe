"""Command line: python -m chartprobe generate | verify | score | compare"""
from __future__ import annotations
import argparse
import json
import os
import sys

from . import __version__
from .specs import CHART_TYPES, DIFFICULTY


def main(argv=None):
    p = argparse.ArgumentParser(prog="chartprobe", description="Synthetic chart tasks with verified answers, and a scoring harness.")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd", required=True)

    g = sub.add_parser("generate", help="make charts, questions and the pixel-based verification")
    g.add_argument("--n", type=int, default=100, help="number of charts to sample")
    g.add_argument("--seed", type=int, default=2026)
    g.add_argument("--out", default="dataset")
    g.add_argument("--questions", type=int, default=2, help="questions per chart")
    g.add_argument("--chart-types", nargs="*", choices=CHART_TYPES)
    g.add_argument("--difficulty", choices=list(DIFFICULTY))

    v = sub.add_parser("verify", help="re-measure every stored image and check every gold answer again")
    v.add_argument("--data", default="dataset")

    s = sub.add_parser("score", help="score one model")
    s.add_argument("--data", default="dataset")
    s.add_argument("--model", required=True, help="oracle, random, first, pixel-ordinal, pixel, openai, or cmd:<command>")
    s.add_argument("--limit", type=int)
    s.add_argument("--out")

    c = sub.add_parser("compare", help="score several models and write a summary table")
    c.add_argument("--data", default="dataset")
    c.add_argument("--models", nargs="+", default=["random", "first", "pixel-ordinal", "pixel", "oracle"])
    c.add_argument("--limit", type=int)
    c.add_argument("--out", default="results")

    a = p.parse_args(argv)
    if a.cmd == "generate":
        from .generate import generate
        r = generate(a.n, a.seed, a.out, a.questions, a.chart_types, a.difficulty)
        v = r["verification"]
        print(f"charts kept {v['charts_kept']}/{v['charts_sampled']}, tasks {r['manifest']['tasks']}, "
              f"agreement {v['agreement_rate']}, mutation catch rate {v['mutation_test']['catch_rate']}")
        print(f"wrote {a.out}/ (tasks.jsonl, charts/, verification.json, diversity.json, manifest.json)")
    elif a.cmd == "verify":
        from .verify_dataset import verify_dataset
        res = verify_dataset(a.data)
        print(json.dumps(res, indent=1))
        sys.exit(0 if res["disagreements"] == 0 and res["image_hash_mismatches"] == 0 else 1)
    elif a.cmd == "score":
        from .score import run, render_report
        res = run(a.data, a.model, a.limit, a.out)
        o = res["overall"]
        print(f"{res['model']}: {o['correct']}/{o['total']} = {o['accuracy'] * 100:.1f}% (95% interval {o['ci95'][0] * 100:.1f}-{o['ci95'][1] * 100:.1f}%)")
        for k, d in res["by_question_type"].items():
            print(f"  {k:18s} {d['correct']:3d}/{d['total']:3d}  {d['accuracy'] * 100:5.1f}%")
    elif a.cmd == "compare":
        from .score import compare
        print(compare(a.data, a.models, a.out, a.limit))


if __name__ == "__main__":
    main()
