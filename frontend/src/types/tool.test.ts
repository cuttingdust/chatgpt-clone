import { describe, expect, it } from "vitest";
import { TOOL_LABELS } from "@/types/tool";

describe("tool types", () => {
  it("has calculator label", () => {
    expect(TOOL_LABELS.calculator).toBe("计算器");
  });

  it("has web_search label", () => {
    expect(TOOL_LABELS.web_search).toBe("联网搜索");
  });
});
