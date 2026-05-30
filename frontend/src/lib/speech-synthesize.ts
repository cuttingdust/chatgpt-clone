import { getApiBase } from "@/lib/api-client";
import { markdownToSpeakableText } from "@/lib/speech-output";

export interface SynthesizeSpeechOptions {
  token: string;
  text: string;
  voice?: string;
  signal?: AbortSignal;
}

export async function synthesizeSpeech({
  token,
  text,
  voice,
  signal,
}: SynthesizeSpeechOptions): Promise<{ blob: Blob; mock: boolean }> {
  const payload = {
    text: markdownToSpeakableText(text),
    ...(voice ? { voice } : {}),
  };
  if (!payload.text.trim()) {
    throw new Error("没有可朗读的文本");
  }

  const res = await fetch(`${getApiBase()}/api/v1/speech/synthesize`, {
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

  const blob = await res.blob();
  const mock = res.headers.get("x-tts-mock") === "true";
  return { blob, mock };
}
