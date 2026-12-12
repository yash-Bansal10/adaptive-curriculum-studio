import hashlib
import math
import re
from collections import Counter
from dataclasses import dataclass
from typing import Literal, Protocol

import chromadb

from app.providers.pdf_parser import TextChunk

RetrievalStrategy = Literal["contextual_bm25", "raw_bm25", "hybrid"]
_TOKEN_RE = re.compile(r"[a-z0-9]+")
_CONTEXT_PREFIX_RE = re.compile(r"^\[Course:[^\]]+\]\s*")

_QUERY_STOPWORDS = frozenset(
    {
        "a",
        "about",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "by",
        "can",
        "could",
        "define",
        "describe",
        "did",
        "do",
        "does",
        "explain",
        "for",
        "from",
        "had",
        "has",
        "have",
        "how",
        "i",
        "in",
        "into",
        "is",
        "it",
        "its",
        "me",
        "of",
        "on",
        "or",
        "should",
        "tell",
        "that",
        "the",
        "their",
        "there",
        "these",
        "they",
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
        "will",
        "with",
        "would",
        "you",
        "your",
    }
)


@dataclass(slots=True)
class ChunkHit:
    """Ranked grounded syllabus chunk returned by local RAG retrieval."""

    chunk_id: str
    syllabus_id: str
    page_or_section: str
    text: str
    score: float


class VectorStoreProtocol(Protocol):
    """Port for 100% local offline chunk indexing and retrieval."""

    def index_chunks(self, syllabus_id: str, chunks: list[TextChunk]) -> list[str]: ...

    def delete_syllabus_chunks(self, syllabus_id: str) -> None: ...

    def search(
        self,
        syllabus_id: str,
        query: str,
        top_k: int = 4,
        strategy: RetrievalStrategy = "contextual_bm25",
    ) -> list[ChunkHit]: ...


def _tokenize(text: str) -> list[str]:
    return _TOKEN_RE.findall(text.lower())


def _hash_embed(text: str, dims: int = 64) -> list[float]:
    """Deterministic offline feature-hashing vector so Chroma never downloads models."""
    vec = [0.0] * dims
    tokens = _tokenize(text)
    if not tokens:
        vec[0] = 1.0
        return vec
    for token in tokens:
        digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
        bucket = int.from_bytes(digest[:4], "little") % dims
        sign = 1.0 if (digest[4] & 1) == 0 else -1.0
        vec[bucket] += sign
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


def _cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    """Dot product of L2-normalized vectors clamped to non-negative relevance."""
    return max(0.0, sum(a * b for a, b in zip(vec_a, vec_b, strict=True)))


class LocalBM25ChromaStore:
    """100% offline local retrieval combining Chroma persistence with BM25 lexical ranking."""

    def __init__(self, chroma_path: str) -> None:
        self._client = chromadb.PersistentClient(path=chroma_path)
        self._collection = self._client.get_or_create_collection(name="syllabus_chunks")

    def index_chunks(self, syllabus_id: str, chunks: list[TextChunk]) -> list[str]:
        if not chunks:
            return []
        ids = [f"{syllabus_id}:{chunk.chunk_index}" for chunk in chunks]
        docs = [chunk.text for chunk in chunks]
        metadatas = [
            {
                "syllabus_id": syllabus_id,
                "chunk_index": chunk.chunk_index,
                "page_or_section": chunk.page_or_section,
            }
            for chunk in chunks
        ]
        embeddings = [_hash_embed(doc) for doc in docs]
        self._collection.upsert(
            ids=ids,
            documents=docs,
            metadatas=metadatas,
            embeddings=embeddings,
        )
        return ids

    def delete_syllabus_chunks(self, syllabus_id: str) -> None:
        self._collection.delete(where={"syllabus_id": syllabus_id})

    def search(
        self,
        syllabus_id: str,
        query: str,
        top_k: int = 4,
        strategy: RetrievalStrategy = "contextual_bm25",
    ) -> list[ChunkHit]:
        records = self._collection.get(
            where={"syllabus_id": syllabus_id},
            include=["documents", "metadatas"],
        )
        ids = records.get("ids") or []
        docs = records.get("documents") or []
        metas = records.get("metadatas") or []
        if not ids:
            return []

        query_terms = [t for t in _tokenize(query) if t not in _QUERY_STOPWORDS]
        if not query_terms:
            return []

        corpus = (
            [_CONTEXT_PREFIX_RE.sub("", doc) for doc in docs]
            if strategy == "raw_bm25"
            else docs
        )
        doc_tokens = [_tokenize(text) for text in corpus]
        n_docs = len(doc_tokens)
        avg_dl = sum(len(toks) for toks in doc_tokens) / max(n_docs, 1)

        doc_freq: Counter[str] = Counter()
        for toks in doc_tokens:
            doc_freq.update(set(toks))

        k1 = 1.5
        b = 0.75
        bm25_candidates: list[tuple[int, float]] = []

        for idx, toks in enumerate(doc_tokens):
            tf = Counter(toks)
            dl = len(toks)
            score = 0.0
            for term in query_terms:
                if term not in tf:
                    continue
                df = doc_freq[term]
                idf = math.log((n_docs - df + 0.5) / (df + 0.5) + 1.0)
                freq = tf[term]
                denom = freq + k1 * (1.0 - b + b * (dl / max(avg_dl, 1.0)))
                score += idf * ((freq * (k1 + 1.0)) / max(denom, 1e-9))
            if score > 0.0:
                bm25_candidates.append((idx, score))

        if not bm25_candidates:
            return []

        query_vec = _hash_embed(" ".join(query_terms)) if strategy == "hybrid" else None
        max_bm25 = max(s for _, s in bm25_candidates) or 1.0
        scored: list[ChunkHit] = []

        for idx, bm25 in bm25_candidates:
            final_score = bm25
            if strategy == "hybrid" and query_vec is not None:
                cos_sim = _cosine_similarity(query_vec, _hash_embed(docs[idx]))
                final_score = 0.7 * (bm25 / max_bm25) + 0.3 * cos_sim

            scored.append(
                ChunkHit(
                    chunk_id=str(ids[idx]),
                    syllabus_id=syllabus_id,
                    page_or_section=str((metas[idx] or {}).get("page_or_section", "Section")),
                    text=docs[idx],
                    score=round(final_score, 6),
                )
            )

        scored.sort(key=lambda h: h.score, reverse=True)
        return scored[: max(top_k, 1)]
