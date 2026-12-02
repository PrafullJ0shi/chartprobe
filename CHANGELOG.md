# Changelog

## 0.1.0: 2 December 2026

- Chart generator for bar, horizontal bar, grouped bar, pie and line charts, with seeded variation in data, topic, size, palette, font, grid, value labels and difficulty.
- Twelve question types with ambiguity guards, typed answers and scoring tolerances.
- Pixel-based verification: every question is re-answered from measurements of the rendered image and kept only if it agrees.
- Mutation check for the verifier, a diversity report, and a stored-dataset re-verification command.
- Scoring harness with per-chart-type, per-question-type, per-difficulty and per-label breakdowns.
- Models: oracle, random, first, pixel, pixel-ordinal, an OpenAI-compatible adapter, and a command adapter.
- Sample dataset of 118 tasks and a static gallery page.
