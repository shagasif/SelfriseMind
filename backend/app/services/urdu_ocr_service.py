import asyncio
import csv
import io
import json
import subprocess
import tempfile
from decimal import Decimal
from pathlib import Path

from PIL import Image

_BACKEND_DIR = Path(__file__).resolve().parents[2]
_UTRNET_EXP_DIR = _BACKEND_DIR / "tools" / "ocr_eval" / "experiments" / "utrnet_page15"
_UTRNET_PYTHON = _UTRNET_EXP_DIR / ".venv_utrnet" / "Scripts" / "python.exe"
_UTRNET_WORKER = _UTRNET_EXP_DIR / "utrnet_worker.py"
_UTRNET_CKPT = _UTRNET_EXP_DIR / "model" / "best_norm_ED.pth"

_URDU_HEADING_TOKENS = ("الأردية", "الأردو", "أردو", "اردو", "urdu")


def is_utrnet_available() -> bool:
    """Return True if the isolated UTRNet-Large runtime and checkpoint exist locally."""
    return _UTRNET_PYTHON.is_file() and _UTRNET_WORKER.is_file() and _UTRNET_CKPT.is_file()


def extract_heading_and_split_y(
    tsv_text: str,
    image_height: int,
) -> tuple[str, int]:
    """
    Extract Arabic heading lines from Tesseract TSV up to the Urdu instruction line
    (e.g., 'ترجم من الأردية إلى العربية:') and return (heading_text, split_y_px).
    """
    reader = csv.DictReader(io.StringIO(tsv_text), delimiter="\t", quoting=csv.QUOTE_NONE)
    lines_map: dict[tuple[str, str, str], dict] = {}

    for row in reader:
        raw_word = (row.get("text") or "").strip()
        if not raw_word:
            continue
        key = (
            row.get("block_num", "0"),
            row.get("par_num", "0"),
            row.get("line_num", "0"),
        )
        top = int(row.get("top") or 0)
        height = int(row.get("height") or 0)
        entry = lines_map.setdefault(
            key, {"words": [], "top": top, "bottom": top + height}
        )
        entry["words"].append(raw_word)
        entry["top"] = min(entry["top"], top)
        entry["bottom"] = max(entry["bottom"], top + height)

    ordered_lines = sorted(lines_map.values(), key=lambda x: x["top"])
    heading_lines: list[str] = []
    split_y = 0

    for line in ordered_lines:
        line_str = " ".join(line["words"])
        # Stop right after the Urdu-instruction heading line
        if any(tok in line_str.lower() for tok in _URDU_HEADING_TOKENS):
            heading_lines.append(line_str)
            split_y = max(split_y, line["bottom"] + 8)
            break
        # Keep top header/exercise lines above the Urdu body
        if line["top"] < int(image_height * 0.25):
            heading_lines.append(line_str)
            split_y = max(split_y, line["bottom"] + 8)

    if split_y == 0:
        split_y = int(image_height * 0.12)

    return "\n".join(heading_lines).strip(), split_y


def segment_urdu_lines(
    image: Image.Image,
    y_start: int = 0,
    y_end: int | None = None,
) -> list[tuple[int, int, int, int]]:
    """
    Segment dark-ink Urdu Nastaliq text lines using horizontal projection and
    valley splitting, ignoring colored dotted answer lines and gradient backgrounds.
    Returns (x0, y0, x1, y1) bounding boxes in top-to-bottom reading order.
    """
    rgb = image.convert("RGB")
    w, h = rgb.size
    px = rgb.load()
    x_min_scan = int(w * 0.06)
    x_max_scan = int(w * 0.94)
    y0_scan = max(0, y_start)
    y1_scan = min(int(h * 0.90) if y_end is None else y_end, h)

    def _row_dark_ink(y: int) -> int:
        cnt = 0
        for x in range(x_min_scan, x_max_scan, 2):
            r, g, b = px[x, y]
            if r < 105 and g < 105 and b < 105:
                cnt += 1
        return cnt

    # Group contiguous rows containing dark ink
    raw_bands: list[tuple[int, int]] = []
    in_line = False
    band_start = 0
    for y in range(y0_scan, y1_scan):
        if _row_dark_ink(y) >= 6:
            if not in_line:
                in_line = True
                band_start = y
        elif in_line:
            in_line = False
            if y - band_start >= 15:
                raw_bands.append((band_start, y))
    if in_line and y1_scan - band_start >= 15:
        raw_bands.append((band_start, y1_scan))

    # Merge tiny vertical gaps (detached diacritics/nuqte <= 10 px)
    merged: list[tuple[int, int]] = []
    for s, e in raw_bands:
        if merged and s - merged[-1][1] <= 10:
            merged[-1] = (merged[-1][0], e)
        else:
            merged.append((s, e))

    # Split abnormally tall bands (> 135 px) where two Nastaliq lines touch vertically
    final_bands: list[tuple[int, int]] = []
    stack = list(merged)
    while stack:
        s, e = stack.pop(0)
        if e - s > 135:
            mid_lo = s + int((e - s) * 0.30)
            mid_hi = s + int((e - s) * 0.70)
            split_y = min(range(mid_lo, mid_hi), key=_row_dark_ink)
            if split_y - s >= 20 and e - split_y >= 20:
                stack.insert(0, (split_y, e))
                stack.insert(0, (s, split_y))
                continue
        final_bands.append((s, e))

    boxes: list[tuple[int, int, int, int]] = []
    for s, e in final_bands:
        xs: list[int] = []
        yy0 = max(0, s - 8)
        yy1 = min(h, e + 8)
        for y in range(yy0, yy1):
            for x in range(x_min_scan, x_max_scan):
                r, g, b = px[x, y]
                # Dark ink or red/blue item numbers (1): (2): (3):
                if (
                    (r < 120 and g < 120 and b < 120)
                    or (r > 160 and g < 90 and b < 90)
                    or (b > 140 and r < 80)
                ):
                    xs.append(x)
        if not xs:
            continue
        x0 = max(0, min(xs) - 16)
        x1 = min(w, max(xs) + 16)
        if x1 - x0 >= 40:
            boxes.append((x0, max(0, s - 10), x1, min(h, e + 10)))

    return boxes


def _run_utrnet_sync(crops: list[Image.Image]) -> tuple[list[str], Decimal]:
    if not crops or not is_utrnet_available():
        return [], Decimal("0.000")

    with tempfile.TemporaryDirectory(prefix="utrnet_lines_") as tmpdir:
        tmp_path = Path(tmpdir)
        for idx, crop in enumerate(crops, 1):
            crop.save(tmp_path / f"line_{idx:03d}.png", format="PNG")

        proc = subprocess.run(
            [str(_UTRNET_PYTHON), str(_UTRNET_WORKER), "--lines-dir", str(tmp_path)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=90,
            check=True,
        )
        payload = json.loads(proc.stdout.strip().splitlines()[-1])
        lines = [item["text"] for item in payload.get("lines", [])]
        mean_prob = float(payload.get("mean_prob", 0.0))
        return lines, Decimal(f"{mean_prob:.3f}")


async def run_utrnet_on_crops(crops: list[Image.Image]) -> tuple[list[str], Decimal]:
    """Run UTRNet-Large on segmented Urdu line crops in the isolated CPU worker."""
    return await asyncio.to_thread(_run_utrnet_sync, crops)
