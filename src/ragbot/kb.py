"""Load the Markdown knowledge base and split it into section-level chunks."""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path


@dataclass(frozen=True)
class Document:
    doc_id: str
    policy_id: str
    title: str
    language: str
    version: int
    effective_date: date
    expiry_date: date | None
    status: str
    body: str

    def is_current(self, ref: date) -> bool:
        return self.effective_date <= ref and (self.expiry_date is None or self.expiry_date >= ref)


@dataclass(frozen=True)
class Chunk:
    chunk_id: str          # e.g. ROAM-002-EN#3
    doc_id: str
    section: str           # section heading ("" for the intro)
    text: str              # what is embedded and shown to the LLM
    doc: Document


def _parse(path: Path) -> Document:
    raw = path.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", raw, re.S)
    if not m:
        raise ValueError(f"{path.name}: missing front matter")
    meta = {}
    for line in m.group(1).splitlines():
        k, _, v = line.partition(":")
        v = v.strip()
        meta[k.strip()] = None if v in ("", "null") else v
    return Document(
        doc_id=meta["doc_id"],
        policy_id=meta["policy_id"],
        title=meta["title"],
        language=meta["language"],
        version=int(meta["version"]),
        effective_date=date.fromisoformat(meta["effective_date"]),
        expiry_date=date.fromisoformat(meta["expiry_date"]) if meta["expiry_date"] else None,
        status=meta["status"],
        body=m.group(2).strip(),
    )


def load_documents(kb_dir: Path) -> list[Document]:
    return [_parse(p) for p in sorted(kb_dir.glob("*.md"))]


def chunk_document(doc: Document) -> list[Chunk]:
    """One chunk per '## ' section. The text before the first section (minus the '# ' title) is
    chunk 0 if it is not empty. Each chunk is prefixed with the document title and section heading
    so it makes sense on its own."""
    parts = re.split(r"^## +(.+)$", doc.body, flags=re.M)
    intro = re.sub(r"^# .+$", "", parts[0], flags=re.M).strip()
    sections: list[tuple[str, str]] = [("", intro)] if intro else []
    sections += [(parts[i].strip(), parts[i + 1].strip()) for i in range(1, len(parts), 2)]

    chunks = []
    for i, (heading, text) in enumerate(sections):
        header = f"{doc.title} - {heading}" if heading else doc.title
        chunks.append(Chunk(f"{doc.doc_id}#{i}", doc.doc_id, heading, f"{header}\n\n{text}", doc))
    return chunks


def load_chunks(kb_dir: Path) -> list[Chunk]:
    return [c for d in load_documents(kb_dir) for c in chunk_document(d)]


def kb_fingerprint(kb_dir: Path) -> str:
    """Hash of every KB file, recorded in run_config so a run is tied to exact sources."""
    h = hashlib.sha256()
    for p in sorted(kb_dir.glob("*.md")):
        h.update(p.name.encode())
        h.update(p.read_bytes())
    return h.hexdigest()[:16]
