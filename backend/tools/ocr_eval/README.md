# SelfriseMind — Read-Only OCR Evaluation Harness

This directory evaluates Arabic OCR quality without modifying database records, re-running OCR, or changing application code.

## Rules & Safeguards
1. **Human-Verified Gold Text Only:** Files in `gold/` must contain manually transcribed Arabic text. Never generate, reconstruct, translate, or auto-correct gold text with AI or OCR. Empty gold files are excluded from CER/WER calculations.
2. **Three Distinct Metrics (`NFKC` + whitespace collapse + stripping only `((` and `))`):**
   - **Raw CER (Primary Target `≤ 12.0%`):** Preserves all Arabic letters, *tashkeel* (harakat), and punctuation.
   - **Diacritic-Insensitive CER:** Strips *tashkeel* (`\u064B-\u065F`, `\u0670`) only.
   - **Orthographic-Normalized CER:** Additionally normalizes Alef variants (`أ إ آ ٱ` → `ا`), Alef Maqsura (`ى` → `ي`), and Taa Marbuta (`ة` → `ه`). Never used as the primary 12% accuracy target.
3. **Fair Aggregation:** `Aggregate CER = sum(edit_distance) / sum(gold_chars)` (not a simple average of per-page percentages).
4. **Decision Rule:** `PASS` or `FAIL` is emitted only when **all** pages in `manifest.json` have non-empty human-verified gold text. Otherwise the decision is **`INCOMPLETE — NOT EVALUATED`**.

## Usage
```powershell
cd d:\Vibe-Coding\SelfriseMind\backend
.\.venv\Scripts\python.exe tools\ocr_eval\evaluate_ocr.py --hyp-dir tools\ocr_eval\hyp
```
(Or pass `--material-id <uuid>` to read `document_pages.extracted_text` via a strictly read-only `SELECT`.)
