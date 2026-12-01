"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { Alert } from "@/components/ui/Alert";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { ApiError } from "@/services/api";
import {
  createConversation,
  deleteConversation,
  getConversation,
  listConversations,
  streamTeacherMessage,
  submitMessageFeedback,
} from "@/services/conversations";
import { listWorkspaces } from "@/services/workspaces";
import type {
  ConversationResponse,
  GroundingStatus,
  LearningAction,
  MessageResponse,
  TeacherLanguage,
  WorkspaceResponse,
} from "@/types/api";

const GROUNDING_LABELS: Record<GroundingStatus, { label: string; style: string }> = {
  grounded: {
    label: "Grounded in Book",
    style: "bg-[#899B86]/25 text-[#3F5D3C]",
  },
  partially_grounded: {
    label: "Partially Grounded",
    style: "bg-amber-100 text-amber-800",
  },
  general_knowledge: {
    label: "General Knowledge",
    style: "bg-slate-100 text-slate-700",
  },
  insufficient_source: {
    label: "Insufficient Source",
    style: "bg-rose-100 text-rose-800",
  },
};

const QUICK_ACTIONS: Array<{ action: LearningAction; label: string; prompt?: string }> = [
  { action: "ask_book", label: "Ask Your Book" },
  { action: "teach_again", label: "Teach Me Again", prompt: "Please teach that again in a different way." },
  { action: "explain_examples", label: "Explain With Examples", prompt: "Explain this with clear examples." },
  { action: "simplify", label: "Simplify This Topic", prompt: "Simplify this into easy bullet points." },
  { action: "test_understanding", label: "Test My Understanding", prompt: "Test my understanding of what we just covered." },
];

