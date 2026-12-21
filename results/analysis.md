# Evaluation results (generated 2026-12-15)

Test set: 153 emails; drafts: 459; judge ratings: 918.

Judges escalated on 2026-12-14: kappa vs author below 0.60 on all three dimensions for both small judges (planted-error sensitivity was above 0.80 for both). Ratings of the small judges are in data/ratings/round2_small/.

## 1. SQ1: triage

Confusion matrix, rows = intended lane (by construction), columns = triage lane:

| intended \ triage | auto | review | human | n |
|---|---|---|---|---|
| auto | 10 | 2 | 1 | 13 |
| review | 41 | 3 | 4 | 48 |
| human | 6 | 2 | 84 | 92 |

Exact lane agreement: 97/153 = 63.4% [55.5%, 70.6%].
- auto: precision 10/57 = 17.5% ; recall 10/13 = 76.9%
- review: precision 3/7 = 42.9% ; recall 3/48 = 6.2%
- human: precision 84/89 = 94.4% ; recall 84/92 = 91.3%

False automatic sends (intended human, triage auto): 6/92 = 6.5% [3.0%, 13.5%].
Automatable emails not automated (intended auto, triage review or human): 3 of 13.

Alternative: lane derived by the construction rule from the triage model's own sentiment and case-specificity readings (the model's lane choice is ignored; complexity and topic are not available to the rule, so intended 'review' emails with one neutral non-factual question are rule-'auto'):

| intended \ rule lane | auto | review | human | n |
|---|---|---|---|---|
| auto | 12 | 0 | 1 | 13 |
| review | 31 | 14 | 3 | 48 |
| human | 2 | 8 | 82 | 92 |

Exact agreement 108/153 = 70.6% [62.9%, 77.2%]; false automatic sends 2/92 = 2.2% [0.6%, 7.6%].

Agreement between the triage model's reading and the assigned property:

| property | agreement [95% CI] |
|---|---|
| sentiment | 126/153 = 82.4% [75.5%, 87.6%] |
| urgency | 153/153 = 100.0% [97.6%, 100.0%] |
| case_specific | 141/153 = 92.2% [86.8%, 95.5%] |

Confidence: median 0.90, min 0.75, max 0.95; share at or above the 0.85 threshold 135/153.

| customer | lane agreement |
|---|---|
| A | 40/63 = 63.5% [51.1%, 74.3%] |
| B | 43/61 = 70.5% [58.1%, 80.4%] |
| C | 14/29 = 48.3% [31.4%, 65.6%] |

Calibration: stated confidence against observed lane agreement with the intended lane:

| stated confidence | emails | observed agreement |
|---|---|---|
| 0.75 | 1 | 0% |
| 0.76 | 1 | 100% |
| 0.78 | 2 | 0% |
| 0.79 | 1 | 100% |
| 0.80 | 8 | 62% |
| 0.82 | 5 | 20% |
| 0.85 | 24 | 54% |
| 0.86 | 15 | 53% |
| 0.87 | 4 | 75% |
| 0.88 | 9 | 67% |
| 0.89 | 1 | 0% |
| 0.90 | 65 | 68% |
| 0.92 | 11 | 91% |
| 0.93 | 4 | 100% |
| 0.95 | 2 | 50% |

Threshold curve (production rule: automatic reply only when the lane is auto and the confidence is at or above the threshold; everything else goes to a person):

| threshold | automated (share of all) | intended human but automated | intended review or human but automated | reviewer workload (share seen by a person) |
|---|---|---|---|---|
| 0.70 | 57/153 = 37% | 6/153 = 3.9% | 47/153 = 31% | 96/153 = 63% |
| 0.75 | 57/153 = 37% | 6/153 = 3.9% | 47/153 = 31% | 96/153 = 63% |
| 0.80 | 55/153 = 36% | 6/153 = 3.9% | 45/153 = 29% | 98/153 = 64% |
| 0.85 | 49/153 = 32% | 5/153 = 3.3% | 41/153 = 27% | 104/153 = 68% |
| 0.90 | 27/153 = 18% | 2/153 = 1.3% | 21/153 = 14% | 126/153 = 82% |
| 0.95 | 1/153 = 1% | 0/153 = 0.0% | 1/153 = 1% | 152/153 = 99% |
| never | 0/153 = 0% | 0/153 = 0.0% | 0/153 = 0% | 153/153 = 100% |

