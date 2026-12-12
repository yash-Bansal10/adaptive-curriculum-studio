from io import BytesIO

import pytest
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from app.core.exceptions import AppError, DomainValidationError
from app.providers.pdf_parser import ParsedPage, PyPDFParser


def _make_pdf_with_text(text: str) -> bytes:
    """Build a minimal valid 1-page PDF containing extractable ASCII text."""
    writer = PdfWriter()
    page = writer.add_blank_page(width=612, height=792)
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    font_ref = writer._add_object(font)
    page[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font_ref})}
    )
    safe_text = text.replace("(", "[").replace(")", "]")
    stream = DecodedStreamObject()
    stream.set_data(f"BT /F1 12 Tf 72 720 Td ({safe_text}) Tj ET".encode("latin-1"))
    page[NameObject("/Contents")] = writer._add_object(stream)
    buf = BytesIO()
    writer.write(buf)
    return buf.getvalue()


def _make_blank_pdf() -> bytes:
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    buf = BytesIO()
    writer.write(buf)
    return buf.getvalue()


def test_extract_pages_from_valid_pdf() -> None:
    parser = PyPDFParser()
    pdf_bytes = _make_pdf_with_text("Graph traversal covers BFS and DFS algorithms.")
    pages = parser.extract_pages(pdf_bytes)
    assert len(pages) == 1
    assert pages[0].page_or_section == "Page 1"
    assert "BFS and DFS" in pages[0].text


def test_blank_pdf_raises_pdf_extraction_empty() -> None:
    parser = PyPDFParser()
    with pytest.raises(AppError) as exc_info:
        parser.extract_pages(_make_blank_pdf())
    assert exc_info.value.code == "PDF_EXTRACTION_EMPTY"


def test_corrupt_pdf_raises_validation_error() -> None:
    parser = PyPDFParser()
    with pytest.raises(DomainValidationError):
        parser.extract_pages(b"not-a-valid-pdf")


def test_chunk_text_creates_deterministic_overlapping_chunks() -> None:
    parser = PyPDFParser()
    long_text = " ".join([f"word{i}" for i in range(250)])
    pages = [ParsedPage(page_or_section="Page 1", text=long_text)]
    chunks = parser.chunk_text(pages, chunk_size=300, overlap=60)
    assert len(chunks) >= 3
    assert chunks[0].chunk_index == 0
    assert chunks[1].chunk_index == 1
    # Overlap guarantees trailing tokens of chunk 0 appear at start of chunk 1
    tail_words = chunks[0].text.split()[-3:]
    assert any(word in chunks[1].text for word in tail_words)


def test_chunk_text_prepends_contextual_header_when_title_provided() -> None:
    parser = PyPDFParser()
    pages = [
        ParsedPage(
            page_or_section="Page 2",
            text="Unit 2: Transport Layer\nTCP uses a three-way handshake and congestion window.",
        )
    ]
    chunks = parser.chunk_text(pages, context_title="Computer Networks")
    assert len(chunks) == 1
    expected = "[Course: Computer Networks | Page 2 | Unit 2: Transport Layer] "
    assert chunks[0].text.startswith(expected)
