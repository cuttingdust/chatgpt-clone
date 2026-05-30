import { describe, expect, it } from "vitest";
import { mergeTranscriptFromEvent, speechErrorMessage } from "@/lib/speech-input";

describe("speech-input", () => {
  it("maps permission errors", () => {
    expect(speechErrorMessage("not-allowed")).toContain("权限");
  });

  it("merges interim and final transcripts", () => {
    const event = {
      resultIndex: 0,
      results: {
        length: 2,
        0: { isFinal: false, 0: { transcript: "你好" } },
        1: { isFinal: true, 0: { transcript: "世界" } },
      },
    };
    expect(mergeTranscriptFromEvent(event)).toEqual({ interim: "你好", final: "世界" });
  });
});
