import argparse
import asyncio
import json
import re
import sys
import unicodedata
from dataclasses import dataclass
from pathlib import Path

_TASHKEEL_RE = re.compile(r"[\u064B-\u065F\u0670]")
_LAYOUT_BRACKETS_RE = re.compile(r"\(\(|\)\)")
_WHITESPACE_RE = re.compile(r"\s+")
_AR_PUNCT = set("،؛؟.:!«»-–—()[]{}\"'")


@dataclass
class EditStats:
    distance: int
    substitutions: int
    insertions: int
    deletions: int
    harakat_errors: int
    punctuation_errors: int


def normalize_base(text: str) -> str:
    """Apply NFKC, strip only (( and )), and collapse whitespace."""
    nfkc = unicodedata.normalize("NFKC", text)
    no_brackets = _LAYOUT_BRACKETS_RE.sub("", nfkc)
    return _WHITESPACE_RE.sub(" ", no_brackets).strip()


def normalize_diacritic_insensitive(text: str) -> str:
    return _WHITESPACE_RE.sub(" ", _TASHKEEL_RE.sub("", normalize_base(text))).strip()


def normalize_orthographic(text: str) -> str:
    """Normalize Alef variants, Yaa/Alef Maqsura, and Taa Marbuta (secondary metric only)."""
    s = normalize_diacritic_insensitive(text)
    s = re.sub(r"[أإآٱ]", "ا", s)
    s = s.replace("ى", "ي").replace("ة", "ه")
    return s


def _is_harakat(ch: str) -> bool:
    return bool(ch and _TASHKEEL_RE.match(ch))


def levenshtein_with_ops(hyp: str, ref: str) -> EditStats:
    """Character-level Levenshtein distance with S/I/D and measured error categories."""
    m, n = len(hyp), len(ref)
    dp = [[0] * (n + 1) for _ in range(m + 1)]
    for i in range(m + 1):
        dp[i][0] = i
    for j in range(n + 1):
        dp[0][j] = j

    for i in range(1, m + 1):
        ch_h = hyp[i - 1]
        for j in range(1, n + 1):
            cost = 0 if ch_h == ref[j - 1] else 1
            dp[i][j] = min(
                dp[i - 1][j] + 1,       # deletion from hyp / insertion relative to ref
                dp[i][j - 1] + 1,       # deletion from ref
                dp[i - 1][j - 1] + cost # sub or match
            )

    # Backtrace
    i, j = m, n
    subs = ins = dels = harakat_err = punct_err = 0
    while i > 0 or j > 0:
        if i > 0 and j > 0 and hyp[i - 1] == ref[j - 1] and dp[i][j] == dp[i - 1][j - 1]:
            i -= 1
            j -= 1
        elif i > 0 and j > 0 and dp[i][j] == dp[i - 1][j - 1] + 1:
            subs += 1
            if _is_harakat(hyp[i - 1]) or _is_harakat(ref[j - 1]):
                harakat_err += 1
            elif hyp[i - 1] in _AR_PUNCT or ref[j - 1] in _AR_PUNCT:
                punct_err += 1
            i -= 1
            j -= 1
        elif i > 0 and dp[i][j] == dp[i - 1][j] + 1:
            ins += 1
            if _is_harakat(hyp[i - 1]):
                harakat_err += 1
            elif hyp[i - 1] in _AR_PUNCT:
                punct_err += 1
            i -= 1
        else:
            dels += 1
            if _is_harakat(ref[j - 1]):
                harakat_err += 1
            elif ref[j - 1] in _AR_PUNCT:
                punct_err += 1
            j -= 1

    return EditStats(
        distance=dp[m][n],
        substitutions=subs,
        insertions=ins,
        deletions=dels,
        harakat_errors=harakat_err,
        punctuation_errors=punct_err,
    )


def word_error_rate(hyp: str, ref: str) -> tuple[int, int]:
    hw = hyp.split()
    rw = ref.split()
    m, n = len(hw), len(rw)
    dp = [[0] * (n + 1) for _ in range(m + 1)]
    for i in range(m + 1):
        dp[i][0] = i
    for j in range(n + 1):
        dp[0][j] = j
    for i in range(1, m + 1):
        for j in range(1, n + 1):
            cost = 0 if hw[i - 1] == rw[j - 1] else 1
            dp[i][j] = min(dp[i - 1][j] + 1, dp[i][j - 1] + 1, dp[i - 1][j - 1] + cost)
    return dp[m][n], n


