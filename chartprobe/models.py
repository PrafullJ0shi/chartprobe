"""Models the harness can score. A model is anything with `answer(task, image_path, chart_info) -> str`.

Included:
  oracle         returns the gold answer; a sanity check that the scorer accepts correct answers
  random         picks a random legal answer; the floor
  first          always picks the first choice, 'yes', or the middle of the axis; a naive prior
  pixel-ordinal  measures bars, lines and wedges from the pixels but cannot read the axis scale
  pixel          measures from the pixels and reads the axis range from the metadata
  openai         any OpenAI-compatible vision endpoint (needs your own key; not run in the tests)
  cmd:<command>  runs a command with the image path and question, reads the answer from stdout

The two pixel models are not machine-learning models. They share code with the verifier, so they show
that the tasks can be answered from the image alone, not how a real model would do.
"""
from __future__ import annotations
import base64
import hashlib
import json
import os
import random
import subprocess
import urllib.request

from .questions import evaluate
from .verify import measure, MeasureError


class Model:
    name = "base"

    def answer(self, task: dict, image_path: str, chart_info: dict) -> str:
        raise NotImplementedError


class Oracle(Model):
    name = "oracle"

    def answer(self, task, image_path, chart_info):
        return str(task["gold"])


class RandomModel(Model):
    name = "random"

    def __init__(self, seed=0):
        self.seed = seed

    def answer(self, task, image_path, chart_info):
        h = int(hashlib.sha256(f"{self.seed}:{task['task_id']}".encode()).hexdigest(), 16)
        rng = random.Random(h)
        if task["choices"]:
            return str(rng.choice(task["choices"]))
        if task["answer_type"] == "integer":
            return str(rng.randint(0, task["n_categories"]))
        va = chart_info["meta"].get("value_axis", {"min": 0, "max": 100})
        return f"{rng.uniform(va['min'], va['max']):.1f}"


class FirstChoice(Model):
    name = "first"

    def answer(self, task, image_path, chart_info):
        if task["choices"]:
            return str(task["choices"][0])
        if task["answer_type"] == "integer":
            return str(task["n_categories"] // 2)
        va = chart_info["meta"].get("value_axis", {"min": 0, "max": 100})
        return f"{(va['min'] + va['max']) / 2:.1f}"


class PixelModel(Model):
    def __init__(self, axis_scale: bool):
        self.axis_scale = axis_scale
        self.name = "pixel" if axis_scale else "pixel-ordinal"

    def answer(self, task, image_path, chart_info):
        meta = json.loads(json.dumps(chart_info["meta"]))
        if not self.axis_scale and "value_axis" in meta:
            meta["value_axis"] = {"min": 0.0, "max": 1.0}
        try:
            measured = measure(image_path, meta)
        except MeasureError:
            return ""
        cats = chart_info["spec"]["categories"]
        out = evaluate(task["question_struct"], measured, cats, list(measured.keys()))
        if isinstance(out, float):
            out = round(out, 2)
        return str(out)


class OpenAICompatible(Model):
    """Sends the image and question to /chat/completions. Reads CHARTPROBE_API_KEY, CHARTPROBE_BASE_URL,
    CHARTPROBE_MODEL. The question text is sent as is; the gold answer and choices are never sent."""
    name = "openai"

    def __init__(self, base_url=None, model=None, api_key=None, timeout=60):
        self.base = (base_url or os.environ.get("CHARTPROBE_BASE_URL", "https://api.openai.com/v1")).rstrip("/")
        self.model = model or os.environ.get("CHARTPROBE_MODEL", "")
        self.key = api_key or os.environ.get("CHARTPROBE_API_KEY", "")
        self.timeout = timeout
        if not self.model:
            raise SystemExit("Set CHARTPROBE_MODEL (and CHARTPROBE_API_KEY) to use the openai model.")
        self.name = f"openai:{self.model}"

    def request_body(self, task, image_path):
        with open(image_path, "rb") as f:
            b64 = base64.b64encode(f.read()).decode()
        return {"model": self.model, "temperature": 0, "max_tokens": 64, "messages": [{
            "role": "user", "content": [
                {"type": "text", "text": task["question"]},
                {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}}]}]}

    def answer(self, task, image_path, chart_info):
        body = json.dumps(self.request_body(task, image_path)).encode()
        req = urllib.request.Request(self.base + "/chat/completions", data=body, method="POST",
                                     headers={"Content-Type": "application/json", "Authorization": f"Bearer {self.key}"})
        with urllib.request.urlopen(req, timeout=self.timeout) as r:
            data = json.loads(r.read().decode())
        return data["choices"][0]["message"]["content"]


class Command(Model):
    def __init__(self, cmd):
        self.cmd = cmd
        self.name = f"cmd:{cmd}"

    def answer(self, task, image_path, chart_info):
        p = subprocess.run(self.cmd, shell=True, input=task["question"], capture_output=True, text=True,
                           env={**os.environ, "CHARTPROBE_IMAGE": image_path}, timeout=120)
        return p.stdout.strip()


def get_model(name: str) -> Model:
    if name == "oracle": return Oracle()
    if name == "random": return RandomModel()
    if name == "first": return FirstChoice()
    if name == "pixel": return PixelModel(True)
    if name == "pixel-ordinal": return PixelModel(False)
    if name == "openai": return OpenAICompatible()
    if name.startswith("cmd:"): return Command(name[4:])
    raise SystemExit(f"unknown model '{name}'")
