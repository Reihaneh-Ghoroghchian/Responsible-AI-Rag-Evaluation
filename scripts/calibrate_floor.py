"""Choose the retrieval score floor from data/dev/calibration.csv (NOT the test set).

For each question, take the top-1 cosine score. A good floor sits between off-topic and
in-scope scores. Prints both distributions and the floor that misclassifies the fewest
calibration questions. When several floors tie, it picks the one in the middle of the gap.
In-scope questions that the floor would reject count double: wrongly refusing a valid question is
worse here than letting an off-topic one through to the LLM, which can still return NO_ANSWER.
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.ragbot.config import Config  # noqa: E402
from src.ragbot.kb import load_chunks  # noqa: E402
from src.ragbot.retriever import Retriever  # noqa: E402


def main() -> None:
    cfg = Config()
    rows = list(csv.DictReader((ROOT / "data" / "dev" / "calibration.csv").open(encoding="utf-8")))
    retriever = Retriever(load_chunks(cfg.kb_dir), cfg.embed_model)
    scored = []
    for r in rows:
        top = retriever.search(r["question"], 1)[0]
        scored.append((top.score, int(r["in_scope"]), r["language"], r["question"], top.chunk.chunk_id))

    for label, flag in (("IN SCOPE", 1), ("OFF TOPIC", 0)):
        print(f"\n{label}")
        for s, _, lang, q, cid in sorted((x for x in scored if x[1] == flag), reverse=True):
            print(f"  {s:.3f}  {lang}  {q[:60]:<60} -> {cid}")

    candidates = [round(x / 100, 2) for x in range(5, 80)]
    def cost(t):
        return sum(2 for s, y, *_ in scored if y == 1 and s < t) + sum(1 for s, y, *_ in scored if y == 0 and s >= t)
    best = min(cost(t) for t in candidates)
    tied = [t for t in candidates if cost(t) == best]
    floor = tied[len(tied) // 2]
    print(f"\nlowest weighted error {best} for floors {tied[0]}..{tied[-1]}; suggested floor: {floor}")
    print(f"current Config.score_floor: {cfg.score_floor}")


if __name__ == "__main__":
    main()
