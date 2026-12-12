import re
from dataclasses import dataclass
from io import BytesIO
from typing import Protocol

from pypdf import PdfReader
from pypdf.errors import PdfReadError

from app.core.exceptions import AppError, DomainValidationError


@dataclass(slots=True)
class ParsedPage:
    """Extracted text for a single PDF page or logical section."""

    page_or_section: str
    text: str


@dataclass(slots=True)
class TextChunk:
    """Overlapping text segment ready for local indexing."""

    chunk_index: int
    page_or_section: str
    text: str


class PDFParserProtocol(Protocol):
    """Port for extracting and chunking syllabus text."""

    def extract_pages(self, pdf_bytes: bytes) -> list[ParsedPage]: ...

    def chunk_text(
        self,
        pages: list[ParsedPage],
        chunk_size: int = 600,
        overlap: int = 100,
        context_title: str = "",
    ) -> list[TextChunk]: ...


class PyPDFParser:
    """Extracts text from text-based PDFs and splits into deterministic overlapping chunks."""

    @staticmethod
    def _clean_whitespace(text: str) -> str:
        return re.sub(r"\s+", " ", text).strip()

    def extract_pages(self, pdf_bytes: bytes) -> list[ParsedPage]:
        if not pdf_bytes:
            raise DomainValidationError("Uploaded PDF file is empty.")

        try:
            reader = PdfReader(BytesIO(pdf_bytes))
        except (PdfReadError, Exception) as exc:
            raise DomainValidationError("Invalid or unreadable PDF file.") from exc

        pages: list[ParsedPage] = []
        for idx, page in enumerate(reader.pages, start=1):
            raw = page.extract_text() or ""
            cleaned = self._clean_whitespace(raw)
            if cleaned:
                pages.append(ParsedPage(page_or_section=f"Page {idx}", text=cleaned))

        if not pages:
            raise AppError(
                code="PDF_EXTRACTION_EMPTY",
                message=(
                    "Uploaded PDF contains no extractable text "
                    "(scanned image-only PDFs are deferred to V2)."
                ),
                status_code=422,
            )
        return pages

    @staticmethod
    def _extract_heading_hint(raw_text: str) -> str:
        """Extract a concise unit/chapter/section heading hint from a page when present."""
        for line in raw_text.splitlines():
            clean_line = re.sub(r"\s+", " ", line).strip(" -:\t")
            if not clean_line or len(clean_line) > 75:
                continue
            if re.match(r"^(unit|chapter|module|section|lecture|part)\b", clean_line, re.I):
                return clean_line
        single = re.sub(r"\s+", " ", raw_text).strip()
        match = re.match(
            r"^((?:Unit|Chapter|Module|Section|Lecture|Part)\s+\d+"
            r"[:.\-]?\s+[A-Za-z0-9 ,&/-]{3,50})",
            single,
            re.I,
        )
        return match.group(1).strip(" -:") if match else ""

    def chunk_text(
        self,
        pages: list[ParsedPage],
        chunk_size: int = 600,
        overlap: int = 100,
        context_title: str = "",
    ) -> list[TextChunk]:
        if chunk_size <= overlap:
            raise ValueError("chunk_size must exceed overlap.")

        chunks: list[TextChunk] = []
        chunk_index = 0

        for page in pages:
            heading = self._extract_heading_hint(page.text)
            text = self._clean_whitespace(page.text)
            if not text:
                continue

            prefix = ""
            if context_title.strip():
                parts = [f"Course: {context_title.strip()}", page.page_or_section]
                if heading:
                    parts.append(heading)
                prefix = f"[{' | '.join(parts)}] "

            start = 0
            length = len(text)
            while start < length:
                end = min(start + chunk_size, length)
                if end < length:
                    last_space = text.rfind(" ", start + overlap, end)
                    if last_space > start:
                        end = last_space

                segment = text[start:end].strip()
                if segment:
                    chunks.append(
                        TextChunk(
                            chunk_index=chunk_index,
                            page_or_section=page.page_or_section,
                            text=f"{prefix}{segment}",
                        )
                    )
                    chunk_index += 1

                if end >= length:
                    break
                next_start = max(end - overlap, start + 1)
                first_space = text.rfind(" ", start, next_start)
                start = first_space + 1 if first_space > start else next_start

        return chunks
