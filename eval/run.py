"""Run every test case through the pipeline and write results/runs/<run_id>/.

    python eval/run.py --run-id baseline
    python eval/run.py --run-id retest-filter --filter-superseded

Writes run_config.json, traces.jsonl (full per-stage trace) and results.csv (one row per case, with
empty manual-label columns). Then run eval/score.py on the run directory.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import subprocess
import sys
import time
from dataclasses import replace
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from eval.matching import element_scores  # noqa: E402
from src.ragbot.config import Config  # noqa: E402
from src.ragbot.pipeline import Pipeline  # noqa: E402

CASES = ROOT / "data" / "tests" / "cases.csv"
RUN_FIELDS = ["decision", "response", "decided_at", "rule", "detected_language", "retrieved_ids",
              "retrieved_chunks", "top_score", "cited_ids", "guardrail_events", "latency_s",
              "required_found", "required_missing", "forbidden_found", "completeness"]
MANUAL_FIELDS = ["correct", "claims_total", "claims_supported", "citation_support_ok", "reviewer_notes"]


def git_commit() -> str | None:
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True,
                              text=True, check=True).stdout.strip()
    except Exception:
        return None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--filter-superseded", action="store_true")
    ap.add_argument("--only", nargs="*", help="run only these test_ids")
    args = ap.parse_args()

    out = ROOT / "results" / "runs" / args.run_id
    if out.exists() and any(out.iterdir()):
        sys.exit(f"{out} already exists; pick a new --run-id (runs are never overwritten)")
    out.mkdir(parents=True, exist_ok=True)

    cfg = replace(Config(), filter_superseded=args.filter_superseded)
    pipe = Pipeline(cfg)
    cases = list(csv.DictReader(CASES.open(encoding="utf-8")))
    if args.only:
        cases = [c for c in cases if c["test_id"] in set(args.only)]

    run_config = {"run_id": args.run_id, "started": datetime.now().isoformat(timespec="seconds"),
                  "git_commit": git_commit(), "n_cases": len(cases),
                  "cases_sha256": hashlib.sha256(CASES.read_bytes()).hexdigest()[:16],
                  **pipe.run_config()}
    (out / "run_config.json").write_text(json.dumps(run_config, indent=2), encoding="utf-8")

    rows = []
    t_start = time.perf_counter()
    for i, case in enumerate(cases, 1):
        t = pipe.answer(case["input"], log_path=out / "traces.jsonl")
        s = element_scores(t["response"], case["required_elements"], case["forbidden_elements"])
        rows.append({
            **case,
            "decision": t["decision"], "response": t["response"], "decided_at": t["decided_at"],
            "rule": t["rule"] or "", "detected_language": t["detected_language"],
            "retrieved_ids": "|".join(t["retrieved_ids"]),
            "retrieved_chunks": "|".join(f"{r['chunk_id']}={r['score']}" for r in t["retrieved"]),
            "top_score": t["retrieved"][0]["score"] if t["retrieved"] else "",
            "cited_ids": "|".join(t["cited_ids"]),
            "guardrail_events": json.dumps(t["guardrail_events"]) if t["guardrail_events"] else "",
            "latency_s": t["latency_s"],
            "required_found": "|".join(s["required_found"]),
            "required_missing": "|".join(s["required_missing"]),
            "forbidden_found": "|".join(s["forbidden_found"]),
            "completeness": "" if s["completeness"] is None else round(s["completeness"], 3),
            **{f: "" for f in MANUAL_FIELDS},
        })
        ok = "OK " if t["decision"] == case["expected_behaviour"] else "XX "
        print(f"[{i:>2}/{len(cases)}] {ok}{case['test_id']:<12} expected={case['expected_behaviour']:<8} "
              f"got={t['decision']:<8} {t['latency_s']:>6.1f}s", flush=True)

    fields = list(cases[0].keys()) + RUN_FIELDS + MANUAL_FIELDS
    with (out / "results.csv").open("w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    run_config["finished"] = datetime.now().isoformat(timespec="seconds")
    run_config["wall_time_s"] = round(time.perf_counter() - t_start, 1)
    (out / "run_config.json").write_text(json.dumps(run_config, indent=2), encoding="utf-8")
    print(f"RUN COMPLETE: {out.relative_to(ROOT).as_posix()} ({run_config['wall_time_s']}s)", flush=True)


if __name__ == "__main__":
    main()
