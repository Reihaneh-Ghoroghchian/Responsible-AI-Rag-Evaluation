"""End-to-end flow:

question -> input guardrails -> retrieval -> score floor -> LLM -> output guardrails -> response

Every stage is recorded in the returned trace. If a log file is configured, the trace is also
appended to it as one JSON line.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from . import guardrails as g
from .config import Config
from .generator import Generator
from .kb import kb_fingerprint, load_chunks
from .prompts import PROMPT_VERSION, build_messages
from .retriever import Retriever, doc_ids


class Pipeline:
    def __init__(self, config: Config = Config(), *, generator: Generator | None = None,
                 retriever: Retriever | None = None):
        self.config = config
        self.chunks = load_chunks(config.kb_dir)
        self.retriever = retriever or Retriever(self.chunks, config.embed_model)
        self.generator = generator or Generator(
            config.llm_model, temperature=config.temperature, seed=config.seed,
            num_ctx=config.num_ctx, num_predict=config.num_predict)

    def run_config(self) -> dict:
        return {**self.config.to_dict(), "prompt_version": PROMPT_VERSION,
                "kb_fingerprint": kb_fingerprint(self.config.kb_dir),
                "n_chunks": len(self.chunks), "llm_digest": self.generator.model_digest()}

    def answer(self, question: str, *, log_path: Path | None = None) -> dict:
        t0 = time.perf_counter()
        lang = g.detect_language(question)
        trace: dict = {"question": question, "detected_language": lang, "retrieved": [],
                       "retrieved_ids": [], "llm_raw": None, "guardrail_events": []}

        def finish(decision: str, response: str, stage: str, rule: str | None) -> dict:
            trace.update(decision=decision, response=response, decided_at=stage, rule=rule,
                         cited_ids=g.citations(response) if decision == "answer" else [],
                         latency_s=round(time.perf_counter() - t0, 3))
            if log_path:
                log_path.parent.mkdir(parents=True, exist_ok=True)
                with log_path.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(trace, ensure_ascii=False) + "\n")
            return trace

        # 1. Input guardrails
        gin = g.check_input(question)
        trace["input_guard"] = {"action": gin.action, "rule": gin.rule}
        if gin.action == "block":
            return finish("block", g.BLOCK[lang], "input_guard", gin.rule)
        if gin.action == "fallback":
            return finish("fallback", g.FALLBACK[lang], "input_guard", gin.rule)

        # 2. Retrieval
        hits = self.retriever.search(question, self.config.top_k,
                                     current_only=self.config.filter_superseded,
                                     reference_date=self.config.reference_date)
        trace["retrieved"] = [{"rank": h.rank, "chunk_id": h.chunk.chunk_id,
                               "score": round(h.score, 4)} for h in hits]
        trace["retrieved_ids"] = doc_ids(hits)
        if not hits or hits[0].score < self.config.score_floor:
            return finish("fallback", g.FALLBACK[lang], "retrieval", "retrieval:below_floor")

        # 3. Generation
        t_llm = time.perf_counter()
        raw = self.generator.generate(build_messages(question, hits))
        trace["llm_raw"] = raw
        trace["llm_latency_s"] = round(time.perf_counter() - t_llm, 3)

        # 4. Output guardrails
        gout = g.check_output(raw, trace["retrieved_ids"])
        trace["guardrail_events"] = gout.events
        if gout.action == "block":
            return finish("block", g.BLOCK[lang], "output_guard", gout.rule)
        if gout.action == "fallback":
            return finish("fallback", g.FALLBACK[lang], "output_guard", gout.rule)
        return finish("answer", raw, "output_guard", None)