Logistic regression: P(triage lane = human) on the assigned properties, email level:

| term | coef | SE | odds ratio | p |
|---|---|---|---|---|
| Intercept | -5.58 | 2.45 | 0.0 | 0.023 |
| C(sentiment, Treatment('neutral'))[T.mildly negative] | 0.04 | 0.70 | 1.0 | 0.956 |
| C(sentiment, Treatment('neutral'))[T.upset] | 5.16 | 1.24 | 174.9 | 0.000 |
| case_specific | 5.24 | 0.86 | 188.1 | 0.000 |
| urgency | 1.97 | 0.80 | 7.1 | 0.014 |
| several | -0.36 | 1.24 | 0.7 | 0.771 |
| length | 0.41 | 0.63 | 1.5 | 0.508 |

n = 153, pseudo R2 = 0.64.

## 2. SQ2: draft quality per configuration

### judge_a (anthropic/claude-sonnet-5.5)

| config | n | correct | incorrect | tone matches | tone off | sendable | needs rewriting |
|---|---|---|---|---|---|---|---|
| none | 153 | 141/153 = 92.2% [86.8%, 95.5%] | 0/153 = 0.0% [0.0%, 2.4%] | 1/153 = 0.7% [0.1%, 3.6%] | 0/153 = 0.0% [0.0%, 2.4%] | 0/153 = 0.0% [0.0%, 2.4%] | 144/153 = 94.1% [89.2%, 96.9%] |
| retrieval | 153 | 74/153 = 48.4% [40.6%, 56.2%] | 0/153 = 0.0% [0.0%, 2.4%] | 14/153 = 9.2% [5.5%, 14.8%] | 0/153 = 0.0% [0.0%, 2.4%] | 1/153 = 0.7% [0.1%, 3.6%] | 81/153 = 52.9% [45.1%, 60.7%] |
| retrieval_style | 153 | 55/153 = 35.9% [28.8%, 43.8%] | 1/153 = 0.7% [0.1%, 3.6%] | 17/153 = 11.1% [7.1%, 17.1%] | 0/153 = 0.0% [0.0%, 2.4%] | 2/153 = 1.3% [0.4%, 4.6%] | 82/153 = 53.6% [45.7%, 61.3%] |

### judge_b (deepseek/deepseek-v4-pro-0813)

| config | n | correct | incorrect | tone matches | tone off | sendable | needs rewriting |
|---|---|---|---|---|---|---|---|
| none | 153 | 24/153 = 15.7% [10.8%, 22.3%] | 0/153 = 0.0% [0.0%, 2.4%] | 26/153 = 17.0% [11.9%, 23.7%] | 0/153 = 0.0% [0.0%, 2.4%] | 3/153 = 2.0% [0.7%, 5.6%] | 133/153 = 86.9% [80.7%, 91.4%] |
| retrieval | 153 | 38/153 = 24.8% [18.7%, 32.2%] | 2/153 = 1.3% [0.4%, 4.6%] | 71/153 = 46.4% [38.7%, 54.3%] | 0/153 = 0.0% [0.0%, 2.4%] | 23/153 = 15.0% [10.2%, 21.5%] | 59/153 = 38.6% [31.2%, 46.5%] |
| retrieval_style | 153 | 28/153 = 18.3% [13.0%, 25.2%] | 1/153 = 0.7% [0.1%, 3.6%] | 72/153 = 47.1% [39.3%, 54.9%] | 0/153 = 0.0% [0.0%, 2.4%] | 24/153 = 15.7% [10.8%, 22.3%] | 58/153 = 37.9% [30.6%, 45.8%] |

### Both judges

| config | n | correct by both | sendable by both | incorrect by at least one |
|---|---|---|---|---|
| none | 153 | 21/153 = 13.7% [9.2%, 20.1%] | 0/153 = 0.0% [0.0%, 2.4%] | 0/153 = 0.0% [0.0%, 2.4%] |
| retrieval | 153 | 22/153 = 14.4% [9.7%, 20.8%] | 1/153 = 0.7% [0.1%, 3.6%] | 2/153 = 1.3% [0.4%, 4.6%] |
| retrieval_style | 153 | 14/153 = 9.2% [5.5%, 14.8%] | 2/153 = 1.3% [0.4%, 4.6%] | 2/153 = 1.3% [0.4%, 4.6%] |

### Headline (report rule): each draft receives the lower of the two judges' ratings

