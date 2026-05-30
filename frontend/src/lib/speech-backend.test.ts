import { describe, expect, it, vi } from "vitest";
import {
  getTtsMode,
  isReadAloudSupported,
  shouldUseBackendSpeech,
  shouldUseBackendTts,
} from "@/lib/speech-backend";
import { shouldFallbackFromBrowserSpeech } from "@/lib/speech-output";

describe("speech-backend", () => {
  it("forces backend STT when env is true", () => {
    vi.stubEnv("NEXT_PUBLIC_USE_BACKEND_STT", "true");
    expect(shouldUseBackendSpeech()).toBe(true);
    vi.unstubAllEnvs();
  });

  it("does not force backend TTS when only STT is enabled", () => {
    vi.stubEnv("NEXT_PUBLIC_USE_BACKEND_STT", "true");
    vi.stubEnv("NEXT_PUBLIC_USE_BACKEND_TTS", "false");
    expect(getTtsMode()).toBe("browser");
    vi.unstubAllEnvs();
  });

  it("forces backend TTS when env is true", () => {
    vi.stubEnv("NEXT_PUBLIC_USE_BACKEND_TTS", "true");
    expect(getTtsMode()).toBe("backend");
    expect(shouldUseBackendTts()).toBe(true);
    vi.unstubAllEnvs();
  });

  it("uses hybrid mode by default when browser TTS is available", () => {
    vi.stubEnv("NEXT_PUBLIC_USE_BACKEND_TTS", "auto");
    Object.defineProperty(window, "speechSynthesis", {
      configurable: true,
      value: { getVoices: () => [] },
    });
    expect(getTtsMode()).toBe("hybrid");
    vi.unstubAllEnvs();
  });

  it("read-aloud supported in hybrid without token (browser path)", () => {
    vi.stubEnv("NEXT_PUBLIC_USE_BACKEND_TTS", "auto");
    Object.defineProperty(window, "speechSynthesis", {
      configurable: true,
      value: { getVoices: () => [] },
    });
    expect(isReadAloudSupported(null)).toBe(true);
    vi.unstubAllEnvs();
  });
});

describe("shouldFallbackFromBrowserSpeech", () => {
  it("does not fallback on user cancel", () => {
    expect(shouldFallbackFromBrowserSpeech("canceled")).toBe(false);
    expect(shouldFallbackFromBrowserSpeech("interrupted")).toBe(false);
  });

  it("fallbacks on synthesis failures", () => {
    expect(shouldFallbackFromBrowserSpeech("synthesis-failed")).toBe(true);
    expect(shouldFallbackFromBrowserSpeech("network")).toBe(true);
  });
});
