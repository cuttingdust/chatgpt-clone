"use client";

import { Loader2, Volume2, VolumeX } from "lucide-react";
import { cn } from "@/lib/utils";

export function ReadAloudButton({
  supported,
  speaking,
  loading,
  disabled,
  onToggle,
}: {
  supported: boolean;
  speaking: boolean;
  loading?: boolean;
  disabled?: boolean;
  onToggle: () => void;
}) {
  if (!supported) return null;

  const busy = speaking || loading;

  return (
    <button
      type="button"
      onClick={onToggle}
      disabled={disabled}
      title={loading ? "正在生成语音…" : speaking ? "停止朗读" : "朗读"}
      aria-pressed={busy}
      className={cn(
        "flex items-center gap-1 rounded-md border border-border bg-background px-2 py-1 text-xs text-muted-foreground hover:bg-accent disabled:opacity-50",
        busy && "border-blue-300 bg-blue-50 text-blue-700",
      )}
      data-testid="read-aloud-btn"
    >
      {loading ? (
        <Loader2 className="h-3 w-3 animate-spin" />
      ) : speaking ? (
        <VolumeX className="h-3 w-3" />
      ) : (
        <Volume2 className="h-3 w-3" />
      )}
      {loading ? "准备中" : speaking ? "停止" : "朗读"}
    </button>
  );
}