async def _load_hyp_from_db(material_id: str, page_numbers: list[int]) -> dict[int, str]:
    """Strictly read-only SELECT from document_pages."""
    from sqlalchemy import select
    from app.db.session import AsyncSessionLocal, engine
    from app.models.material import DocumentPage

    out: dict[int, str] = {}
    async with AsyncSessionLocal() as db:
        rows = list(
            await db.scalars(
                select(DocumentPage).where(
                    DocumentPage.material_id == material_id,
                    DocumentPage.page_number.in_(page_numbers),
                )
            )
        )
        for row in rows:
            out[row.page_number] = row.extracted_text
    await engine.dispose()
    return out


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="Read-only Arabic OCR evaluation harness")
    parser.add_argument(
        "--manifest",
        default=str(Path(__file__).resolve().parent / "manifest.json"),
    )
    parser.add_argument("--hyp-dir", default=None)
    parser.add_argument("--material-id", default=None)
    args = parser.parse_args()

    eval_root = Path(args.manifest).resolve().parent
    manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    target_cer = float(manifest.get("primary_raw_cer_target", 0.12))
    pages = manifest["pages"]

    db_hyps: dict[int, str] = {}
    if args.material_id:
        db_hyps = asyncio.run(_load_hyp_from_db(args.material_id, [p["page_number"] for p in pages]))

    valid_gold_count = 0
    pending_pages: list[int] = []

    raw_dist_sum = raw_len_sum = 0
    di_dist_sum = di_len_sum = 0
    orth_dist_sum = orth_len_sum = 0
    wer_dist_sum = wer_len_sum = 0
    total_sub = total_ins = total_del = total_har = total_punct = 0

    worst_page: tuple[int, float] | None = None

    print(f"=== OCR Evaluation: {manifest['book_title']} ===")
    print(f"Primary Target: Raw CER <= {target_cer * 100:.1f}%\n")

    for entry in pages:
        pno = int(entry["page_number"])
        gold_path = eval_root / entry["gold_file"]
        gold_raw_text = gold_path.read_text(encoding="utf-8") if gold_path.is_file() else ""
        if not gold_raw_text.strip():
            pending_pages.append(pno)
            print(f"Page {pno}: PENDING (empty gold file: {entry['gold_file']})")
            continue

        valid_gold_count += 1
        if args.material_id:
            hyp_raw_text = db_hyps.get(pno, "")
        else:
            hyp_base = Path(args.hyp_dir) if args.hyp_dir else eval_root
            hyp_path = hyp_base / Path(entry["hyp_file"]).name if args.hyp_dir else eval_root / entry["hyp_file"]
            hyp_raw_text = hyp_path.read_text(encoding="utf-8") if hyp_path.is_file() else ""

        g_raw = normalize_base(gold_raw_text)
        h_raw = normalize_base(hyp_raw_text)
        raw_stats = levenshtein_with_ops(h_raw, g_raw)

        g_di = normalize_diacritic_insensitive(gold_raw_text)
        h_di = normalize_diacritic_insensitive(hyp_raw_text)
        di_stats = levenshtein_with_ops(h_di, g_di)

        g_orth = normalize_orthographic(gold_raw_text)
        h_orth = normalize_orthographic(hyp_raw_text)
        orth_stats = levenshtein_with_ops(h_orth, g_orth)

        w_dist, w_len = word_error_rate(h_raw, g_raw)

        page_raw_cer = raw_stats.distance / max(1, len(g_raw))
        page_di_cer = di_stats.distance / max(1, len(g_di))
        page_orth_cer = orth_stats.distance / max(1, len(g_orth))
        page_wer = w_dist / max(1, w_len)

        if worst_page is None or page_raw_cer > worst_page[1]:
            worst_page = (pno, page_raw_cer)

        raw_dist_sum += raw_stats.distance
        raw_len_sum += len(g_raw)
        di_dist_sum += di_stats.distance
        di_len_sum += len(g_di)
        orth_dist_sum += orth_stats.distance
        orth_len_sum += len(g_orth)
        wer_dist_sum += w_dist
        wer_len_sum += w_len

        total_sub += raw_stats.substitutions
        total_ins += raw_stats.insertions
        total_del += raw_stats.deletions
        total_har += raw_stats.harakat_errors
        total_punct += raw_stats.punctuation_errors

        print(
            f"Page {pno}: Raw_CER={page_raw_cer*100:.2f}% | Diacritic_Insensitive_CER={page_di_cer*100:.2f}% "
            f"| Orthographic_CER={page_orth_cer*100:.2f}% | WER={page_wer*100:.2f}% "
            f"| S={raw_stats.substitutions} I={raw_stats.insertions} D={raw_stats.deletions} "
            f"(Measured: harakat={raw_stats.harakat_errors}, punct={raw_stats.punctuation_errors})"
        )

    print("\n=== Summary ===")
    print(f"Valid gold pages: {valid_gold_count}/{len(pages)} | Pending pages: {pending_pages}")

    if valid_gold_count > 0:
        agg_raw = raw_dist_sum / max(1, raw_len_sum)
        agg_di = di_dist_sum / max(1, di_len_sum)
        agg_orth = orth_dist_sum / max(1, orth_len_sum)
        agg_wer = wer_dist_sum / max(1, wer_len_sum)
        print(f"Aggregate Raw CER (Primary):            {agg_raw*100:.2f}% ({raw_dist_sum}/{raw_len_sum})")
        print(f"Aggregate Diacritic-Insensitive CER:    {agg_di*100:.2f}% ({di_dist_sum}/{di_len_sum})")
        print(f"Aggregate Orthographic-Normalized CER:  {agg_orth*100:.2f}% ({orth_dist_sum}/{orth_len_sum})")
        print(f"Aggregate WER:                          {agg_wer*100:.2f}% ({wer_dist_sum}/{wer_len_sum})")
        print(f"Measured Errors (Raw): S={total_sub}, I={total_ins}, D={total_del}, harakat={total_har}, punctuation={total_punct}")
        if worst_page is not None:
            print(f"Worst Page: Page {worst_page[0]} (Raw CER={worst_page[1]*100:.2f}%)")

    if pending_pages or valid_gold_count == 0:
        print("Decision: INCOMPLETE — NOT EVALUATED")
    else:
        agg_raw = raw_dist_sum / max(1, raw_len_sum)
        decision = "PASS" if agg_raw <= target_cer else "FAIL"
        print(f"Decision: {decision}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