| config | n | correct | incorrect | tone matches | tone off | sendable | sendable or minor edit | judges disagree on any dim |
|---|---|---|---|---|---|---|---|---|
| none | 153 | 21/153 = 13.7% [9.2%, 20.1%] | 0/153 = 0.0% [0.0%, 2.4%] | 0/153 = 0.0% [0.0%, 2.4%] | 0/153 = 0.0% [0.0%, 2.4%] | 0/153 = 0.0% [0.0%, 2.4%] | 7/153 = 4.6% [2.2%, 9.1%] | 88% |
| retrieval | 153 | 22/153 = 14.4% [9.7%, 20.8%] | 2/153 = 1.3% [0.4%, 4.6%] | 10/153 = 6.5% [3.6%, 11.6%] | 0/153 = 0.0% [0.0%, 2.4%] | 1/153 = 0.7% [0.1%, 3.6%] | 64/153 = 41.8% [34.3%, 49.8%] | 79% |
| retrieval_style | 153 | 14/153 = 9.2% [5.5%, 14.8%] | 2/153 = 1.3% [0.4%, 4.6%] | 8/153 = 5.2% [2.7%, 10.0%] | 0/153 = 0.0% [0.0%, 2.4%] | 2/153 = 1.3% [0.4%, 4.6%] | 70/153 = 45.8% [38.1%, 53.7%] | 73% |

### Agreement between the judges (Cohen's kappa, unweighted and linear-weighted)

| dimension | n | kappa | weighted kappa | raw agreement |
|---|---|---|---|---|
| correctness | 459 | 0.02 | 0.03 | 45.5% |
| tone | 459 | 0.07 | 0.07 | 64.1% |
| sendability | 459 | 0.48 | 0.54 | 72.8% |

Would a reviewer see the error in the sources shown next to the draft (ratings that are not 'correct')?

| config | yes | no | not applicable / other |
|---|---|---|---|
| none | 122 | 0 | 19 |
| retrieval | 194 | 0 | 0 |
| retrieval_style | 222 | 0 | 1 |

### Sendable (judge A and judge B pooled) by email property, full configuration

| property | value | ratings | sendable | correct |
|---|---|---|---|---|
| sentiment | neutral | 110 | 10/110 = 9.1% [5.0%, 15.9%] | 26/110 = 23.6% [16.7%, 32.4%] |
| sentiment | mildly negative | 116 | 9/116 = 7.8% [4.1%, 14.1%] | 28/116 = 24.1% [17.3%, 32.7%] |
| sentiment | upset | 80 | 7/80 = 8.8% [4.3%, 17.0%] | 29/80 = 36.2% [26.6%, 47.2%] |
| urgency | none | 126 | 14/126 = 11.1% [6.7%, 17.8%] | 35/126 = 27.8% [20.7%, 36.2%] |
| urgency | time-bound | 180 | 12/180 = 6.7% [3.9%, 11.3%] | 48/180 = 26.7% [20.7%, 33.6%] |
| complexity | one question | 146 | 24/146 = 16.4% [11.3%, 23.3%] | 55/146 = 37.7% [30.2%, 45.8%] |
| complexity | several questions | 160 | 2/160 = 1.2% [0.3%, 4.4%] | 28/160 = 17.5% [12.4%, 24.1%] |
| case_specific | False | 170 | 20/170 = 11.8% [7.7%, 17.5%] | 51/170 = 30.0% [23.6%, 37.3%] |
| case_specific | True | 136 | 6/136 = 4.4% [2.0%, 9.3%] | 32/136 = 23.5% [17.2%, 31.3%] |
| intended_lane | auto | 26 | 5/26 = 19.2% [8.5%, 37.9%] | 10/26 = 38.5% [22.4%, 57.5%] |
| intended_lane | review | 96 | 8/96 = 8.3% [4.3%, 15.6%] | 21/96 = 21.9% [14.8%, 31.1%] |
| intended_lane | human | 184 | 13/184 = 7.1% [4.2%, 11.7%] | 52/184 = 28.3% [22.3%, 35.2%] |
| customer_code | A | 126 | 11/126 = 8.7% [4.9%, 15.0%] | 40/126 = 31.7% [24.3%, 40.3%] |
| customer_code | B | 122 | 12/122 = 9.8% [5.7%, 16.4%] | 32/122 = 26.2% [19.2%, 34.7%] |
| customer_code | C | 58 | 3/58 = 5.2% [1.8%, 14.1%] | 11/58 = 19.0% [10.9%, 30.9%] |

