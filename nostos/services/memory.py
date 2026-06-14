"""Persistent memory store with hybrid retrieval.

Odysseus uses ChromaDB + ONNX embeddings. To keep Nostos dependency-light and
fully offline by default, this is a self-contained store: a JSON-backed corpus
with TF-IDF cosine ranking plus keyword overlap. It implements the same
contract (remember / recall / forget / export) so a Chroma-backed driver can be
dropped in later without touching callers.
"""

from __future__ import annotations

import json
import math
import re
import time
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

_TOKEN_RE = re.compile(r"[a-z0-9]+")


def _tokenize(text: str) -> list[str]:
    return _TOKEN_RE.findall(text.lower())


@dataclass
class MemoryItem:
    id: str
    text: str
    tags: list[str]
    created_at: float
    score: float = 0.0


class MemoryStore:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._items: list[dict] = []
        self._load()

    def _load(self) -> None:
        if self.path.exists():
            self._items = json.loads(self.path.read_text() or "[]")

    def _save(self) -> None:
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self._items, indent=2))
        tmp.replace(self.path)  # atomic on POSIX

    def remember(self, text: str, tags: list[str] | None = None) -> MemoryItem:
        item = {
            "id": f"mem_{int(time.time() * 1000)}_{len(self._items)}",
            "text": text,
            "tags": tags or [],
            "created_at": time.time(),
        }
        self._items.append(item)
        self._save()
        return MemoryItem(**item)

    def forget(self, item_id: str) -> bool:
        before = len(self._items)
        self._items = [i for i in self._items if i["id"] != item_id]
        if len(self._items) != before:
            self._save()
            return True
        return False

    def all(self) -> list[MemoryItem]:
        return [MemoryItem(**i) for i in self._items]

    def recall(self, query: str, top_k: int = 5) -> list[MemoryItem]:
        """Hybrid rank: TF-IDF cosine similarity blended with keyword overlap."""
        if not self._items:
            return []

        query_tokens = _tokenize(query)
        if not query_tokens:
            return []

        docs = [_tokenize(i["text"]) for i in self._items]
        idf = self._idf(docs)
        query_vec = self._tfidf_vec(query_tokens, idf)
        query_set = set(query_tokens)

        ranked: list[MemoryItem] = []
        for item, tokens in zip(self._items, docs, strict=True):
            doc_vec = self._tfidf_vec(tokens, idf)
            cosine = self._cosine(query_vec, doc_vec)
            overlap = len(query_set & set(tokens)) / len(query_set)
            score = 0.7 * cosine + 0.3 * overlap
            if score > 0:
                ranked.append(MemoryItem(**item, score=round(score, 4)))

        ranked.sort(key=lambda m: m.score, reverse=True)
        return ranked[:top_k]

    @staticmethod
    def _idf(docs: list[list[str]]) -> dict[str, float]:
        n = len(docs)
        df: Counter[str] = Counter()
        for tokens in docs:
            for term in set(tokens):
                df[term] += 1
        return {term: math.log((n + 1) / (count + 1)) + 1 for term, count in df.items()}

    @staticmethod
    def _tfidf_vec(tokens: list[str], idf: dict[str, float]) -> dict[str, float]:
        tf = Counter(tokens)
        total = len(tokens) or 1
        return {t: (c / total) * idf.get(t, 1.0) for t, c in tf.items()}

    @staticmethod
    def _cosine(a: dict[str, float], b: dict[str, float]) -> float:
        common = set(a) & set(b)
        dot = sum(a[t] * b[t] for t in common)
        na = math.sqrt(sum(v * v for v in a.values()))
        nb = math.sqrt(sum(v * v for v in b.values()))
        if na == 0 or nb == 0:
            return 0.0
        return dot / (na * nb)

    def export(self) -> list[dict]:
        return list(self._items)

    def import_items(self, items: list[dict]) -> int:
        added = 0
        existing = {i["id"] for i in self._items}
        for item in items:
            if item.get("id") not in existing:
                self._items.append(item)
                added += 1
        if added:
            self._save()
        return added
