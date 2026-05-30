import { describe, expect, it } from "vitest";
import { parseSseStream } from "./sse";

function mkResponse(text: string, chunkSize = 16): Response {
  const enc = new TextEncoder();
  const bytes = enc.encode(text);
  let offset = 0;
  const stream = new ReadableStream<Uint8Array>({
    pull(controller) {
      if (offset >= bytes.length) {
        controller.close();
        return;
      }
      controller.enqueue(bytes.slice(offset, offset + chunkSize));
      offset += chunkSize;
    },
  });
  return new Response(stream);
}

describe("parseSseStream", () => {
  it("parses reasoning / content / done events emitted by the backend", async () => {
    const wire =
      `event: reasoning\ndata: {"delta": "let me think"}\n\n` +
      `event: content\ndata: {"delta": "hello"}\n\n` +
      `event: content\ndata: {"delta": " world"}\n\n` +
      `event: done\ndata: {"message_id": "abc", "status": "completed"}\n\n`;

    const events: { event: string; data: Record<string, unknown> }[] = [];
    for await (const e of parseSseStream(mkResponse(wire))) {
      events.push(e);
    }

    expect(events).toHaveLength(4);
    expect(events[0]).toEqual({ event: "reasoning", data: { delta: "let me think" } });
    expect(events[1]).toEqual({ event: "content", data: { delta: "hello" } });
    expect(events[2]).toEqual({ event: "content", data: { delta: " world" } });
    expect(events[3].event).toBe("done");
    expect(events[3].data.message_id).toBe("abc");
  });

  it("parses citation events", async () => {
    const wire =
      `event: citation\ndata: {"index": 1, "chunk_id": "c1", "document_id": "d1", "knowledge_base_id": "kb1", "snippet": "hello"}\n\n` +
      `event: done\ndata: {"message_id": "abc", "status": "completed"}\n\n`;

    const events: { event: string; data: Record<string, unknown> }[] = [];
    for await (const e of parseSseStream(mkResponse(wire))) {
      events.push(e);
    }

    expect(events).toHaveLength(2);
    expect(events[0].event).toBe("citation");
    expect(events[0].data.index).toBe(1);
    expect(events[0].data.chunk_id).toBe("c1");
  });

  it("survives chunk splits in the middle of an event", async () => {
    const wire =
      `event: content\ndata: {"delta": "abcdef"}\n\n` +
      `event: done\ndata: {"status": "completed"}\n\n`;
    const events: { event: string; data: Record<string, unknown> }[] = [];
    for await (const e of parseSseStream(mkResponse(wire, 3))) {
      events.push(e);
    }
    expect(events).toHaveLength(2);
    expect(events[0].data.delta).toBe("abcdef");
  });
});
