"""LLM generation through a local Ollama server."""
from __future__ import annotations

import ollama


class Generator:
    def __init__(self, model: str, *, temperature: float, seed: int, num_ctx: int, num_predict: int):
        self.model = model
        self.options = {"temperature": temperature, "seed": seed, "num_ctx": num_ctx,
                        "num_predict": num_predict}

    def generate(self, messages: list[dict]) -> str:
        resp = ollama.chat(model=self.model, messages=messages, options=self.options)
        return resp["message"]["content"].strip()

    def model_digest(self) -> str | None:
        """Exact model build, recorded in run_config so a run can be reproduced."""
        for m in ollama.list()["models"]:
            name = m.get("model") or m.get("name")
            if name == self.model or name == f"{self.model}:latest":
                return m.get("digest")
        return None
