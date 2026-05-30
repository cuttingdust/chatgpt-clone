import { describe, expect, it } from "vitest";
import { formatQuotaError, isQuotaError, quotaUsagePercent, quotaUsageTone } from "@/lib/quota-messages";

describe("quota-messages", () => {
  it("detects 429", () => {
    expect(isQuotaError(429, "")).toBe(true);
  });

  it("formats rate limit", () => {
    expect(formatQuotaError("请求过于频繁，请 58 秒后再试", 429)).toContain("58 秒");
  });

  it("formats token quota", () => {
    expect(formatQuotaError("今日 Token 配额已用尽（100/100）")).toContain("配额已用完");
  });

  it("usage percent and tone", () => {
    expect(quotaUsagePercent(900, 1000)).toBe(90);
    expect(quotaUsageTone(90)).toBe("warn");
    expect(quotaUsageTone(96)).toBe("danger");
  });
});
