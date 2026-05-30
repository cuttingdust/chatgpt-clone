import { isImageContentType } from "@/lib/attachment-upload";
import type { ChatAttachment } from "@/types/chat";
import type { ModelInfo } from "@/types/model";

/** True when pending images exist but the selected model cannot receive Vision input. */
export function shouldShowVisionModelWarning(
  attachments: ChatAttachment[],
  model: ModelInfo | undefined,
): boolean {
  if (!model || model.supports_vision) return false;
  return attachments.some((a) => isImageContentType(a.content_type));
}

export function visionCapableModelHint(models: ModelInfo[]): string {
  const names = models.filter((m) => m.available && m.supports_vision).map((m) => m.label);
  if (names.length === 0) return "GPT-4o 等视觉模型";
  if (names.length <= 3) return names.join("、");
  return `${names.slice(0, 3).join("、")} 等`;
}
