"use client";

import { Loader2, Mic, MicOff } from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

export function VoiceInputButton({
  supported,
  listening,
  processing,
  disabled,
  onToggle,
}: {
  supported: boolean;
  listening: boolean;
  processing?: boolean;
  disabled?: boolean;
  onToggle: () => void;
}) {
  if (!supported) return null;

  return (
    <Button
      type="button"
      variant="outline"
      size="icon"
      disabled={disabled}
      title={
        processing ? "正在识别" : listening ? "停止语音输入" : "语音输入"
      }
      aria-pressed={listening || processing}
      onClick={onToggle}
      className={cn(
        (listening || processing) && "border-red-300 bg-red-50 text-red-600 hover:bg-red-100",
      )}
      data-testid="chat-voice-btn"
    >
      {processing ? (
        <Loader2 className="h-4 w-4 animate-spin" />
      ) : listening ? (
        <MicOff className="h-4 w-4" />
      ) : (
        <Mic className="h-4 w-4" />
      )}
    </Button>
  );
}
