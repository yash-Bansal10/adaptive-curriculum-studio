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
