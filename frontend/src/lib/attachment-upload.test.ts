import { describe, expect, it } from "vitest";
import { isImageContentType } from "@/lib/attachment-upload";

describe("attachment-upload vision helpers", () => {
  it("detects image types", () => {
    expect(isImageContentType("image/png")).toBe(true);
    expect(isImageContentType("text/plain")).toBe(false);
  });
});
