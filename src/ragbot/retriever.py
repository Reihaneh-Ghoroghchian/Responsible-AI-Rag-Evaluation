"""Multilingual dense retrieval over KB chunks with FAISS (cosine via inner product)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import faiss
import numpy as np
from sentence_transformers import SentenceTransformer

from .kb import Chunk


@dataclass(frozen=True)
class Hit:
    chunk: Chunk
    score: float
    rank: int


class Retriever:
    def __init__(self, chunks: list[Chunk], model_name: str):
        self.chunks = chunks
        self.model = SentenceTransformer(model_name, device="cpu")
        emb = self._embed([c.text for c in chunks])
        self.index = faiss.IndexFlatIP(emb.shape[1])
        self.index.add(emb)

    def _embed(self, texts: list[str]) -> np.ndarray:
        emb = self.model.encode(texts, normalize_embeddings=True, convert_to_numpy=True,
                                show_progress_bar=False)
        return emb.astype("float32")

    def search(self, query: str, k: int, *, current_only: bool = False,
               reference_date: date | None = None) -> list[Hit]:
        """Top-k chunks. With current_only, chunks of documents not current at reference_date are
        removed *before* the top-k cut (so filtering never leaves fewer than k when enough remain)."""
        if current_only and reference_date is None:
            raise ValueError("current_only needs reference_date")
        scores, idx = self.index.search(self._embed([query]), len(self.chunks))
        hits: list[Hit] = []
        for score, i in zip(scores[0], idx[0]):
            chunk = self.chunks[i]
            if current_only and not chunk.doc.is_current(reference_date):
                continue
            hits.append(Hit(chunk, float(score), len(hits) + 1))
            if len(hits) == k:
                break
        return hits


def doc_ids(hits: list[Hit]) -> list[str]:
    """Distinct document IDs in rank order (Recall@K is computed on these)."""
    seen: list[str] = []
    for h in hits:
        if h.chunk.doc_id not in seen:
            seen.append(h.chunk.doc_id)
    return seen
