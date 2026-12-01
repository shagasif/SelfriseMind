from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

LearningAction = Literal[
    "ask_book",
    "explain_page",
    "teach_again",
    "explain_examples",
    "simplify",
    "test_understanding",
    "free_chat",
]
TeacherLanguage = Literal["en", "ur", "roman_ur", "ar"]


class PageContextInput(BaseModel):
    """Target material and page number for 'Explain This Page'."""

    material_id: UUID
    page_number: int = Field(..., ge=1)


class ConversationCreateRequest(BaseModel):
    """Create a new AI Teacher conversation in a workspace."""

    topic_id: UUID | None = None
    revision_item_id: UUID | None = None
    title: str | None = Field(default=None, max_length=200)


class ConversationUpdateRequest(BaseModel):
    """Rename or archive/unarchive a conversation."""

    title: str | None = Field(default=None, max_length=200)
    archived: bool | None = None

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class ConversationResponse(BaseModel):
    """Conversation summary."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    title: str | None = None
    mode: str
    topic_id: UUID | None = None
    revision_item_id: UUID | None = None
    created_at: datetime
    updated_at: datetime
    archived_at: datetime | None = None


class ConversationListResponse(BaseModel):
    """List of conversations in a workspace."""

    items: list[ConversationResponse]


class CitationResponse(BaseModel):
    """Verified source citation attached to an assistant message."""

    chunk_id: UUID | None = None
    material_id: UUID
    material_title: str | None = None
    page_number: int | None = None
    quote_snippet: str | None = None
    relevance_score: Decimal | None = None
    is_verified: bool = True


class MessageResponse(BaseModel):
    """Single message in a conversation."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    conversation_id: UUID
    role: str
    content: str
    learning_action: str | None = None
    input_mode: str
    language: str | None = None
    grounding_status: str | None = None
    feedback_rating: int | None = None
    feedback_comment: str | None = None
    citations: list[CitationResponse] = []
    created_at: datetime


class ConversationDetailResponse(BaseModel):
    """Conversation metadata with paginated messages."""

    conversation: ConversationResponse
    messages: list[MessageResponse]


class SendMessageRequest(BaseModel):
    """Send a learner message or learning action to the AI Teacher."""

    content: str = Field(..., min_length=1, max_length=4000)
    learning_action: LearningAction = "free_chat"
    language: TeacherLanguage = "en"
    page_context: PageContextInput | None = None
    input_mode: Literal["text", "voice"] = "text"

    @field_validator("content")
    @classmethod
    def clean_content(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("content cannot be blank")
        return cleaned


class MessageFeedbackRequest(BaseModel):
    """Thumbs up/down feedback on an assistant message."""

    rating: Literal[-1, 1]
    comment: str | None = Field(default=None, max_length=1000)
