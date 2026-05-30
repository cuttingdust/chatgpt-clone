import { getApiBase } from "@/lib/api-client";

export interface TranscribeSpeechOptions {
  token: string;
  blob: Blob;
  language?: string;
  filename?: string;
  signal?: AbortSignal;
}

export interface TranscribeSpeechResponse {
  text: string;
  mock: boolean;
  language: string;
}

export async function transcribeSpeech({
  token,
  blob,
  language = "zh",
  filename = "speech.webm",
  signal,
}: TranscribeSpeechOptions): Promise<TranscribeSpeechResponse> {
  const form = new FormData();
  form.append("file", blob, filename);
  form.append("language", language);

  const res = await fetch(`${getApiBase()}/api/v1/speech/transcribe`, {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
    body: form,
    signal,
  });

  if (!res.ok) {
    let detail = `语音识别失败 (${res.status})`;
    try {
      const body = (await res.json()) as { detail?: string };
      if (body.detail) detail = body.detail;
    } catch {
      /* ignore */
    }
    throw new Error(detail);
  }

  return res.json() as Promise<TranscribeSpeechResponse>;
}
