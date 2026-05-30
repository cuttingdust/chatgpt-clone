import { describe, expect, it, vi, beforeEach, afterEach } from "vitest";
import { uploadAvatar, AVATAR_MAX_BYTES } from "./upload";

class FakeXHRUpload {
  onprogress: ((e: ProgressEvent) => void) | null = null;
}
class FakeXHR {
  upload = new FakeXHRUpload();
  onload: (() => void) | null = null;
  onerror: (() => void) | null = null;
  onabort: (() => void) | null = null;
  status = 0;
  open = vi.fn();
  setRequestHeader = vi.fn();
  abort = vi.fn();
  send = vi.fn((_body: unknown) => {
    queueMicrotask(() => {
      this.upload.onprogress?.({
        lengthComputable: true,
        loaded: 50,
        total: 100,
      } as ProgressEvent);
      this.upload.onprogress?.({
        lengthComputable: true,
        loaded: 100,
        total: 100,
      } as ProgressEvent);
      this.status = 200;
      this.onload?.();
    });
  });
}

const fetchMock = vi.fn();

beforeEach(() => {
  fetchMock.mockReset();
  (globalThis as unknown as { fetch: typeof fetch }).fetch =
    fetchMock as unknown as typeof fetch;
  (globalThis as unknown as { XMLHttpRequest: typeof XMLHttpRequest }).XMLHttpRequest =
    FakeXHR as unknown as typeof XMLHttpRequest;
});

afterEach(() => {
  vi.restoreAllMocks();
});

function ok(json: unknown) {
  return Promise.resolve({
    ok: true,
    status: 200,
    json: () => Promise.resolve(json),
  });
}

describe("uploadAvatar", () => {
  it("rejects unsupported content type before calling backend", async () => {
    const file = new File(["x"], "f.svg", { type: "image/svg+xml" });
    await expect(
      uploadAvatar({ token: "t", file }),
    ).rejects.toThrow(/不支持的文件类型/);
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("rejects oversized file before calling backend", async () => {
    const big = new File([new Uint8Array(AVATAR_MAX_BYTES + 1)], "x.png", {
      type: "image/png",
    });
    await expect(uploadAvatar({ token: "t", file: big })).rejects.toThrow(
      /超出范围/,
    );
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("runs full presign → PUT → confirm flow and returns cache-busted URL", async () => {
    fetchMock.mockImplementationOnce(() =>
      ok({
        object_key: "avatars/u/abc.png",
        upload_url: "http://minio/put",
        method: "PUT",
        expires_in: 600,
        public_url: "http://minio/file",
      }),
    );
    fetchMock.mockImplementationOnce(() =>
      ok({ avatar_url: "http://minio/file" }),
    );

    const file = new File(["x"], "abc.png", { type: "image/png" });
    const progress: number[] = [];
    const url = await uploadAvatar({
      token: "tok",
      file,
      onProgress: (l, t) => progress.push(Math.round((l / t) * 100)),
    });

    expect(url.startsWith("http://minio/file?t=")).toBe(true);
    expect(progress).toEqual([50, 100]);
    expect(fetchMock).toHaveBeenCalledTimes(2);
    // First call = presign, second = confirm
    expect(fetchMock.mock.calls[0][0]).toContain("/uploads/avatar/presign");
    expect(fetchMock.mock.calls[1][0]).toContain("/uploads/avatar/confirm");
  });

  it("propagates backend error from presign", async () => {
    fetchMock.mockImplementationOnce(() =>
      Promise.resolve({
        ok: false,
        status: 400,
        json: () => Promise.resolve({ detail: "Unsupported content_type" }),
      }),
    );
    const file = new File(["x"], "x.png", { type: "image/png" });
    await expect(uploadAvatar({ token: "t", file })).rejects.toThrow(
      /Unsupported content_type/,
    );
  });
});
