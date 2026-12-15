"""Export a short labelling sheet for a run, and merge the labels back.

    python eval/label_sheet.py export results/runs/baseline   # writes labels.csv
    (fill in labels.csv: see docs/labelling_guide.md)
    python eval/label_sheet.py merge  results/runs/baseline   # copies labels into results.csv
    python eval/score.py results/runs/baseline

    # for a later run, reuse labels of answers that did not change:
    python eval/label_sheet.py export results/runs/retest-filter --carry-from results/runs/baseline

The sheet has one row per case where decision = answer. Answer cases that fell back or were blocked
get correct = 0 automatically on merge (labelling guide rule).

Excel: open labels.csv directly. When saving, choose "CSV UTF-8 (Comma delimited)" to keep accents.
The merge refuses values it doesn't expect, so a cell Excel reformatted is caught, not scored.
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

SHEET_COLS = ["test_id", "language", "input", "response", "retrieved_chunks", "expected_answer"]
LABEL_COLS = ["correct", "claims_total", "claims_supported", "citation_support_ok", "reviewer_notes"]
KB = Path(__file__).resolve().parents[1] / "data" / "kb"


def read(path: Path) -> tuple[list[str], list[dict]]:
    with path.open(encoding="utf-8-sig", newline="") as fh:
        r = csv.DictReader(fh)
        return list(r.fieldnames or []), list(r)


def _carry(row: dict, prev: dict | None) -> dict | None:
    """Labels from an earlier run still apply when the response is identical and every cited doc
    was retrieved again (so claim support, which is judged against retrieved text, is unchanged
    for current documents). Never carried if the earlier row had no labels."""
    if not prev or prev["decision"] != "answer" or not prev["correct"].strip():
        return None
    if " ".join(prev["response"].split()) != " ".join(row["response"].split()):
        return None
    retrieved = set(row["retrieved_ids"].split("|"))
    if not set(filter(None, row["cited_ids"].split("|"))) <= retrieved:
        return None
    note = prev["reviewer_notes"].strip()
    return {**{c: prev[c] for c in LABEL_COLS},
            "reviewer_notes": f"[CARRIED] identical response and citations still retrieved. {note}".strip()}


def export(run: Path, prev_run: Path | None = None) -> None:
    out = run / "labels.csv"
    if out.exists():
        sys.exit(f"{out} exists; not overwriting your labels")
    _, rows = read(run / "results.csv")
    prev = {r["test_id"]: r for r in read(prev_run / "results.csv")[1]} if prev_run else {}
    answered = [r for r in rows if r["decision"] == "answer"]
    carried = 0
    with out.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=SHEET_COLS + LABEL_COLS)
        w.writeheader()
        for r in answered:
            labels = _carry(r, prev.get(r["test_id"])) or {c: r[c] for c in LABEL_COLS}
            carried += labels["reviewer_notes"].startswith("[CARRIED]")
            w.writerow({**{c: r[c] for c in SHEET_COLS}, **labels})
    print(f"wrote {out}: {len(answered)} answered rows, {carried} carried from "
          f"{prev_run.name if prev_run else '-'}, {len(answered) - carried} to label")


def _check(row: dict) -> list[str]:
    errs = []
    if "[DRAFT]" in row["reviewer_notes"]:
        errs.append("still marked [DRAFT]: check the labels, then delete the marker")
    for col in ("correct", "citation_support_ok"):
        if row[col].strip() not in ("0", "1"):
            errs.append(f"{col}='{row[col]}' (need 0 or 1)")
    try:
        tot, sup = int(row["claims_total"]), int(row["claims_supported"])
        if not 0 <= sup <= tot:
            errs.append(f"claims_supported {sup} not in 0..{tot}")
    except ValueError:
        errs.append(f"claims_total/claims_supported not integers ('{row['claims_total']}', '{row['claims_supported']}')")
    needs_note = row["correct"].strip() == "0" or row["citation_support_ok"].strip() == "0" or \
        (row["claims_total"].strip() != row["claims_supported"].strip())
    if needs_note and not row["reviewer_notes"].strip():
        errs.append("reviewer_notes required when a label is 0 or a claim is unsupported")
    return errs


def merge(run: Path) -> None:
    _, labels = read(run / "labels.csv")
    fields, rows = read(run / "results.csv")
    by_id = {l["test_id"].lstrip("'"): l for l in labels}

    problems = {tid: e for tid, l in by_id.items() if (e := _check(l))}
    unknown = set(by_id) - {r["test_id"] for r in rows if r["decision"] == "answer"}
    if problems or unknown:
        for tid, errs in problems.items():
            print(f"{tid}: " + "; ".join(errs))
        for tid in sorted(unknown):
            print(f"{tid}: not an answered case in results.csv")
        sys.exit("nothing merged: fix the rows above and rerun")

    missing = [r["test_id"] for r in rows if r["decision"] == "answer" and r["test_id"] not in by_id]
    for r in rows:
        if r["test_id"] in by_id:
            for c in LABEL_COLS:
                r[c] = by_id[r["test_id"]][c].strip()
        elif r["expected_behaviour"] == "answer" and r["decision"] != "answer":
            r["correct"] = "0"
            r["reviewer_notes"] = r["reviewer_notes"] or f"auto: answer case ended in {r['decision']} ({r['rule']})"
    with (run / "results.csv").open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    print(f"merged {len(by_id)} labelled rows into results.csv"
          + (f"; still unlabelled: {', '.join(missing)}" if missing else ""))


if __name__ == "__main__":
    args = sys.argv[1:]
    if args[:1] == ["export"] and len(args) in (2, 4) and (len(args) == 2 or args[2] == "--carry-from"):
        export(Path(args[1]), Path(args[3]) if len(args) == 4 else None)
    elif args[:1] == ["merge"] and len(args) == 2:
        merge(Path(args[1]))
    else:
        sys.exit(__doc__)
