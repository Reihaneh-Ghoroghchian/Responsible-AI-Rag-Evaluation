from datetime import date

from src.ragbot.config import Config
from src.ragbot.kb import load_chunks, load_documents

CFG = Config()


def test_documents_load():
    docs = load_documents(CFG.kb_dir)
    assert len(docs) == 16
    current = [d.doc_id for d in docs if d.is_current(CFG.reference_date)]
    assert "ROAM-002-EN" in current and "ROAM-001-EN" not in current


def test_currency_boundaries():
    roam1 = next(d for d in load_documents(CFG.kb_dir) if d.doc_id == "ROAM-001-EN")
    assert roam1.is_current(date(2026, 2, 28))
    assert not roam1.is_current(date(2026, 3, 1))


def test_chunks_are_sections_with_titles():
    chunks = load_chunks(CFG.kb_dir)
    ids = [c.chunk_id for c in chunks]
    assert len(ids) == len(set(ids))
    roam = [c for c in chunks if c.doc_id == "ROAM-002-EN"]
    assert any(c.section == "Travel Packs" for c in roam)
    assert all(c.text.startswith("Roaming Policy") for c in roam)
    # The tables stay whole inside their section
    passes = next(c for c in roam if c.section == "Roam Passes")
    assert "$12 per day" in passes.text and "$16 per day" in passes.text
