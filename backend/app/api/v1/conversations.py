import json
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.agents.teaching import generate_teacher_stream, rewrite_search_query
from app.ai.llm.gateway import OllamaUnavailableError
from app.ai.tools.retrieval import (
    get_page_for_explain,
    retrieve_workspace_chunks,
    workspace_has_ready_materials,
)
from app.api.deps import WorkspaceContext, get_workspace_context
from app.core.config import settings
from app.core.errors import AppError
from app.db.session import AsyncSessionLocal, get_db
from app.models.conversation import Conversation, Message, MessageCitation
from app.models.material import Material
from app.models.topic import Topic
from app.models.workspace import WorkspaceSettings
from app.schemas.conversation import (
    CitationResponse,
    ConversationCreateRequest,
    ConversationDetailResponse,
    ConversationListResponse,
    ConversationResponse,
    ConversationUpdateRequest,
    MessageFeedbackRequest,
    MessageResponse,
    SendMessageRequest,
)

router = APIRouter(prefix="/workspaces/{workspace_id}", tags=["ai-teacher"])


async def _get_owned_conversation(
    db: AsyncSession, ctx: WorkspaceContext, conversation_id: UUID
) -> Conversation:
    conv = await db.scalar(
        select(Conversation).where(
            Conversation.id == conversation_id,
            Conversation.workspace_id == ctx.workspace_id,
            Conversation.user_id == ctx.owner_id,
        )
    )
    if conv is None:
        raise AppError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="CONVERSATION_NOT_FOUND",
            message="Conversation not found.",
        )
    return conv


