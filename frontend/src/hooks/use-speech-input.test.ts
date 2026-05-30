import { act, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { SpeechRecognitionLike } from "@/lib/speech-input";
import { useSpeechInput } from "@/hooks/use-speech-input";

class MockSpeechRecognition implements SpeechRecognitionLike {
  lang = "zh-CN";
  continuous = false;
  interimResults = true;
  onresult: ((event: import("@/lib/speech-input").SpeechRecognitionEventLike) => void) | null = null;
  onerror: ((event: { error: string }) => void) | null = null;
  onend: (() => void) | null = null;
  started = false;

  start() {
    this.started = true;
  }

  stop() {
    this.started = false;
    this.onend?.();
  }

  abort() {
    this.started = false;
    this.onerror?.({ error: "aborted" });
    this.onend?.();
  }
}

describe("useSpeechInput", () => {
  let instances: MockSpeechRecognition[];

  beforeEach(() => {
    instances = [];
    vi.stubGlobal(
      "window",
      Object.assign(window, {
        SpeechRecognition: class extends MockSpeechRecognition {
          constructor() {
            super();
            instances.push(this);
          }
        },
      }),
    );
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("stops on second toggle even before React re-renders", () => {
    const { result } = renderHook(() => useSpeechInput());

    act(() => {
      result.current.toggleListening();
    });
    expect(result.current.listening).toBe(true);
    expect(instances[0]?.started).toBe(true);

    act(() => {
      result.current.toggleListening();
    });
    expect(result.current.listening).toBe(false);
    expect(instances[0]?.started).toBe(false);
  });

  it("does not restart when toggling off", () => {
    const { result } = renderHook(() => useSpeechInput());

    act(() => {
      result.current.toggleListening();
      result.current.toggleListening();
    });

    expect(instances).toHaveLength(1);
    expect(result.current.listening).toBe(false);
  });
});
