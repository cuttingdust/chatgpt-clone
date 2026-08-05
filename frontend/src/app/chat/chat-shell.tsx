"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { Loader2, Menu, Paperclip, Square, X } from "lucide-react";
import { MessageBubble } from "@/components/chat/message-bubble";
import { ImageRegionLightbox } from "@/components/chat/image-region-lightbox";
import type { ImageRegionConfirmPayload } from "@/components/chat/image-region-lightbox";
import { PendingAttachmentChip } from "@/components/chat/pending-attachment-chip";
import { VisionModelWarning } from "@/components/chat/vision-model-warning";
import { useModelCatalog } from "@/hooks/use-model-catalog";
import { ModelPicker } from "@/components/chat/model-picker";
import { KbPicker } from "@/components/chat/kb-picker";
import { Sidebar } from "@/components/chat/sidebar";
import { AuthGuard } from "@/components/auth/auth-guard";
import { Button } from "@/components/ui/button";
import { apiFetch } from "@/lib/api-client";
import { ChatQuotaBanner } from "@/components/chat/chat-quota-banner";
import { VoiceInputButton } from "@/components/chat/voice-input-button";
import { shouldUseBackendSpeech, speechInputModeLabel } from "@/lib/speech-backend";
import { useBackendSpeechInput } from "@/hooks/use-backend-speech-input";
import { useSpeechInput } from "@/hooks/use-speech-input";
import { stopAllReadAloud } from "@/hooks/use-read-aloud";
import { useMobileSidebar } from "@/hooks/use-mobile-sidebar";
import { cn } from "@/lib/utils";
import { uploadChatAttachment } from "@/lib/attachment-upload";
import { formatQuotaError, isQuotaError } from "@/lib/quota-messages";
import { shouldShowQuotaHints } from "@/lib/quota-hints";
import { streamChatMessage, streamRegenerate } from "@/lib/sse";
import type { SseEvent } from "@/lib/sse";
import { useAuthStore } from "@/stores/auth-store";
import { useSettingsStore } from "@/stores/settings-store";
import type { Citation, ChatAttachment, Conversation, Message } from "@/types/chat";
import type { QuotaStatus } from "@/types/quota";
import type { ToolCallStep } from "@/types/tool";

interface ChatPageProps {
  conversationId?: string;
}

function resolveChatError(e: unknown, fallback: string): { message: string; isQuota: boolean } {
  const err = e as Error & { status?: number; retryAfter?: number };
  const raw = err.message || fallback;
  if (isQuotaError(err.status, raw)) {
    let message = formatQuotaError(raw, err.status);
    if (err.retryAfter && !message.match(/\d+\s*秒/)) {
      message = `发送太快了，请 ${err.retryAfter} 秒后再试。`;
    }
    return { message, isQuota: true };
  }
  return { message: raw, isQuota: false };
}

