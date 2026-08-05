import { describe, expect, it } from "vitest";
import { shouldShowVisionModelWarning, visionCapableModelHint } from "@/lib/vision-warning";
import type { ChatAttachment } from "@/types/chat";
import type { ModelInfo } from "@/types/model";

const imageAtt: ChatAttachment = {
  id: "1",
  filename: "a.png",
  content_type: "image/png",
  size_bytes: 100,
  status: "ready",
  created_at: "2026-01-01T00:00:00Z",
};

const textModel: ModelInfo = {
  id: "deepseek/deepseek-v4-flash",
  label: "DeepSeek V4 Flash",
  provider: "deepseek",
  supports_reasoning: false,
  supports_vision: false,
  context_window: 64000,
  description: "",
  available: true,
  mock: false,
};

describe("vision-warning", () => {
  it("warns when images pending on non-vision model", () => {
    expect(shouldShowVisionModelWarning([imageAtt], textModel)).toBe(true);
  });

  it("does not warn for vision models", () => {
    expect(
      shouldShowVisionModelWarning([imageAtt], { ...textModel, supports_vision: true }),
    ).toBe(false);
  });

  it("builds hint from available vision models", () => {
    expect(
      visionCapableModelHint([
        { ...textModel, label: "DeepSeek V4 Flash", supports_vision: false },
        { ...textModel, id: "openai/gpt-4o", label: "GPT-4o", supports_vision: true },
      ]),
    ).toBe("GPT-4o");
  });
});
