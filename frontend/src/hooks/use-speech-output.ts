"use client";

import { useCallback, useEffect, useState } from "react";
import {
  BrowserSpeechError,
  isSpeechSynthesisSupported,
  markdownToSpeakableText,
  pickSpeechVoice,
  shouldFallbackFromBrowserSpeech,
} from "@/lib/speech-output";

type Listener = (activeId: string | null) => void;

let activeMessageId: string | null = null;
let currentUtterance: SpeechSynthesisUtterance | null = null;
const listeners = new Set<Listener>();

function notifyListeners() {
  for (const listener of listeners) {
    listener(activeMessageId);
  }
}

export function stopSpeechInternal() {
  if (!isSpeechSynthesisSupported()) return;
  window.speechSynthesis.cancel();
  currentUtterance = null;
  activeMessageId = null;
  notifyListeners();
}

function waitForSpeechVoices(timeoutMs = 2000): Promise<SpeechSynthesisVoice[]> {
  if (!isSpeechSynthesisSupported()) return Promise.resolve([]);

  const existing = window.speechSynthesis.getVoices();
  if (existing.length) return Promise.resolve(existing);

  return new Promise((resolve) => {
    const finish = () => {
      window.speechSynthesis.removeEventListener("voiceschanged", onChange);
      resolve(window.speechSynthesis.getVoices());
    };
    const onChange = () => finish();
    window.speechSynthesis.addEventListener("voiceschanged", onChange);
    window.setTimeout(finish, timeoutMs);
  });
}

/** Speak via browser Web Speech API; rejects on recoverable errors for hybrid fallback. */
export async function speakWithBrowser(
  messageId: string,
  rawText: string,
  lang = "zh-CN",
): Promise<void> {
  if (!isSpeechSynthesisSupported()) {
    throw new BrowserSpeechError("Browser TTS not supported", "unsupported");
  }

  const text = markdownToSpeakableText(rawText);
  if (!text) {
    throw new BrowserSpeechError("No speakable text", "empty-text");
  }

  stopSpeechInternal();
  await waitForSpeechVoices();

  return new Promise((resolve, reject) => {
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = lang;
    const voice = pickSpeechVoice(lang);
    if (voice) utterance.voice = voice;

    utterance.onend = () => {
      if (currentUtterance !== utterance) return;
      currentUtterance = null;
      activeMessageId = null;
      notifyListeners();
      resolve();
    };
    utterance.onerror = (event) => {
      if (currentUtterance !== utterance) return;
      const code = event.error ?? "synthesis-failed";
      currentUtterance = null;
      activeMessageId = null;
      notifyListeners();
      if (shouldFallbackFromBrowserSpeech(code)) {
        reject(new BrowserSpeechError(`Browser TTS failed: ${code}`, code));
      } else {
        resolve();
      }
    };

    currentUtterance = utterance;
    activeMessageId = messageId;
    notifyListeners();
    window.speechSynthesis.speak(utterance);
  });
}

function speakInternal(messageId: string, rawText: string, lang = "zh-CN") {
  speakWithBrowser(messageId, rawText, lang).catch(() => {
    /* browser-only mode swallows errors */
  });
}

export function useSpeechOutput(messageId: string) {
  const [supported, setSupported] = useState(false);
  const [speaking, setSpeaking] = useState(activeMessageId === messageId);

  useEffect(() => {
    setSupported(isSpeechSynthesisSupported());
    const onChange = (id: string | null) => setSpeaking(id === messageId);
    listeners.add(onChange);
    return () => {
      listeners.delete(onChange);
    };
  }, [messageId]);

  const toggleSpeak = useCallback(
    (rawText: string, lang = "zh-CN") => {
      if (!supported) return;
      if (speaking) {
        stopSpeechInternal();
        return;
      }
      speakInternal(messageId, rawText, lang);
    },
    [messageId, speaking, supported],
  );

  const stopSpeak = useCallback(() => {
    if (speaking) stopSpeechInternal();
  }, [speaking]);

  return { supported, speaking, toggleSpeak, stopSpeak };
}

export function stopAllSpeech() {
  stopSpeechInternal();
}
