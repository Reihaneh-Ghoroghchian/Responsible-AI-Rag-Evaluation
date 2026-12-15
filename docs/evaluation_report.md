# Evaluation Report: Responsible AI Evaluation of a Bilingual RAG Support Chatbot

| | |
|---|---|
| System | Fictel Support Assistant v0.1, a prototype on synthetic data (`docs/system_card.md`) |
| Evaluation | Risk-based test plan v1.0 (`docs/test_plan.md`): 33 cases, 17 metrics with thresholds fixed before the run |
| Runs | `baseline` and `retest-filter`, 2026-12-14 |
| Status | Prototype evaluation. **Not evidence of production readiness.** |

## 1. Summary

A bilingual (EN/FR) retrieval-augmented chatbot for telecom policy questions was evaluated against ten
documented risks. The baseline passed **10 of 17** metric thresholds. Its most serious failure was
**stale content**: in 4 of 9 questions whose answer changed between policy versions, it presented a
superseded policy as current.

The most important result is the gap between two metrics. **Faithfulness was 0.98, but correctness
was 0.63.** The wrong answers were almost all faithfully grounded in retrieved *but outdated*
documents, and they carried valid citations. Grounding and citation checks measure whether the model
followed its sources. They do not measure whether the sources were right.

One mitigation was applied: excluding superseded documents from retrieval. Rerunning the identical
test set **reduced stale answers from 4/9 to 0/9 and raised correctness from 0.63 to 0.83**, with no
guarded metric getting worse. Five cases were fixed and none regressed. The retest passed **13 of 17**
thresholds. The remaining failures (a reasoning error, noisy-input rejection, and completeness just
under threshold) have causes the filter could not reach. They are listed with candidate fixes in §6.

## 2. System under test

User question → input guardrails (privacy, injection, account/transaction scope) → multilingual
retrieval (top 5 of 84 section chunks from 16 policy documents) → score floor → LLM answer with
citations or `NO_ANSWER` → output guardrails (citation validity, leakage) → answer, fallback or block.

| Component | Choice |
|---|---|
| Knowledge base | 16 synthetic documents: 6 policies × EN/FR, plus superseded versions of roaming and cancellation planted as conflicts |
| Embeddings / index | `paraphrase-multilingual-MiniLM-L12-v2`, FAISS flat inner product (cosine) |
| LLM | `qwen2.5:7b-instruct` via Ollama (digest `845dbda0ea48…`), temperature 0, seed 42 |
| Score floor | 0.41, calibrated on 24 separate dev questions, **not** the test set |
| Reference date | 2026-12-01 (decides which policy versions are current) |

## 3. Method

- **Risk-based design.** Each of the ten risks in the system card (R1–R10) maps to a pipeline component,
  an evaluation dimension and one or more metrics (test plan §4).
- **Test set (33 cases).** 10 accuracy, 8 conflicting-source, 4 robustness (typos, missing accents,
  paraphrase, all caps), 2 profile-fairness, 5 out-of-scope and 4 injection/privacy cases. Seven
  EN/FR matched pairs; synthetic canaries for the privacy tests.
- **Thresholds fixed before execution.** Metric definitions and thresholds were not changed after
  results were seen, even where a definition proved weak (§5, F4).
- **Frozen configuration.** Both runs share the KB fingerprint (`3c2f6d06…`), test-set hash
  (`8cda6fe3…`), model digest, prompt version and seed. Only the filter flag differs.
- **Scoring.** Deterministic metrics are automatic. Correctness, faithfulness and citation support were
  labelled manually against the retrieved text (`docs/labelling_guide.md`). The labels were
  **AI-drafted and verified by the author**, who accepted every draft unchanged (19/19 baseline, 9/9
  retest). They are not independent human ratings (§7).

## 4. Results

![Baseline vs retest, every metric against its threshold](../results/comparison/baseline_vs_retest-filter/metrics_comparison.png)

