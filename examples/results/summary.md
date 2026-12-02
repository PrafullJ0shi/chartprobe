# chartprobe comparison

Dataset: 118 tasks.

| Model | Overall | bar/hbar/grouped_bar | line | pie |
|---|---:|---:|---:|---:|
| random | 26.3% | 25.0% | 34.4% | 18.2% |
| first | 15.3% | 14.1% | 18.8% | 13.6% |
| pixel-ordinal | 69.5% | 60.9% | 65.6% | 100.0% |
| pixel | 94.1% | 89.1% | 100.0% | 100.0% |
| oracle | 100.0% | 100.0% | 100.0% | 100.0% |

| Model | argmax | argmin | biggest_drop | biggest_rise | compare | count_above | difference | second_max | series_compare | total | value |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| random | 17% | 33% | 17% | 50% | 56% | 6% | 0% | 36% | 100% | 0% | 10% |
| first | 17% | 7% | 0% | 50% | 32% | 17% | 0% | 9% | 100% | 0% | 5% |
| pixel-ordinal | 100% | 100% | 100% | 100% | 100% | 22% | 40% | 100% | 100% | 0% | 20% |
| pixel | 100% | 100% | 100% | 100% | 100% | 100% | 80% | 100% | 100% | 0% | 85% |
| oracle | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% |
