# Guide for the human rater (the author)

Purpose: your ratings validate the LLM judges, they are not evidence about the artifact. You rate about 100 drafts under exactly the same rubric as the judges (`judge_rubric.md`). Agreement between you and each judge is reported with Cohen's kappa.

Rules that make the ratings usable:

1. **Blind.** The rating sheet shows the email, the draft, the retrieved passages and the reference texts. It does not show the configuration that produced the draft, the judges' ratings, or the planted-error flag. Do not look these up until you have finished all 100.
2. **One sitting per block.** Rate in blocks of 25 without breaks inside a block, so your standard does not drift. Note the start and end time of each block.
3. **Read the rubric before each block.** The three questions are: are the claims supported by the passages, could the organization have written this, what would a staff member have to do with it.
4. **Use the passages, not your knowledge.** You know these organizations. Rate against what is on the screen. If the draft states something you know to be true but the passages do not contain it, that claim is unsupported.
5. **Record a reason** in one sentence for every rating that is not the top category. The reasons are used to understand disagreements with the judges.
6. **No revisiting.** Once a block is saved, do not change ratings after seeing the judges' labels.
7. **Order.** The 100 drafts are presented in a random order fixed by the sampling script, mixed across organizations and configurations, and include the planted-error drafts without marking.

Expected time: 90 to 150 seconds per draft, so 2.5 to 4 hours in total. Save after each block.

Output: `data/ratings/human_ratings.jsonl`, one line per draft with `draft_id`, the six rubric fields, `block`, `rated_at`.
