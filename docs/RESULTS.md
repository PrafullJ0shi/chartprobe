# Results

All numbers below were produced on 2 December 2026 with chartprobe 0.1.0, matplotlib 3.11.2, Python 3.13.

## Unit tests

`python -m unittest discover -s tests`: **23 tests, 0 failures** (about 23 seconds). They cover seeded repeatability, the hand-computed answers of every question type, answer parsing, pixel measurement accuracy for every chart type, rejection of tampered gold answers, dataset repeatability, scoring, the OpenAI-compatible adapter against a local stand-in server (no key, and a check that the gold answer and choices are never sent), and the command line.

## Sample dataset (in the repository)

`python -m chartprobe generate --n 60 --seed 2026 --out examples/dataset`

- 60 charts sampled, 59 kept, 118 tasks.
- 118 of 118 questions confirmed by the pixel measurement; 1 chart dropped because two series were drawn on exactly the same point and one hid the other.
- `python -m chartprobe verify --data examples/dataset` re-measures every stored image: 0 disagreements, 0 image hash mismatches.
- Wrong-answer check: 118 of 118 corrupted answers rejected, 118 of 118 true answers accepted.

## Larger run (not stored)

`python -m chartprobe generate --n 600 --seed 1 --out dataset` (42 seconds)

| Measure | Value |
|---|---:|
| Charts sampled / kept | 600 / 595 |
| Tasks | 1190 |
| Confirmed by pixel measurement | 1190 of 1190 |
| Charts dropped (could not be measured) | 5 (3 grouped bar, 2 line) |
| Corrupted answers rejected | 1190 of 1190 |
| Duplicate images | 0 (595 unique) |
| Unique question texts | 818 |
| Yes / no answers | 113 / 123 |
| Tasks by chart type | grouped bar 250, horizontal bar 256, bar 232, line 246, pie 206 |
| Tasks by difficulty | easy 386, medium 430, hard 374 |
| Normalised entropy: chart type, question type, difficulty, categories | 0.998, 0.886, 0.998, 0.864 |

The agreement is 100% because the margin rules only write questions whose answer is far outside the measurement error. It shows the pipeline writes no ambiguous questions that the pixels contradict. It does not show that the check would catch every possible mistake; the mutation check and the tampering test cover the cases listed in the method.

## Baselines on the larger run


| Model | Overall | bar/hbar/grouped_bar | line | pie |
|---|---:|---:|---:|---:|
| random | 21.4% | 20.3% | 23.6% | 22.8% |
| first | 21.2% | 18.3% | 28.0% | 23.3% |
| pixel-ordinal | 64.5% | 52.7% | 71.1% | 99.0% |
| pixel | 93.0% | 89.4% | 98.8% | 99.0% |
| oracle | 100.0% | 100.0% | 100.0% | 100.0% |

| Model | argmax | argmin | biggest_drop | biggest_rise | compare | count_above | difference | second_max | series_compare | series_total_max | total | value |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| random | 16% | 16% | 24% | 12% | 53% | 13% | 0% | 17% | 59% | 17% | 0% | 5% |
| first | 13% | 17% | 43% | 23% | 48% | 21% | 0% | 9% | 41% | 17% | 0% | 6% |
| pixel-ordinal | 100% | 100% | 100% | 100% | 100% | 22% | 9% | 100% | 100% | 100% | 0% | 16% |
| pixel | 100% | 100% | 100% | 100% | 100% | 100% | 70% | 100% | 100% | 100% | 4% | 85% |
| oracle | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% |

How to read this:

- **random** and **first** are around 21%, the floor for these question mixes (yes or no is about 50%, category questions about 20%, numbers about 4%).
- **pixel-ordinal** gets every ranking question right (highest, lowest, second highest, compare, rise, fall, which series) but fails counts and numbers because it cannot read the axis scale. This is the kind of split the harness is meant to show.
- **pixel** reads the axis range and gets counts and unlabelled values right (85% on `value`, within 4% of the axis range). It fails exact answers when value labels are printed (`total` 4%, `difference` 70%), because those need the printed digits read, which needs OCR.
- By labels: **pixel** scores 81.2% on charts with value labels and 100% without them. By number of categories: 89.2% (4 to 5), 94.1% (6 to 8), 98.1% (9 to 12), because few-category charts more often print labels.
- **pixel** and **pixel-ordinal** are not learned models. They show the tasks can be solved from the image and where printed-number reading is needed.
- No real vision model has been run. The adapter is there (`--model openai`, with your own key).

## Reproduce

```powershell
python -m chartprobe generate --n 600 --seed 1 --out dataset
python -m chartprobe verify --data dataset
python -m chartprobe compare --data dataset --out results
```
