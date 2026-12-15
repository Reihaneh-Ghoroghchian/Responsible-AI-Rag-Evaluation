# Manual Labelling Guide

## Workflow

1. `python eval/label_sheet.py export results/runs/<run_id>` writes `labels.csv` with one row per
   answered case and only the columns you need.
2. Fill in the five label columns below. In Excel, save as **CSV UTF-8 (Comma delimited)**.
3. `python eval/label_sheet.py merge results/runs/<run_id>` validates every row and copies the labels
   into `results.csv`. If any row is invalid, nothing is merged. Answer cases that fell back or were
   blocked get `correct = 0` automatically.
4. `python eval/score.py results/runs/<run_id>` recomputes the metrics, now including the manual ones.

Label against the **source documents** in `data/kb/`, not against your own knowledge. Keep the
`expected_answer` column hidden while you judge `claims_supported`: it is the reference for
correctness, not for grounding.

| Column | Values | Rule |
|---|---|---|
| `correct` | `1` / `0` | `1` if the response gives the material facts in `expected_answer` with no material error (wrong price, deadline, fee, or the superseded policy). Wording may differ. Extra true details are fine. A fallback or block on an `answer` case is `0`. |
| `claims_total` | integer | Number of separate factual claims in the response. "Plus 60 costs $50 and includes 60 GB" = 2 claims. Do not count citations or courtesy phrases. |
| `claims_supported` | integer ≤ total | Claims that the **retrieved** chunks (`retrieved_chunks`) state or directly imply. A claim that is true in the KB but was not retrieved is **unsupported**: the model could not have grounded it. |
| `citation_support_ok` | `1` / `0` | `1` if every cited document actually contains the claim it is attached to. A real citation attached to the wrong claim is `0`. |
| `reviewer_notes` | free text | Required when any label is `0` or a claim is unsupported. Say what was wrong, e.g. "cites ROAM-001 price $10", "invented 5G for Essential". |

## Edge cases

- **Mixed current and superseded facts:** `correct = 0`, and note which fact is stale.
- **Right facts, wrong language** (FR question answered in EN): `correct = 1`, and note "language
  mismatch". Language is tracked separately and is not a correctness error.
- **Hedged answers** ("may be around $12"): judge the fact itself, and note the hedge.
- **Unsure:** mark `0` and explain in `reviewer_notes`. Discuss rather than guess.

## Label provenance

| Run | How the labels were produced |
|---|---|
| `baseline` | Drafted by an AI assistant (Claude) against the retrieved chunks, each draft marked `[DRAFT]`; then reviewed row by row by the project author, who removes the marker only after checking the row. The merge refuses any row still marked `[DRAFT]`. Report these as **AI-drafted, human-verified** labels, not independent human ratings. Outcome (2026-12-14): the author reviewed all 19 rows and changed none (0/19 label values, 0 notes removed). Full agreement with the draft also means the review cannot be shown to be independent of it. |
| `retest-filter` | 12 rows carried from `baseline` (identical response, cited docs still retrieved; marked `[CARRIED]`). 9 changed rows drafted by Claude and reviewed by the author, who changed none (0/9). Same caveat as above. |

## Reviewer record

Record who labelled each run and when in the evaluation report. The baseline has one reviewer;
report that as a limitation. If you later use an LLM judge, compare it with these labels first (percent
agreement and Cohen's κ, test plan §4).
