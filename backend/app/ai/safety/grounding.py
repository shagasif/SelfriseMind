from app.ai.tools.retrieval import RetrievedChunk


def verify_citations_and_grounding(
    retrieved: list[RetrievedChunk],
    answer_mode: str,
    used_general_knowledge: bool = False,
) -> tuple[list[RetrievedChunk], str]:
    """Filter citations strictly to retrieved workspace chunks and compute grounding_status."""
    if not retrieved:
        if answer_mode == "source_only":
            return [], "insufficient_source"
        return [], "general_knowledge"

    has_verified = any(c.is_verified for c in retrieved)
    # Deduplicate by (material_id, page_number) preserving order
    seen: set[tuple[str, int]] = set()
    unique_citations: list[RetrievedChunk] = []
    for chunk in retrieved:
        key = (str(chunk.material_id), chunk.page_number)
        if key in seen:
            continue
        seen.add(key)
        unique_citations.append(chunk)

    if not has_verified or used_general_knowledge or answer_mode == "mixed_labeled":
        return unique_citations, "partially_grounded" if has_verified else "partially_grounded"
    return unique_citations, "grounded"
