import { describe, expect, it } from "vitest";
import { formatTokens, formatUsd } from "@/lib/admin-usage";

describe("admin-usage formatters", () => {
  it("formats large token counts", () => {
    expect(formatTokens(1500)).toBe("1.5K");
    expect(formatTokens(2_500_000)).toBe("2.50M");
  });

  it("formats usd", () => {
    expect(formatUsd(1.234)).toBe("$1.23");
    expect(formatUsd(0.001)).toBe("$0.0010");
  });
});
