import { describe, expect, it, vi, afterEach } from "vitest";
import { shouldShowQuotaHints } from "@/lib/quota-hints";

describe("shouldShowQuotaHints", () => {
  afterEach(() => {
    vi.unstubAllEnvs();
  });

  it("super_admin always sees hints", () => {
    vi.stubEnv("NEXT_PUBLIC_SHOW_QUOTA_HINTS", "false");
    expect(shouldShowQuotaHints("super_admin")).toBe(true);
  });

  it("regular user hidden when env false", () => {
    vi.stubEnv("NEXT_PUBLIC_SHOW_QUOTA_HINTS", "false");
    expect(shouldShowQuotaHints("user")).toBe(false);
    expect(shouldShowQuotaHints("admin")).toBe(false);
  });

  it("regular user sees hints when env true", () => {
    vi.stubEnv("NEXT_PUBLIC_SHOW_QUOTA_HINTS", "true");
    expect(shouldShowQuotaHints("user")).toBe(true);
  });
});