def _sse_event(event_name: str, data: dict) -> str:
    return f"event: {event_name}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@router.post(
    "/conversations",
    response_model=ConversationResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_conversation(
    payload: ConversationCreateRequest,
    ctx: Annotated[WorkspaceContext, Depends(get_workspace_context)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ConversationResponse:
    """Start a new AI Teacher conversation inside the owned workspace."""
    if payload.topic_id is not None:
        topic = await db.scalar(
            select(Topic).where(
                Topic.id == payload.topic_id,
                Topic.workspace_id == ctx.workspace_id,
                Topic.deleted_at.is_(None),
            )
        )
        if topic is None:
            raise AppError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="TOPIC_NOT_FOUND",
                message="Topic not found in this workspace.",
            )

    conv = Conversation(
        workspace_id=ctx.workspace_id,
        user_id=ctx.owner_id,
        title=payload.title.strip() if payload.title else None,
        mode="teacher",
        topic_id=payload.topic_id,
        revision_item_id=payload.revision_item_id,
    )
    db.add(conv)
    await db.commit()
    await db.refresh(conv)
    return ConversationResponse.model_validate(conv)


@router.get("/conversations", response_model=ConversationListResponse)
async def list_conversations(
    ctx: Annotated[WorkspaceContext, Depends(get_workspace_context)],
    db: Annotated[AsyncSession, Depends(get_db)],
    include_archived: bool = Query(default=False),
) -> ConversationListResponse:
    """List AI Teacher conversations in the workspace."""
    stmt = select(Conversation).where(
        Conversation.workspace_id == ctx.workspace_id,
        Conversation.user_id == ctx.owner_id,
    )
    if not include_archived:
        stmt = stmt.where(Conversation.archived_at.is_(None))
    rows = list(await db.scalars(stmt.order_by(Conversation.updated_at.desc())))
    return ConversationListResponse(
        items=[ConversationResponse.model_validate(c) for c in rows]
    )


@router.get("/conversations/{conversation_id}", response_model=ConversationDetailResponse)
async def get_conversation(
    conversation_id: UUID,
    ctx: Annotated[WorkspaceContext, Depends(get_workspace_context)],
    db: Annotated[AsyncSession, Depends(get_db)],
    limit: int = Query(default=50, ge=1, le=200),
) -> ConversationDetailResponse:
    """Fetch conversation metadata, messages, and normalized citations."""
    conv = await _get_owned_conversation(db, ctx, conversation_id)
    msgs = list(
        await db.scalars(
            select(Message)
            .where(Message.conversation_id == conv.id)
            .order_by(Message.created_at.asc())
            .limit(limit)
        )
    )
    msg_ids = [m.id for m in msgs]
    citations_by_msg: dict[UUID, list[CitationResponse]] = {}
    if msg_ids:
        cit_rows = (
            await db.execute(
                select(MessageCitation, Material.title)
                .outerjoin(Material, Material.id == MessageCitation.material_id)
                .where(MessageCitation.message_id.in_(msg_ids))
            )
        ).all()
        for cit, mat_title in cit_rows:
            citations_by_msg.setdefault(cit.message_id, []).append(
                CitationResponse(
                    chunk_id=cit.chunk_id,
                    material_id=cit.material_id,
                    material_title=mat_title,
                    page_number=cit.page_number,
                    quote_snippet=cit.quote_snippet,
                    relevance_score=cit.relevance_score,
                )
            )

    msg_responses = [
        MessageResponse(
            id=m.id,
            conversation_id=m.conversation_id,
            role=m.role,
            content=m.content,
            learning_action=m.learning_action,
            input_mode=m.input_mode,
            language=m.language,
            grounding_status=m.grounding_status,
            feedback_rating=m.feedback_rating,
            feedback_comment=m.feedback_comment,
            citations=citations_by_msg.get(m.id, []),
            created_at=m.created_at,
        )
        for m in msgs
    ]
    return ConversationDetailResponse(
        conversation=ConversationResponse.model_validate(conv),
        messages=msg_responses,
    )


@router.patch("/conversations/{conversation_id}", response_model=ConversationResponse)
async def update_conversation(
    conversation_id: UUID,
    payload: ConversationUpdateRequest,
    ctx: Annotated[WorkspaceContext, Depends(get_workspace_context)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ConversationResponse:
    """Rename or archive/unarchive a conversation."""
    conv = await _get_owned_conversation(db, ctx, conversation_id)
    now = datetime.now(UTC)
    if payload.title is not None:
        conv.title = payload.title
    if payload.archived is not None:
        conv.archived_at = now if payload.archived else None
    conv.updated_at = now
    await db.commit()
    await db.refresh(conv)
    return ConversationResponse.model_validate(conv)


@router.delete(
    "/conversations/{conversation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_conversation(
    conversation_id: UUID,
    ctx: Annotated[WorkspaceContext, Depends(get_workspace_context)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Response:
    """Delete a conversation and its messages/citations."""
    conv = await _get_owned_conversation(db, ctx, conversation_id)
    await db.delete(conv)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/conversations/{conversation_id}/messages")
async def send_teacher_message(
    conversation_id: UUID,
    payload: SendMessageRequest,
    ctx: Annotated[WorkspaceContext, Depends(get_workspace_context)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> StreamingResponse:
    """Send a learner message and stream the AI Teacher's grounded response via SSE."""
    conv = await _get_owned_conversation(db, ctx, conversation_id)

    if payload.learning_action == "explain_page" and payload.page_context is None:
        raise AppError(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            code="PAGE_CONTEXT_REQUIRED",
            message="explain_page requires material_id and page_number.",
        )

    # Enforce daily $0 message quota
    day_ago = datetime.now(UTC) - timedelta(hours=24)
    daily_count = (
        await db.scalar(
            select(func.count())
            .select_from(Message)
            .join(Conversation, Conversation.id == Message.conversation_id)
            .where(
                Conversation.user_id == ctx.owner_id,
                Message.role == "user",
                Message.created_at >= day_ago,
            )
        )
    ) or 0
    if daily_count >= settings.daily_teacher_message_limit:
        raise AppError(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            code="QUOTA_EXCEEDED",
            message="Daily AI Teacher message quota reached.",
        )

    if not await workspace_has_ready_materials(db, ctx.workspace_id):
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="MATERIALS_NOT_READY",
            message="Please upload and process at least one learning material first.",
        )

    ws_settings = await db.scalar(
        select(WorkspaceSettings).where(WorkspaceSettings.workspace_id == ctx.workspace_id)
    )
    answer_mode = ws_settings.answer_mode if ws_settings else "mixed_labeled"
    learner_level = ws_settings.learner_level if ws_settings else None

    recent_rows = list(
        await db.scalars(
            select(Message)
            .where(Message.conversation_id == conv.id)
            .order_by(Message.created_at.desc())
            .limit(8)
        )
    )
    recent_history = [
        {"role": m.role, "content": m.content}
        for m in reversed(recent_rows)
        if m.role in {"user", "assistant"}
    ]

    # Save learner message immediately
    user_msg = Message(
        conversation_id=conv.id,
        workspace_id=ctx.workspace_id,
        role="user",
        content=payload.content,
        learning_action=payload.learning_action,
        input_mode=payload.input_mode,
        language=payload.language,
        page_context=(
            {
                "material_id": str(payload.page_context.material_id),
                "page_number": payload.page_context.page_number,
            }
            if payload.page_context
            else None
        ),
    )
    db.add(user_msg)
    if conv.title is None:
        conv.title = payload.content[:80]
    conv.updated_at = datetime.now(UTC)
    await db.commit()

    # Retrieve source passages (OCR-aware)
    page_explain_status: str | None = None
    if payload.learning_action == "explain_page" and payload.page_context is not None:
        retrieved, page_explain_status = await get_page_for_explain(
            db,
            ctx.workspace_id,
            payload.page_context.material_id,
            payload.page_context.page_number,
        )
    else:
        search_query = await rewrite_search_query(
            payload.content, recent_history, payload.learning_action
        )
        retrieved = await retrieve_workspace_chunks(
            db,
            ctx.workspace_id,
            search_query,
            top_k=8,
            topic_id=conv.topic_id,
        )

    token_stream, citations, grounding_status, gk_note = await generate_teacher_stream(
        user_content=payload.content,
        retrieved=retrieved,
        recent_messages=recent_history,
        answer_mode=answer_mode,
        learning_action=payload.learning_action,
        language=payload.language,
        page_explain_status=page_explain_status,
        learner_level=learner_level,
    )

    # Pull first token eagerly so if Ollama is offline we return 503 AI_UNAVAILABLE cleanly
    first_token: str | None = None
    try:
        first_token = await anext(token_stream, None)
    except OllamaUnavailableError as exc:
        raise AppError(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            code="AI_UNAVAILABLE",
            message=str(exc),
        ) from exc

    conv_id = conv.id
    ws_id = ctx.workspace_id
    req_lang = payload.language
    req_action = payload.learning_action

    async def event_generator() -> AsyncIterator[str]:
        collected: list[str] = []
        if first_token:
            collected.append(first_token)
            yield _sse_event("token", {"text": first_token})

        try:
            async for tok in token_stream:
                collected.append(tok)
                yield _sse_event("token", {"text": tok})
        except OllamaUnavailableError as exc:
            yield _sse_event("error", {"code": "AI_UNAVAILABLE", "message": str(exc)})
            return

        full_text = "".join(collected).strip() or "I could not generate a response."
        async with AsyncSessionLocal() as save_db:
            asst_msg = Message(
                conversation_id=conv_id,
                workspace_id=ws_id,
                role="assistant",
                content=full_text,
                learning_action=req_action,
                input_mode="text",
                language=req_lang,
                grounding_status=grounding_status,
            )
            save_db.add(asst_msg)
            await save_db.flush()

            cit_payload: list[dict] = []
            for ch in citations:
                save_db.add(
                    MessageCitation(
                        message_id=asst_msg.id,
                        workspace_id=ws_id,
                        chunk_id=ch.chunk_id,
                        material_id=ch.material_id,
                        page_number=ch.page_number,
                        quote_snippet=ch.content[:200],
                        relevance_score=ch.relevance_score,
                    )
                )
                cit_payload.append(
                    {
                        "chunk_id": str(ch.chunk_id) if ch.chunk_id else None,
                        "material_id": str(ch.material_id),
                        "material_title": ch.material_title,
                        "page_number": ch.page_number,
                        "snippet": ch.content[:200],
                        "is_verified": ch.is_verified,
                    }
                )

            conv_row = await save_db.scalar(
                select(Conversation).where(Conversation.id == conv_id)
            )
            if conv_row is not None:
                conv_row.updated_at = datetime.now(UTC)

            await save_db.commit()
            await save_db.refresh(asst_msg)

            yield _sse_event(
                "done",
                {
                    "message": {
                        "id": str(asst_msg.id),
                        "role": "assistant",
                        "content": full_text,
                        "grounding_status": grounding_status,
                        "general_knowledge_note": gk_note,
                        "citations": cit_payload,
                        "created_at": asst_msg.created_at.isoformat(),
                    }
                },
            )

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.post(
    "/messages/{message_id}/feedback",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def submit_message_feedback(
    message_id: UUID,
    payload: MessageFeedbackRequest,
    ctx: Annotated[WorkspaceContext, Depends(get_workspace_context)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Response:
    """Record learner thumbs-up/down feedback on an assistant message."""
    msg = await db.scalar(
        select(Message)
        .join(Conversation, Conversation.id == Message.conversation_id)
        .where(
            Message.id == message_id,
            Message.workspace_id == ctx.workspace_id,
            Conversation.user_id == ctx.owner_id,
            Message.role == "assistant",
        )
    )
    if msg is None:
        raise AppError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="MESSAGE_NOT_FOUND",
            message="Assistant message not found.",
        )

    msg.feedback_rating = payload.rating
    msg.feedback_comment = payload.comment.strip() if payload.comment else None
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
