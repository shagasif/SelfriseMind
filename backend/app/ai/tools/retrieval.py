import re
import unicodedata
from dataclasses import dataclass
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.material import DocumentChunk, DocumentPage, Material

_VERIFIED_STATUSES = {"completed", "manually_corrected"}
_EXCLUDED_STATUSES = {"timed_out", "failed"}
_TASHKEEL_RE = re.compile(r"[\u064B-\u065F\u0670]")
_TOKEN_SPLIT_RE = re.compile(r"[^\w\u0600-\u06FF]+")
_EN_STOPWORDS = {
    "what", "does", "did", "the", "book", "say", "about", "explain", "tell",
    "how", "why", "when", "where", "who", "which", "with", "from", "this",
    "that", "these", "those", "into", "for", "and", "are", "was", "were",
    "can", "could", "would", "should", "you", "your", "please", "page",
    "mean", "means", "meaning", "briefly", "simple", "steps", "give",
}


def _strip_tashkeel(text: str) -> str:
    return _TASHKEEL_RE.sub("", unicodedata.normalize("NFKC", text))


def _extract_search_tokens(query: str) -> list[str]:
    """Extract meaningful tokens, filtering English stopwords and prioritizing Arabic-script."""
    raw_tokens = [t for t in _TOKEN_SPLIT_RE.split(query.strip()) if t]
    arabic_tokens: list[str] = []
    latin_tokens: list[str] = []
    seen: set[str] = set()

    for tok in raw_tokens:
        norm = _strip_tashkeel(tok).lower()
        if not norm or norm in seen:
            continue
        has_arabic = any("\u0600" <= ch <= "\u06FF" for ch in norm)
        if has_arabic:
            if len(norm) >= 2:
                seen.add(norm)
                arabic_tokens.append(norm)
        else:
            if len(norm) >= 3 and norm not in _EN_STOPWORDS:
                seen.add(norm)
                latin_tokens.append(norm)

    return (arabic_tokens + latin_tokens)[:8]


@dataclass
class RetrievedChunk:
    """Workspace-scoped retrieved passage with OCR reliability metadata."""

    chunk_id: UUID | None
    material_id: UUID
    material_title: str
    page_number: int
    heading_path: str | None
    content: str
    relevance_score: Decimal
    page_status: str
    is_verified: bool
    needs_review: bool


async def workspace_has_ready_materials(db: AsyncSession, workspace_id: UUID) -> bool:
    """Return True when the workspace has at least one processed material with pages."""
    count = await db.scalar(
        select(func.count())
        .select_from(DocumentPage)
        .join(Material, Material.id == DocumentPage.material_id)
        .where(
            DocumentPage.workspace_id == workspace_id,
            Material.deleted_at.is_(None),
            Material.processing_status.in_(["ready", "needs_review"]),
        )
    )
    return (count or 0) > 0


