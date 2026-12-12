from pathlib import Path

from app.providers.pdf_parser import TextChunk
from app.providers.vector_store import LocalBM25ChromaStore


def test_local_bm25_chroma_store_indexes_and_retrieves_offline(tmp_path: Path) -> None:
    store = LocalBM25ChromaStore(chroma_path=str(tmp_path / "chroma"))
    chunks = [
        TextChunk(
            chunk_index=0,
            page_or_section="Unit 1",
            text=(
                "Breadth-First Search uses a FIFO queue to explore "
                "shortest paths in unweighted graphs."
            ),
        ),
        TextChunk(
            chunk_index=1,
            page_or_section="Unit 2",
            text=(
                "Dynamic programming solves overlapping subproblems "
                "using memoization and tabulation."
            ),
        ),
        TextChunk(
            chunk_index=2,
            page_or_section="Unit 3",
            text=(
                "QuickSort partitions arrays around a pivot with "
                "average O(n log n) complexity."
            ),
        ),
    ]

    store.index_chunks(syllabus_id="syl-1", chunks=chunks)

    hits = store.search(syllabus_id="syl-1", query="FIFO queue breadth first graph", top_k=2)
    assert len(hits) >= 1
    assert hits[0].page_or_section == "Unit 1"
    assert hits[0].score > 0.0

    # Isolation across syllabus IDs
    other_hits = store.search(syllabus_id="syl-other", query="FIFO queue", top_k=2)
    assert other_hits == []


def test_search_ignores_stopwords_and_returns_empty_for_unrelated_query(tmp_path: Path) -> None:
    store = LocalBM25ChromaStore(chroma_path=str(tmp_path / "chroma"))
    chunks = [
        TextChunk(
            chunk_index=0,
            page_or_section="Page 1",
            text="[Course: Computer Networks | Page 1] What is TCP congestion control and window?",
        ),
        TextChunk(
            chunk_index=1,
            page_or_section="Page 2",
            text="[Course: Computer Networks | Page 2] IPv4 routing uses longest prefix match.",
        ),
    ]
    store.index_chunks(syllabus_id="syl-cn", chunks=chunks)

    # 'what' and 'is' are stripped as query stopwords; 'python' has zero matches -> []
    assert store.search(syllabus_id="syl-cn", query="what is python", top_k=4) == []
    assert store.search(syllabus_id="syl-cn", query="what is", top_k=4) == []

    # Content query still matches cleanly
    valid_hits = store.search(syllabus_id="syl-cn", query="what is congestion window", top_k=4)
    assert len(valid_hits) == 1
    assert valid_hits[0].page_or_section == "Page 1"


def test_retrieval_strategies_compare_contextual_vs_raw_and_hybrid(tmp_path: Path) -> None:
    store = LocalBM25ChromaStore(chroma_path=str(tmp_path / "chroma"))
    chunks = [
        TextChunk(
            chunk_index=0,
            page_or_section="Page 2",
            text=(
                "[Course: Computer Networks | Page 2 | Unit 2 Transport] "
                "TCP uses sliding window flow control."
            ),
        ),
        TextChunk(
            chunk_index=1,
            page_or_section="Page 5",
            text=(
                "[Course: Computer Networks | Page 5 | Unit 4 Routing] "
                "Dijkstra shortest path computes forwarding tables."
            ),
        ),
    ]
    store.index_chunks(syllabus_id="syl-strat", chunks=chunks)

    # Header-only terms ('Unit', 'Transport') match contextual_bm25 & hybrid, not raw_bm25.
    ctx_hits = store.search(
        syllabus_id="syl-strat",
        query="Transport",
        top_k=4,
        strategy="contextual_bm25",
    )
    raw_hits = store.search(
        syllabus_id="syl-strat",
        query="Transport",
        top_k=4,
        strategy="raw_bm25",
    )
    hybrid_hits = store.search(
        syllabus_id="syl-strat",
        query="Transport",
        top_k=4,
        strategy="hybrid",
    )

    assert len(ctx_hits) == 1
    assert ctx_hits[0].page_or_section == "Page 2"
    assert raw_hits == []
    assert len(hybrid_hits) == 1
    assert 0.0 < hybrid_hits[0].score <= 1.0

    # Zero-overlap out-of-domain guard holds across every strategy.
    for strategy in ("contextual_bm25", "raw_bm25", "hybrid"):
        assert store.search(
            syllabus_id="syl-strat",
            query="what is python",
            top_k=4,
            strategy=strategy,
        ) == []
