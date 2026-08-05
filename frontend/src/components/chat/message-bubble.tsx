"use client";

import { Loader2, RefreshCw } from "lucide-react";
import { cn } from "@/lib/utils";
import { MarkdownRenderer } from "@/components/chat/markdown-renderer";
import { ReadAloudButton } from "@/components/chat/read-aloud-button";
import { ReasoningBlock } from "@/components/chat/reasoning-block";
import { CitationBadges } from "@/components/chat/citation-badges";
import { AttachmentBadges } from "@/components/chat/attachment-badges";
import { ToolCallBlock } from "@/components/chat/tool-call-block";
import { useSettingsStore } from "@/stores/settings-store";
import { useReadAloud } from "@/hooks/use-read-aloud";
import type { ToolCallStep } from "@/types/tool";
import type { Citation, ChatAttachment, Message } from "@/types/chat";

interface MessageBubbleProps {
  message: Message;
  token?: string | null;
  streamingReasoning?: string;
  streamingContent?: string;
  streamingCitations?: Citation[];
  streamingToolCalls?: ToolCallStep[];
  toolCalls?: ToolCallStep[];
  isStreaming?: boolean;
  onRegenerate?: () => void;
  onImageRegionSelect?: (attachment: ChatAttachment, imageUrl: string) => void;
}

export function MessageBubble({
  message,
  token,
  streamingReasoning,
  streamingContent,
  streamingCitations,
  streamingToolCalls,
  toolCalls,
  isStreaming = false,
  onRegenerate,
  onImageRegionSelect,
}: MessageBubbleProps) {
  const showReasoning = useSettingsStore((s) => s.showReasoning);
  const reasoningExpandedByDefault = useSettingsStore(
    (s) => s.reasoningExpandedByDefault,
  );
  const isUser = message.role === "user";
  const reasoning = streamingReasoning ?? message.reasoning_content ?? "";
  const content = streamingContent ?? message.content;
  const citations = streamingCitations ?? message.citations ?? [];
  const toolSteps = streamingToolCalls ?? toolCalls ?? message.tool_calls ?? [];
  const isWaitingForModel =
    !isUser && isStreaming && !reasoning && !content && toolSteps.length === 0;
  const { supported: ttsSupported, speaking, loading: ttsLoading, toggleSpeak } = useReadAloud(
    message.id,
    token,
  );
  const canReadAloud = !isUser && !isStreaming && !!content.trim();

  return (
    <div className={cn("flex w-full", isUser ? "justify-end" : "justify-start")}>
      <div
        className={cn(
          "max-w-[85%] rounded-2xl px-4 py-3 text-sm",
          isUser ? "bg-primary text-primary-foreground" : "bg-muted text-foreground",
        )}
      >
        {!isUser && showReasoning && (reasoning || (isStreaming && streamingReasoning !== undefined)) && (
          <ReasoningBlock
            content={reasoning}
            durationMs={message.reasoning_duration_ms ?? undefined}
            isStreaming={isStreaming && !!streamingReasoning && !streamingContent}
            defaultOpen={reasoningExpandedByDefault}
          />
        )}
        {isUser ? (
          <>
            {message.attachments && message.attachments.length > 0 && (
              <AttachmentBadges
                attachments={message.attachments}
                inverted
                token={token}
                onImageRegionSelect={onImageRegionSelect}
              />
            )}
            {content ? <p className="whitespace-pre-wrap">{content}</p> : null}
          </>
        ) : (
          <div>
            {isWaitingForModel && (
              <div
                className="flex items-center gap-2 text-sm text-muted-foreground"
                role="status"
                aria-live="polite"
                data-testid="model-waiting-indicator"
              >
                <Loader2 className="h-4 w-4 animate-spin" />
                <span>正在等待模型…</span>
              </div>
            )}
            {toolSteps.length > 0 && <ToolCallBlock steps={toolSteps} />}
            <MarkdownRenderer content={content} />
            {isStreaming && !!content && (
              <span className="ml-0.5 inline-block h-4 w-0.5 animate-pulse bg-foreground" />
            )}
            {!isUser && citations.length > 0 && <CitationBadges citations={citations} />}
            {(canReadAloud || onRegenerate) && !isStreaming && (
              <div className="mt-2 flex justify-end gap-2">
                {canReadAloud && (
                  <ReadAloudButton
                    supported={ttsSupported}
                    speaking={speaking}
                    loading={ttsLoading}
                    onToggle={() => toggleSpeak(content)}
                  />
                )}
                {onRegenerate && (
                  <button
                    type="button"
                    onClick={onRegenerate}
                    className="flex items-center gap-1 rounded-md border border-border bg-background px-2 py-1 text-xs text-muted-foreground hover:bg-accent"
                    title="重新生成"
                    data-testid="regenerate-btn"
                  >
                    <RefreshCw className="h-3 w-3" />
                    重新生成
                  </button>
                )}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