function AiTeacherContent() {
  const searchParams = useSearchParams();
  const initialWs = searchParams.get("workspace") ?? "";
  const explainMaterialId = searchParams.get("material") ?? "";
  const explainPageNum = Number(searchParams.get("page") ?? "0");
  const tmpIdRef = useRef(0);

  const [workspaces, setWorkspaces] = useState<WorkspaceResponse[]>([]);
  const [selectedWsId, setSelectedWsId] = useState(initialWs);
  const [conversations, setConversations] = useState<ConversationResponse[]>([]);
  const [activeConvId, setActiveConvId] = useState("");
  const [messages, setMessages] = useState<MessageResponse[]>([]);

  const [language, setLanguage] = useState<TeacherLanguage>("en");
  const [selectedAction, setSelectedAction] = useState<LearningAction>("ask_book");
  const [inputText, setInputText] = useState(
    explainMaterialId && explainPageNum > 0
      ? `Explain page ${explainPageNum} of my book in simple steps.`
      : ""
  );
  const [streamingText, setStreamingText] = useState("");
  const [sending, setSending] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    listWorkspaces("active")
      .then((res) => {
        if (!active) return;
        setWorkspaces(res.items);
        if (res.items.length > 0) {
          const valid = res.items.find((w) => w.id === initialWs);
          setSelectedWsId(valid ? valid.id : res.items[0].id);
        }
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof ApiError ? err.message : "Failed to load workspaces.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [initialWs]);

  const loadConversations = useCallback(async (wsId: string) => {
    const res = await listConversations(wsId);
    setConversations(res.items);
    if (res.items.length > 0) {
      setActiveConvId((prev) =>
        res.items.some((c) => c.id === prev) ? prev : res.items[0].id
      );
    } else {
      setActiveConvId("");
      setMessages([]);
    }
  }, []);

  useEffect(() => {
    if (!selectedWsId) return;
    let active = true;
    listConversations(selectedWsId)
      .then((res) => {
        if (!active) return;
        setConversations(res.items);
        if (res.items.length > 0) {
          setActiveConvId((prev) =>
            res.items.some((c) => c.id === prev) ? prev : res.items[0].id
          );
        } else {
          setActiveConvId("");
          setMessages([]);
        }
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof ApiError ? err.message : "Failed to load conversations.");
      });
    return () => {
      active = false;
    };
  }, [selectedWsId]);

  useEffect(() => {
    if (!selectedWsId || !activeConvId) return;
    let active = true;
    getConversation(selectedWsId, activeConvId)
      .then((res) => {
        if (!active) return;
        setMessages(res.messages);
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof ApiError ? err.message : "Failed to load messages.");
      });
    return () => {
      active = false;
    };
  }, [selectedWsId, activeConvId]);

  async function handleNewConversation() {
    if (!selectedWsId) return;
    setError(null);
    try {
      const conv = await createConversation(selectedWsId);
      setConversations((prev) => [conv, ...prev]);
      setActiveConvId(conv.id);
      setMessages([]);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not start conversation.");
    }
  }

  async function handleDeleteConversation(convId: string) {
    if (!selectedWsId) return;
    setError(null);
    try {
      await deleteConversation(selectedWsId, convId);
      const remaining = conversations.filter((c) => c.id !== convId);
      setConversations(remaining);
      if (activeConvId === convId) {
        setActiveConvId(remaining[0]?.id ?? "");
        if (remaining.length === 0) setMessages([]);
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not delete conversation.");
    }
  }

  async function sendPrompt(
    promptText: string,
    action: LearningAction,
    pageCtx?: { material_id: string; page_number: number } | null
  ) {
    if (!selectedWsId || !promptText.trim() || sending) return;
    setError(null);
    setSending(true);
    setStreamingText("");

    let targetConvId = activeConvId;
    try {
      if (!targetConvId) {
        const created = await createConversation(selectedWsId);
        targetConvId = created.id;
        setConversations((prev) => [created, ...prev]);
        setActiveConvId(created.id);
      }

      tmpIdRef.current += 1;
      const optimisticUser: MessageResponse = {
        id: `tmp-${tmpIdRef.current}`,
        conversation_id: targetConvId,
        role: "user",
        content: promptText.trim(),
        learning_action: action,
        input_mode: "text",
        language,
        grounding_status: null,
        feedback_rating: null,
        feedback_comment: null,
        citations: [],
        created_at: new Date().toISOString(),
      };
      setMessages((prev) => [...prev, optimisticUser]);
      setInputText("");

      let assembled = "";
      await streamTeacherMessage(
        selectedWsId,
        targetConvId,
        {
          content: promptText.trim(),
          learning_action: action,
          language,
          page_context: pageCtx ?? null,
        },
        {
          onToken: (tok) => {
            assembled += tok;
            setStreamingText(assembled);
          },
          onDone: (done) => {
            setStreamingText("");
            const finalMsg: MessageResponse = {
              id: done.id,
              conversation_id: targetConvId,
              role: "assistant",
              content: done.content,
              learning_action: action,
              input_mode: "text",
              language,
              grounding_status: done.grounding_status,
              feedback_rating: null,
              feedback_comment: null,
              citations: done.citations,
              created_at: done.created_at,
              general_knowledge_note: done.general_knowledge_note,
            };
            setMessages((prev) => [...prev, finalMsg]);
          },
        }
      );
      await loadConversations(selectedWsId);
    } catch (err) {
      setStreamingText("");
      setError(
        err instanceof ApiError
          ? err.message
          : "AI Teacher could not complete this response. Ensure local Ollama is running."
      );
    } finally {
      setSending(false);
    }
  }

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    const usePageCtx =
      explainMaterialId && explainPageNum > 0 && selectedAction === "explain_page"
        ? { material_id: explainMaterialId, page_number: explainPageNum }
        : explainMaterialId && explainPageNum > 0 && messages.length === 0
        ? { material_id: explainMaterialId, page_number: explainPageNum }
        : null;
    const actionToSend = usePageCtx ? "explain_page" : selectedAction;
    void sendPrompt(inputText, actionToSend, usePageCtx);
  }

  async function handleFeedback(messageId: string, rating: 1 | -1) {
    if (!selectedWsId) return;
    try {
      await submitMessageFeedback(selectedWsId, messageId, rating);
      setMessages((prev) =>
        prev.map((m) => (m.id === messageId ? { ...m, feedback_rating: rating } : m))
      );
    } catch {
      // Non-blocking
    }
  }

  if (loading) {
    return (
      <Card>
        <p className="text-sm text-[#4B3A44]">Loading AI Teacher...</p>
      </Card>
    );
  }

  if (workspaces.length === 0) {
    return (
      <Card className="max-w-xl text-center py-8">
        <h1 className="text-xl font-bold text-[#633D55]">No Active Workspaces</h1>
        <p className="mt-2 text-sm text-[#4B3A44]">
          Create a workspace and upload study materials before chatting with AI Teacher.
        </p>
        <Link
          href="/workspaces"
          className="mt-4 inline-flex rounded-lg bg-[#633D55] px-4 py-2 text-sm font-medium text-white hover:bg-[#513046]"
        >
          Create a Workspace
        </Link>
      </Card>
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-[#633D55]">AI Teacher</h1>
          <p className="text-sm text-[#4B3A44]">
            Source-grounded tutoring from your uploaded books using local Ollama ($0).
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <select
            aria-label="Workspace"
            value={selectedWsId}
            onChange={(e) => setSelectedWsId(e.target.value)}
            className="rounded-lg border border-[#D8C8C0] bg-white px-3 py-1.5 text-sm font-medium text-[#633D55]"
          >
            {workspaces.map((ws) => (
              <option key={ws.id} value={ws.id}>
                {ws.name}
              </option>
            ))}
          </select>

          <select
            aria-label="Response Language"
            value={language}
            onChange={(e) => setLanguage(e.target.value as TeacherLanguage)}
            className="rounded-lg border border-[#D8C8C0] bg-white px-3 py-1.5 text-sm font-medium text-[#2A1B24]"
          >
            <option value="en">English</option>
            <option value="roman_ur">Roman Urdu</option>
            <option value="ur">Urdu (اردو)</option>
            <option value="ar">Arabic (العربية)</option>
          </select>
        </div>
      </div>

      {error && <Alert tone="error">{error}</Alert>}

      <div className="grid grid-cols-1 lg:grid-cols-4 gap-4">
        {/* Conversation List */}
        <Card className="lg:col-span-1 space-y-3 h-fit">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-[#633D55]">Conversations</h2>
            <Button onClick={() => void handleNewConversation()} className="!px-2.5 !py-1 !text-xs">
              + New
            </Button>
          </div>
          {conversations.length === 0 ? (
            <p className="text-xs text-[#4B3A44]">
              No conversations yet. Ask a question to begin.
            </p>
          ) : (
            <div className="space-y-1.5">
              {conversations.map((c) => (
                <div
                  key={c.id}
                  className={`flex items-center justify-between gap-2 rounded-lg px-2.5 py-2 text-xs border ${
                    activeConvId === c.id
                      ? "bg-[#633D55] text-white border-[#633D55]"
                      : "bg-white text-[#2A1B24] border-[#D8C8C0]"
                  }`}
                >
                  <button
                    type="button"
                    onClick={() => setActiveConvId(c.id)}
                    className="truncate text-left flex-1 cursor-pointer font-medium"
                  >
                    {c.title || "New Conversation"}
                  </button>
                  <button
                    type="button"
                    onClick={() => void handleDeleteConversation(c.id)}
                    className={`text-[11px] cursor-pointer ${
                      activeConvId === c.id ? "text-white/80 hover:text-white" : "text-[#8B2635]"
                    }`}
                  >
                    Del
                  </button>
                </div>
              ))}
            </div>
          )}
        </Card>

        {/* Chat Area */}
        <Card className="lg:col-span-3 flex flex-col space-y-4">
          <div className="flex flex-wrap gap-2">
            {QUICK_ACTIONS.map((item) => (
              <button
                key={item.action}
                type="button"
                disabled={sending}
                onClick={() => {
                  setSelectedAction(item.action);
                  if (item.prompt && messages.length > 0) {
                    void sendPrompt(item.prompt, item.action);
                  }
                }}
                className={`rounded-full px-3 py-1 text-xs font-medium border cursor-pointer transition-colors ${
                  selectedAction === item.action
                    ? "bg-[#633D55] text-white border-[#633D55]"
                    : "bg-[#F5EFEC] text-[#633D55] border-[#D8C8C0] hover:bg-[#D8C8C0]/40"
                }`}
              >
                {item.label}
              </button>
            ))}
          </div>

          <div className="space-y-3 min-h-[320px] max-h-[520px] overflow-y-auto rounded-xl border border-[#D8C8C0] bg-[#F5EFEC]/50 p-4">
            {messages.length === 0 && !streamingText ? (
              <p className="text-sm text-[#4B3A44] text-center py-12">
                Ask any question from your uploaded materials in English, Urdu, Roman Urdu, or Arabic.
              </p>
            ) : (
              messages.map((m) => {
                const badge = m.grounding_status ? GROUNDING_LABELS[m.grounding_status] : null;
                return (
                  <div
                    key={m.id}
                    className={`rounded-xl p-3.5 text-sm ${
                      m.role === "user"
                        ? "bg-[#633D55] text-white ml-8"
                        : "bg-white border border-[#D8C8C0] text-[#2A1B24] mr-4"
                    }`}
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2 mb-1.5">
                      <span className="text-[11px] font-semibold opacity-80">
                        {m.role === "user" ? "You" : "AI Teacher"}
                      </span>
                      {badge && (
                        <span className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${badge.style}`}>
                          {badge.label}
                        </span>
                      )}
                    </div>

                    <div dir="auto" className="whitespace-pre-wrap leading-relaxed">
                      {m.content}
                    </div>

                    {m.general_knowledge_note && (
                      <p className="mt-2 text-xs text-amber-800 bg-amber-50 rounded px-2 py-1">
                        {m.general_knowledge_note}
                      </p>
                    )}

                    {m.citations && m.citations.length > 0 && (
                      <div className="mt-2.5 flex flex-wrap gap-1.5">
                        {m.citations.map((cit, idx) => (
                          <Link
                            key={`${m.id}-cit-${idx}`}
                            href={`/materials?workspace=${selectedWsId}`}
                            className="inline-flex items-center gap-1 rounded-md border border-[#D8C8C0] bg-[#F5EFEC] px-2 py-0.5 text-[11px] text-[#633D55] hover:bg-[#D8C8C0]/50"
                          >
                            <span>
                              {cit.material_title || "Material"} · Page {cit.page_number ?? "?"}
                            </span>
                            {cit.is_verified === false && (
                              <span className="text-amber-700 font-semibold">(Unverified OCR)</span>
                            )}
                          </Link>
                        ))}
                      </div>
                    )}

                    {m.role === "assistant" && !m.id.startsWith("tmp-") && (
                      <div className="mt-2 flex items-center gap-2 text-xs text-[#4B3A44]">
                        <button
                          type="button"
                          onClick={() => void handleFeedback(m.id, 1)}
                          className={`rounded px-2 py-0.5 border cursor-pointer ${
                            m.feedback_rating === 1
                              ? "bg-[#899B86] text-white border-[#899B86]"
                              : "border-[#D8C8C0] hover:bg-[#F5EFEC]"
                          }`}
                        >
                          Helpful
                        </button>
                        <button
                          type="button"
                          onClick={() => void handleFeedback(m.id, -1)}
                          className={`rounded px-2 py-0.5 border cursor-pointer ${
                            m.feedback_rating === -1
                              ? "bg-rose-600 text-white border-rose-600"
                              : "border-[#D8C8C0] hover:bg-[#F5EFEC]"
                          }`}
                        >
                          Unclear
                        </button>
                      </div>
                    )}
                  </div>
                );
              })
            )}

            {streamingText && (
              <div className="rounded-xl p-3.5 text-sm bg-white border border-[#D8C8C0] text-[#2A1B24] mr-4">
                <div className="text-[11px] font-semibold text-[#633D55] mb-1">
                  AI Teacher (typing...)
                </div>
                <div dir="auto" className="whitespace-pre-wrap leading-relaxed">
                  {streamingText}
                </div>
              </div>
            )}
          </div>

          <form onSubmit={handleSubmit} className="flex flex-wrap gap-2">
            <input
              dir="auto"
              type="text"
              value={inputText}
              onChange={(e) => setInputText(e.target.value)}
              placeholder="Ask a question about your uploaded book..."
              className="flex-1 min-w-[240px] rounded-lg border border-[#D8C8C0] px-3 py-2 text-sm focus:border-[#633D55] focus:outline-none"
            />
            <Button type="submit" disabled={sending || !inputText.trim()}>
              {sending ? "Thinking..." : "Send"}
            </Button>
          </form>
        </Card>
      </div>
    </div>
  );
}

export default function AiTeacherPage() {
  return (
    <Suspense
      fallback={
        <Card>
          <p className="text-sm text-[#4B3A44]">Loading AI Teacher...</p>
        </Card>
      }
    >
      <AiTeacherContent />
    </Suspense>
  );
}
