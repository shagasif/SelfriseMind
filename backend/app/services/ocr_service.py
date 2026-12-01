import asyncio
import csv
import io
import os
import re
import shutil
import subprocess
import unicodedata
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

import pypdfium2 as pdfium
from PIL import Image, ImageOps

from app.core.config import settings

_WINDOWS_TESSERACT_CANDIDATES = (
    r"C:\Program Files\Tesseract-OCR\tesseract.exe",
    r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
)
_URDU_PAGE_HINTS = ("الأردية", "الأردو", "أردو", "اردو", "urdu")
_URDU_ONLY_CHARS = frozenset("ٹڈڑںےھہپچژگ")


def has_urdu_page_signals(text: str | None) -> bool:
    """Detect clear Urdu exercise headings or Urdu-specific characters on a page."""
    if not text:
        return False
    lowered = text.lower()
    if any(hint in lowered for hint in _URDU_PAGE_HINTS):
        return True
    return sum(1 for ch in text if ch in _URDU_ONLY_CHARS) >= 2


def resolve_page_ocr_languages(
    base_languages: str,
    existing_page_text: str | None = None,
) -> str:
    """Escalate Arabic-only OCR to Urdu+Arabic when clear Urdu page signals exist."""
    if base_languages == settings.ocr_languages_arabic and has_urdu_page_signals(existing_page_text):
        return "urd+ara"
    return base_languages


@dataclass
class OcrResult:
    """Result from running local Tesseract OCR on a single image."""

    text: str
    confidence: Decimal
    page_status: str
    needs_review: bool
    language: str | None = None
    raw_tsv: str | None = None


def resolve_tesseract_cmd() -> str:
    """Locate the local Tesseract executable."""
    if settings.tesseract_cmd and Path(settings.tesseract_cmd).exists():
        return settings.tesseract_cmd
    on_path = shutil.which("tesseract")
    if on_path:
        return on_path
    for candidate in _WINDOWS_TESSERACT_CANDIDATES:
        if Path(candidate).exists():
            return candidate
    raise FileNotFoundError("Tesseract OCR executable not found.")


def resolve_tessdata_dir() -> str | None:
    """Resolve local tessdata directory containing ara/urd/eng traineddata."""
    td = Path(settings.tessdata_dir)
    if not td.is_absolute():
        td = Path(__file__).resolve().parents[2] / td
    if td.exists():
        return str(td.resolve())
    return None


def _preprocess_image_to_png(image_bytes: bytes) -> bytes:
    """Convert image to grayscale with mild autocontrast and return PNG bytes."""
    with Image.open(io.BytesIO(image_bytes)) as img:
        gray = ImageOps.grayscale(img)
        enhanced = ImageOps.autocontrast(gray, cutoff=1)
        out = io.BytesIO()
        enhanced.save(out, format="PNG")
        return out.getvalue()


def _detect_primary_script(text: str) -> str | None:
    arabic_count = sum(1 for c in text if "\u0600" <= c <= "\u06FF")
    latin_count = sum(1 for c in text if ("A" <= c <= "Z" or "a" <= c <= "z"))
    if arabic_count == 0 and latin_count == 0:
        return None
    if arabic_count >= latin_count:
        return "ar"
    return "en"


def _parse_tesseract_tsv(tsv_text: str) -> tuple[str, Decimal]:
    """Reconstruct ordered lines and compute mean word confidence from Tesseract TSV."""
    reader = csv.DictReader(io.StringIO(tsv_text), delimiter="\t", quoting=csv.QUOTE_NONE)
    lines_map: dict[tuple[str, str, str], list[str]] = {}
    confs: list[float] = []

    for row in reader:
        raw_word = (row.get("text") or "").strip()
        if not raw_word:
            continue
        key = (
            row.get("block_num", "0"),
            row.get("par_num", "0"),
            row.get("line_num", "0"),
        )
        lines_map.setdefault(key, []).append(raw_word)
        try:
            conf_val = float(row.get("conf", "-1"))
            if conf_val >= 0:
                confs.append(conf_val)
        except ValueError:
            pass

    reconstructed = "\n".join(" ".join(words) for words in lines_map.values())
    normalized = unicodedata.normalize("NFKC", reconstructed).replace("\x00", "")
    normalized = re.sub(r"\n{3,}", "\n\n", normalized).strip()

    if not confs:
        return normalized, Decimal("0.000")
    mean_conf = max(0.0, min(1.0, (sum(confs) / len(confs)) / 100.0))
    return normalized, Decimal(f"{mean_conf:.3f}")


