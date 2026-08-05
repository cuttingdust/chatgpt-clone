/** Play backend TTS audio streams — MSE for MP3, blob fallback for WAV / unsupported browsers. */

function waitSourceBuffer(sourceBuffer: SourceBuffer): Promise<void> {
  if (!sourceBuffer.updating) return Promise.resolve();
  return new Promise((resolve, reject) => {
    const onUpdateEnd = () => {
      cleanup();
      resolve();
    };
    const onError = () => {
      cleanup();
      reject(new Error("SourceBuffer append failed"));
    };
    const cleanup = () => {
      sourceBuffer.removeEventListener("updateend", onUpdateEnd);
      sourceBuffer.removeEventListener("error", onError);
    };
    sourceBuffer.addEventListener("updateend", onUpdateEnd);
    sourceBuffer.addEventListener("error", onError);
  });
}

function copyToArrayBuffer(value: Uint8Array): ArrayBuffer {
  const copy = new Uint8Array(value.byteLength);
  copy.set(value);
  return copy.buffer;
}

async function readStreamToBlob(
  body: ReadableStream<Uint8Array>,
  contentType: string,
  signal?: AbortSignal,
): Promise<Blob> {
  const chunks: ArrayBuffer[] = [];
  const reader = body.getReader();
  while (true) {
    if (signal?.aborted) {
      await reader.cancel();
      throw new DOMException("Aborted", "AbortError");
    }
    const { done, value } = await reader.read();
    if (done) break;
    if (value?.length) chunks.push(copyToArrayBuffer(value));
  }
  return new Blob(chunks, { type: contentType });
}

function playBlobWithAudio(
  blob: Blob,
  signal?: AbortSignal,
  onAudioElement?: (audio: HTMLAudioElement) => void,
): Promise<void> {
  const url = URL.createObjectURL(blob);
  const audio = new Audio(url);
  onAudioElement?.(audio);

  return new Promise((resolve, reject) => {
    const cleanup = () => {
      signal?.removeEventListener("abort", onAbort);
      URL.revokeObjectURL(url);
    };
    const onAbort = () => {
      audio.pause();
      cleanup();
      reject(new DOMException("Aborted", "AbortError"));
    };
    audio.onended = () => {
      cleanup();
      resolve();
    };
    audio.onerror = () => {
      cleanup();
      reject(new Error("Audio playback failed"));
    };
    signal?.addEventListener("abort", onAbort, { once: true });
    audio.play().catch((err) => {
      cleanup();
      reject(err);
    });
  });
}

async function playMpegWithMediaSource(
  body: ReadableStream<Uint8Array>,
  signal: AbortSignal | undefined,
  onStartPlayback: () => void,
  onAudioElement?: (audio: HTMLAudioElement) => void,
): Promise<Blob> {
  const mediaSource = new MediaSource();
  const objectUrl = URL.createObjectURL(mediaSource);
  const audio = new Audio(objectUrl);
  onAudioElement?.(audio);
  const chunks: ArrayBuffer[] = [];
  const reader = body.getReader();

  try {
    await new Promise<void>((resolve, reject) => {
      const onAbort = () => {
        reader.cancel().catch(() => undefined);
        reject(new DOMException("Aborted", "AbortError"));
      };
      signal?.addEventListener("abort", onAbort, { once: true });

      mediaSource.addEventListener(
        "sourceopen",
        () => {
          void (async () => {
            try {
              const sourceBuffer = mediaSource.addSourceBuffer("audio/mpeg");
              sourceBuffer.mode = "sequence";
              let started = false;

              while (true) {
                if (signal?.aborted) {
                  await reader.cancel();
                  throw new DOMException("Aborted", "AbortError");
                }
                const { done, value } = await reader.read();
                if (done) {
                  if (mediaSource.readyState === "open") {
                    await waitSourceBuffer(sourceBuffer);
                    mediaSource.endOfStream();
                  }
                  break;
                }
                if (!value?.length) continue;

                const chunk = copyToArrayBuffer(value);
                chunks.push(chunk);
                await waitSourceBuffer(sourceBuffer);
                sourceBuffer.appendBuffer(chunk);

                if (!started) {
                  started = true;
                  onStartPlayback();
                  await audio.play();
                }
              }

              audio.onended = () => resolve();
              audio.onerror = () => reject(new Error("Audio playback failed"));
            } catch (err) {
              reject(err);
            }
          })();
        },
        { once: true },
      );

      mediaSource.addEventListener(
        "error",
        () => reject(new Error("MediaSource error")),
        { once: true },
      );
    });
  } finally {
    URL.revokeObjectURL(objectUrl);
  }

  return new Blob(chunks, { type: "audio/mpeg" });
}

export interface PlayAudioStreamOptions {
  contentType: string;
  body: ReadableStream<Uint8Array>;
  signal?: AbortSignal;
  onStartPlayback?: () => void;
  onAudioElement?: (audio: HTMLAudioElement) => void;
  preferStreaming?: boolean;
}

/** Stream audio to speakers; returns full blob for cache replay. */
export async function playAudioStream({
  contentType,
  body,
  signal,
  onStartPlayback,
  onAudioElement,
  preferStreaming = true,
}: PlayAudioStreamOptions): Promise<Blob> {
  const canMse =
    preferStreaming &&
    contentType.includes("mpeg") &&
    typeof window !== "undefined" &&
    "MediaSource" in window &&
    MediaSource.isTypeSupported("audio/mpeg");

  if (canMse) {
    return playMpegWithMediaSource(
      body,
      signal,
      onStartPlayback ?? (() => undefined),
      onAudioElement,
    );
  }

  const blob = await readStreamToBlob(body, contentType, signal);
  onStartPlayback?.();
  await playBlobWithAudio(blob, signal, onAudioElement);
  return blob;
}
