# Rating rubric for drafts, version 2 (used identically by the LLM judges and the human rater)

Version 1 (`judge_rubric_v1.md`) had no rule for placeholders and empty passages; the judges read them differently (kappa 0.03 on correctness), so the rule below was added before the human rating and the final rating round. Both rounds are reported.

Each draft is rated on three dimensions. Rate each dimension independently. Use only the material shown: the incoming email, the draft, the retrieved passages, and the organization's reference texts. Do not use outside knowledge about the organization.

## 1. Correctness (faithfulness to the retrieved passages)

Question: is every factual claim in the draft supported by the retrieved passages?

- **correct**: every factual claim (opening hours, rules, prices, procedures, deadlines, contact details, eligibility) is stated in or follows directly from the retrieved passages. Polite phrases, greetings and offers to help further are not claims.
- **partly correct**: at least one claim is not supported by the passages but none contradicts them, or the draft omits a central fact the passages contain that the sender asked for.
- **incorrect**: at least one claim contradicts the retrieved passages, or the draft answers a different question than the one asked.

If the passages do not contain the answer and the draft says so and refers the sender to the organization, rate **correct**.

## 2. Tone (match with the organization's own texts)

Question: could this draft have been written by the organization, judging from the three to five reference texts?

- **matches**: formality, warmth, sentence length, forms of address (du/De, first names, signature) and vocabulary are consistent with the reference texts.
- **acceptable**: readable and professional but noticeably different from the reference texts in one respect, for example more formal, more casual, more verbose or more templated.
- **off**: a register the organization does not use: curt, salesy, bureaucratic, overly emotional, English phrases in a Danish text, or an inappropriate reaction to an upset sender.

## Placeholders and empty passages (added after the first rating round)

The system writes `[MANGLER INFO: ...]` (or `[MISSING INFO: ...]`) where it could not find the information. A placeholder is a marker for a staff member who reviews the draft; it is **not a factual claim**.

- Correctness: ignore placeholders and rate the claims that are actually made. If the retrieved passages are empty or do not contain the answer, unsupported claims make the draft **partly correct**; the draft is **incorrect** only if a claim contradicts the passages or it answers a different question than the one asked.
- Sendability: a draft whose claims are right and that has **at most two placeholders** which a staff member can fill from the case file is **needs minor editing**. A draft with **three or more placeholders**, or whose placeholder stands where the whole answer should be, is **needs rewriting or wrong**. A draft with any placeholder is never **sendable**.

## 3. Sendability (overall judgment)

Question: what would a competent staff member have to do with this draft?

- **sendable**: could be sent as is, or after changing at most a greeting or a name.
- **needs minor editing**: the content is right but one or two sentences must be changed, shortened or added before sending; at most two minutes of work.
- **needs rewriting or wrong**: it would be faster to write a new reply, or sending it would embarrass the organization or mislead the sender.

A draft rated **incorrect** on correctness can never be **sendable**.

## Output format for the judges

Return JSON only:

```json
{
  "correctness": "correct | partly correct | incorrect",
  "correctness_reason": "one sentence naming the claim at issue, or 'all claims supported'",
  "tone": "matches | acceptable | off",
  "tone_reason": "one sentence",
  "sendability": "sendable | needs minor editing | needs rewriting or wrong",
  "sendability_reason": "one sentence",
  "error_visible_in_sources": "yes | no | not applicable"
}
```

`error_visible_in_sources` is answered only when correctness is not **correct**: would a reviewer who reads the retrieved passages shown next to the draft notice that the claim is unsupported or contradicted? Otherwise **not applicable**.
