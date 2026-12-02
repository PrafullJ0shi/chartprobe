import json
import os
import random
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from chartprobe.specs import sample_spec, CHART_TYPES, DIFFICULTY, ChartSpec
from chartprobe.render import render
from chartprobe.questions import evaluate, make_questions, parse_response, answers_match
from chartprobe.verify import measure, verify_question
from chartprobe.generate import generate
from chartprobe.score import run, load_tasks, is_correct
from chartprobe.models import OpenAICompatible, Command
from chartprobe.verify_dataset import verify_dataset
from chartprobe import cli


def axis_range(spec, meta):
    return 100.0 if spec.chart_type == "pie" else meta["value_axis"]["max"] - meta["value_axis"]["min"]


class SpecTests(unittest.TestCase):
    def test_same_seed_gives_same_spec(self):
        for s in range(20):
            self.assertEqual(sample_spec(s).to_dict(), sample_spec(s).to_dict())

    def test_spec_round_trips_through_json(self):
        spec = sample_spec(5)
        again = ChartSpec.from_dict(json.loads(json.dumps(spec.to_dict())))
        self.assertEqual(spec.to_dict(), again.to_dict())

    def test_pie_shares_sum_to_100_and_are_separated(self):
        for s in range(200):
            sp = sample_spec(s, "pie")
            v = sp.series[0]["values"]
            self.assertEqual(sum(v), 100)
            self.assertGreaterEqual(min(v), 4)

    def test_all_chart_types_and_difficulties_are_reachable(self):
        seen = {(sample_spec(s).chart_type, sample_spec(s).difficulty) for s in range(300)}
        self.assertEqual(len(seen), len(CHART_TYPES) * len(DIFFICULTY))

    def test_values_are_whole_numbers_when_decimals_is_zero(self):
        for s in range(100):
            sp = sample_spec(s)
            if sp.decimals == 0:
                for ser in sp.series:
                    self.assertTrue(all(isinstance(x, int) for x in ser["values"]))


class EvaluateTests(unittest.TestCase):
    cats = ["A", "B", "C", "D"]
    vals = {"s": [10, 40, 25, 5]}

    def ev(self, **q):
        return evaluate(q, self.vals, self.cats, ["s"])

    def test_hand_computed_answers(self):
        self.assertEqual(self.ev(qtype="argmax"), "B")
        self.assertEqual(self.ev(qtype="argmin"), "D")
        self.assertEqual(self.ev(qtype="second_max"), "C")
        self.assertEqual(self.ev(qtype="compare", a="B", b="A"), "yes")
        self.assertEqual(self.ev(qtype="compare", a="A", b="B"), "no")
        self.assertEqual(self.ev(qtype="count_above", threshold=20), 2)
        self.assertEqual(self.ev(qtype="value", a="C"), 25)
        self.assertEqual(self.ev(qtype="difference", a="B", b="D"), 35)
        self.assertEqual(self.ev(qtype="total"), 80)
        self.assertEqual(self.ev(qtype="biggest_rise"), "A to B")
        self.assertEqual(self.ev(qtype="biggest_drop"), "C to D")

    def test_two_series_questions(self):
        vals = {"x": [1, 9, 3], "y": [5, 2, 9]}
        cats = ["P", "Q", "R"]
        self.assertEqual(evaluate({"qtype": "series_compare", "a": "Q"}, vals, cats, ["x", "y"]), "x")
        self.assertEqual(evaluate({"qtype": "series_total_max"}, vals, cats, ["x", "y"]), "R")
        self.assertEqual(evaluate({"qtype": "argmax", "series": "y"}, vals, cats, ["x", "y"]), "R")


class ParseTests(unittest.TestCase):
    def test_parsing_and_matching(self):
        cat = {"answer_type": "category", "choices": ["North", "South", "Q1 to Q2"], "tolerance": 0, "qtype": "argmax"}
        self.assertEqual(parse_response(cat, "The answer is North."), "North")
        self.assertEqual(parse_response(cat, "north"), "North")
        self.assertIsNone(parse_response(cat, "North or South"))
        self.assertIsNone(parse_response(cat, "I cannot tell"))
        yn = {"answer_type": "yesno", "choices": ["yes", "no"], "tolerance": 0, "qtype": "compare"}
        self.assertEqual(parse_response(yn, "Yes, it is."), "yes")
        num = {"answer_type": "number", "choices": None, "tolerance": 2.0, "qtype": "value"}
        self.assertEqual(parse_response(num, "About 1,250.5 units"), 1250.5)
        self.assertTrue(answers_match(num, 100, 101.9))
        self.assertFalse(answers_match(num, 100, 102.5))
        self.assertFalse(answers_match(num, 100, "n/a"))
        integer = {"answer_type": "integer", "choices": None, "tolerance": 0, "qtype": "count_above"}
        self.assertEqual(parse_response(integer, "3"), 3)
        self.assertTrue(answers_match(integer, 3, 3))
        self.assertFalse(answers_match(integer, 3, 4))