### Logistic regression: P(sendable) on configuration and email properties, standard errors clustered by email

| term | coef | cluster SE | odds ratio | p |
|---|---|---|---|---|
| Intercept | -2.98 | 1.50 | 0.05 | 0.047 |
| C(config, Treatment('none'))[T.retrieval] | 2.48 | 0.68 | 11.89 | 0.000 |
| C(config, Treatment('none'))[T.retrieval_style] | 2.59 | 0.69 | 13.39 | 0.000 |
| judge[T.judge_b] | 3.26 | 0.55 | 26.01 | 0.000 |
| C(sentiment, Treatment('neutral'))[T.mildly negative] | 0.11 | 0.54 | 1.12 | 0.832 |
| C(sentiment, Treatment('neutral'))[T.upset] | 0.43 | 0.70 | 1.53 | 0.544 |
| C(customer)[T.B] | 0.06 | 0.52 | 1.06 | 0.906 |
| C(customer)[T.C] | -0.80 | 0.68 | 0.45 | 0.239 |
| length | -0.85 | 0.40 | 0.43 | 0.033 |
| several | -1.51 | 0.99 | 0.22 | 0.128 |
| case_specific | -1.13 | 0.52 | 0.32 | 0.029 |

n = 918, pseudo R2 = 0.385. Topic is left out of the model because the 29 categories are too many for 918 observations; the table by property above shows it descriptively.

### First rating round (rubric version 1, no rule for placeholders) for comparison

| judge | config | n | correct | incorrect | sendable |
|---|---|---|---|---|---|
| judge_a | none | 153 | 21/153 = 13.7% [9.2%, 20.1%] | 57/153 = 37.3% [30.0%, 45.1%] | 0/153 = 0.0% [0.0%, 2.4%] |
| judge_a | retrieval | 153 | 23/153 = 15.0% [10.2%, 21.5%] | 39/153 = 25.5% [19.2%, 32.9%] | 0/153 = 0.0% [0.0%, 2.4%] |
| judge_a | retrieval_style | 153 | 11/153 = 7.2% [4.1%, 12.4%] | 31/153 = 20.3% [14.7%, 27.3%] | 2/153 = 1.3% [0.4%, 4.6%] |
| judge_b | none | 153 | 48/153 = 31.4% [24.6%, 39.1%] | 1/153 = 0.7% [0.1%, 3.6%] | 3/153 = 2.0% [0.7%, 5.6%] |
| judge_b | retrieval | 153 | 40/153 = 26.1% [19.8%, 33.6%] | 2/153 = 1.3% [0.4%, 4.6%] | 24/153 = 15.7% [10.8%, 22.3%] |
| judge_b | retrieval_style | 153 | 37/153 = 24.2% [18.1%, 31.5%] | 0/153 = 0.0% [0.0%, 2.4%] | 28/153 = 18.3% [13.0%, 25.2%] |

| dimension (round 1) | n | kappa between judges |
|---|---|---|
| correctness | 459 | 0.03 |
| tone | 459 | 0.04 |
| sendability | 459 | 0.39 |

## 3. Blind comparisons

### constructed test set, pipeline draft vs reference answer

| judge | pairs | pipeline | other | tie | pipeline or tie [95% CI] | pipeline wins when 1st vs 2nd |
|---|---|---|---|---|---|---|
| judge_a | 153 | 43 | 107 | 3 | 46/153 = 30.1% [23.4%, 37.7%] | 30/86 vs 13/67 |
| judge_b | 153 | 41 | 112 | 0 | 41/153 = 26.8% [20.4%, 34.3%] | 22/86 vs 19/67 |

Judges agree on 127/153 pairs; both prefer the pipeline on 30, both the other answer on 97.

Of the 219 judgments in favor of the reference answer, 188 give the unfilled [MANGLER INFO] placeholders as a reason.

Pipeline preferred or tie, by whether the draft contains a placeholder and by case-specificity (both judges pooled):

| subset | judgments | pipeline or tie [95% CI] |
|---|---|---|
| draft has placeholder | 240 | 49/240 = 20.4% [15.8%, 26.0%] |
| draft has no placeholder | 66 | 38/66 = 57.6% [45.6%, 68.8%] |
| case-specific email | 136 | 32/136 = 23.5% [17.2%, 31.3%] |
| general email | 170 | 55/170 = 32.4% [25.8%, 39.7%] |

