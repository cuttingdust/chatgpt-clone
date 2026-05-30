import { describe, expect, it } from "vitest";
import { MOBILE_MAX_WIDTH_PX, MOBILE_MEDIA_QUERY } from "@/lib/mobile-layout";

describe("mobile-layout", () => {
  it("uses a standard mobile breakpoint query", () => {
    expect(MOBILE_MEDIA_QUERY).toBe(`(max-width: ${MOBILE_MAX_WIDTH_PX}px)`);
  });
});
