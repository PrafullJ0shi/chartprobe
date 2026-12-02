# Roadmap

- Run the harness against real vision models and publish the numbers, with the exact model names and dates. The adapter exists and is tested against a local stand-in server; it has not been run against a live model.
- Read printed value labels with OCR, so labelled exact-number answers can be verified from pixels too.
- More chart families: stacked bars, scatter plots, area charts, histograms, dual-axis charts.
- Distractor styles: truncated axes, log axes, crowded labels, low contrast, rotated text.
- Multi-step questions that need two chart reads and arithmetic.
- A harder verifier mode that uses a second renderer, so the pixels do not come from matplotlib.