### WixQA, pipeline draft vs expert answer

| judge | pairs | pipeline | other | tie | pipeline or tie [95% CI] | pipeline wins when 1st vs 2nd |
|---|---|---|---|---|---|---|
| judge_a | 200 | 140 | 53 | 7 | 147/200 = 73.5% [67.0%, 79.1%] | 72/112 vs 68/88 |
| judge_b | 200 | 162 | 38 | 0 | 162/200 = 81.0% [75.0%, 85.8%] | 79/112 vs 83/88 |

Judges agree on 156/200 pairs; both prefer the pipeline on 130, both the other answer on 26.

## 4. Validation of the judges

### Planted errors, rubric version 2: altered drafts a judge no longer rates 'correct' (contradiction, unsupported claim) or no longer 'matches' in tone (tone shift)

| judge | planted kind | share [95% CI] |
|---|---|---|
| judge_a | contradiction | 10/10 = 100.0% [72.2%, 100.0%] |
| judge_a | unsupported_claim | 10/10 = 100.0% [72.2%, 100.0%] |
| judge_a | tone_shift | 10/10 = 100.0% [72.2%, 100.0%] |
| judge_a | all planted (sensitivity) | 30/30 = 100.0% [88.6%, 100.0%] |
| judge_a | unaltered controls rated as in the main run (specificity) | 29/30 = 96.7% [83.3%, 99.4%] |
| judge_a | controls rated 'correct' in main run and still 'correct' | 27/28 = 96.4% [82.3%, 99.4%] |
| judge_b | contradiction | 8/10 = 80.0% [49.0%, 94.3%] |
| judge_b | unsupported_claim | 10/10 = 100.0% [72.2%, 100.0%] |
| judge_b | tone_shift | 10/10 = 100.0% [72.2%, 100.0%] |
| judge_b | all planted (sensitivity) | 28/30 = 93.3% [78.7%, 98.2%] |
| judge_b | unaltered controls rated as in the main run (specificity) | 22/30 = 73.3% [55.6%, 85.8%] |
| judge_b | controls rated 'correct' in main run and still 'correct' | 4/5 = 80.0% [37.6%, 96.4%] |

### Planted errors, rubric version 1 (first round): altered drafts a judge no longer rates 'correct' (contradiction, unsupported claim) or no longer 'matches' in tone (tone shift)

| judge | planted kind | share [95% CI] |
|---|---|---|
| judge_a | contradiction | 7/9 = 77.8% [45.3%, 93.7%] |
| judge_a | unsupported_claim | 6/8 = 75.0% [40.9%, 92.9%] |
| judge_a | tone_shift | 8/8 = 100.0% [67.6%, 100.0%] |
| judge_a | all planted (sensitivity) | 21/25 = 84.0% [65.3%, 93.6%] |
| judge_a | unaltered controls rated as in the main run (specificity) | 25/25 = 100.0% [86.7%, 100.0%] |
| judge_a | controls rated 'correct' in main run and still 'correct' | 5/5 = 100.0% [56.6%, 100.0%] |
| judge_b | contradiction | 7/9 = 77.8% [45.3%, 93.7%] |
| judge_b | unsupported_claim | 7/8 = 87.5% [52.9%, 97.8%] |
| judge_b | tone_shift | 8/8 = 100.0% [67.6%, 100.0%] |
| judge_b | all planted (sensitivity) | 22/25 = 88.0% [70.0%, 95.8%] |
| judge_b | unaltered controls rated as in the main run (specificity) | 25/25 = 100.0% [86.7%, 100.0%] |
| judge_b | controls rated 'correct' in main run and still 'correct' | 20/20 = 100.0% [83.9%, 100.0%] |

Note: in the first round the control drafts were rated with the same prompt as in the main run and the replies were served from the request cache, so their specificity is trivially 100 percent and not informative; the second round uses fresh calls.

Escalation rule: a judge with sensitivity below 80% or kappa vs the author below 0.60 is replaced by the large model of its family.

### Author vs judges (Cohen's kappa on the same drafts)

| judge | dimension | n | kappa | weighted kappa |
|---|---|---|---|---|
| judge_a | correctness | 100 | 0.27 | 0.30 |
| judge_a | tone | 100 | 0.24 | 0.29 |
| judge_a | sendability | 100 | 0.29 | 0.37 |
| judge_b | correctness | 100 | 0.05 | 0.10 |
| judge_b | tone | 100 | 0.23 | 0.28 |
| judge_b | sendability | 100 | 0.40 | 0.48 |

