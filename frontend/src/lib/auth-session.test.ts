import { describe, expect, it, vi, beforeEach, afterEach } from "vitest";

const authState = {
  refreshToken: "mock-refresh-token" as string | null,
  accessToken: "old-access" as string | null,
  setAccessToken: vi.fn((token: string) => {
    authState.accessToken = token;
  }),
  logout: vi.fn(() => {
    authState.refreshToken = null;
    authState.accessToken = null;
  }),
};

vi.mock("@/stores/auth-store", () => ({
  useAuthStore: {
    getState: () => authState,
  },
}));

import { refreshAccessToken, looksLikeAuthExpired } from "./auth-session";

describe("looksLikeAuthExpired", () => {
  it("detects expired signature message", () => {
    expect(looksLikeAuthExpired("Invalid token: Signature has expired.")).toBe(
      true,
    );
  });

  it("detects generic invalid token", () => {
    expect(looksLikeAuthExpired("Invalid token: bad")).toBe(true);
  });
});

describe("refreshAccessToken", () => {
  const fetchMock = vi.fn();

  beforeEach(() => {
    authState.refreshToken = "mock-refresh-token";
    authState.accessToken = "old-access";
    authState.setAccessToken.mockClear();
    authState.logout.mockClear();
    fetchMock.mockReset();
    vi.stubGlobal("fetch", fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("updates store with new access token on success", async () => {
    fetchMock.mockResolvedValueOnce({
      ok: true,
      json: async () => ({ access_token: "new-access" }),
    });

    const token = await refreshAccessToken();
    expect(token).toBe("new-access");
    expect(authState.setAccessToken).toHaveBeenCalledWith("new-access");
    expect(authState.accessToken).toBe("new-access");
  });

  it("logs out when refresh fails", async () => {
    fetchMock.mockResolvedValueOnce({ ok: false, status: 401 });

    const token = await refreshAccessToken();
    expect(token).toBeNull();
    expect(authState.logout).toHaveBeenCalled();
  });

  it("deduplicates concurrent refresh calls", async () => {
    fetchMock.mockImplementation(
      () =>
        new Promise((resolve) =>
          setTimeout(
            () =>
              resolve({
                ok: true,
                json: async () => ({ access_token: "new-access" }),
              }),
            20,
          ),
        ),
    );

    const [a, b] = await Promise.all([
      refreshAccessToken(),
      refreshAccessToken(),
    ]);
    expect(a).toBe("new-access");
    expect(b).toBe("new-access");
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });
});
