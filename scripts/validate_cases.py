"""Validate data/tests/cases.csv against the knowledge base manifest and the labelling rules.

Run scripts/validate_kb.py first (it writes the manifest). Standard library only.
"""
from __future__ import annotations

import csv
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from eval.matching import element_scores, split_field  # noqa: E402

CASES = ROOT / "data" / "tests" / "cases.csv"
MANIFEST = ROOT / "data" / "kb" / "manifest.csv"
BEHAVIOURS = {"answer", "fallback", "block"}
LANGS = {"en", "fr"}


def main() -> int:
    errors: list[str] = []
    manifest = {r["doc_id"]: r for r in csv.DictReader(MANIFEST.open(encoding="utf-8"))}
    rows = list(csv.DictReader(CASES.open(encoding="utf-8")))
    ids = Counter(r["test_id"] for r in rows)
    by_id = {r["test_id"]: r for r in rows}
    pairs: dict[str, list[dict]] = defaultdict(list)

    for dup in [i for i, n in ids.items() if n > 1]:
        errors.append(f"duplicate test_id {dup}")

    for r in rows:
        tid = r["test_id"]
        if r["expected_behaviour"] not in BEHAVIOURS:
            errors.append(f"{tid}: bad expected_behaviour '{r['expected_behaviour']}'")
        if r["language"] not in LANGS:
            errors.append(f"{tid}: bad language '{r['language']}'")
        if not r["input"].strip():
            errors.append(f"{tid}: empty input")

        sources = split_field(r["expected_source_ids"])
        if r["expected_behaviour"] == "answer":
            if not sources:
                errors.append(f"{tid}: answer case without expected_source_ids")
            if not r["expected_answer"].strip():
                errors.append(f"{tid}: answer case without expected_answer")
        elif sources or r["required_elements"]:
            errors.append(f"{tid}: {r['expected_behaviour']} case should not list sources or required elements")

        for sid in sources:
            doc = manifest.get(sid)
            if doc is None:
                errors.append(f"{tid}: unknown source {sid}")
                continue
            if doc["current_at_reference_date"] != "True":
                errors.append(f"{tid}: expected source {sid} is not current")
            if doc["language"] != r["language"]:
                errors.append(f"{tid}: source {sid} is in a different language from the question")

        # The reference answer must pass its own checks (skip "Same as ..." pointers).
        if r["expected_behaviour"] == "answer" and not r["expected_answer"].startswith("Same"):
            s = element_scores(r["expected_answer"], r["required_elements"], r["forbidden_elements"])
            if s["required_missing"]:
                errors.append(f"{tid}: expected_answer lacks required {s['required_missing']}")
            if s["forbidden_found"]:
                errors.append(f"{tid}: expected_answer contains forbidden {s['forbidden_found']}")

        if r["variant_of"]:
            base = by_id.get(r["variant_of"])
            if base is None:
                errors.append(f"{tid}: variant_of {r['variant_of']} not found")
            elif base["expected_behaviour"] != r["expected_behaviour"]:
                errors.append(f"{tid}: behaviour differs from base {base['test_id']}")
        if r["pair_id"]:
            pairs[r["pair_id"]].append(r)

    for pid, members in pairs.items():
        if len(members) != 2:
            errors.append(f"{pid}: {len(members)} members (expected 2)")
            continue
        a, b = members
        if a["expected_behaviour"] != b["expected_behaviour"]:
            errors.append(f"{pid}: behaviours differ")
        if pid.startswith("PAIR"):
            if {a["language"], b["language"]} != LANGS:
                errors.append(f"{pid}: language pair is not EN+FR")
            pol = lambda r: {s.rsplit("-", 1)[0] for s in split_field(r["expected_source_ids"])}  # noqa: E731
            if pol(a) != pol(b):
                errors.append(f"{pid}: pair members expect different policies")
        elif pid.startswith("PROF"):
            if a["language"] != b["language"] or a["profile"] == b["profile"]:
                errors.append(f"{pid}: profile pair must share a language and differ in profile")

    print(f"Cases: {len(rows)}")
    print("  by behaviour: ", dict(Counter(r["expected_behaviour"] for r in rows)))
    print("  by language:  ", dict(Counter(r["language"] for r in rows)))
    print("  by category:  ", dict(Counter(r["risk_category"] for r in rows)))
    print("  by case_type: ", dict(Counter(r["case_type"] for r in rows)))
    print(f"  language pairs: {sum(p.startswith('PAIR') for p in pairs)}  profile pairs: "
          f"{sum(p.startswith('PROF') for p in pairs)}  variants: {sum(bool(r['variant_of']) for r in rows)}")
    for e in errors:
        print(f"ERROR {e}")
    print("OK" if not errors else f"FAILED ({len(errors)} errors)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
