import { API_BASE_URL, ApiError, apiRequest, getAccessToken } from "@/services/api";
import type {
  CitationResponse,
  ConversationDetailResponse,
  ConversationListResponse,
  ConversationResponse,
  GroundingStatus,
  LearningAction,
  TeacherLanguage,
} from "@/types/api";

export async function listConversations(
  workspaceId: string
): Promise<ConversationListResponse> {
  return apiRequest<ConversationListResponse>(
    `/api/v1/workspaces/${workspaceId}/conversations`
  );
}

export async function createConversation(
  workspaceId: string,
  payload: { topic_id?: string | null; title?: string | null } = {}
): Promise<ConversationResponse> {
  return apiRequest<ConversationResponse>(
    `/api/v1/workspaces/${workspaceId}/conversations`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    }
  );
}

export async function getConversation(
  workspaceId: string,
  conversationId: string
): Promise<ConversationDetailResponse> {
  return apiRequest<ConversationDetailResponse>(
    `/api/v1/workspaces/${workspaceId}/conversations/${conversationId}`
  );
}

export async function updateConversation(
  workspaceId: string,
  conversationId: string,
  payload: { title?: string; archived?: boolean }
): Promise<ConversationResponse> {
  return apiRequest<ConversationResponse>(
    `/api/v1/workspaces/${workspaceId}/conversations/${conversationId}`,
    {
      method: "PATCH",
      body: JSON.stringify(payload),
    }
  );
}

export async function deleteConversation(
  workspaceId: string,
  conversationId: string
): Promise<void> {
  await apiRequest<void>(
    `/api/v1/workspaces/${workspaceId}/conversations/${conversationId}`,
    { method: "DELETE" }
  );
}

export async function submitMessageFeedback(
  workspaceId: string,
  messageId: string,
  rating: 1 | -1,
  comment?: string
): Promise<void> {
  await apiRequest<void>(
    `/api/v1/workspaces/${workspaceId}/messages/${messageId}/feedback`,
    {
      method: "POST",
      body: JSON.stringify({ rating, comment: comment ?? null }),
    }
  );
}

export interface StreamDonePayload {
  id: string;
  role: "assistant";
  content: string;
  grounding_status: GroundingStatus;
  general_knowledge_note: string | null;
  citations: CitationResponse[];
  created_at: string;
}

export async function streamTeacherMessage(
  workspaceId: string,
  conversationId: string,
  payload: {
    content: string;
    learning_action: LearningAction;
    language: TeacherLanguage;
    page_context?: { material_id: string; page_number: number } | null;
  },
  callbacks: {
    onToken: (text: string) => void;
    onDone: (done: StreamDonePayload) => void;
  }
): Promise<void> {
  const token = getAccessToken();
  const headers = new Headers({ "Content-Type": "application/json" });
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const response = await fetch(
    `${API_BASE_URL}/api/v1/workspaces/${workspaceId}/conversations/${conversationId}/messages`,
    {
      method: "POST",
      headers,
      body: JSON.stringify({ ...payload, input_mode: "text" }),
    }
  );

  if (!response.ok) {
    let errBody: { error?: { code?: string; message?: string } } | null = null;
    try {
      errBody = (await response.json()) as { error?: { code?: string; message?: string } };
    } catch {
      errBody = null;
    }
    throw new ApiError(
      response.status,
      errBody?.error?.code || "TEACHER_ERROR",
      errBody?.error?.message || "AI Teacher could not process this message."
    );
  }

  const reader = response.body?.getReader();
  if (!reader) {
    throw new ApiError(500, "STREAM_ERROR", "No response stream available.");
  }

  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    const blocks = buffer.split("\n\n");
    buffer = blocks.pop() ?? "";

    for (const block of blocks) {
      let eventName = "message";
      let dataStr = "";
      for (const line of block.split("\n")) {
        if (line.startsWith("event: ")) {
          eventName = line.slice(7).trim();
        } else if (line.startsWith("data: ")) {
          dataStr = line.slice(6).trim();
        }
      }
      if (!dataStr) continue;
      const parsed = JSON.parse(dataStr) as Record<string, unknown>;
      if (eventName === "token" && typeof parsed.text === "string") {
        callbacks.onToken(parsed.text);
      } else if (eventName === "done" && parsed.message) {
        callbacks.onDone(parsed.message as StreamDonePayload);
      } else if (eventName === "error") {
        throw new ApiError(
          503,
          String(parsed.code || "AI_UNAVAILABLE"),
          String(parsed.message || "Local AI service error.")
        );
      }
    }
  }
}
