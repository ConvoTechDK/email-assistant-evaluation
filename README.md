# Evaluation code for "Extending an AI chatbot service into email"

This repository holds the evaluation code, rubrics and aggregated results of a semester project in Business Data Science at Aalborg University (December 2026). The project builds and evaluates an AI email assistant at a small chatbot vendor. The assistant triages incoming emails into three lanes (automatic reply, draft for review, human handling), writes reply drafts grounded in the customer's knowledge base, and shows the sources to a human reviewer.

## What is here

| Path | Content |
| --- | --- |
| `build_testset.py` | Builds the test set: topic coding, stratified sampling, rewriting of chatbot questions into emails with assigned properties, independent property check, intended lane by rule |
| `rate_drafts.py` | Ratings by two LLM judges (correctness, tone, sendability), the planted-error check, the sample for the human rater and the self-consistency rerun |
| `rate_human.py` | Local blind rating tool for the human rater |
| `compare_pairs.py` | Blind pairwise comparison of pipeline drafts with reference answers and with the WixQA expert answers |
| `analyze.py` | All tables of the report: confusion matrix, calibration, threshold curve, logistic regressions, kappa, value estimate |
| `results/make_figures.py` | The figures of the report |
| `results/analysis.md`, `results/tables.json` | Aggregated results as reported |
| `rubrics/` | The judge rubric in both versions, the Danish translation and the guide for the human rater |
| `config.json` | Models, sample design and parameters |
| `llm.py` | OpenRouter client with a request cache |

## What is not here, and why

- **Data.** The test emails are constructed from questions that members of the public typed into the customers' chatbots. The customers agreed to the use of these pseudonymized questions for this study only, so the questions, the constructed emails, the drafts and the individual ratings are not published. `data/` is excluded by `.gitignore`.
- **The production system.** The triage layer and the draft generator are part of the vendor's commercial product. The scripts here read the pipeline's output as a JSON Lines file (`data/drafts/pipeline_output.jsonl`) with one record per draft: email id, configuration, lane, confidence, sentiment, urgency, case-specificity, retrieved passages, draft text and latency.

## What can be replicated

1. **The WixQA comparison.** WixQA (Hugging Face `Wix/WixQA`, MIT license) contains 200 real support queries with expert answers and the help-center articles behind them. Run your own retrieval-augmented pipeline on the queries, write its output in the format above, and run `python3 compare_pairs.py wixqa`.
2. **The protocol on your own data.** Put pseudonymized questions in `data/raw/<code>.jsonl`, then run `build_testset.py topics`, `build_testset.py all`, your pipeline, `rate_drafts.py judge`, `rate_drafts.py plant`, `rate_drafts.py human_sample`, `rate_human.py`, `rate_drafts.py consistency`, `compare_pairs.py reference` and `analyze.py`.

Set `OPENROUTER_API_KEY` in the environment. All calls run at temperature zero and are cached by request hash under `data/cache/`.

## Method in brief

- Intended lanes are fixed by construction from four assigned properties (sentiment, urgency, complexity, case-specificity) and checked by an independent model.
- Two judges from model families other than the generator's rate each draft. The lower rating counts where they disagree.
- The judges are validated against a human rater (Cohen's kappa), against planted errors (sensitivity and specificity) and against themselves on a later day.
- An escalation rule replaces a small judge with the large model of its family when kappa against the human rater is below 0.60 or planted-error sensitivity is below 0.80.