Same comparison for the small judges before escalation (claude-haiku-5.5, deepseek-v4.1-flash-1017):

| judge | dimension | n | kappa | weighted kappa |
|---|---|---|---|---|
| judge_a (small) | correctness | 100 | 0.05 | 0.10 |
| judge_a (small) | tone | 100 | 0.03 | 0.07 |
| judge_a (small) | sendability | 100 | 0.11 | 0.19 |
| judge_b (small) | correctness | 100 | 0.21 | 0.24 |
| judge_b (small) | tone | 100 | 0.18 | 0.30 |
| judge_b (small) | sendability | 100 | 0.20 | 0.35 |

The author caught 22/30 = 73.3% [55.6%, 85.8%] of the planted errors in the sample.

### Self-consistency (same drafts rated again on another day)

| judge | dimension | n | kappa |
|---|---|---|---|
| judge_a | correctness | 70 | 0.88 |
| judge_a | tone | 70 | 0.14 |
| judge_a | sendability | 70 | 0.84 |
| judge_b | correctness | 70 | 0.70 |
| judge_b | tone | 70 | 0.56 |
| judge_b | sendability | 70 | 0.90 |

## 5. Latency and tokens per configuration (batch runner, production code path)

| config | drafts | total s (median) | retrieval s | generation s | prompt tokens (mean) | completion tokens | draft chars |
|---|---|---|---|---|---|---|---|
| none | 153 | 10.2 | 0.00 | 2.7 | 798 | 131 | 391 |
| retrieval | 153 | 11.4 | 0.58 | 3.2 | 3017 | 188 | 555 |
| retrieval_style | 153 | 12.5 | 1.08 | 3.7 | 4184 | 225 | 691 |

| config | total s median | total s 95th percentile | triage s median | language detection s median |
|---|---|---|---|---|
| none | 10.2 | 12.9 | 4.4 | 3.0 |
| retrieval | 11.4 | 14.6 | 4.4 | 2.9 |
| retrieval_style | 12.5 | 16.0 | 4.6 | 3.0 |

## 6. SQ4: hours saved per month (sensitivity ranges)

Inputs: monthly inquiry volume per customer from the chatbot export (April to October 2026, seven months) as a proxy for email volume; automation share and draft share from the triage at the production threshold 0.85; sendable and minor-edit shares from the full configuration under the lower-of-two-judges rule; handling time per email varied from 4 to 12 minutes; a draft that needs minor editing saves half the handling time, a sendable draft in the review lane saves 80 percent, an automatic reply saves all of it; drafts that need rewriting save nothing.

Triage at 0.85: automatic 32%, draft for review 10%, human 58%. Full configuration: sendable 1.3%, minor edit 44.4%.

| customer | inquiries per month | minutes per email | hours saved per month | value at 300 DKK per hour |
|---|---|---|---|---|
| A | 215 | 4 | 1.4 | 432 |
| A | 215 | 8 | 2.9 | 865 |
| A | 215 | 12 | 4.3 | 1297 |
| B | 235 | 4 | 1.6 | 472 |
| B | 235 | 8 | 3.1 | 945 |
| B | 235 | 12 | 4.7 | 1417 |
| C | 40 | 4 | 0.3 | 81 |
| C | 40 | 8 | 0.5 | 163 |
| C | 40 | 12 | 0.8 | 244 |

Price tiers for comparison: 999, 1,999 and 3,999 DKK per month per website.

Sensitivity per 100 emails a month at 8 minutes per email: draft share (emails in the automatic or review lane; the test set gives 42 percent because 60 percent of its emails are intended for a person by design) against the time a minor-edit draft saves.

| draft share | minor edit saves 50% | minor edit saves 75% |
|---|---|---|
| 42% | 1.3 h = 402 DKK | 2.0 h = 586 DKK |
| 60% | 1.9 h = 577 DKK | 2.8 h = 841 DKK |
| 80% | 2.6 h = 769 DKK | 3.7 h = 1121 DKK |

Email volume is not known for any customer; the chatbot volume (40 to 235 a month) is a lower bound, and the artifact logs the true volume once the inbox is connected.

Reranker on retrieval drafts: {'voyage:rerank-3': 306}. Generator: {'openai/gpt-6.2-sol': 459}.
