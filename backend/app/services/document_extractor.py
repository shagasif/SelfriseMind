import hashlib
import re
import unicodedata
import zipfile
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

import docx
import pdfplumber
import pypdfium2 as pdfium

from app.core.config import settings
from app.services.ocr_service import (
    OcrResult,
    ocr_image_bytes,
    ocr_page_with_routing,
    render_pdf_page_png,
)


class ExtractionError(Exception):
    """Base error raised during document extraction."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(message)


@dataclass
class ExtractedPage:
    page_number: int
    extraction_method: str
    extracted_text: str
    extraction_confidence: Decimal
    needs_review: bool
    page_status: str = "completed"
    language: str | None = None
    headings: list[tuple[str, str]] = field(default_factory=list)


@dataclass
class DetectedTopic:
    title: str
    topic_type: str
    start_page: int
    end_page: int
    order_index: int
    parent_index: int | None = None


@dataclass
class ChunkSpec:
    chunk_index: int
    page_start: int
    page_end: int
    heading_path: str | None
    content: str
    token_count: int


_CHAPTER_RE = re.compile(
    r"^(?:chapter|unit)\s+\d+(?:[:.\-\s]+.+)?$",
    re.IGNORECASE,
)
_NUMBERED_CHAPTER_RE = re.compile(r"^[0-9٠-٩]+[.\-]\s+[A-Z\u0600-\u06FF][^\n]{2,80}$")
_SUBTOPIC_RE = re.compile(r"^[0-9٠-٩]+\.[0-9٠-٩]+\s+[A-Za-z\u0600-\u06FF][^\n]{2,80}$")
_AR_CHAPTER_RE = re.compile(
    r"^(?:الدرس|الوحدة|الباب|الفصل|باب|سبق)\s+[\u0600-\u06FF0-9٠-٩][^\n]{0,80}$"
)
_AR_TOPIC_RE = re.compile(
    r"^(?:التدريبات|التمارين|تمرين|المفردات|الكلمات\s+الجديدة|القواعد|الحوار|النص|سوال|أسئلة|الأسئلة)(?:[:\s\-–]+.{0,80})?$"
)


def _clean_text(text: str) -> str:
    normalized = unicodedata.normalize("NFKC", text.replace("\x00", ""))
    lines = [line.rstrip() for line in normalized.splitlines()]
    cleaned = "\n".join(lines).strip()
    return re.sub(r"\n{3,}", "\n\n", cleaned)


def get_pdf_page_count(file_path: Path, max_pages: int) -> int:
    """Inspect PDF page count from disk without loading all pages into memory."""
    try:
        pdf_doc = pdfium.PdfDocument(str(file_path))
        page_count = len(pdf_doc)
        pdf_doc.close()
    except Exception as exc:
        raise ExtractionError(
            "CORRUPTED_OR_ENCRYPTED_PDF",
            "Could not open PDF. It may be corrupted or password-protected.",
        ) from exc

    if page_count == 0:
        raise ExtractionError("EMPTY_DOCUMENT", "The PDF contains zero pages.")
    if page_count > max_pages:
        raise ExtractionError(
            "PAGE_LIMIT_EXCEEDED",
            f"PDF has {page_count} pages, exceeding the {max_pages}-page limit.",
        )
    return page_count


async def extract_pdf_page_batch(
    file_path: Path,
    start_page: int,
    end_page: int,
    ocr_languages: str = "ara+eng",
) -> list[ExtractedPage]:
    """Extract a 1-indexed page range from a PDF, using local OCR only for scanned pages."""
    pages: list[ExtractedPage] = []
    with pdfplumber.open(file_path) as plumber_pdf:
        total = len(plumber_pdf.pages)
        bounded_end = min(end_page, total)
        for pno in range(start_page, bounded_end + 1):
            raw_text = plumber_pdf.pages[pno - 1].extract_text() or ""
            cleaned = _clean_text(raw_text)
            if len(cleaned) >= 10:
                pages.append(
                    ExtractedPage(
                        page_number=pno,
                        extraction_method="text_layer",
                        extracted_text=cleaned,
                        extraction_confidence=Decimal("0.950"),
                        needs_review=False,
                        page_status="completed",
                    )
                )
                continue

            try:
                png_bytes = await render_pdf_page_png(file_path, pno - 1)
                ocr = await ocr_page_with_routing(png_bytes, languages=ocr_languages)
                method = "ocr_timeout" if ocr.page_status == "timed_out" else "tesseract_ocr"
                pages.append(
                    ExtractedPage(
                        page_number=pno,
                        extraction_method=method,
                        extracted_text=ocr.text,
                        extraction_confidence=ocr.confidence,
                        needs_review=ocr.needs_review,
                        page_status=ocr.page_status,
                        language=ocr.language,
                    )
                )
            except Exception:
                pages.append(
                    ExtractedPage(
                        page_number=pno,
                        extraction_method="tesseract_ocr",
                        extracted_text="",
                        extraction_confidence=Decimal("0.000"),
                        needs_review=True,
                        page_status="failed",
                    )
                )
    return pages


def extract_pdf_pages(file_path: Path, max_pages: int) -> list[ExtractedPage]:
    """Extract text per page from a digital PDF using pdfplumber with pypdfium2 fallback."""
    try:
        pdf_doc = pdfium.PdfDocument(str(file_path))
        page_count = len(pdf_doc)
        pdf_doc.close()
    except Exception as exc:
        raise ExtractionError(
            "CORRUPTED_OR_ENCRYPTED_PDF",
            "Could not open PDF. It may be corrupted or password-protected.",
        ) from exc

    if page_count == 0:
        raise ExtractionError("EMPTY_DOCUMENT", "The PDF contains zero pages.")
    if page_count > max_pages:
        raise ExtractionError(
            "PAGE_LIMIT_EXCEEDED",
            f"PDF has {page_count} pages, exceeding the {max_pages}-page limit.",
        )

    pages: list[ExtractedPage] = []
    with pdfplumber.open(file_path) as plumber_pdf:
        for idx, page in enumerate(plumber_pdf.pages, start=1):
            raw_text = page.extract_text() or ""
            cleaned = _clean_text(raw_text)
            needs_review = len(cleaned) < 10
            confidence = Decimal("0.000") if needs_review else Decimal("0.950")
            pages.append(
                ExtractedPage(
                    page_number=idx,
                    extraction_method="text_layer",
                    extracted_text=cleaned,
                    extraction_confidence=confidence,
                    needs_review=needs_review,
                )
            )
    return pages


def extract_docx_pages(file_path: Path, max_pages: int) -> list[ExtractedPage]:
    """Extract paragraphs and heading styles from a DOCX file into logical pages."""
    try:
        document = docx.Document(str(file_path))
    except Exception as exc:
        raise ExtractionError("CORRUPTED_DOCX", "Could not read DOCX file.") from exc

    pages: list[ExtractedPage] = []
    current_lines: list[str] = []
    current_headings: list[tuple[str, str]] = []
    current_chars = 0
    page_num = 1
    max_chars_per_page = 1800

    for para in document.paragraphs:
        text = para.text.strip()
        if not text:
            continue

        style_name = (para.style.name if para.style else "") or ""
        if style_name in {"Title", "Heading 1"}:
            current_headings.append(("chapter", text))
        elif style_name in {"Heading 2", "Heading 3"}:
            current_headings.append(("topic", text))

        if current_chars + len(text) > max_chars_per_page and current_lines:
            pages.append(
                ExtractedPage(
                    page_number=page_num,
                    extraction_method="docx",
                    extracted_text=_clean_text("\n".join(current_lines)),
                    extraction_confidence=Decimal("0.980"),
                    needs_review=False,
                    headings=current_headings,
                )
            )
            page_num += 1
            if page_num > max_pages:
                raise ExtractionError(
                    "PAGE_LIMIT_EXCEEDED",
                    f"DOCX exceeds the {max_pages}-page limit.",
                )
            current_lines = []
            current_headings = []
            current_chars = 0

        current_lines.append(text)
        current_chars += len(text) + 1

    if current_lines:
        pages.append(
            ExtractedPage(
                page_number=page_num,
                extraction_method="docx",
                extracted_text=_clean_text("\n".join(current_lines)),
                extraction_confidence=Decimal("0.980"),
                needs_review=False,
                headings=current_headings,
            )
        )

    if not pages:
        raise ExtractionError("EMPTY_DOCUMENT", "DOCX file contains no readable text.")

    return pages


def _extract_rel_ids_from_element(elem) -> list[str]:
    """Return all embedded image relationship IDs inside an XML element in document order."""
    rel_ids: list[str] = []
    r_embed = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}embed"
    r_id = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
    for node in elem.iter():
        tag = node.tag.split("}")[-1]
        if tag == "blip" and r_embed in node.attrib:
            rel_ids.append(node.attrib[r_embed])
        elif tag == "imagedata" and r_id in node.attrib:
            rel_ids.append(node.attrib[r_id])
    return rel_ids


async def _ocr_cached_blob(
    blob: bytes,
    ocr_cache: dict[str, OcrResult],
    ocr_languages: str = "ara+eng",
) -> OcrResult:
    digest = hashlib.sha256(blob).hexdigest()
    cached = ocr_cache.get(digest)
    if cached is not None:
        return cached
    result = await ocr_image_bytes(blob, languages=ocr_languages)
    ocr_cache[digest] = result
    return result


async def extract_docx_sections(
    file_path: Path,
    ocr_languages: str = "ara+eng",
) -> list[ExtractedPage]:
    """Extract DOCX paragraphs, tables, and embedded images in exact document order."""
    try:
        document = docx.Document(str(file_path))
    except Exception as exc:
        raise ExtractionError("CORRUPTED_DOCX", "Could not read DOCX file.") from exc

    ocr_cache: dict[str, OcrResult] = {}
    blocks: list[tuple[str, str, list[tuple[str, str]], OcrResult | None]] = []

    para_map = {p._element: p for p in document.paragraphs}
    table_map = {t._element: t for t in document.tables}

    for child in document.element.body:
        tag = child.tag.split("}")[-1]
        if tag == "p" and child in para_map:
            para = para_map[child]
            text = _clean_text(para.text)
            headings: list[tuple[str, str]] = []
            style_name = (para.style.name if para.style else "") or ""
            if text:
                if style_name in {"Title", "Heading 1"}:
                    headings.append(("chapter", text))
                elif style_name in {"Heading 2", "Heading 3"}:
                    headings.append(("topic", text))
                blocks.append(("text", text, headings, None))

            for rid in _extract_rel_ids_from_element(child):
                part = document.part.related_parts.get(rid)
                if part is not None and getattr(part, "blob", None):
                    ocr_res = await _ocr_cached_blob(part.blob, ocr_cache, ocr_languages)
                    blocks.append(("image", ocr_res.text, [], ocr_res))

        elif tag == "tbl" and child in table_map:
            table = table_map[child]
            row_lines: list[str] = []
            for row in table.rows:
                cells = [_clean_text(cell.text).replace("\n", " ") for cell in row.cells]
                non_empty = [c for c in cells if c]
                if non_empty:
                    row_lines.append(" | ".join(non_empty))
            if row_lines:
                blocks.append(("text", "\n".join(row_lines), [], None))

            for rid in _extract_rel_ids_from_element(child):
                part = document.part.related_parts.get(rid)
                if part is not None and getattr(part, "blob", None):
                    ocr_res = await _ocr_cached_blob(part.blob, ocr_cache, ocr_languages)
                    blocks.append(("image", ocr_res.text, [], ocr_res))

    # Fallback to unreferenced word/media/* only when XML body walk yielded nothing
    if not blocks:
        with zipfile.ZipFile(file_path, "r") as zf:
            media_names = sorted(
                n
                for n in zf.namelist()
                if n.startswith("word/media/")
                and Path(n).suffix.lower() in {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}
            )
            for media_name in media_names:
                blob = zf.read(media_name)
                ocr_res = await _ocr_cached_blob(blob, ocr_cache, ocr_languages)
                blocks.append(("image", ocr_res.text, [], ocr_res))

    if not blocks:
        raise ExtractionError("EMPTY_DOCUMENT", "DOCX file contains no readable text or images.")

    sections: list[ExtractedPage] = []
    current_lines: list[str] = []
    current_headings: list[tuple[str, str]] = []
    current_chars = 0
    sec_num = 1
    max_chars_per_section = 1800

    for kind, content, headings, ocr_res in blocks:
        if kind == "image" and ocr_res is not None:
            if current_lines:
                sections.append(
                    ExtractedPage(
                        page_number=sec_num,
                        extraction_method="docx",
                        extracted_text=_clean_text("\n".join(current_lines)),
                        extraction_confidence=Decimal("0.980"),
                        needs_review=False,
                        page_status="completed",
                        headings=current_headings,
                    )
                )
                sec_num += 1
                current_lines = []
                current_headings = []
                current_chars = 0

            method = "ocr_timeout" if ocr_res.page_status == "timed_out" else "docx_ocr"
            sections.append(
                ExtractedPage(
                    page_number=sec_num,
                    extraction_method=method,
                    extracted_text=ocr_res.text,
                    extraction_confidence=ocr_res.confidence,
                    needs_review=ocr_res.needs_review,
                    page_status=ocr_res.page_status,
                    language=ocr_res.language,
                )
            )
            sec_num += 1
            continue

        if current_chars + len(content) > max_chars_per_section and current_lines:
            sections.append(
                ExtractedPage(
                    page_number=sec_num,
                    extraction_method="docx",
                    extracted_text=_clean_text("\n".join(current_lines)),
                    extraction_confidence=Decimal("0.980"),
                    needs_review=False,
                    page_status="completed",
                    headings=current_headings,
                )
            )
            sec_num += 1
            current_lines = []
            current_headings = []
            current_chars = 0

        current_lines.append(content)
        current_headings.extend(headings)
        current_chars += len(content) + 1

    if current_lines:
        sections.append(
            ExtractedPage(
                page_number=sec_num,
                extraction_method="docx",
                extracted_text=_clean_text("\n".join(current_lines)),
                extraction_confidence=Decimal("0.980"),
                needs_review=False,
                page_status="completed",
                headings=current_headings,
            )
        )

    return sections


async def extract_image_material(
    file_path: Path,
    ocr_languages: str = "ara+eng",
) -> list[ExtractedPage]:
    """Extract text from a standalone uploaded image using local OCR."""
    image_bytes = file_path.read_bytes()
    ocr = await ocr_image_bytes(image_bytes, languages=ocr_languages)
    method = "ocr_timeout" if ocr.page_status == "timed_out" else "tesseract_ocr"
    return [
        ExtractedPage(
            page_number=1,
            extraction_method=method,
            extracted_text=ocr.text,
            extraction_confidence=ocr.confidence,
            needs_review=ocr.needs_review,
            page_status=ocr.page_status,
            language=ocr.language,
        )
    ]


def detect_headings_and_topics(pages: list[ExtractedPage]) -> list[DetectedTopic]:
    """Detect chapter and topic headings using deterministic rules."""
    detected: list[DetectedTopic] = []
    last_chapter_idx: int | None = None
    seen_titles: set[str] = set()

    for page in pages:
        candidates: list[tuple[str, str]] = list(page.headings)
        if not candidates:
            for line in page.extracted_text.splitlines():
                stripped = line.strip()
                if not stripped or len(stripped) > 100:
                    continue
                if (
                    _CHAPTER_RE.match(stripped)
                    or _NUMBERED_CHAPTER_RE.match(stripped)
                    or _AR_CHAPTER_RE.match(stripped)
                ):
                    candidates.append(("chapter", stripped))
                elif _SUBTOPIC_RE.match(stripped) or _AR_TOPIC_RE.match(stripped):
                    candidates.append(("topic", stripped))

        for topic_type, title in candidates:
            norm = title.lower()
            if norm in seen_titles:
                continue
            seen_titles.add(norm)

            idx = len(detected)
            if topic_type == "chapter":
                detected.append(
                    DetectedTopic(
                        title=title,
                        topic_type="chapter",
                        start_page=page.page_number,
                        end_page=page.page_number,
                        order_index=idx,
                        parent_index=None,
                    )
                )
                last_chapter_idx = idx
            else:
                detected.append(
                    DetectedTopic(
                        title=title,
                        topic_type="topic",
                        start_page=page.page_number,
                        end_page=page.page_number,
                        order_index=idx,
                        parent_index=last_chapter_idx,
                    )
                )

    # Extend each topic's end_page up to the page before the next topic
    last_page = pages[-1].page_number if pages else 1
    for i, item in enumerate(detected):
        if i + 1 < len(detected):
            item.end_page = max(item.start_page, detected[i + 1].start_page - 1)
        else:
            item.end_page = last_page

    return detected


def chunk_page_text(
    text: str,
    page_number: int,
    heading_path: str | None,
    start_chunk_index: int = 0,
    max_chars: int = 800,
    overlap_chars: int = 120,
) -> list[ChunkSpec]:
    """Split page text into overlapping chunks for keyword (and future vector) search."""
    cleaned = text.strip()
    if not cleaned:
        return []

    chunks: list[ChunkSpec] = []
    start = 0
    chunk_idx = start_chunk_index
    text_len = len(cleaned)

    while start < text_len:
        end = min(text_len, start + max_chars)
        if end < text_len:
            space_pos = cleaned.rfind(" ", start + max_chars // 2, end)
            if space_pos > start:
                end = space_pos

        piece = cleaned[start:end].strip()
        if piece:
            chunks.append(
                ChunkSpec(
                    chunk_index=chunk_idx,
                    page_start=page_number,
                    page_end=page_number,
                    heading_path=heading_path,
                    content=piece,
                    token_count=max(1, len(piece.split())),
                )
            )
            chunk_idx += 1

        if end >= text_len:
            break
        start = max(end - overlap_chars, start + 1)

    return chunks
