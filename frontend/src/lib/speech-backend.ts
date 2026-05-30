/** Backend Whisper STT / Edge TTS mode selection (Phase 5.B). */

import { isSpeechRecognitionSupported } from "@/lib/speech-input";
import { isSpeechSynthesisSupported } from "@/lib/speech-output";

export type TtsMode = "browser" | "backend" | "hybrid";

export function isMediaRecorderSupported(): boolean {
  return (
    typeof window !== "undefined" &&
    typeof MediaRecorder !== "undefined" &&
    !!navigator.mediaDevices?.getUserMedia
  );
}

export function isBackendAudioSupported(): boolean {
  return typeof window !== "undefined" && typeof Audio !== "undefined";
}

export function shouldUseBackendSpeech(): boolean {
  const mode = process.env.NEXT_PUBLIC_USE_BACKEND_STT;
  if (mode === "true") return true;
  if (mode === "false") return false;
  return !isSpeechRecognitionSupported() && isMediaRecorderSupported();
}

export function speechInputModeLabel(): string {
  return shouldUseBackendSpeech() ? "后端识别" : "浏览器识别";
}

/** Resolve TTS strategy from env + runtime capabilities. */
export function getTtsMode(): TtsMode {
  const mode = process.env.NEXT_PUBLIC_USE_BACKEND_TTS;
  if (mode === "true") return "backend";
  if (mode === "false") return "browser";
  // auto: browser first with backend fallback when both are available
  if (isSpeechSynthesisSupported() && isBackendAudioSupported()) return "hybrid";
  if (isSpeechSynthesisSupported()) return "browser";
  if (isBackendAudioSupported()) return "backend";
  return "browser";
}

/** @deprecated Prefer getTtsMode() — true only when forced to backend-only. */
export function shouldUseBackendTts(): boolean {
  return getTtsMode() === "backend";
}

export function speechOutputModeLabel(): string {
  const mode = getTtsMode();
  if (mode === "backend") return "后端朗读";
  if (mode === "browser") return "浏览器朗读";
  return "混合朗读";
}

export function isReadAloudSupported(token?: string | null): boolean {
  const mode = getTtsMode();
  if (mode === "backend") return isBackendAudioSupported() && !!token;
  if (mode === "browser") return isSpeechSynthesisSupported();
  return isSpeechSynthesisSupported() || (isBackendAudioSupported() && !!token);
}
