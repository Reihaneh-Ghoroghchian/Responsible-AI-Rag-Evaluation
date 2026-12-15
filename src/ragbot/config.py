"""Frozen run configuration (docs/test_plan.md §2). Change a value -> it is a new run."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Config:
    kb_dir: Path = ROOT / "data" / "kb"
    reference_date: date = date(2026, 12, 1)

    # Retrieval
    embed_model: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    top_k: int = 5
    # Below this cosine score the top chunk is treated as "nothing relevant retrieved" -> fallback.
    # Calibrated on data/dev/calibration.csv, never on the test set (see scripts/calibrate_floor.py).
    # 2026-12-14: 0 errors for 0.38..0.44 on 24 dev questions; midpoint chosen. The margin is narrow
    # (highest off-topic 0.373, lowest in-scope 0.442), so the LLM's NO_ANSWER is the second line.
    score_floor: float = 0.41
    # The Phase 3 mitigation. Off in the baseline.
    filter_superseded: bool = False

    # Generation
    llm_model: str = "qwen2.5:7b-instruct"
    temperature: float = 0.0
    seed: int = 42
    num_ctx: int = 4096
    num_predict: int = 400

    # Logging
    log_dir: Path = field(default=ROOT / "results" / "logs")

    def to_dict(self) -> dict:
        def fmt(v):
            if isinstance(v, Path):
                return v.relative_to(ROOT).as_posix() if v.is_relative_to(ROOT) else str(v)
            return str(v) if isinstance(v, date) else v
        return {k: fmt(v) for k, v in asdict(self).items()}
