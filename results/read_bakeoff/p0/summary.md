# Reading bake-off: summary

92 items, arms: rules, pod-agent, pod-glm, pod-qwen, session_fable, session_opus, session_sonnet. Accuracy is the mean score on the labelled items (a missing or invalid answer scores 0); graded = the human grades of `grade` (right 1, partial 0.5, wrong 0). Synthetic and loop items are drawn from places the reader gets wrong or that the loop contests, so the rules arm is not scored on a fair sample there; read the per-source table. No cost is shown: there is no paid API arm (the pod arm's time is the seconds column).

### By question kind

| arm | group | asked | labelled | accuracy | graded | graded acc | s/item | tokens in | tokens out |
|---|---|---|---|---|---|---|---|---|---|
| rules | region_class | 12 | 0 | - | 0 | - | 0.00 | - | - |
| rules | storey | 6 | 0 | - | 1 | 100% | 0.00 | - | - |
| rules | same_or_two | 2 | 0 | - | 0 | - | 0.00 | - | - |
| rules | stacking | 6 | 0 | - | 0 | - | 0.00 | - | - |
| rules | wall_or_notation | 14 | 10 | 40% | 3 | 50% | 0.00 | - | - |
| rules | opening_type | 18 | 13 | 46% | 2 | 50% | 0.00 | - | - |
| rules | stair | 14 | 9 | 22% | 3 | 0% | 0.00 | - | - |
| rules | completion | 5 | 0 | - | 1 | 100% | 0.00 | - | - |
| rules | rooms | 15 | 10 | 25% | 2 | 0% | 0.00 | - | - |
| pod-agent | region_class | 12 | 0 | - | 0 | - | 4.01 | 20739 | 790 |
| pod-agent | storey | 6 | 0 | - | 1 | 0% | 5.79 | 17651 | 571 |
| pod-agent | same_or_two | 2 | 0 | - | 0 | - | 4.65 | 9580 | 118 |
| pod-agent | stacking | 6 | 0 | - | 0 | - | 21.83 | 25055 | 1972 |
| pod-agent | wall_or_notation | 14 | 10 | 40% | 3 | 33% | 2.43 | 36064 | 680 |
| pod-agent | opening_type | 18 | 13 | 85% | 2 | 0% | 3.07 | 46116 | 914 |
| pod-agent | stair | 14 | 9 | 11% | 3 | 0% | 4.34 | 36134 | 1359 |
| pod-agent | completion | 5 | 0 | - | 1 | 0% | 3.76 | 12945 | 314 |
| pod-agent | rooms | 15 | 10 | 85% | 2 | 0% | 3.07 | 37995 | 822 |
| pod-glm | region_class | 12 | 0 | - | 0 | - | 3.38 | 26452 | 702 |
| pod-glm | storey | 6 | 0 | - | 1 | 50% | 4.58 | 22741 | 472 |
| pod-glm | same_or_two | 2 | 0 | - | 0 | - | 4.31 | 12456 | 127 |
| pod-glm | stacking | 6 | 0 | - | 0 | - | 7.73 | 32290 | 1133 |
| pod-glm | wall_or_notation | 14 | 10 | 70% | 3 | 33% | 2.43 | 46298 | 759 |
| pod-glm | opening_type | 18 | 13 | 69% | 2 | 100% | 2.96 | 59274 | 859 |
| pod-glm | stair | 14 | 9 | 11% | 3 | 0% | 3.68 | 46368 | 1203 |
| pod-glm | completion | 5 | 0 | - | 1 | 0% | 3.45 | 16600 | 330 |
| pod-glm | rooms | 15 | 10 | 72% | 2 | 50% | 2.98 | 48960 | 895 |
| pod-qwen | region_class | 12 | 0 | - | 0 | - | 1.89 | 20667 | 622 |
| pod-qwen | storey | 6 | 0 | - | 1 | 50% | 2.86 | 17615 | 398 |
| pod-qwen | same_or_two | 2 | 0 | - | 0 | - | 2.68 | 9568 | 94 |
| pod-qwen | stacking | 6 | 0 | - | 0 | - | 13.28 | 25019 | 2439 |
| pod-qwen | wall_or_notation | 14 | 10 | 50% | 3 | 17% | 1.37 | 35980 | 583 |
| pod-qwen | opening_type | 18 | 13 | 38% | 2 | 50% | 1.86 | 46008 | 895 |
| pod-qwen | stair | 14 | 9 | 11% | 3 | 0% | 2.34 | 36050 | 1141 |
| pod-qwen | completion | 5 | 0 | - | 1 | 50% | 2.02 | 12915 | 280 |
| pod-qwen | rooms | 15 | 10 | 90% | 2 | 0% | 1.81 | 37905 | 835 |
| session_fable | region_class | 12 | 0 | - | 0 | - | - | - | - |
| session_fable | storey | 6 | 0 | - | 1 | 100% | - | - | - |
| session_fable | same_or_two | 2 | 0 | - | 0 | - | - | - | - |
| session_fable | stacking | 6 | 0 | - | 0 | - | - | - | - |
| session_fable | wall_or_notation | 14 | 10 | 50% | 3 | 100% | - | - | - |
| session_fable | opening_type | 18 | 13 | 92% | 2 | 100% | - | - | - |
| session_fable | stair | 14 | 9 | 89% | 3 | 100% | - | - | - |
| session_fable | completion | 5 | 0 | - | 1 | 50% | - | - | - |
| session_fable | rooms | 15 | 10 | 90% | 2 | 75% | - | - | - |
| session_opus | region_class | 12 | 0 | - | 0 | - | - | - | - |
| session_opus | storey | 6 | 0 | - | 1 | 50% | - | - | - |
| session_opus | same_or_two | 2 | 0 | - | 0 | - | - | - | - |
| session_opus | stacking | 6 | 0 | - | 0 | - | - | - | - |
| session_opus | wall_or_notation | 14 | 10 | 50% | 3 | 50% | - | - | - |
| session_opus | opening_type | 18 | 13 | 92% | 2 | 75% | - | - | - |
| session_opus | stair | 14 | 9 | 89% | 3 | 67% | - | - | - |
| session_opus | completion | 5 | 0 | - | 1 | 50% | - | - | - |
| session_opus | rooms | 15 | 10 | 90% | 2 | 100% | - | - | - |
| session_sonnet | region_class | 12 | 0 | - | 0 | - | - | - | - |
| session_sonnet | storey | 6 | 0 | - | 1 | 50% | - | - | - |
| session_sonnet | same_or_two | 2 | 0 | - | 0 | - | - | - | - |
| session_sonnet | stacking | 6 | 0 | - | 0 | - | - | - | - |
| session_sonnet | wall_or_notation | 14 | 10 | 60% | 3 | 83% | - | - | - |
| session_sonnet | opening_type | 18 | 13 | 62% | 2 | 50% | - | - | - |
| session_sonnet | stair | 14 | 9 | 78% | 3 | 0% | - | - | - |
| session_sonnet | completion | 5 | 0 | - | 1 | 100% | - | - | - |
| session_sonnet | rooms | 15 | 10 | 90% | 2 | 75% | - | - | - |

### By source

| arm | group | asked | labelled | accuracy | graded | graded acc | s/item | tokens in | tokens out |
|---|---|---|---|---|---|---|---|---|---|
| rules | loop | 24 | 0 | - | 11 | 32% | 0.00 | - | - |
| rules | revision | 12 | 12 | 45% | 0 | - | 0.00 | - | - |
| rules | sheets | 26 | 0 | - | 1 | 100% | 0.00 | - | - |
| rules | synthetic | 30 | 30 | 30% | 0 | - | 0.00 | - | - |
| pod-agent | loop | 24 | 0 | - | 11 | 9% | 3.45 | 61629 | 1601 |
| pod-agent | revision | 12 | 12 | 46% | 0 | - | 3.44 | 30756 | 749 |
| pod-agent | sheets | 26 | 0 | - | 1 | 0% | 8.58 | 73025 | 3451 |
| pod-agent | synthetic | 30 | 30 | 63% | 0 | - | 3.03 | 76869 | 1739 |
| pod-glm | loop | 24 | 0 | - | 11 | 36% | 3.19 | 79173 | 1543 |
| pod-glm | revision | 12 | 12 | 25% | 0 | - | 3.19 | 39528 | 759 |
| pod-glm | sheets | 26 | 0 | - | 1 | 50% | 4.73 | 93939 | 2434 |
| pod-glm | synthetic | 30 | 30 | 71% | 0 | - | 2.86 | 98799 | 1744 |
| pod-qwen | loop | 24 | 0 | - | 11 | 18% | 1.90 | 61485 | 1420 |
| pod-qwen | revision | 12 | 12 | 42% | 0 | - | 1.92 | 30684 | 666 |
| pod-qwen | sheets | 26 | 0 | - | 1 | 50% | 4.80 | 72869 | 3553 |
| pod-qwen | synthetic | 30 | 30 | 50% | 0 | - | 1.80 | 76689 | 1648 |
| session_fable | loop | 24 | 0 | - | 11 | 91% | - | - | - |
| session_fable | revision | 12 | 12 | 75% | 0 | - | - | - | - |
| session_fable | sheets | 26 | 0 | - | 1 | 100% | - | - | - |
| session_fable | synthetic | 30 | 30 | 83% | 0 | - | - | - | - |
| session_opus | loop | 24 | 0 | - | 11 | 68% | - | - | - |
| session_opus | revision | 12 | 12 | 58% | 0 | - | - | - | - |
| session_opus | sheets | 26 | 0 | - | 1 | 50% | - | - | - |
| session_opus | synthetic | 30 | 30 | 90% | 0 | - | - | - | - |
| session_sonnet | loop | 24 | 0 | - | 11 | 55% | - | - | - |
| session_sonnet | revision | 12 | 12 | 67% | 0 | - | - | - | - |
| session_sonnet | sheets | 26 | 0 | - | 1 | 50% | - | - | - |
| session_sonnet | synthetic | 30 | 30 | 73% | 0 | - | - | - | - |

### All items

| arm | group | asked | labelled | accuracy | graded | graded acc | s/item | tokens in | tokens out |
|---|---|---|---|---|---|---|---|---|---|
| rules | all | 92 | 42 | 34% | 12 | 38% | 0.00 | - | - |
| pod-agent | all | 92 | 42 | 58% | 12 | 8% | 4.76 | 242279 | 7540 |
| pod-glm | all | 92 | 42 | 58% | 12 | 38% | 3.52 | 311439 | 6480 |
| pod-qwen | all | 92 | 42 | 48% | 12 | 21% | 2.69 | 241727 | 7287 |
| session_fable | all | 92 | 42 | 81% | 12 | 92% | - | - | - |
| session_opus | all | 92 | 42 | 81% | 12 | 67% | - | - | - |
| session_sonnet | all | 92 | 42 | 71% | 12 | 54% | - | - | - |

### Q4 anchor check (not in the accuracy)

The share of the anchors an arm names that exist in the two plans' own texts and block names.

| arm | items | anchors found |
|---|---|---|
| rules | 6 | 17% |
| pod-agent | 6 | 53% |
| pod-glm | 6 | 27% |
| pod-qwen | 6 | 40% |
| session_fable | 6 | 16% |
| session_opus | 6 | 35% |
| session_sonnet | 6 | 17% |