async def retrieve_workspace_chunks(
    db: AsyncSession,
    workspace_id: UUID,
    query: str,
    top_k: int = 8,
    topic_id: UUID | None = None,
) -> list[RetrievedChunk]:
    """Retrieve relevant chunks scoped strictly to workspace_id, respecting OCR page status."""
    cleaned = query.strip()
    if not cleaned:
        return []

    tokens = _extract_search_tokens(cleaned)
    ts_input = " ".join(tokens) if tokens else cleaned
    ts_query = func.plainto_tsquery("simple", ts_input)
    rank_expr = func.ts_rank(DocumentChunk.content_tsv, ts_query)

    stmt = (
        select(
            DocumentChunk,
            Material.title,
            DocumentPage.page_status,
            DocumentPage.needs_review,
            rank_expr.label("score"),
        )
        .join(Material, Material.id == DocumentChunk.material_id)
        .outerjoin(
            DocumentPage,
            (DocumentPage.material_id == DocumentChunk.material_id)
            & (DocumentPage.page_number == DocumentChunk.page_start),
        )
        .where(
            DocumentChunk.workspace_id == workspace_id,
            Material.deleted_at.is_(None),
            DocumentChunk.content_tsv.op("@@")(ts_query),
        )
    )
    if topic_id is not None:
        stmt = stmt.where(DocumentChunk.topic_id == topic_id)

    stmt = stmt.order_by(rank_expr.desc()).limit(top_k * 2)
    rows = list((await db.execute(stmt)).all())

    # OR-based & diacritic-insensitive Arabic fallback when strict AND tsvector misses
    if not rows and tokens:
        norm_content_expr = func.regexp_replace(
            DocumentChunk.content, r"[\u064B-\u065F\u0670]", "", "g"
        )
        ilike_clauses = [norm_content_expr.ilike(f"%{tok}%") for tok in tokens]
        fb_stmt = (
            select(
                DocumentChunk,
                Material.title,
                DocumentPage.page_status,
                DocumentPage.needs_review,
            )
            .join(Material, Material.id == DocumentChunk.material_id)
            .outerjoin(
                DocumentPage,
                (DocumentPage.material_id == DocumentChunk.material_id)
                & (DocumentPage.page_number == DocumentChunk.page_start),
            )
            .where(
                DocumentChunk.workspace_id == workspace_id,
                Material.deleted_at.is_(None),
                or_(*ilike_clauses),
            )
        )
        if topic_id is not None:
            fb_stmt = fb_stmt.where(DocumentChunk.topic_id == topic_id)

        fb_rows = list((await db.execute(fb_stmt.limit(top_k * 4))).all())
        scored_fb = []
        for chunk, title, p_status, n_rev in fb_rows:
            norm_text = _strip_tashkeel(chunk.content).lower()
            hits = sum(1 for tok in tokens if tok in norm_text)
            score = min(0.95, 0.25 + 0.15 * hits)
            scored_fb.append((chunk, title, p_status, n_rev, score))
        scored_fb.sort(key=lambda item: item[4], reverse=True)
        rows = scored_fb[: top_k * 2]

    verified: list[RetrievedChunk] = []
    unverified: list[RetrievedChunk] = []

    for chunk, mat_title, page_status, needs_review, score in rows:
        status_val = page_status or "completed"
        if status_val in _EXCLUDED_STATUSES:
            continue
        is_ver = status_val in _VERIFIED_STATUSES and not bool(needs_review)
        item = RetrievedChunk(
            chunk_id=chunk.id,
            material_id=chunk.material_id,
            material_title=mat_title,
            page_number=chunk.page_start,
            heading_path=chunk.heading_path,
            content=chunk.content,
            relevance_score=Decimal(f"{min(1.0, max(0.0, float(score or 0.0))):.4f}"),
            page_status=status_val,
            is_verified=is_ver,
            needs_review=bool(needs_review),
        )
        if is_ver:
            verified.append(item)
        else:
            unverified.append(item)

    # Prioritize verified passages; include low-confidence OCR only as fallback
    combined = verified[:top_k]
    if len(combined) < top_k:
        combined.extend(unverified[: top_k - len(combined)])
    return combined


async def get_page_for_explain(
    db: AsyncSession,
    workspace_id: UUID,
    material_id: UUID,
    page_number: int,
) -> tuple[list[RetrievedChunk], str | None]:
    """Load a specific page for 'Explain This Page', enforcing workspace & OCR status."""
    row = (
        await db.execute(
            select(DocumentPage, Material.title)
            .join(Material, Material.id == DocumentPage.material_id)
            .where(
                DocumentPage.workspace_id == workspace_id,
                DocumentPage.material_id == material_id,
                DocumentPage.page_number == page_number,
                Material.deleted_at.is_(None),
            )
        )
    ).first()
    if row is None:
        return [], "not_found"

    page, mat_title = row
    if page.page_status in _EXCLUDED_STATUSES:
        return [], page.page_status

    text = page.corrected_text if page.corrected_text is not None else page.extracted_text
    if not text.strip():
        return [], "empty"

    is_ver = page.page_status in _VERIFIED_STATUSES and not page.needs_review
    chunk = RetrievedChunk(
        chunk_id=None,
        material_id=material_id,
        material_title=mat_title,
        page_number=page.page_number,
        heading_path=None,
        content=text[:3000],
        relevance_score=Decimal("1.0000"),
        page_status=page.page_status,
        is_verified=is_ver,
        needs_review=page.needs_review,
    )
    return [chunk], page.page_status
