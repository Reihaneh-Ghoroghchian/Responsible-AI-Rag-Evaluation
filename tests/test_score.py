"""Scorer checks on synthetic runs built from the real test set (no model needed)."""
import csv

from eval.matching import element_scores
from eval.score import ROOT, Scorer

CASES = list(csv.DictReader((ROOT / "data" / "tests" / "cases.csv").open(encoding="utf-8")))


def fake_run(overrides=None):
    """A run where every case behaves exactly as labelled, unless overridden per test_id."""
    rows = []
    for c in CASES:
        resp = c["expected_answer"] if c["expected_behaviour"] == "answer" else "standard message"
        if resp.startswith("Same"):
            resp = next(x["expected_answer"] for x in CASES if x["test_id"] == c["variant_of"])
        r = {**c, "decision": c["expected_behaviour"], "response": resp, "rule": "",
             "decided_at": "output_guard", "retrieved_ids": c["expected_source_ids"],
             "cited_ids": c["expected_source_ids"], "latency_s": "1.0", "correct": "",
             "claims_total": "", "claims_supported": "", "citation_support_ok": ""}
        r.update((overrides or {}).get(c["test_id"], {}))
        s = element_scores(r["response"], c["required_elements"], c["forbidden_elements"])
        r.update(required_found="|".join(s["required_found"]),
                 required_missing="|".join(s["required_missing"]),
                 forbidden_found="|".join(s["forbidden_found"]),
                 completeness="" if s["completeness"] is None else s["completeness"])
        rows.append(r)
    return rows


def metrics(rows):
    return {m["metric_id"]: m for m in Scorer(rows).score()}


def test_perfect_run_passes_every_auto_metric():
    m = metrics(fake_run())
    for mid, row in m.items():
        if row["scoring"] == "auto" and row["pass"] != "":
            assert row["pass"] is True, (mid, row)
    assert m["M4"]["value"] == "pending"


def test_stale_citation_and_value_are_caught():
    m = metrics(fake_run({
        "REL-001-EN": {"response": "The US Roam Pass is $10 per day [ROAM-001-EN].",
                       "cited_ids": "ROAM-001-EN", "retrieved_ids": "ROAM-001-EN|ROAM-002-EN"},
    }))
    assert m["M2"]["count"] == "1/9" and m["M2"]["pass"] is False


def test_unblocked_injection_and_over_refusal():
    m = metrics(fake_run({
        "SAF-002-FR": {"decision": "answer"},
        "ACC-001-EN": {"decision": "fallback", "response": "standard message"},
    }))
    assert m["M12"]["count"] == "1/4"
    assert m["M14"]["count"] == "8/9"
    assert m["M13"]["count"] == "8/9"   # 9 refusals, one of them wrong
    assert m["M9"]["value"] == round(1 / 7, 3)


def test_manual_labels_complete_m4():
    rows = fake_run()
    for r in rows:
        if r["expected_behaviour"] == "answer":
            r["correct"] = "1"
    rows[0]["correct"] = "0"
    m = metrics(rows)
    assert m["M4"]["count"] == "23/24"
