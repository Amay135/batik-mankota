import { afterEach, describe, expect, it, vi } from "vitest";

import { ApiError, api } from "./api";

const dok = { cookie: "" };

function jawab(status: number, body: unknown) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("api() dan CSRF basi", () => {
  it("menyegarkan token sekali lalu mengulang POST saat 403 CSRF", async () => {
    dok.cookie = "csrftoken=lama";
    vi.stubGlobal("document", dok);
    const panggilan: { url: string; token: string | null }[] = [];
    const fetchPalsu = vi.fn(async (url: string, init?: RequestInit) => {
      const headers = (init?.headers ?? {}) as Record<string, string>;
      panggilan.push({ url, token: headers["X-CSRFToken"] ?? null });
      if (url === "/api/v1/auth/csrf/") {
        dok.cookie = "csrftoken=baru";
        return jawab(200, { csrf: "baru" });
      }
      if (headers["X-CSRFToken"] === "lama") {
        return jawab(403, { detail: "CSRF Failed: CSRF token incorrect." });
      }
      return jawab(200, { ok: true });
    });
    vi.stubGlobal("fetch", fetchPalsu);

    await expect(
      api("/auth/masuk/", { method: "POST", body: { email: "a@b.c" } }),
    ).resolves.toEqual({ ok: true });
    expect(panggilan.map((p) => p.url)).toEqual([
      "/api/v1/auth/masuk/",
      "/api/v1/auth/csrf/",
      "/api/v1/auth/masuk/",
    ]);
    expect(panggilan[0].token).toBe("lama");
    expect(panggilan[2].token).toBe("baru");
  });

  it("tidak mengulang tanpa batas bila token tetap ditolak", async () => {
    dok.cookie = "csrftoken=lama";
    vi.stubGlobal("document", dok);
    const fetchPalsu = vi.fn(async (url: string) => {
      if (url === "/api/v1/auth/csrf/") return jawab(200, { csrf: "baru" });
      return jawab(403, { detail: "CSRF Failed: CSRF token incorrect." });
    });
    vi.stubGlobal("fetch", fetchPalsu);

    await expect(
      api("/auth/masuk/", { method: "POST", body: {} }),
    ).rejects.toBeInstanceOf(ApiError);
    expect(fetchPalsu).toHaveBeenCalledTimes(3);
  });

  it("tidak mengulang 403 non-CSRF", async () => {
    dok.cookie = "csrftoken=valid";
    vi.stubGlobal("document", dok);
    const fetchPalsu = vi.fn(async () =>
      jawab(403, { detail: "Anda tidak memiliki izin." }),
    );
    vi.stubGlobal("fetch", fetchPalsu);

    await expect(api("/stok/", { method: "POST", body: {} })).rejects.toBeInstanceOf(
      ApiError,
    );
    expect(fetchPalsu).toHaveBeenCalledTimes(1);
  });
});
