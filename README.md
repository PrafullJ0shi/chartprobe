<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/banner-dark.png">
    <img alt="chartprobe: synthetic chart images with pixel-verified questions and a scoring harness for vision models" src="docs/assets/banner-light.png" width="100%">
  </picture>
</p>

<p align="center">
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-2F5D50"></a>
  <img alt="Python 3.9+" src="https://img.shields.io/badge/python-3.9%2B-2F5D50">
  <img alt="tests: 23 passed" src="https://img.shields.io/badge/tests-23%20passed-2F5D50">
  <img alt="Verified: 1190 of 1190 questions" src="https://img.shields.io/badge/verified-1190%20of%201190-2F5D50">
  <img alt="No API key needed" src="https://img.shields.io/badge/API%20key-not%20needed-2F5D50">
</p>

# chartprobe: synthetic chart questions with verified answers, and a scoring harness for vision models

**chartprobe** is a visual task factory. It draws synthetic charts (bar, horizontal bar, grouped
bar, pie and line), writes questions about them, and keeps a question only if its answer is
confirmed by measuring the image pixels. A scoring harness then runs any vision model over the
tasks and shows where it succeeds and where it fails, by chart type, question type and difficulty.
It runs offline with no API key.

**Gallery:** [prafullj0shi.github.io/chartprobe](https://prafullj0shi.github.io/chartprobe/)

![Sample tasks from the dataset](docs/assets/demo.png)

## What it does

- Generates charts from a seed, so the same seed gives the same tasks. Data, topic, number of
  categories, orientation, palette, font, size, grid, value labels and difficulty all vary.
- Writes twelve kinds of question: highest, lowest, second highest, compare two, count above a
  threshold, read a value, difference, total, biggest rise, biggest fall, which series is higher,
  and highest combined total. Ambiguous cases are never asked.
- Checks each answer a second way. The gold answer comes from the data the chart was drawn from.
  The check measures the PNG (bar lengths, wedge areas, line heights) and answers the same question.
  A task is kept only if the two agree.
- Reports diversity: tasks by chart and question type, style options, yes/no balance, duplicate
  images and a normalised entropy.
- Scores models and writes a report by chart type, question type, difficulty, categories and labels.

## Why it matters

Chart questions with a known answer are cheap to make, but a wrong answer key quietly ruins a
benchmark. chartprobe measures the picture a model sees and refuses any task where the picture and
the key disagree. The breakdown shows what a model gets wrong, for example ranking bars correctly
but misreading the scale.

## Status

Version 0.1.0. What is true today ([full results](docs/RESULTS.md)):

- `python -m unittest discover -s tests` reports **23 tests, 0 failures**.
- A run of 600 charts produced 1190 tasks. All 1190 were confirmed by the pixel measurement. 5 charts
  were dropped because they could not be measured. All 1190 deliberately wrong answers were rejected.
- The bundled sample (`examples/dataset`, 118 tasks) re-verifies with 0 disagreements.
- No real vision model has been scored yet. The adapter is tested against a local stand-in server only.

## Quick start (Windows)

You need [Python 3.9+](https://www.python.org/downloads/) and [Git](https://git-scm.com). In PowerShell:

```powershell
git clone https://github.com/PrafullJ0shi/chartprobe
cd chartprobe
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m chartprobe generate --n 60 --seed 2026 --out dataset
python -m chartprobe verify --data dataset
python -m chartprobe compare --data dataset --out results
```

On macOS or Linux, activate with `source .venv/bin/activate`. To run the tests:

```powershell
python -m unittest discover -s tests -v
```

## Usage

```powershell
# make tasks (add --chart-types pie line, or --difficulty hard)
python -m chartprobe generate --n 200 --seed 7 --out dataset

# re-measure every stored image and check every gold answer again
python -m chartprobe verify --data dataset

# score one model, or several side by side
python -m chartprobe score --data dataset --model pixel --out results/pixel
python -m chartprobe compare --data dataset --models random first pixel-ordinal pixel oracle
```

A dataset folder holds `tasks.jsonl` (one task per line: image, question, gold answer, tolerance),
`charts/` (PNG plus the layout metadata), `verification.json`, `diversity.json` and `manifest.json`.

To score a real vision model through any OpenAI-compatible endpoint, with your own key:

```powershell
$env:CHARTPROBE_API_KEY = "..."
$env:CHARTPROBE_MODEL = "your-model-name"
$env:CHARTPROBE_BASE_URL = "https://api.openai.com/v1"
python -m chartprobe score --data dataset --model openai --out results/mymodel
```

Only the image and the question text are sent. The gold answer and the choices are not. Or use
`--model "cmd:python my_model.py"`: the command receives the question on stdin and the image path in
`CHARTPROBE_IMAGE`, and prints its answer.

## How it works

```mermaid
flowchart LR
  S["Seeded chart spec"] --> R["Render PNG + layout metadata"]
  S --> Q["Write unambiguous questions"]
  Q --> G["Gold answer from the data"]
  R --> M["Measure pixels: bars, wedges, lines"]
  M --> V["Same question, answered from pixels"]
  G --> C{"Agree?"}
  V --> C
  C -->|yes| T["Task kept"]
  C -->|no| X["Task dropped and listed"]
  T --> H["Scoring harness: any model"]
```

Details and tolerances: [docs/METHOD.md](docs/METHOD.md).

## Baselines

On 1190 tasks (see [results](docs/RESULTS.md)):

| Model | Overall | What it shows |
|---|---:|---|
| random | 21.4% | the floor |
| first | 21.2% | a naive prior |
| pixel-ordinal | 64.5% | ranks bars correctly, cannot read the scale |
| pixel | 93.0% | reads the scale, fails exact printed numbers (needs OCR) |
| oracle | 100.0% | checks the scorer |

`pixel` and `pixel-ordinal` are measurement programs, not learned models. They show that the tasks
can be solved from the image alone.

## Project structure

```text
chartprobe/specs.py       seeded chart specifications
chartprobe/render.py      matplotlib rendering and layout metadata
chartprobe/questions.py   question types, answers, tolerances, reply parsing
chartprobe/verify.py      pixel measurement and the independent check
chartprobe/generate.py    the factory: sample, render, ask, verify, report diversity
chartprobe/models.py      oracle, random, first, pixel, openai, command adapters
chartprobe/score.py       the scoring harness and reports
examples/dataset/         118 sample tasks (images, tasks.jsonl, reports)
examples/results/         baseline reports on the sample
docs/                     gallery page, method, results, roadmap
tests/test_core.py        23 tests
ci/tests.yml              GitHub Actions workflow (copy to .github/workflows to enable)
```

## Documentation

[Method](docs/METHOD.md) · [Results](docs/RESULTS.md) · [Roadmap](docs/ROADMAP.md) ·
[Changelog](CHANGELOG.md) · [Design notes](DESIGN.md)

## Roadmap

- Score real vision models and publish the numbers.
- Read printed value labels with OCR so labelled exact answers are verified from pixels too.
- More chart families and harder visual styles.

## Limits

- All charts come from one renderer. A model that learned matplotlib's look has an advantage.
- Verification precision is about 0.5% of the axis range; finer questions are not asked.
- Labelled exact-number answers are verified only to measurement precision.
- `verify` also checks image hashes. Hashes depend on the matplotlib version, so a dataset made with another version can report hash mismatches even when every answer still agrees.
- The two halves of the check share the small function that answers a question from values. It is
  tested separately against hand-computed answers. What is independent is the source of the data.

## About this project

Built with AI-assisted coding. The generator, verifier and harness are covered by the tests above,
and the figures in this README come from commands you can re-run.

## License

[MIT](LICENSE)
