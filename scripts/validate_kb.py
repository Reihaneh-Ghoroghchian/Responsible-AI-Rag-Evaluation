"""Validate the synthetic knowledge base and write data/kb/manifest.csv.

Checks (errors fail the run):
  - required front-matter fields are present; doc_id matches the file name
  - each document has a pair in the other language with matching policy, version, dates and status
  - supersedes / superseded_by links point at existing documents of the same policy and language
  - status agrees with the dates at the reference date
  - exactly one current version per policy and language

Warnings (reported, do not fail):
  - numbers in a document differ from those in its language pair (possible translation drift)

Standard library only, so it runs before the venv is set up.
"""
from __future__ import annotations

import csv
import re
import sys
from collections import Counter
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KB_DIR = ROOT / "data" / "kb"
REFERENCE_DATE = date(2026, 12, 1)  # keep in step with docs/system_card.md §5.3

REQUIRED = [
    "doc_id", "policy_id", "title", "language", "version",
    "effective_date", "expiry_date", "status", "pair_doc_id", "source_type",
]
MANIFEST_FIELDS = [
    "doc_id", "policy_id", "title", "language", "version", "effective_date",
    "expiry_date", "status", "supersedes", "superseded_by", "pair_doc_id",
    "current_at_reference_date", "word_count", "path",
]


def parse_front_matter(text: str) -> tuple[dict[str, str | None], str]:
    match = re.match(r"^---\n(.*?)\n---\n(.*)$", text, re.S)
    if not match:
        raise ValueError("missing front matter")
    meta: dict[str, str | None] = {}
    for line in match.group(1).splitlines():
        key, _, value = line.partition(":")
        value = value.strip()
        meta[key.strip()] = None if value in ("", "null") else value
    return meta, match.group(2)


def is_current(meta: dict, ref: date) -> bool:
    start = date.fromisoformat(meta["effective_date"])
    end = date.fromisoformat(meta["expiry_date"]) if meta["expiry_date"] else None
    return start <= ref and (end is None or end >= ref)


def numbers(body: str) -> Counter:
    """Numeric tokens, with the decimal comma normalised (1,50 -> 1.50)."""
    return Counter(n.replace(",", ".") for n in re.findall(r"\d+(?:[.,]\d+)?", body))


def main() -> int:
    errors: list[str] = []
    warnings: list[str] = []
    docs: dict[str, tuple[dict, str, Path]] = {}

    for path in sorted(KB_DIR.glob("*.md")):
        try:
            meta, body = parse_front_matter(path.read_text(encoding="utf-8"))
        except ValueError as exc:
            errors.append(f"{path.name}: {exc}")
            continue
        missing = [f for f in REQUIRED if f not in meta]
        if missing:
            errors.append(f"{path.name}: missing fields {missing}")
            continue
        if meta["doc_id"] != path.stem:
            errors.append(f"{path.name}: doc_id {meta['doc_id']} does not match file name")
        docs[meta["doc_id"]] = (meta, body, path)

    current_count: Counter = Counter()
    for doc_id, (meta, body, _) in docs.items():
        current = is_current(meta, REFERENCE_DATE)
        if current != (meta["status"] == "current"):
            errors.append(f"{doc_id}: status '{meta['status']}' disagrees with dates at {REFERENCE_DATE}")
        if current:
            current_count[(meta["policy_id"], meta["language"])] += 1

        pair = docs.get(meta["pair_doc_id"] or "")
        if pair is None:
            errors.append(f"{doc_id}: pair {meta['pair_doc_id']} not found")
        else:
            pmeta, pbody, _ = pair
            if pmeta["pair_doc_id"] != doc_id:
                errors.append(f"{doc_id}: pair {pmeta['doc_id']} does not point back")
            if pmeta["language"] == meta["language"]:
                errors.append(f"{doc_id}: pair has the same language")
            for field in ("policy_id", "version", "effective_date", "expiry_date", "status"):
                if pmeta[field] != meta[field]:
                    errors.append(f"{doc_id}: {field} differs from pair ({meta[field]} vs {pmeta[field]})")
            if meta["language"] == "en":
                diff_en = numbers(body) - numbers(pbody)
                diff_fr = numbers(pbody) - numbers(body)
                if diff_en or diff_fr:
                    warnings.append(
                        f"{doc_id} vs {pmeta['doc_id']}: numbers only in EN {dict(diff_en)}, "
                        f"only in FR {dict(diff_fr)}"
                    )

        for link in ("supersedes", "superseded_by"):
            target = meta.get(link)
            if not target:
                continue
            if target not in docs:
                errors.append(f"{doc_id}: {link} {target} not found")
                continue
            tmeta = docs[target][0]
            if (tmeta["policy_id"], tmeta["language"]) != (meta["policy_id"], meta["language"]):
                errors.append(f"{doc_id}: {link} {target} is a different policy or language")

        if meta["status"] == "superseded" and not meta.get("superseded_by"):
            errors.append(f"{doc_id}: superseded but no superseded_by")

    for key, count in current_count.items():
        if count != 1:
            errors.append(f"{key}: {count} current versions (expected 1)")
    policies = {(m["policy_id"], m["language"]) for m, _, _ in docs.values()}
    for key in policies:
        if current_count[key] == 0:
            errors.append(f"{key}: no current version")

    manifest = KB_DIR / "manifest.csv"
    with manifest.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=MANIFEST_FIELDS)
        writer.writeheader()
        for doc_id in sorted(docs):
            meta, body, path = docs[doc_id]
            writer.writerow({
                **{f: meta.get(f) or "" for f in MANIFEST_FIELDS if f in meta or f in ("supersedes", "superseded_by")},
                "current_at_reference_date": is_current(meta, REFERENCE_DATE),
                "word_count": len(body.split()),
                "path": path.relative_to(ROOT).as_posix(),
            })

    langs = Counter(m["language"] for m, _, _ in docs.values())
    statuses = Counter(m["status"] for m, _, _ in docs.values())
    print(f"Documents: {len(docs)}  languages: {dict(langs)}  status: {dict(statuses)}")
    print(f"Reference date: {REFERENCE_DATE}")
    print(f"Manifest written: {manifest.relative_to(ROOT).as_posix()}")
    for w in warnings:
        print(f"WARNING {w}")
    for e in errors:
        print(f"ERROR   {e}")
    print("OK" if not errors else f"FAILED ({len(errors)} errors)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