export default function ChatPage({ conversationId }: ChatPageProps) {
  const router = useRouter();
  const token = useAuthStore((s) => s.accessToken);
  const user = useAuthStore((s) => s.user);
  const showQuotaHints = shouldShowQuotaHints(user?.role);
  const defaultModel = useSettingsStore((s) => s.defaultModel);
  const { models, getModel } = useModelCatalog();
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [messages, setMessages] = useState<Message[]>([]);
  const [activeConv, setActiveConv] = useState<Conversation | null>(null);
  const [input, setInput] = useState("");
  const [isStreaming, setIsStreaming] = useState(false);
  const [streamingReasoning, setStreamingReasoning] = useState("");
  const [streamingContent, setStreamingContent] = useState("");
  const [streamingCitations, setStreamingCitations] = useState<Citation[]>([]);
  const [streamingToolCalls, setStreamingToolCalls] = useState<ToolCallStep[]>([]);
  const [toolCallsByMessageId, setToolCallsByMessageId] = useState<Record<string, ToolCallStep[]>>({});
  const streamingToolCallsRef = useRef<ToolCallStep[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [errorIsQuota, setErrorIsQuota] = useState(false);
  const [quota, setQuota] = useState<QuotaStatus | null>(null);
  const abortRef = useRef<AbortController | null>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const inputBaseRef = useRef("");
  const fileInputRef = useRef<HTMLInputElement>(null);
  const bottomRef = useRef<HTMLDivElement>(null);
  const [pendingAttachments, setPendingAttachments] = useState<ChatAttachment[]>([]);
  const [uploadingAttachment, setUploadingAttachment] = useState(false);
  const [regionSelect, setRegionSelect] = useState<{ src: string; filename: string } | null>(
    null,
  );
  const [regionSelectLoading, setRegionSelectLoading] = useState(false);
  const {
    isMobile: isMobileSidebar,
    open: isMobileSidebarOpen,
    toggle: toggleMobileSidebar,
    close: closeMobileSidebar,
  } = useMobileSidebar();

  const activeModelId = activeConv?.model ?? defaultModel;
  const activeModel = activeModelId ? getModel(activeModelId) : undefined;

  const useBackendStt = shouldUseBackendSpeech();

  const speechCallbacks = {
    onStart: () => {
      inputBaseRef.current = input;
    },
    onInterim: (text: string) => {
      setInput(inputBaseRef.current + text);
    },
    onFinal: (text: string) => {
      inputBaseRef.current = inputBaseRef.current + text;
      setInput(inputBaseRef.current);
    },
    onError: (message: string) => {
      setError(message);
      setErrorIsQuota(false);
    },
  };

  const webSpeech = useSpeechInput({
    lang: "zh-CN",
    ...speechCallbacks,
  });

  const backendSpeech = useBackendSpeechInput({
    token,
    lang: "zh",
    onStart: speechCallbacks.onStart,
    onFinal: (text) => {
      inputBaseRef.current = inputBaseRef.current + text;
      setInput(inputBaseRef.current);
    },
    onError: speechCallbacks.onError,
  });

  const voiceSupported = useBackendStt ? backendSpeech.supported : webSpeech.supported;
  const voiceListening = useBackendStt ? backendSpeech.listening : webSpeech.listening;
  const voiceProcessing = useBackendStt ? backendSpeech.processing : false;
  const toggleListening = useBackendStt ? backendSpeech.toggleListening : webSpeech.toggleListening;
  const stopListening = useBackendStt ? backendSpeech.stopListening : webSpeech.stopListening;

  const focusInput = useCallback(() => {
    requestAnimationFrame(() => {
      inputRef.current?.focus();
    });
  }, []);

  const loadConversations = useCallback(async () => {
    try {
      const data = await apiFetch<Conversation[]>("/api/v1/conversations", {}, token);
      setConversations(data);
      return data;
    } catch (e) {
      setError((e as Error).message || "加载会话失败");
      return [];
    }
  }, [token]);

  const loadMessages = useCallback(
    async (id: string) => {
      try {
        const data = await apiFetch<Message[]>(`/api/v1/conversations/${id}/messages`, {}, token);
        setMessages(data);
      } catch (e) {
        setError((e as Error).message || "加载消息失败");
      }
    },
    [token],
  );

  const loadConversation = useCallback(
    async (id: string) => {
      try {
        const conv = await apiFetch<Conversation>(`/api/v1/conversations/${id}`, {}, token);
        setActiveConv(conv);
      } catch (e) {
        setError((e as Error).message || "加载会话失败");
        setActiveConv(null);
      }
    },
    [token],
  );

  useEffect(() => {
    if (!token) return;
    void loadConversations();
  }, [loadConversations, token]);

  const refreshQuota = useCallback(async () => {
    if (!token) return;
    try {
      const data = await apiFetch<QuotaStatus>("/api/v1/me/quota", {}, token);
      setQuota(data);
    } catch {
      setQuota(null);
    }
  }, [token]);

  useEffect(() => {
    if (!token) return;
    void refreshQuota();
  }, [refreshQuota, token]);

  useEffect(() => {
    if (!token) return;
    if (conversationId) {
      void loadMessages(conversationId);
      void loadConversation(conversationId);
    } else {
      setMessages([]);
      setActiveConv(null);
    }
  }, [conversationId, loadMessages, loadConversation, token]);

  useEffect(() => {
    if (isStreaming) {
      stopListening();
      stopAllReadAloud();
    }
  }, [isStreaming, stopListening]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, streamingContent, streamingReasoning]);

  useEffect(() => {
    if (conversationId && !isStreaming) {
      focusInput();
    }
  }, [conversationId, isStreaming, focusInput]);

  useEffect(() => {
    closeMobileSidebar();
  }, [conversationId, closeMobileSidebar]);

  async function handleNewChat() {
    try {
      const payload: { title: string; model?: string } = { title: "新对话" };
      if (defaultModel) payload.model = defaultModel;
      const conv = await apiFetch<Conversation>(
        "/api/v1/conversations",
        { method: "POST", body: JSON.stringify(payload) },
        token,
      );
      await loadConversations();
      router.push(`/chat/${conv.id}`);
    } catch (e) {
      setError((e as Error).message || "创建会话失败");
    }
  }

  function applyStreamingToolCalls(updater: (prev: ToolCallStep[]) => ToolCallStep[]) {
    setStreamingToolCalls((prev) => {
      const next = updater(prev);
      streamingToolCallsRef.current = next;
      return next;
    });
  }

  function onStreamEvent(evt: SseEvent) {
    if (evt.event === "reasoning" && typeof evt.data.delta === "string") {
      setStreamingReasoning((r) => r + evt.data.delta);
    } else if (evt.event === "content" && typeof evt.data.delta === "string") {
      setStreamingContent((c) => c + evt.data.delta);
    } else if (evt.event === "citation") {
      const citation = evt.data as unknown as Citation;
      if (typeof citation.index === "number" && citation.chunk_id) {
        setStreamingCitations((prev) => {
          if (prev.some((c) => c.index === citation.index)) return prev;
          return [...prev, citation].sort((a, b) => a.index - b.index);
        });
      }
    } else if (evt.event === "tool_call") {
      const data = evt.data as {
        id?: string;
        name?: string;
        arguments?: Record<string, unknown>;
        phase?: ToolCallStep["phase"];
        result?: string;
        error?: string;
      };
      if (!data.id || !data.name) return;
      applyStreamingToolCalls((prev) => {
        const step: ToolCallStep = {
          id: data.id!,
          name: data.name!,
          arguments: data.arguments ?? {},
          phase: data.phase ?? "start",
          result: data.result,
          error: data.error,
        };
        if (data.phase === "start") {
          return [...prev.filter((s) => s.id !== step.id), step];
        }
        const idx = prev.findIndex((s) => s.id === step.id);
        if (idx >= 0) {
          const next = [...prev];
          next[idx] = { ...next[idx], ...step, phase: "result" };
          return next;
        }
        return [...prev, step];
      });
    } else if (evt.event === "done") {
      const messageId = evt.data.message_id;
      if (typeof messageId === "string" && streamingToolCallsRef.current.length > 0) {
        setToolCallsByMessageId((prev) => ({
          ...prev,
          [messageId]: streamingToolCallsRef.current,
        }));
      }
    } else if (evt.event === "error") {
      setError((evt.data.message as string) || "生成失败");
    }
  }

  async function handleFileSelect(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file || !token || uploadingAttachment || isStreaming) return;
    setUploadingAttachment(true);
    setError(null);
    try {
      const att = await uploadChatAttachment({ token, file });
      setPendingAttachments((prev) => [...prev, att]);
      focusInput();
    } catch (err) {
      const { message, isQuota } = resolveChatError(err, "附件上传失败");
      setError(message);
      setErrorIsQuota(isQuota);
    } finally {
      setUploadingAttachment(false);
    }
  }

  function removePendingAttachment(id: string) {
    setPendingAttachments((prev) => prev.filter((a) => a.id !== id));
  }

  function openImageRegionSelect(attachment: ChatAttachment, imageUrl: string) {
    if (isStreaming) return;
    setRegionSelect({ src: imageUrl, filename: attachment.filename });
  }

  async function handleRegionConfirm(payload: ImageRegionConfirmPayload) {
    if (!token) return;
    setRegionSelectLoading(true);
    setError(null);
    setErrorIsQuota(false);
    try {
      const base = regionSelect?.filename.replace(/\.[^.]+$/, "") || "image";
      const file = new File([payload.croppedBlob], `${base}-region.png`, { type: "image/png" });
      const att = await uploadChatAttachment({ token, file });
      setPendingAttachments((prev) => [...prev, att]);
      setInput(payload.question);
      setRegionSelect(null);
      focusInput();
    } catch (err) {
      const { message, isQuota } = resolveChatError(err, "圈选附件上传失败");
      setError(message);
      setErrorIsQuota(isQuota);
      throw err;
    } finally {
      setRegionSelectLoading(false);
    }
  }

  async function handleSend() {
    const content = input.trim();
    const attachmentIds = pendingAttachments.map((a) => a.id);
    if ((!content && attachmentIds.length === 0) || !conversationId || isStreaming) return;

    setInput("");
    setPendingAttachments([]);
    setError(null);
    setErrorIsQuota(false);
    setIsStreaming(true);
    setStreamingReasoning("");
    setStreamingContent("");
    setStreamingCitations([]);
    setStreamingToolCalls([]);
    streamingToolCallsRef.current = [];

    const tempUser: Message = {
      id: `temp-u-${Date.now()}`,
      conversation_id: conversationId,
      role: "user",
      content: content || "（附件）",
      status: "completed",
      created_at: new Date().toISOString(),
      attachments: pendingAttachments.length ? [...pendingAttachments] : null,
    };
    setMessages((prev) => [...prev, tempUser]);

    abortRef.current = new AbortController();
    try {
      await streamChatMessage(
        conversationId,
        content,
        token,
        onStreamEvent,
        abortRef.current.signal,
        {
          knowledge_base_id: activeConv?.knowledge_base_id ?? null,
          attachment_ids: attachmentIds.length ? attachmentIds : undefined,
        },
      );
      await loadMessages(conversationId);
      await loadConversations();
      void refreshQuota();
    } catch (e) {
      if ((e as Error).name !== "AbortError") {
        const { message, isQuota } = resolveChatError(e, "发送消息失败");
        setError(message);
        setErrorIsQuota(isQuota);
        if (isQuota) void refreshQuota();
      }
    } finally {
      setIsStreaming(false);
      setStreamingReasoning("");
      setStreamingContent("");
      setStreamingCitations([]);
    setStreamingToolCalls([]);
    streamingToolCallsRef.current = [];
      abortRef.current = null;
      focusInput();
    }
  }

  async function handleRegenerate() {
    if (!conversationId || isStreaming) return;
    setError(null);
    setErrorIsQuota(false);
    setIsStreaming(true);
    setStreamingReasoning("");
    setStreamingContent("");
    setStreamingCitations([]);
    setStreamingToolCalls([]);
    streamingToolCallsRef.current = [];
    // Visually remove the last assistant message immediately
    setMessages((prev) => {
      if (prev.length && prev[prev.length - 1].role === "assistant") {
        return prev.slice(0, -1);
      }
      return prev;
    });

    abortRef.current = new AbortController();
    try {
      await streamRegenerate(conversationId, token, onStreamEvent, abortRef.current.signal, {
        knowledge_base_id: activeConv?.knowledge_base_id ?? null,
      });
      await loadMessages(conversationId);
      await loadConversations();
      void refreshQuota();
    } catch (e) {
      if ((e as Error).name !== "AbortError") {
        const { message, isQuota } = resolveChatError(e, "重新生成失败");
        setError(message);
        setErrorIsQuota(isQuota);
        if (isQuota) void refreshQuota();
        // Restore so the user still sees the prior reply
        await loadMessages(conversationId);
      }
    } finally {
      setIsStreaming(false);
      setStreamingReasoning("");
      setStreamingContent("");
      setStreamingCitations([]);
    setStreamingToolCalls([]);
    streamingToolCallsRef.current = [];
      abortRef.current = null;
      focusInput();
    }
  }

  function handleStop() {
    abortRef.current?.abort();
    setIsStreaming(false);
    focusInput();
  }

  async function handleModelChange(modelId: string) {
    if (!conversationId || !activeConv || activeConv.model === modelId) return;
    const prev = activeConv.model;
    setActiveConv({ ...activeConv, model: modelId });
    try {
      const updated = await apiFetch<Conversation>(
        `/api/v1/conversations/${conversationId}`,
        { method: "PATCH", body: JSON.stringify({ model: modelId }) },
        token,
      );
      setActiveConv(updated);
      await loadConversations();
    } catch (e) {
      setActiveConv({ ...activeConv, model: prev });
      setError((e as Error).message || "切换模型失败");
    }
  }

  async function handleKbChange(kbId: string | null) {
    if (!conversationId || !activeConv) return;
    const prev = activeConv.knowledge_base_id ?? null;
    if (prev === kbId) return;
    setActiveConv({ ...activeConv, knowledge_base_id: kbId });
    try {
      const updated = await apiFetch<Conversation>(
        `/api/v1/conversations/${conversationId}`,
        { method: "PATCH", body: JSON.stringify({ knowledge_base_id: kbId }) },
        token,
      );
      setActiveConv(updated);
    } catch (e) {
      setActiveConv({ ...activeConv, knowledge_base_id: prev });
      setError((e as Error).message || "切换知识库失败");
    }
  }

  // Show feedback immediately after submit; do not wait for the first SSE event.
  const showStreamingBubble = isStreaming;

  return (
    <AuthGuard>
      <div className="flex h-[100dvh] overflow-hidden">
        {isMobileSidebar && isMobileSidebarOpen && (
          <button
            type="button"
            aria-label="关闭菜单"
            className="fixed inset-0 z-40 bg-black/40"
            onClick={closeMobileSidebar}
            data-testid="chat-sidebar-backdrop"
          />
        )}

        <Sidebar
          conversations={conversations}
          onNewChat={() => void handleNewChat()}
          onNavigate={closeMobileSidebar}
          className={cn(
            isMobileSidebar &&
              "fixed inset-y-0 left-0 z-50 bg-background shadow-lg transition-transform duration-200 ease-out",
            isMobileSidebar && !isMobileSidebarOpen && "-translate-x-full pointer-events-none",
          )}
        />

        <div className="flex min-w-0 flex-1 flex-col">
          <header className="relative z-40 flex h-14 shrink-0 items-center justify-between gap-2 overflow-visible border-b bg-background px-3 sm:px-4">
            <div className="flex min-w-0 flex-1 items-center gap-2">
              {isMobileSidebar && (
                <Button
                  type="button"
                  variant="outline"
                  size="icon"
                  className="shrink-0"
                  aria-label="打开菜单"
                  onClick={toggleMobileSidebar}
                  data-testid="chat-menu-btn"
                >
                  <Menu className="h-4 w-4" />
                </Button>
              )}
              {conversationId && activeConv ? (
                <div className="flex min-w-0 flex-1 items-center gap-2">
                  <ModelPicker
                    value={activeConv.model}
                    onChange={(m) => void handleModelChange(m)}
                    disabled={isStreaming}
                  />
                  <KbPicker
                    value={activeConv.knowledge_base_id}
                    onChange={(kbId) => void handleKbChange(kbId)}
                    disabled={isStreaming}
                  />
                </div>
              ) : (
                <span className="truncate text-sm font-medium text-muted-foreground">
                  选择或创建对话
                </span>
              )}
            </div>
            <div className="hidden shrink-0 items-center gap-2 sm:flex">
              <span className="rounded bg-muted px-2 py-0.5 text-xs text-muted-foreground">
                {process.env.NEXT_PUBLIC_USE_MOCK === "true" ? "Mock" : "Live"}
              </span>
            {showQuotaHints && quota?.exempt && (
              <span
                className="rounded bg-amber-100 px-2 py-0.5 text-xs text-amber-800"
                data-testid="chat-quota-exempt-badge"
                title="管理员账号不受限流与 Token 配额约束"
              >
                管理员·不限流
              </span>
            )}
            {showQuotaHints && quota && !quota.exempt && quota.rate_limit_per_minute != null && (
              <span
                className="rounded bg-muted px-2 py-0.5 text-xs text-muted-foreground"
                data-testid="chat-rate-limit-badge"
              >
                限流 {quota.rate_limit_per_minute}/分钟
              </span>
            )}
            </div>
          </header>

          {quota && <ChatQuotaBanner quota={quota} />}

          {showQuotaHints && process.env.NEXT_PUBLIC_USE_MOCK === "true" && (
            <div
              className="border-b border-amber-200 bg-amber-50 px-4 py-2 text-xs text-amber-800"
              data-testid="chat-mock-banner"
            >
              Mock 模式下请求不会到达后端，限流与配额不会生效。请将{" "}
              <code className="rounded bg-amber-100 px-1">NEXT_PUBLIC_USE_MOCK=false</code>{" "}
              并重启 <code className="rounded bg-amber-100 px-1">make fe</code>。
            </div>
          )}

          {showQuotaHints && quota?.exempt && process.env.NEXT_PUBLIC_USE_MOCK !== "true" && (
            <div
              className="border-b border-amber-200 bg-amber-50 px-4 py-2 text-xs text-amber-800"
              data-testid="chat-quota-exempt-banner"
            >
              当前为管理员账号，不受限流约束。要测试 429，请注册普通用户，或在{" "}
              <code className="rounded bg-amber-100 px-1">.env</code> 设置{" "}
              <code className="rounded bg-amber-100 px-1">QUOTA_EXEMPT_ROLES=</code> 后重启 backend。
            </div>
          )}

          {error && (
            <div
              className={
                errorIsQuota
                  ? "flex items-center justify-between border-b border-amber-200 bg-amber-50 px-4 py-2 text-sm text-amber-900"
                  : "flex items-center justify-between border-b border-red-200 bg-red-50 px-4 py-2 text-sm text-red-700"
              }
              role="alert"
              data-testid="chat-error-banner"
            >
              <span className="flex-1">{error}</span>
              {conversationId && messages.some((m) => m.role === "user") && !errorIsQuota && (
                <button
                  type="button"
                  onClick={() => void handleRegenerate()}
                  disabled={isStreaming}
                  className="ml-2 rounded border border-red-300 px-2 py-0.5 text-xs hover:bg-red-100 disabled:opacity-50"
                  data-testid="chat-error-retry"
                >
                  重试
                </button>
              )}
              <button
                type="button"
                onClick={() => {
                  setError(null);
                  setErrorIsQuota(false);
                }}
                className={
                  errorIsQuota
                    ? "ml-2 rounded p-1 hover:bg-amber-100"
                    : "ml-2 rounded p-1 hover:bg-red-100"
                }
                aria-label="关闭错误提示"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </div>
          )}

          <div className="flex-1 overflow-y-auto px-4 py-6" data-testid="chat-messages">
            {!conversationId ? (
              <div className="flex h-full items-center justify-center text-muted-foreground">
                选择或创建一个对话开始聊天
              </div>
            ) : messages.length === 0 && !showStreamingBubble ? (
              <div className="flex h-full items-center justify-center text-muted-foreground">
                发送一条消息开始对话
              </div>
            ) : (
              <div className="mx-auto max-w-3xl space-y-6">
                {messages.map((msg, idx) => {
                  const isLast = idx === messages.length - 1;
                  const canRegenerate =
                    isLast &&
                    msg.role === "assistant" &&
                    !isStreaming &&
                    !showStreamingBubble;
                  return (
                    <MessageBubble
                      key={msg.id}
                      message={msg}
                      token={token}
                      toolCalls={toolCallsByMessageId[msg.id]}
                      onRegenerate={canRegenerate ? () => void handleRegenerate() : undefined}
                      onImageRegionSelect={
                        msg.role === "user" ? openImageRegionSelect : undefined
                      }
                    />
                  );
                })}
                {showStreamingBubble && (
                  <MessageBubble
                    message={{
                      id: "streaming",
                      conversation_id: conversationId,
                      role: "assistant",
                      content: "",
                      status: "streaming",
                      created_at: new Date().toISOString(),
                    }}
                    token={token}
                    streamingReasoning={streamingReasoning}
                    streamingContent={streamingContent}
                    streamingCitations={streamingCitations}
                    streamingToolCalls={streamingToolCalls}
                    isStreaming
                  />
                )}
                <div ref={bottomRef} />
              </div>
            )}
          </div>

          {conversationId && (
            <div className="border-t bg-background p-3 pb-[max(0.75rem,env(safe-area-inset-bottom))] sm:p-4">
              <div className="mx-auto max-w-3xl space-y-2">
                <VisionModelWarning
                  pendingAttachments={pendingAttachments}
                  currentModel={activeModel}
                  models={models}
                />
                {pendingAttachments.length > 0 && (
                  <div className="flex flex-wrap gap-2" data-testid="chat-pending-attachments">
                    {pendingAttachments.map((att) => (
                      <PendingAttachmentChip
                        key={att.id}
                        attachment={att}
                        token={token}
                        onRemove={() => removePendingAttachment(att.id)}
                        onRegionSelect={openImageRegionSelect}
                      />
                    ))}
                  </div>
                )}
                {(voiceListening || voiceProcessing) && (
                  <p className="text-xs text-red-600" data-testid="chat-voice-listening">
                    {voiceProcessing
                      ? "正在识别…"
                      : useBackendStt
                        ? `正在录音…（${speechInputModeLabel()}）再次点击结束`
                        : "正在聆听… 再次点击麦克风结束"}
                  </p>
                )}
                <div className="flex gap-2">
                  <input
                    ref={fileInputRef}
                    type="file"
                    className="hidden"
                    onChange={(e) => void handleFileSelect(e)}
                    data-testid="chat-file-input"
                  />
                  <Button
                    type="button"
                    variant="outline"
                    size="icon"
                    disabled={isStreaming || uploadingAttachment}
                    title="上传附件（任意格式，最大 20MB）"
                    onClick={() => fileInputRef.current?.click()}
                    data-testid="chat-attach-btn"
                  >
                    {uploadingAttachment ? (
                      <Loader2 className="h-4 w-4 animate-spin" />
                    ) : (
                      <Paperclip className="h-4 w-4" />
                    )}
                  </Button>
                  <VoiceInputButton
                    supported={voiceSupported}
                    listening={voiceListening}
                    processing={voiceProcessing}
                    disabled={isStreaming || uploadingAttachment || voiceProcessing}
                    onToggle={toggleListening}
                  />
                  <textarea
                    ref={inputRef}
                    className="min-h-[52px] flex-1 resize-none rounded-xl border bg-background px-4 py-3 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                    placeholder="输入消息… (Enter 发送, Shift+Enter 换行)"
                    value={input}
                    onChange={(e) => setInput(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === "Enter" && !e.shiftKey) {
                        e.preventDefault();
                        void handleSend();
                      }
                    }}
                    rows={1}
                    disabled={isStreaming}
                    data-testid="chat-input"
                  />
                  {isStreaming ? (
                    <Button variant="outline" size="icon" onClick={handleStop} title="停止生成">
                      <Square className="h-4 w-4" />
                    </Button>
                  ) : (
                    <Button
                      onClick={() => void handleSend()}
                      disabled={!input.trim() && pendingAttachments.length === 0}
                      data-testid="chat-send-btn"
                    >
                      发送
                    </Button>
                  )}
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
      <ImageRegionLightbox
        open={!!regionSelect}
        src={regionSelect?.src ?? ""}
        filename={regionSelect?.filename}
        loading={regionSelectLoading}
        onClose={() => {
          if (!regionSelectLoading) setRegionSelect(null);
        }}
        onConfirm={handleRegionConfirm}
      />
    </AuthGuard>
  );
}
