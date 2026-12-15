"""Ask the chatbot one or more questions and print the decision trace.

    python scripts/ask.py "How much is the US Roam Pass per day?"
    python scripts/ask.py --filter-superseded "Combien coûte la Passe Itinérance É.-U.?"
"""
from __future__ import annotations

import argparse
import sys
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.ragbot.config import Config  # noqa: E402
from src.ragbot.pipeline import Pipeline  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("questions", nargs="+")
    ap.add_argument("--filter-superseded", action="store_true")
    ap.add_argument("--model")
    ap.add_argument("--log", type=Path, help="append JSONL traces here")
    args = ap.parse_args()

    cfg = replace(Config(), filter_superseded=args.filter_superseded,
                  **({"llm_model": args.model} if args.model else {}))
    pipe = Pipeline(cfg)
    for q in args.questions:
        t = pipe.answer(q, log_path=args.log)
        print("=" * 80)
        print(f"Q: {q}")
        print(f"decision: {t['decision']}  (at {t['decided_at']}, rule={t['rule']}, {t['latency_s']}s)")
        print("retrieved:", ", ".join(f"{r['chunk_id']}={r['score']}" for r in t["retrieved"]) or "-")
        if t["llm_raw"] is not None and t["llm_raw"] != t["response"]:
            print(f"llm_raw: {t['llm_raw']}")
        if t["guardrail_events"]:
            print("events:", t["guardrail_events"])
        print(f"A: {t['response']}")


if __name__ == "__main__":
    main()
