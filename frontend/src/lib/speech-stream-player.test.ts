import { describe, expect, it } from "vitest";
import { isStreamingTtsPlaybackSupported } from "@/lib/speech-synthesize-stream";

describe("speech-synthesize-stream", () => {
  it("detects MSE MP3 support when available", () => {
    if (typeof MediaSource === "undefined") {
      expect(isStreamingTtsPlaybackSupported()).toBe(false);
      return;
    }
    expect(isStreamingTtsPlaybackSupported()).toBe(
      MediaSource.isTypeSupported("audio/mpeg"),
    );
  });
});

describe("collect stream blob", () => {
  it("merges stream chunks into a blob", async () => {
    const stream = new ReadableStream<Uint8Array>({
      start(controller) {
        controller.enqueue(new Uint8Array([1, 2, 3]));
        controller.enqueue(new Uint8Array([4, 5]));
        controller.close();
      },
    });

    const { playAudioStream } = await import("@/lib/speech-stream-player");
    const playCalls: HTMLAudioElement[] = [];
    const originalAudio = globalThis.Audio;

    class MockAudio {
      onended: (() => void) | null = null;
      onerror: (() => void) | null = null;
      play = () => {
        queueMicrotask(() => this.onended?.());
        return Promise.resolve();
      };
      pause = () => undefined;
      constructor(_url: string) {
        playCalls.push(this as unknown as HTMLAudioElement);
      }
    }

    // @ts-expect-error test mock
    globalThis.Audio = MockAudio;
    const originalCreate = URL.createObjectURL;
    const originalRevoke = URL.revokeObjectURL;
    URL.createObjectURL = () => "blob:mock";
    URL.revokeObjectURL = () => undefined;

    try {
      const blob = await playAudioStream({
        contentType: "audio/wav",
        body: stream,
        preferStreaming: false,
      });
      expect(blob.size).toBe(5);
      expect(playCalls.length).toBe(1);
    } finally {
      globalThis.Audio = originalAudio;
      URL.createObjectURL = originalCreate;
      URL.revokeObjectURL = originalRevoke;
    }
  });
});
