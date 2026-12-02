# chartprobe: design

## What it is

A Python command line and a static gallery page. The pipeline draws synthetic charts, writes questions, and verifies each answer by measuring the image. The harness scores a model and breaks the result down by chart type, question type and difficulty.

## Colour and type (gallery page)

- Paper `#F6F4EF`, ink `#1A1B1E`, muted `#5C6068`, line `#D9D6CD`.
- One accent: `#2F5D50`, with `#8FBFAF` on the dark banner only.
- Display: Gabarito. Body: Atkinson Hyperlegible. IBM Plex Mono for code only.
- No gradients, no glows, no emoji.

## Honesty

- The pixel models are measurement programs, and the page says so.
- The gold answer comes from the data, the check from the pixels; the two are kept apart in the code.
- Rejected charts and tasks are counted and listed, not hidden.
