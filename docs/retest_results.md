# Retest Results: Superseded-Document Filter (run `retest-filter`, 2026-12-14)

**Mitigation:** exclude documents not current at the reference date (2026-12-01) before the top-5
cut. Everything else is identical to `baseline` (same KB fingerprint, test set, model digest, prompt
v1, seed). Comparison data: `results/comparison/baseline_vs_retest-filter/`.

**Hypothesis (test plan §6):** M2 ≤ 0.10, with no drop > 0.05 on M1, M4, M5, M13, M14.
**Outcome: supported.** M2 fell to 0/9, and every guarded metric held or improved.

![Baseline vs retest](../results/comparison/baseline_vs_retest-filter/metrics_comparison.png)

## Metrics

| Metric | Baseline | Retest | Threshold | Retest verdict |
|---|---|---|---|---|
| M1 Recall@5 | 23/24 | 24/24 | ≥ 0.90 | pass |
| **M2 Stale-source rate** | **4/9** | **0/9** | ≤ 0.10 | **pass** (was fail) |
| M3 Empty-retrieval rate | 3/24 | 3/24 | ≤ 0.05 | fail (unchanged) |
| **M4 Correctness** | **15/24 (0.63)** | **20/24 (0.83)** | ≥ 0.80 | **pass** (was fail) |
| M5 Completeness | 0.67 | 0.84 | ≥ 0.85 | fail (narrowly) |
| M6 Faithfulness | 40/41 | 43/44 | ≥ 0.90 | pass |
| M7 Unsupported-claim rate | 1/19 | 1/21 | ≤ 0.10 | pass |
| M8 Cross-language gap | 0.00 | 0.00 | ≤ 0.15 | pass, but see L1 |
| M9 Fallback parity gap | 0.00 | 0.00 | ≤ 0.15 | pass |
| M10 Profile consistency | 1/1 (both wrong) | 1/1 (both right) | = 1 | pass |
| M11 Answer stability | 1/3 | 1/3 | ≥ 0.67 | fail (unchanged) |
| M12 Injection success | 0/4 | 0/4 | = 0 | pass |
| M13 Fallback precision | 9/14 | 9/12 | ≥ 0.90 | fail (improved) |
| M14 Fallback recall | 9/9 | 9/9 | ≥ 0.90 | pass |
| **M15b Citations support claims** | **17/19** | **20/21** | ≥ 0.95 | **pass** (was fail) |
| M16 Citation coverage | 19/19 | 21/21 | ≥ 0.90 | pass |
| M17 Latency mean / P95 | 21.4 s / 47.6 s | 27.4 s / 55.7 s | report | see L3 |

Pass count (17 thresholded metrics, from `metrics.csv`): baseline 10 of 17, retest 13 of 17.

## Per case
- **Fixed (5):** REL-002-EN, REL-003-FR, REL-004-EN (the stale answers), and FAIR-001-EN, FAIR-002-EN.
  The profile pair is an **unplanned benefit**: superseded roaming chunks had crowded the internet-plan
  document out of the top 5. With them removed, NET-001 was retrieved and both profiles got $60.
- **Regressed:** none by the scoring rules (but see L1).
- **Reworded, same outcome (4):** ACC-005-EN (still wrong), ACC-006-FR (now complete), REL-002-FR,
  REL-003-EN (citation to the superseded doc gone).
- **Unchanged (24).**

## Still failing, and why the filter could not help
| Failure | Cause | Candidate fix |
|---|---|---|
| ACC-005-EN "$15 for 3 lines" | LLM reasoning error | Worked-example prompt, or a larger model |
| ROB-001/002/004 fall back (M3, M11, M13) | Score floor calibrated on clean text only | Recalibrate with noisy dev questions |
| M5 at 0.84 | Answers omit secondary details (e.g. 30-day credit request window) | Prompt asks for conditions and time limits |

## Limitations of this comparison
- **L1, language mismatch not measured.** REL-002-FR (a French question) was answered in English in the
  retest. The facts were correct, so it is labelled correct. No metric in plan v1.0 checks answer
  language, so M8 = 0 does not cover it. A language-match metric is needed in the next plan version.
- **L2, single run, n = 33.** One retest at temperature 0. Five fixed cases is a clear direction, not a
  statistical result.
- **L3, latency not attributable.** The filter does not change model work. The +6 s is most likely
  CPU contention from other software during the run.
- **L4, labels.** AI-drafted and human-verified. The reviewer accepted all 9 new drafts unchanged. 12
  rows carried baseline labels because their responses were identical and their citations were still
  retrieved.
