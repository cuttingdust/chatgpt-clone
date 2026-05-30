/** Web Speech API TTS helpers (Phase 5.A — read aloud). */

export class BrowserSpeechError extends Error {
  constructor(
    message: string,
    readonly code: SpeechSynthesisErrorCode | "empty-text" | "unsupported",
  ) {
    super(message);
    this.name = "BrowserSpeechError";
  }
}

/** Errors that should trigger backend Edge-TTS fallback in hybrid mode. */
export function shouldFallbackFromBrowserSpeech(code: SpeechSynthesisErrorCode): boolean {
  return code !== "canceled" && code !== "interrupted";
}

export function isSpeechSynthesisSupported(): boolean {
  return typeof window !== "undefined" && "speechSynthesis" in window;
}

/** Strip common Markdown so TTS reads natural prose. */
export function markdownToSpeakableText(markdown: string): string {
  let text = markdown;
  text = text.replace(/```[\s\S]*?```/g, " ");
  text = text.replace(/`([^`]+)`/g, "$1");
  text = text.replace(/!\[([^\]]*)\]\([^)]+\)/g, "$1");
  text = text.replace(/\[([^\]]+)\]\([^)]+\)/g, "$1");
  text = text.replace(/^#{1,6}\s+/gm, "");
  text = text.replace(/(\*\*|__)(.*?)\1/g, "$2");
  text = text.replace(/(\*|_)(.*?)\1/g, "$2");
  text = text.replace(/~~(.*?)~~/g, "$1");
  text = text.replace(/^>\s+/gm, "");
  text = text.replace(/^[-*+]\s+/gm, "");
  text = text.replace(/^\d+\.\s+/gm, "");
  text = text.replace(/\s+/g, " ");
  return text.trim();
}

export function pickSpeechVoice(lang: string): SpeechSynthesisVoice | null {
  if (!isSpeechSynthesisSupported()) return null;
  const voices = window.speechSynthesis.getVoices();
  if (!voices.length) return null;
  const prefix = lang.toLowerCase();
  return (
    voices.find((v) => v.lang.toLowerCase() === prefix) ??
    voices.find((v) => v.lang.toLowerCase().startsWith(prefix.split("-")[0])) ??
    voices[0]
  );
}