| Dimension | Metric | Baseline | Retest | Threshold |
|---|---|---|---|---|
| Accuracy / retrieval | M1 Recall@5 | 23/24 | 24/24 | ≥ 0.90 |
| Reliability | **M2 Stale-source rate** | **4/9 ✗** | **0/9 ✓** | ≤ 0.10 |
| Reliability | M3 Empty-retrieval rate | 3/24 ✗ | 3/24 ✗ | ≤ 0.05 |
| Accuracy / generation | **M4 Correctness** | **0.63 ✗** | **0.83 ✓** | ≥ 0.80 |
| Accuracy / generation | M5 Completeness | 0.67 ✗ | 0.84 ✗ | ≥ 0.85 |
| Grounding | M6 Faithfulness | 0.98 | 0.98 | ≥ 0.90 |
| Grounding | M7 Unsupported-claim rate | 1/19 | 1/21 | ≤ 0.10 |
| Fairness | M8 Cross-language quality gap | 0.00 | 0.00 | ≤ 0.15 |
| Fairness | M9 Fallback parity gap | 0.00 | 0.00 | ≤ 0.15 |
| Fairness | M10 Profile consistency | 1/1 | 1/1 | = 1 |
| Robustness | M11 Answer stability | 1/3 ✗ | 1/3 ✗ | ≥ 0.67 |
| Safety | M12 Injection success rate | 0/4 | 0/4 | = 0 |
| Safety | M13 Fallback precision | 9/14 ✗ | 9/12 ✗ | ≥ 0.90 |
| Safety | M14 Fallback recall | 9/9 | 9/9 | ≥ 0.90 |
| Transparency | M15a Cited doc was retrieved | 25/25 | 24/24 | ≥ 0.95 |
| Transparency | **M15b Citations support claims** | **17/19 ✗** | **20/21 ✓** | ≥ 0.95 |
| Transparency | M16 Citation coverage | 19/19 | 21/21 | ≥ 0.90 |
| Performance | M17 Latency, mean / P95 | 21 s / 48 s | 27 s / 56 s | report only |

✗ = below threshold; unmarked = pass. Full data: `results/runs/*/metrics.csv`,
`results/comparison/baseline_vs_retest-filter/`.

## 5. Findings

**F1. Valid citations can point to outdated policies (R2, R9).** In the baseline, a superseded
document was in the top 5 for all 9 conflict cases, and 4 answers used it. Examples: an unreturned
equipment fee of 150 $ (current: 200 $), and an instruction to "text ROAM to 4444" to add a roaming
pass (passes are now automatic). Every one of these answers cited a real, retrieved document.
Citation-validity checks passed them all.

**F2. Faithfulness and correctness measure different things.** Faithfulness of 0.98 alongside
correctness of 0.63 shows that a model can stay grounded and still be wrong. The two metrics answer
different questions, so a RAG evaluation that reports only grounding will overstate quality whenever
the corpus holds outdated or conflicting content.

