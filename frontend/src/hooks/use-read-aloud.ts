"use client";

import { useCallback, useRef } from "react";
import {
  getTtsMode,
  isReadAloudSupported,
} from "@/lib/speech-backend";
import { BrowserSpeechError } from "@/lib/speech-output";
import {
  speakWithBackend,
  stopBackendSpeechInternal,
  useBackendSpeechOutput,
} from "@/hooks/use-backend-speech-output";
import {
  speakWithBrowser,
  stopSpeechInternal,
  useSpeechOutput,
} from "@/hooks/use-speech-output";

export function useReadAloud(messageId: string, token?: string | null) {
  const mode = getTtsMode();
  const browser = useSpeechOutput(messageId);
  const backend = useBackendSpeechOutput(messageId, token);
  const abortRef = useRef<AbortController | null>(null);

  const stopSpeak = useCallback(() => {
    abortRef.current?.abort();
    abortRef.current = null;
    stopSpeechInternal();
    stopBackendSpeechInternal();
  }, []);

  const toggleSpeakHybrid = useCallback(
    async (rawText: string, lang = "zh-CN") => {
      const busy = browser.speaking || backend.speaking || backend.loading;
      if (busy) {
        stopSpeak();
        return;
      }
      if (!token) return;

      abortRef.current?.abort();
      const controller = new AbortController();
      abortRef.current = controller;

      try {
        await speakWithBrowser(messageId, rawText, lang);
      } catch (err) {
        if (controller.signal.aborted) return;

        const shouldFallback =
          err instanceof BrowserSpeechError &&
          err.code !== "empty-text" &&
          err.code !== "canceled" &&
          err.code !== "interrupted";

        if (!shouldFallback) return;

        try {
          await speakWithBackend(messageId, rawText, token, controller.signal);
        } catch (backendErr) {
          if ((backendErr as Error).name !== "AbortError") {
            stopSpeak();
          }
        }
      } finally {
        if (abortRef.current === controller) abortRef.current = null;
      }
    },
    [
      backend.loading,
      backend.speaking,
      browser.speaking,
      messageId,
      stopSpeak,
      token,
    ],
  );

  if (mode === "hybrid") {
    return {
      supported: isReadAloudSupported(token),
      speaking: browser.speaking || backend.speaking,
      loading: backend.loading,
      toggleSpeak: (rawText: string, lang = "zh-CN") => {
        toggleSpeakHybrid(rawText, lang).catch(() => stopSpeak());
      },
      stopSpeak,
    };
  }

  if (mode === "backend") {
    return {
      supported: backend.supported,
      speaking: backend.speaking,
      loading: backend.loading,
      toggleSpeak: backend.toggleSpeak,
      stopSpeak: backend.stopSpeak,
    };
  }

  return {
    supported: browser.supported,
    speaking: browser.speaking,
    loading: false,
    toggleSpeak: browser.toggleSpeak,
    stopSpeak: browser.stopSpeak,
  };
}

export function stopAllReadAloud() {
  stopSpeechInternal();
  stopBackendSpeechInternal();
}