class MeasureTests(unittest.TestCase):
    def test_pixel_measurement_is_close_to_the_true_values(self):
        with tempfile.TemporaryDirectory() as d:
            for ct in CHART_TYPES:
                for seed in range(6):
                    sp = sample_spec(seed, ct)
                    p = os.path.join(d, "c.png")
                    meta = render(sp, p)
                    try:
                        m = measure(p, meta)
                    except Exception:
                        continue  # a chart that cannot be measured is rejected by the factory, not scored here
                    tol = (2.0 if ct == "pie" else 0.02 * axis_range(sp, meta))
                    for ser in sp.series:
                        got = m[ser["name"]]
                        for a, b in zip(ser["values"], got):
                            self.assertLessEqual(abs(a - b), tol, (ct, seed, ser["name"], a, b))

    def test_verifier_rejects_a_tampered_gold_answer(self):
        """Swap the two largest values in the data the gold is computed from; the image still shows the originals."""
        rejected = total = 0
        with tempfile.TemporaryDirectory() as d:
            for seed in range(30):
                sp = sample_spec(seed, "bar", "easy")
                p = os.path.join(d, "c.png")
                meta = render(sp, p)
                names = [s["name"] for s in sp.series]
                true_vals = {s["name"]: s["values"] for s in sp.series}
                qs = [q for q in make_questions(sp, axis_range(sp, meta), random.Random(seed), 4) if q["qtype"] in ("argmax", "argmin")]
                measured = measure(p, meta)
                for q in qs:
                    v = list(true_vals[names[0]])
                    order = sorted(range(len(v)), key=lambda i: -v[i])
                    i, j = (order[0], order[-1])
                    v[i], v[j] = v[j], v[i]
                    tampered = dict(q, gold=evaluate(q, {names[0]: v}, sp.categories, names))
                    ok, _ = verify_question(tampered, measured, sp.categories)
                    good, _ = verify_question(q, measured, sp.categories)
                    self.assertTrue(good)
                    total += 1
                    rejected += (not ok)
        self.assertGreater(total, 12)
        self.assertEqual(rejected, total)


class FactoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.dir = os.path.join(cls.tmp.name, "ds")
        cls.result = generate(24, 7, cls.dir)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_files_exist_and_agree(self):
        for f in ("tasks.jsonl", "verification.json", "diversity.json", "manifest.json"):
            self.assertTrue(os.path.exists(os.path.join(self.dir, f)), f)
        v = self.result["verification"]
        self.assertEqual(v["questions_rejected_disagreement"], 0)
        self.assertEqual(v["mutation_test"]["wrongly_accepted"], 0)
        self.assertEqual(v["mutation_test"]["true_answers_rejected"], 0)
        tasks = load_tasks(self.dir)
        self.assertGreaterEqual(len(tasks), 30)
        for t in tasks:
            self.assertTrue(os.path.exists(os.path.join(self.dir, t["image"])))

    def test_generation_is_repeatable(self):
        other = os.path.join(self.tmp.name, "again")
        generate(24, 7, other)
        a = [(t["task_id"], t["question"], t["gold"]) for t in load_tasks(self.dir)]
        b = [(t["task_id"], t["question"], t["gold"]) for t in load_tasks(other)]
        self.assertEqual(a, b)

    def test_a_different_seed_gives_different_tasks(self):
        other = os.path.join(self.tmp.name, "seed8")
        generate(24, 8, other)
        a = {(t["question"], str(t["gold"])) for t in load_tasks(self.dir)}
        b = {(t["question"], str(t["gold"])) for t in load_tasks(other)}
        self.assertLess(len(a & b), len(a) // 2)

    def test_stored_dataset_reverifies(self):
        r = verify_dataset(self.dir)
        self.assertEqual(r["disagreements"], 0)
        self.assertEqual(r["image_hash_mismatches"], 0)

    def test_diversity_report_shows_variety(self):
        dv = self.result["diversity"]
        self.assertGreaterEqual(len(dv["by_chart_type"]), 4)
        self.assertGreaterEqual(len(dv["by_question_type"]), 6)
        self.assertEqual(dv["duplicate_images"], 0)
        self.assertGreater(dv["normalised_entropy"]["chart_type"], 0.8)

    def test_yes_no_answers_are_not_one_sided(self):
        big = os.path.join(self.tmp.name, "big")
        r = generate(120, 3, big)
        yn = r["diversity"]["yes_no_balance"]
        total = sum(yn.values())
        self.assertGreater(total, 10)
        self.assertGreater(min(yn.values()) / total, 0.25)


class ScoreTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.dir = os.path.join(cls.tmp.name, "ds")
        generate(30, 11, cls.dir)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_oracle_scores_100_and_random_is_low(self):
        self.assertEqual(run(self.dir, "oracle")["overall"]["accuracy"], 1.0)
        self.assertLess(run(self.dir, "random")["overall"]["accuracy"], 0.6)

    def test_pixel_model_beats_naive_models_and_ordinal_misses_numbers(self):
        px = run(self.dir, "pixel")
        po = run(self.dir, "pixel-ordinal")
        first = run(self.dir, "first")
        self.assertGreater(px["overall"]["accuracy"], 0.8)
        self.assertGreater(px["overall"]["accuracy"], first["overall"]["accuracy"] + 0.4)
        self.assertGreaterEqual(px["by_answer_type"]["number"]["accuracy"], po["by_answer_type"]["number"]["accuracy"])

    def test_unparsable_reply_counts_as_wrong(self):
        t = load_tasks(self.dir)[0]
        ok, parsed = is_correct(t, "I do not know")
        self.assertFalse(ok)

    def test_report_files_are_written(self):
        out = os.path.join(self.tmp.name, "out")
        run(self.dir, "first", out_dir=out)
        for f in ("predictions.jsonl", "results.json", "report.md"):
            self.assertTrue(os.path.exists(os.path.join(out, f)))

    def test_command_model_adapter(self):
        os.environ["CHARTPROBE_TEST"] = "1"
        m = Command(f'"{sys.executable}" -c "print(\'yes\')"')
        self.assertEqual(m.answer({"question": "q"}, "x.png", {}), "yes")


class _Fake(BaseHTTPRequestHandler):
    seen = []

    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        _Fake.seen.append((self.path, self.headers.get("Authorization"), json.loads(body)))
        out = json.dumps({"choices": [{"message": {"content": "North"}}]}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)

    def log_message(self, *a):
        pass


class OpenAIAdapterTests(unittest.TestCase):
    def test_request_shape_and_no_answer_leak(self):
        srv = HTTPServer(("127.0.0.1", 0), _Fake)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            with tempfile.TemporaryDirectory() as d:
                img = os.path.join(d, "a.png")
                sp = sample_spec(1, "bar")
                render(sp, img)
                task = {"question": "Which region has the highest value?", "gold": "SECRET-GOLD", "choices": ["SECRET-CHOICE"]}
                m = OpenAICompatible(base_url=f"http://127.0.0.1:{srv.server_port}/v1", model="test-model", api_key="k")
                self.assertEqual(m.answer(task, img, {}), "North")
        finally:
            srv.shutdown()
            srv.server_close()
        path, auth, body = _Fake.seen[-1]
        self.assertEqual(path, "/v1/chat/completions")
        self.assertEqual(auth, "Bearer k")
        parts = body["messages"][0]["content"]
        self.assertEqual(parts[0]["text"], "Which region has the highest value?")
        self.assertTrue(parts[1]["image_url"]["url"].startswith("data:image/png;base64,"))
        raw = json.dumps(body)
        self.assertNotIn("SECRET-GOLD", raw)
        self.assertNotIn("SECRET-CHOICE", raw)


class CliTests(unittest.TestCase):
    def test_generate_and_score_through_the_cli(self):
        with tempfile.TemporaryDirectory() as d:
            ds = os.path.join(d, "ds")
            cli.main(["generate", "--n", "6", "--seed", "1", "--out", ds, "--chart-types", "bar", "pie"])
            self.assertTrue(os.path.exists(os.path.join(ds, "tasks.jsonl")))
            types = {t["chart_type"] for t in load_tasks(ds)}
            self.assertTrue(types <= {"bar", "pie"})
            cli.main(["score", "--data", ds, "--model", "oracle", "--out", os.path.join(d, "r")])


if __name__ == "__main__":
    unittest.main()
