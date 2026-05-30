"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { markdownToSpeakableText } from "@/lib/speech-output";
import { synthesizeSpeechStream } from "@/lib/speech-synthesize-stream";
import { playAudioStream } from "@/lib/speech-stream-player";

type Listener = (state: { activeId: string | null; loadingId: string | null }) => void;

let activeMessageId: string | null = null;
let loadingMessageId: string | null = null;
let currentAudio: HTMLAudioElement | null = null;
let currentObjectUrl: string | null = null;
const audioCache = new Map<string, Blob>();
const listeners = new Set<Listener>();

function cacheKey(text: string): string {
  return text;
}

function notifyListeners() {
  const state = { activeId: activeMessageId, loadingId: loadingMessageId };
  for (const listener of listeners) {
    listener(state);
  }
}

function cleanupAudio() {
  if (currentAudio) {
    currentAudio.pause();
    currentAudio.onended = null;
    currentAudio.onerror = null;
    currentAudio = null;
  }
  if (currentObjectUrl) {
    URL.revokeObjectURL(currentObjectUrl);
    currentObjectUrl = null;
  }
}

export function stopBackendSpeechInternal() {
  cleanupAudio();
  activeMessageId = null;
  loadingMessageId = null;
  notifyListeners();
}

async function playBlob(messageId: string, blob: Blob) {
  const url = URL.createObjectURL(blob);
  const audio = new Audio(url);
  currentObjectUrl = url;
  currentAudio = audio;
  activeMessageId = messageId;
  loadingMessageId = null;
  notifyListeners();

  return new Promise<void>((resolve, reject) => {
    audio.onended = () => {
      if (currentAudio === audio) stopBackendSpeechInternal();
      resolve();
    };
    audio.onerror = () => {
      if (currentAudio === audio) stopBackendSpeechInternal();
      reject(new Error("Audio playback failed"));
    };
    audio.play().catch(reject);
  });
}

/** Synthesize (with cache) and play via Edge-TTS backend. */
export async function speakWithBackend(
  messageId: string,
  rawText: string,
  token: string,
  signal?: AbortSignal,
): Promise<void> {
  if (typeof Audio === "undefined") {
    throw new Error("Audio playback not supported");
  }

  stopBackendSpeechInternal();
  const speakable = markdownToSpeakableText(rawText);
  if (!speakable) {
    throw new Error("No speakable text");
  }

  const cached = audioCache.get(cacheKey(speakable));
  if (cached) {
    await playBlob(messageId, cached);
    return;
  }

  loadingMessageId = messageId;
  notifyListeners();

  try {
    const { contentType, body } = await synthesizeSpeechStream({
      token,
      text: speakable,
      signal,
    });
    if (signal?.aborted) return;

    const blob = await playAudioStream({
      contentType,
      body,
      signal,
      onStartPlayback: () => {
        loadingMessageId = null;
        activeMessageId = messageId;
        notifyListeners();
      },
      onAudioElement: (audio) => {
        currentAudio = audio;
      },
    });
    if (signal?.aborted) return;

    audioCache.set(cacheKey(speakable), blob);
    stopBackendSpeechInternal();
  } catch (err) {
    loadingMessageId = null;
    notifyListeners();
    throw err;
  }
}

export function useBackendSpeechOutput(messageId: string, token?: string | null) {
  const [supported, setSupported] = useState(false);
  const [speaking, setSpeaking] = useState(activeMessageId === messageId);
  const [loading, setLoading] = useState(loadingMessageId === messageId);
  const abortRef = useRef<AbortController | null>(null);

  useEffect(() => {
    setSupported(typeof window !== "undefined" && typeof Audio !== "undefined");
    const onChange = (state: { activeId: string | null; loadingId: string | null }) => {
      setSpeaking(state.activeId === messageId);
      setLoading(state.loadingId === messageId);
    };
    listeners.add(onChange);
    return () => {
      listeners.delete(onChange);
      if (activeMessageId === messageId || loadingMessageId === messageId) {
        abortRef.current?.abort();
        stopBackendSpeechInternal();
      }
    };
  }, [messageId]);

  const stopSpeak = useCallback(() => {
    abortRef.current?.abort();
    abortRef.current = null;
    if (activeMessageId === messageId || loadingMessageId === messageId) {
      stopBackendSpeechInternal();
    }
    setLoading(false);
  }, [messageId]);

  const toggleSpeak = useCallback(
    async (rawText: string) => {
      if (!supported || !token) return;
      if (speaking || loading) {
        stopSpeak();
        return;
      }

      abortRef.current?.abort();
      const controller = new AbortController();
      abortRef.current = controller;

      try {
        await speakWithBackend(messageId, rawText, token, controller.signal);
      } catch (err) {
        if ((err as Error).name !== "AbortError") {
          throw err;
        }
      } finally {
        if (abortRef.current === controller) abortRef.current = null;
      }
    },
    [loading, messageId, speaking, stopSpeak, supported, token],
  );

  return {
    supported: supported && !!token,
    speaking,
    loading,
    toggleSpeak: (rawText: string) => {
      toggleSpeak(rawText).catch(() => {
        stopSpeak();
      });
    },
    stopSpeak,
  };
}
