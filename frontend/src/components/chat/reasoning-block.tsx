"use client";

import { useState } from "react";
import { ChevronDown, ChevronRight, Brain } from "lucide-react";
import { cn } from "@/lib/utils";

interface ReasoningBlockProps {
  content: string;
  durationMs?: number;
  isStreaming?: boolean;
  defaultOpen?: boolean;
}

export function ReasoningBlock({
  content,
  durationMs,
  isStreaming = false,
  defaultOpen = false,
}: ReasoningBlockProps) {
  const [open, setOpen] = useState(defaultOpen || isStreaming);

  if (!content && !isStreaming) return null;

  const label = isStreaming
    ? "思考中…"
    : durationMs
      ? `已思考 ${(durationMs / 1000).toFixed(1)}s`
      : "查看思考过程";

  return (
    <div className="mb-3 rounded-lg border border-border/60 bg-muted/40" data-testid="reasoning-block">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="flex w-full items-center gap-2 px-3 py-2 text-left text-xs text-muted-foreground hover:text-foreground"
        data-testid="reasoning-toggle"
      >
        <Brain className="h-3.5 w-3.5 shrink-0" />
        <span className="flex-1">{label}</span>
        {open ? <ChevronDown className="h-3.5 w-3.5" /> : <ChevronRight className="h-3.5 w-3.5" />}
      </button>
      {open && (
        <div
          className={cn(
            "border-t border-border/40 px-3 py-2 font-mono text-xs leading-relaxed text-muted-foreground",
            isStreaming && "animate-pulse",
          )}
          data-testid="reasoning-content"
        >
          {content || "…"}
        </div>
      )}
    </div>
  );
}
