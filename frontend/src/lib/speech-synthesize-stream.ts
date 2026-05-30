import { getApiBase } from "@/lib/api-client";
import { markdownToSpeakableText } from "@/lib/speech-output";

export interface SynthesizeSpeechStreamOptions {
  token: string;
  text: string;
  voice?: string;
  signal?: AbortSignal;
}

export interface SpeechStreamResponse {
  contentType: string;
  body: ReadableStream<Uint8Array>;
  mock: boolean;
}

export async function synthesizeSpeechStream({
  token,
  text,
  voice,
  signal,
}: SynthesizeSpeechStreamOptions): Promise<SpeechStreamResponse> {
  const payload = {
    text: markdownToSpeakableText(text),
    ...(voice ? { voice } : {}),
  };
  if (!payload.text.trim()) {
    throw new Error("没有可朗读的文本");
  }

  const res = await fetch(`${getApiBase()}/api/v1/speech/synthesize/stream`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${token}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify(payload),
    signal,
  });

  if (!res.ok) {
    let message = `语音合成失败 (${res.status})`;
    try {
      const body = (await res.json()) as { detail?: string };
      if (typeof body.detail === "string") message = body.detail;
    } catch {
      /* ignore */
    }
    throw new Error(message);
  }

  if (!res.body) {
    throw new Error("语音流不可用");
  }

  return {
    contentType: res.headers.get("content-type") ?? "audio/mpeg",
    body: res.body,
    mock: res.headers.get("x-tts-mock") === "true",
  };
}

export function isStreamingTtsPlaybackSupported(): boolean {
  return (
    typeof window !== "undefined" &&
    "MediaSource" in window &&
    MediaSource.isTypeSupported("audio/mpeg")
  );
}