def _run_tesseract_sync(
    cmd: list[str],
    png_bytes: bytes,
    timeout: int,
) -> tuple[int, bytes, bool]:
    """Run Tesseract in a worker thread so it works on all Windows event loops (incl. Uvicorn)."""
    creationflags = getattr(os, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
    proc = subprocess.Popen(
        cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        creationflags=creationflags,
    )
    try:
        stdout_bytes, _stderr_bytes = proc.communicate(input=png_bytes, timeout=timeout)
        return proc.returncode, stdout_bytes, False
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.communicate()
        return -1, b"", True
    except Exception:
        if proc.poll() is None:
            proc.kill()
            proc.communicate()
        raise


async def ocr_image_bytes(
    image_bytes: bytes,
    languages: str = "ara+eng",
    timeout_seconds: int | None = None,
    psm: str = "3",
) -> OcrResult:
    """Run Tesseract OCR in an isolated subprocess with hard kill on timeout."""
    timeout = timeout_seconds or settings.ocr_page_timeout_seconds
    try:
        tesseract_exe = resolve_tesseract_cmd()
        png_bytes = await asyncio.to_thread(_preprocess_image_to_png, image_bytes)
    except Exception:
        return OcrResult(
            text="",
            confidence=Decimal("0.000"),
            page_status="failed",
            needs_review=True,
            language=None,
        )

    cmd = [tesseract_exe, "stdin", "stdout"]
    tessdata = resolve_tessdata_dir()
    tsv_arg = "tsv"
    if tessdata:
        cmd.extend(["--tessdata-dir", tessdata])
        sys_tsv = Path(tesseract_exe).parent / "tessdata" / "configs" / "tsv"
        if sys_tsv.is_file():
            tsv_arg = str(sys_tsv)
    cmd.extend(["-l", languages, "--psm", psm, tsv_arg])

    try:
        returncode, stdout_bytes, timed_out = await asyncio.to_thread(
            _run_tesseract_sync, cmd, png_bytes, timeout
        )
    except Exception:
        return OcrResult(
            text="",
            confidence=Decimal("0.000"),
            page_status="failed",
            needs_review=True,
            language=None,
        )

    if timed_out:
        return OcrResult(
            text="",
            confidence=Decimal("0.000"),
            page_status="timed_out",
            needs_review=True,
            language=None,
        )

    if returncode != 0:
        return OcrResult(
            text="",
            confidence=Decimal("0.000"),
            page_status="failed",
            needs_review=True,
            language=None,
        )

    tsv_text = stdout_bytes.decode("utf-8", errors="replace")
    cleaned, conf = _parse_tesseract_tsv(tsv_text)
    script_lang = _detect_primary_script(cleaned)
    has_meaningful_chars = sum(1 for c in cleaned if c.isalnum()) >= 10

    if len(cleaned) >= 20 and conf >= Decimal("0.700") and has_meaningful_chars:
        return OcrResult(
            text=cleaned,
            confidence=conf,
            page_status="completed",
            needs_review=False,
            language=script_lang,
            raw_tsv=tsv_text,
        )

    return OcrResult(
        text=cleaned,
        confidence=conf,
        page_status="low_confidence",
        needs_review=True,
        language=script_lang,
        raw_tsv=tsv_text,
    )


async def ocr_page_with_routing(
    image_bytes: bytes,
    languages: str = "ara+eng",
    timeout_seconds: int | None = None,
) -> OcrResult:
    """
    Run Tesseract OCR, and if clear Urdu Nastaliq page signals are detected,
    route Urdu body regions through the local UTRNet-Large line recognizer
    (falling back to Tesseract urd+ara if UTRNet is unavailable).
    """
    ocr = await ocr_image_bytes(
        image_bytes, languages=languages, timeout_seconds=timeout_seconds
    )
    if (
        languages == settings.ocr_languages_arabic or "urd" in languages
    ) and has_urdu_page_signals(ocr.text):
        from app.services.urdu_ocr_service import (
            extract_heading_and_split_y,
            is_utrnet_available,
            run_utrnet_on_crops,
            segment_urdu_lines,
        )

        if is_utrnet_available() and ocr.raw_tsv:
            with Image.open(io.BytesIO(image_bytes)) as img:
                rgb_img = img.convert("RGB")
                heading_text, split_y = extract_heading_and_split_y(
                    ocr.raw_tsv, rgb_img.height
                )
                boxes = segment_urdu_lines(rgb_img, y_start=split_y)
                crops = [rgb_img.crop(b) for b in boxes]
            if crops:
                urdu_lines, utrnet_prob = await run_utrnet_on_crops(crops)
                if urdu_lines:
                    combined = (
                        f"{heading_text}\n" + "\n".join(urdu_lines)
                        if heading_text
                        else "\n".join(urdu_lines)
                    )
                    return OcrResult(
                        text=combined.strip(),
                        confidence=utrnet_prob,
                        page_status="low_confidence",
                        needs_review=True,
                        language="ar",
                        raw_tsv=ocr.raw_tsv,
                    )

        if languages == settings.ocr_languages_arabic and ocr.page_status == "low_confidence":
            return await ocr_image_bytes(
                image_bytes, languages="urd+ara", timeout_seconds=timeout_seconds
            )

    return ocr


def _render_pdf_page_sync(file_path: Path, page_index: int, dpi: int) -> bytes:
    pdf_doc = pdfium.PdfDocument(str(file_path))
    try:
        page = pdf_doc[page_index]
        try:
            scale = dpi / 72.0
            bitmap = page.render(scale=scale)
            try:
                pil_img = bitmap.to_pil()
                buf = io.BytesIO()
                pil_img.save(buf, format="PNG")
                return buf.getvalue()
            finally:
                bitmap.close()
        finally:
            page.close()
    finally:
        pdf_doc.close()


async def render_pdf_page_png(
    file_path: Path,
    page_index_zero_based: int,
    dpi: int | None = None,
) -> bytes:
    """Render a single PDF page to PNG bytes in a worker thread, closing resources immediately."""
    target_dpi = dpi or settings.ocr_dpi
    return await asyncio.to_thread(
        _render_pdf_page_sync,
        file_path,
        page_index_zero_based,
        target_dpi,
    )
