from collections.abc import AsyncIterator
from pathlib import Path

from app.ai.llm.gateway import complete_chat, stream_chat
from app.ai.safety.grounding import verify_citations_and_grounding
from app.ai.safety.injection_guard import sanitize_source_text
from app.ai.tools.retrieval import RetrievedChunk

_PROMPT_PATH = Path(__file__).resolve().parents[1] / "prompts" / "teaching.v1.md"

_LANGUAGE_INSTRUCTIONS = {
    "en": "Respond in clear, beginner-friendly English.",
    "ur": "Respond in clear Urdu script (اردو) suitable for right-to-left reading.",
    "roman_ur": "Respond in natural Roman Urdu (Urdu written in the Latin alphabet, e.g., 'Yeh concept is tarah kaam karta hai...').",
    "ar": "Respond in clear Arabic (العربية) suitable for right-to-left reading.",
}

_ACTION_INSTRUCTIONS = {
    "ask_book": "Answer the learner's question directly from their uploaded book passages.",
    "explain_page": "Explain the provided page step-by-step in simple terms, highlighting key ideas.",
    "teach_again": "Re-explain the concept from the previous turn using a fresh, simpler analogy and different wording.",
    "explain_examples": "Explain the concept using concrete, step-by-step worked examples.",
    "simplify": "Simplify the explanation into short, easy bullet points for a beginner.",
    "test_understanding": "Ask 3 short check-for-understanding questions based on the passages (do not reveal answers until the learner replies).",
    "free_chat": "Help the learner with their question while staying grounded in their workspace materials.",
}


def load_system_prompt() -> str:
    return _PROMPT_PATH.read_text(encoding="utf-8").strip()


async def rewrite_search_query(
    user_content: str,
    recent_messages: list[dict[str, str]],
    learning_action: str,
) -> str:
    """Turn follow-ups or Roman Urdu queries into clean search keywords."""
    if learning_action != "teach_again" and len(user_content.split()) >= 3:
        return user_content
    if not recent_messages:
        return user_content
    last_turns = "\n".join(f"{m['role']}: {m['content'][:200]}" for m in recent_messages[-4:])
    try:
        rewritten = await complete_chat(
            [
                {
                    "role": "system",
                    "content": "Rewrite the learner's latest message into a short 3-8 word search query for their textbook. Output ONLY the search query.",
                },
                {"role": "user", "content": f"History:\n{last_turns}\n\nLatest: {user_content}"},
            ],
            temperature=0.0,
        )
        return rewritten or user_content
    except Exception:
        return user_content


def build_teaching_messages(
    user_content: str,
    retrieved: list[RetrievedChunk],
    recent_messages: list[dict[str, str]],
    answer_mode: str,
    learning_action: str,
    language: str,
    learner_level: str | None = None,
) -> list[dict[str, str]]:
    """Build safe, grounded chat messages for local Ollama."""
    system_parts = [
        load_system_prompt(),
        f"Current answer_mode: {answer_mode}",
        _LANGUAGE_INSTRUCTIONS.get(language, _LANGUAGE_INSTRUCTIONS["en"]),
        _ACTION_INSTRUCTIONS.get(learning_action, _ACTION_INSTRUCTIONS["free_chat"]),
    ]
    if learner_level:
        system_parts.append(f"Learner level: {learner_level}.")

    passages_block: list[str] = []
    for idx, ch in enumerate(retrieved, start=1):
        status_tag = (
            "[Verified Source]"
            if ch.is_verified
            else "[Unverified OCR — low confidence: warn learner to verify in Page Viewer]"
        )
        safe_text = sanitize_source_text(ch.content)
        passages_block.append(
            f"<source_passage index=\"{idx}\" material=\"{ch.material_title}\" page=\"{ch.page_number}\" reliability=\"{status_tag}\">\n"
            f"{safe_text}\n"
            f"</source_passage>"
        )

    context_msg = (
        "Retrieved workspace passages:\n\n" + "\n\n".join(passages_block)
        if passages_block
        else "No matching passages were found in the uploaded workspace materials."
    )

    messages: list[dict[str, str]] = [{"role": "system", "content": "\n\n".join(system_parts)}]
    for m in recent_messages[-6:]:
        if m["role"] in {"user", "assistant"}:
            messages.append({"role": m["role"], "content": m["content"]})

    messages.append(
        {
            "role": "user",
            "content": f"{context_msg}\n\nLearner request:\n{user_content}",
        }
    )
    return messages


async def generate_teacher_stream(
    user_content: str,
    retrieved: list[RetrievedChunk],
    recent_messages: list[dict[str, str]],
    answer_mode: str,
    learning_action: str,
    language: str,
    page_explain_status: str | None = None,
    learner_level: str | None = None,
) -> tuple[AsyncIterator[str], list[RetrievedChunk], str, str | None]:
    """Prepare streaming generator, verified citations, grounding_status, and general_knowledge_note."""
    if page_explain_status in {"timed_out", "failed", "empty", "not_found"}:
        msg = (
            "I could not read this page reliably because its extraction "
            f"status is '{page_explain_status}'. Please retry OCR or enter the page text manually in the Page Viewer."
        )

        async def _static_page_err() -> AsyncIterator[str]:
            yield msg

        return _static_page_err(), [], "insufficient_source", None

    if not retrieved and answer_mode == "source_only":
        refusal = (
            "Your uploaded material does not contain enough information to answer this in source-only mode. "
            "You can upload a relevant resource or switch the workspace answer mode to mixed."
        )

        async def _static_refusal() -> AsyncIterator[str]:
            yield refusal

        return _static_refusal(), [], "insufficient_source", None

    citations, grounding_status = verify_citations_and_grounding(
        retrieved,
        answer_mode=answer_mode,
        used_general_knowledge=(not retrieved and answer_mode == "mixed_labeled"),
    )
    gk_note: str | None = None
    if not retrieved and answer_mode == "mixed_labeled":
        gk_note = "No matching passage was found in your book; this explanation uses general knowledge."
    elif any(not c.is_verified for c in citations):
        gk_note = "Some cited pages have low OCR confidence; please verify them in the Page Viewer."

    prompt_messages = build_teaching_messages(
        user_content=user_content,
        retrieved=retrieved,
        recent_messages=recent_messages,
        answer_mode=answer_mode,
        learning_action=learning_action,
        language=language,
        learner_level=learner_level,
    )
    token_stream = stream_chat(prompt_messages, temperature=0.2)
    return token_stream, citations, grounding_status, gk_note
