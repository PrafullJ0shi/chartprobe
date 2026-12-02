# Method

## 1. Sampling

`sample_spec(seed)` draws a chart specification from a seeded random generator: chart type (bar, horizontal bar, grouped bar, pie, line), difficulty, a topic with its title, unit and category names, the number of categories (4 to 12), the values, and the style (palette, background, font, font size, figure size, dpi, grid, value labels, spines). The same seed always gives the same specification.

Difficulty sets the number of categories, how likely value labels are, and the margin: the smallest gap between the values that decide an answer, as a fraction of the axis range (easy 15%, medium 8%, hard 4.5%; for pie charts 6, 4 and 3 percentage points).

Values are whole numbers or one decimal. Pie values are whole percentages that sum to 100. Values within a chart are drawn by rejection sampling so that they are normally at least 3% of the axis maximum apart; the question guards below decide whether a given pair is far enough apart to ask about.

## 2. Rendering

`render` draws the chart with matplotlib (Agg). Bars, wedges and lines are drawn without anti-aliasing so each series is an exact colour. Alongside the PNG it writes layout metadata: the plot rectangle in pixels, the visible axis range, the orientation and the colour of each series. It never writes values.

## 3. Questions

Twelve question types: highest, lowest, second highest, compare two, count above a threshold, read a value, difference of two, total, biggest rise, biggest fall, which series is higher, which category has the highest combined total. Each is a small structure (`qtype`, series, categories, threshold). `evaluate` answers it from a set of values.

A question is written only if its answer is not ambiguous: the values that decide it are at least one margin apart, a threshold is at least one margin from every value, and a number answer that would need to add several read errors is only asked when value labels are printed.

Answers are typed: category, yes or no, integer, or number. Numbers carry a scoring tolerance: exact (half the last printed digit) when value labels are shown, otherwise 4% of the axis range (3 points for a pie share).

## 4. Independent verification

The gold answer is computed by `evaluate` from the true data. The check is separate:

1. `measure` reads only the PNG and the metadata.
2. Bars: the pixels of one series colour inside the plot rectangle are split into runs, one per category. Each bar's length in pixels, times the axis range per pixel, is its value. Bars must start at zero.
3. Pie charts: each wedge's pixel count divided by the total is its share.
4. Lines: at each category's x position, the middle of the series' pixels in that column is the point; its height gives the value.
5. The same question is answered from the measured values with `evaluate`. Categorical, yes or no and integer answers must match exactly. Numbers must match within the verification tolerance (2.5% of the axis range, or 2.5 percentage points for a pie, scaled for derived answers).

If a chart cannot be measured (for example two series drawn on exactly the same point so one hides the other) or an answer disagrees, the task is dropped and recorded in `verification.json`.

The two halves share `evaluate`. That function is tested on its own against hand-computed cases (`tests/test_core.py`). What is independent is the source of the data: the stored values on one side, pixel measurements on the other.

## 5. Mutation check

For every kept task a deliberately wrong answer is built (another category, the opposite yes or no, an off-by-one count, a number far outside tolerance). The check must accept the true answer and reject the wrong one. A second test swaps the highest and lowest values in the data a gold answer is computed from and requires the pixel check to reject it.

## 6. Diversity report

`diversity.json` counts charts and tasks by chart type, difficulty, question type, answer type, categories per chart, each style option, yes/no balance and the position of the highest and lowest answers. It also lists unique images (by hash) and unique questions, and a normalised entropy for the main axes of variation.

## 7. Scoring

`chartprobe score` sends each model the image and the question text. Not the gold answer, not the choices. The reply is parsed (a category name found in the text, yes or no, the first number) and compared with the gold. A reply that cannot be parsed counts as wrong. Results are reported overall with a 95% Wilson interval, and by chart type, question type, answer type, difficulty, number of categories, and labels shown or not.

## Limits

- All charts come from one renderer and one set of styles. A model that learned matplotlib's look has an advantage.
- Verification precision is about 0.5% of the axis range. Answers that depend on smaller differences are not asked.
- Labelled exact-number answers are checked only to measurement precision. The label text comes from the same data by construction, but it is not read back from the image.
- The pixel models are programs that share code with the verifier. Their scores show the tasks can be solved from pixels, not how a learned model performs.
