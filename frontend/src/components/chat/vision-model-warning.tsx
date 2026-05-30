"use client";

import { AlertTriangle } from "lucide-react";
import {
  shouldShowVisionModelWarning,
  visionCapableModelHint,
} from "@/lib/vision-warning";
import type { ChatAttachment } from "@/types/chat";
import type { ModelInfo } from "@/types/model";

export function VisionModelWarning({
  pendingAttachments,
  currentModel,
  models,
}: {
  pendingAttachments: ChatAttachment[];
  currentModel: ModelInfo | undefined;
  models: ModelInfo[];
}) {
  if (!shouldShowVisionModelWarning(pendingAttachments, currentModel)) return null;

  const hint = visionCapableModelHint(models);
  const label = currentModel?.label ?? "当前模型";

  return (
    <div
      className="flex items-start gap-2 rounded-lg border border-amber-300/80 bg-amber-50 px-3 py-2 text-xs text-amber-950 dark:border-amber-700 dark:bg-amber-950/40 dark:text-amber-100"
      role="status"
      data-testid="vision-model-warning"
    >
      <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-600 dark:text-amber-400" />
      <p>
        <strong>{label}</strong> 不支持图片理解，圈选或图片附件不会被模型看到。请切换到{" "}
        <strong>{hint}</strong> 后再发送。
      </p>
    </div>
  );
}
