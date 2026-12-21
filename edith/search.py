"""Session-owned vector index and offline keyword ranking."""

import re
import weakref
from collections import Counter
from math import hypot, log, sumprod
from uuid import uuid4

from langchain_core.documents import Document

STOP = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "by",
    "can",
    "do",
    "does",
    "for",
    "from",
    "has",
    "have",
    "how",
    "i",
    "in",
    "is",
    "it",
    "me",
    "my",
    "of",
    "on",
    "or",
    "tell",
    "that",
    "the",
    "their",
    "this",
    "to",
    "was",
    "were",
    "what",
    "when",
    "where",
    "which",
    "who",
    "why",
    "with",
    "would",
    "you",
    "about",
    "pdf",
}


def tokens(text):
    return [w for w in re.findall(r"\w+", text.casefold()) if w not in STOP]


def keyword_search(query: str, chunks: list[Document]) -> list[Document]:
    """BM25 over a small, bounded corpus. Never generate an answer offline."""
    terms = set(tokens(query))
    counts = [Counter(tokens(c.page_content)) for c in chunks]
    avg = sum(c.total() for c in counts) / max(len(counts), 1) or 1
    freq = Counter(t for c in counts for t in c.keys() & terms)

    def score(c):
        k = 1.2 * (0.25 + 0.75 * c.total() / avg)
        return sum(
            log(1 + (len(counts) - freq[t] + 0.5) / (freq[t] + 0.5)) * c[t] * 2.2 / (c[t] + k)
            for t in terms
            if c[t]
        )

    ranked = sorted(zip(chunks, map(score, counts)), key=lambda item: -item[1])
    # Ignore weak incidental matches such as a running header on every page.
    threshold = ranked[0][1] * 0.30 if ranked else 0
    return [doc for doc, value in ranked if value > 0 and value >= threshold]


class Index:
    """Chroma's ephemeral engine may be shared. A collection belongs to one session."""

    def __init__(self):
        import chromadb
        from chromadb.config import Settings

        client = chromadb.EphemeralClient(settings=Settings(anonymized_telemetry=False))
        name = "edith-" + uuid4().hex
        self.collection = client.create_collection(
            name, embedding_function=None, metadata={"hnsw:space": "cosine"}
        )
        self.close = weakref.finalize(self, client.delete_collection, name)
        self.close.atexit = False
        self.ids = set()

    def sync(self, chunks, embed):
        missing = [doc for doc in chunks if doc.id not in self.ids]
        for start in range(0, len(missing), 15):
            batch = missing[start : start + 15]
            vectors = embed(
                [f"title: {c.metadata['source']} | text: {c.page_content}" for c in batch]
            )
            ids = [c.id for c in batch]
            self.collection.upsert(
                ids=ids, embeddings=vectors, metadatas=[c.metadata for c in batch]
            )
            self.ids.update(ids)

    def rank(self, vector, chunks):
        from chromadb.errors import InternalError

        allowed = {c.id: c for c in chunks}
        # Filtered ANN queries can fail on freshly indexed small collections.
        # The library is bounded, so use exact cosine for a subset of files.
        if allowed.keys() == self.ids:
            try:
                result = self.collection.query(
                    query_embeddings=[vector], n_results=min(20, len(chunks)), include=["distances"]
                )
                ranked = [allowed[i] for i in result["ids"][0] if i in allowed]
                if len(ranked) == min(20, len(chunks)):
                    return ranked
            except InternalError:
                pass
        return self.exact_rank(vector, allowed)

    def exact_rank(self, vector, allowed):
        rows = self.collection.get(ids=list(allowed), include=["embeddings"])
        magnitude = hypot(*vector)
        scores = {}
        for ident, embedding in zip(rows["ids"], rows["embeddings"], strict=True):
            scale = magnitude * hypot(*embedding)
            if ident in allowed and scale:
                scores[ident] = sumprod(vector, embedding) / scale
        return [allowed[i] for i in sorted(scores, key=scores.get, reverse=True)[:20]]


def retrieve(index, chunks, query, embed, broad=False):
    index.sync(chunks, embed)
    vector = embed(["task: question answering | query: " + query])[0]
    semantic = index.rank(vector, chunks)
    lexical = keyword_search(query, chunks)
    # Reciprocal rank fusion keeps exact names alongside semantic matches.
    scores = Counter()
    for ranking, weight in ((semantic, 1), (lexical, 0.7)):
        for rank, doc in enumerate(ranking):
            scores[doc.id] += weight / (10 + rank)
    ranked = sorted(chunks, key=lambda d: -scores[d.id])
    if not broad:
        return ranked[:8]
    # Cover each file, sampling from beginning to end for long documents.
    groups = {}
    for doc in chunks:
        groups.setdefault(doc.metadata["file_id"], []).append(doc)
    selected = {}
    for group in groups.values():
        n = min(len(group), 14 // len(groups))
        for i in range(n):
            doc = group[round(i * (len(group) - 1) / max(n - 1, 1))]
            selected[doc.id] = doc
    for doc in ranked:
        if len(selected) >= 18:
            break
        selected[doc.id] = doc
    return list(selected.values())
