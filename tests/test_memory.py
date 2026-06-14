"""Tests for the hybrid memory store."""

from pathlib import Path

from nostos.services.memory import MemoryStore


def _store(tmp_path: Path) -> MemoryStore:
    return MemoryStore(tmp_path / "mem.json")


def test_remember_and_list(tmp_path):
    store = _store(tmp_path)
    store.remember("The harbor is calm at dawn", tags=["sea"])
    items = store.all()
    assert len(items) == 1
    assert items[0].tags == ["sea"]


def test_recall_ranks_relevant_first(tmp_path):
    store = _store(tmp_path)
    store.remember("Python is my primary scripting language")
    store.remember("I sail a small wooden boat on weekends")
    store.remember("TypeScript is used for the web frontend")

    hits = store.recall("which programming language for scripts", top_k=2)
    assert hits
    assert "Python" in hits[0].text


def test_recall_empty_store(tmp_path):
    assert _store(tmp_path).recall("anything") == []


def test_forget(tmp_path):
    store = _store(tmp_path)
    item = store.remember("ephemeral fact")
    assert store.forget(item.id) is True
    assert store.forget("nonexistent") is False
    assert store.all() == []


def test_persistence_across_instances(tmp_path):
    path = tmp_path / "mem.json"
    MemoryStore(path).remember("durable across reloads")
    reopened = MemoryStore(path)
    assert len(reopened.all()) == 1


def test_export_import_roundtrip(tmp_path):
    src = _store(tmp_path / "a")
    src.remember("fact one")
    src.remember("fact two")
    exported = src.export()

    dst = _store(tmp_path / "b")
    added = dst.import_items(exported)
    assert added == 2
    # idempotent: importing again adds nothing
    assert dst.import_items(exported) == 0