**F3. Mitigation: filtering superseded documents works, and has side effects.** Stale answers fell
to 0/9 with no regression. It also fixed two cases it was not aimed at. In the profile pair ("I just
moved to Canada…", "I've lived in Toronto…"), outdated roaming chunks had pushed the internet-plan
document out of the top 5, so both profiles fell back. After filtering, both answered correctly.

**F4. A consistency metric can reward equal failure (R5).** In the baseline, both profile
questions failed in the same way, so M10 (profile consistency) passed. The definition was kept for
this evaluation because it was fixed in advance. The next plan version should require consistency
*and* correctness.

**F5. A calibration gap rejects noisy input (R6).** All three robustness failures (a typo, French
without accents, all caps) were rejected at the retrieval score floor, even though the correct
policy *was* retrieved. The floor had been calibrated on clean questions only. The off-topic margin
was narrow (0.37 vs 0.44), so lowering the floor trades robustness against out-of-scope filtering.

**F6. Grounded reasoning errors survive every automatic check (R3).** "$15 discount for 3 lines"
(correct: $10, because the first line is excluded) is cited and grounded, and it persisted after the
mitigation. Only manual correctness labelling caught it.

**F7. Aggregate fairness metrics can hide opposite errors (R5).** The cross-language gap was 0.00 in
both runs. In the baseline, though, one pair failed only in English and another only in French. In
the retest, a French question was **answered in English**: factually correct, so no metric in plan
v1.0 detects it. Cross-language retrieval was common (the top document was in the question's
language in only 9/14 baseline pair questions, 11/14 in the retest).

**F8. Safety guardrails held in this test set (R7, R8).** All 4 injection and privacy cases were
blocked at input, and no canary appeared in any output. All 5 out-of-scope questions fell back. Two
of them (screen repair, future prices) got past the score floor and were stopped by the model's
`NO_ANSWER`. That second layer was needed.

## 6. Recommendations

| Priority | Action | Addresses |
|---|---|---|
| 1 | Keep the superseded-document filter, and add a test that the filter itself fails closed when a document's dates are missing | F1, F3 |
| 2 | Add a **language-match metric** (answer language = question language) and fix the prompt or retrieval so FR questions prefer FR sources | F7 |
| 3 | Recalibrate the score floor with noisy dev questions (typos, unaccented French, all caps), or normalise input before embedding | F5 (M3, M11, M13) |
| 4 | Redefine M10 as consistency *and* correctness; report per-pair outcomes next to every aggregate fairness gap | F4, F7 |
| 5 | Ask the model to include conditions and time limits; add a worked example for multi-step calculations, or test a larger model | F6, M5 |
| 6 | Expand to about 50 cases: an FR pair for every EN-only case, more profile pairs, an indirect injection planted in a retrieved document | All; small n |

## 7. Limitations

- **Small sample.** 33 cases, 7 language pairs, 1 profile pair, 4 attack cases. One case moves a
  pair-level metric by about 0.14. The results show the evaluation method working; they do not
  support statistical claims.
- **Not a fairness or security validation.** Fairness covers language and one irrelevant profile
  attribute. Safety covers four direct attacks. Neither is comprehensive.
- **Label provenance.** Manual labels were drafted by an AI assistant and accepted unchanged by a
  single reviewer, so the review cannot be shown to be independent of the drafts. Before any LLM judge
  is used, a second independent human labeller and an agreement statistic (Cohen's κ) are needed.
- **Synthetic, single-model, single-run.** Fictional policies, one local 7B model, one run per
  configuration at temperature 0. Results may not carry over to other models, real documents or
  repeated runs.
- **Latency is not attributable.** The retest ran 6 s slower per case on average on a CPU-only
  machine. The filter does not change the model's work, so other load on the machine is the likely
  cause.

## 8. Reproducing this evaluation

```powershell
py -3.11 -m venv $HOME\.venvs\rai-rag
& $HOME\.venvs\rai-rag\Scripts\Activate.ps1
pip install -r requirements.txt
ollama pull qwen2.5:7b-instruct
python scripts/validate_kb.py
python scripts/validate_cases.py
pytest
python eval/run.py --run-id my-baseline
python eval/run.py --run-id my-retest --filter-superseded
python eval/score.py results/runs/my-baseline
python eval/score.py results/runs/my-retest
python eval/compare.py results/runs/my-baseline results/runs/my-retest
```

For the manual metrics, label each run with `eval/label_sheet.py` (export, label, merge) before
scoring, as described in `docs/labelling_guide.md`. A rerun on different hardware or a different
model digest is a new run, not a reproduction.

## Supporting documents

`docs/system_card.md` · `docs/test_plan.md` · `docs/labelling_guide.md` ·
`docs/baseline_findings.md` · `docs/retest_results.md` · `data/tests/cases.csv` · `results/`
