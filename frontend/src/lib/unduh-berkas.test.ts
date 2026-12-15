import { afterEach, describe, expect, it, vi } from "vitest";

import { ApiError, unduhBerkas } from "./api";

function pasangDom() {
  const anchor = { href: "", download: "", click: vi.fn() };
  vi.stubGlobal("document", {
    cookie: "csrftoken=token-123",
    createElement: () => anchor,
  });
  vi.spyOn(URL, "createObjectURL").mockReturnValue("blob:label");
  vi.spyOn(URL, "revokeObjectURL").mockImplementation(() => {});
  return anchor;
}

function tanggapi(body: BodyInit, status = 200, tipe = "application/json") {
  return vi.fn(
    async (_url: string, _init?: RequestInit): Promise<Response> =>
      new Response(body, { status, headers: { "Content-Type": tipe } }),
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("unduhBerkas", () => {
  it("meminta PDF dengan header yang diterima backend dan mengunduh blob", async () => {
    const anchor = pasangDom();
    const fetchMock = tanggapi("%PDF-1.4", 200, "application/pdf");
    vi.stubGlobal("fetch", fetchMock);

    await unduhBerkas("/katalog/label/", { ukuran: "40x30" }, "label.pdf");

    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe("/api/v1/katalog/label/");
    expect(init?.headers).toMatchObject({
      Accept: "application/pdf",
      "Content-Type": "application/json",
      "X-CSRFToken": "token-123",
    });
    expect(init?.body).toBe(JSON.stringify({ ukuran: "40x30" }));
    expect(anchor.href).toBe("blob:label");
    expect(anchor.download).toBe("label.pdf");
    expect(anchor.click).toHaveBeenCalled();
  });

  it("menerjemahkan galat JSON backend, bukan mem-parse sebagai PDF", async () => {
    pasangDom();
    vi.stubGlobal(
      "fetch",
      tanggapi(JSON.stringify({ varian: ["Produk tidak punya varian aktif."] }), 400),
    );

    const galat = await unduhBerkas("/katalog/label/", {}, "label.pdf").catch((e: unknown) => e);

    expect(galat).toBeInstanceOf(ApiError);
    expect((galat as ApiError).status).toBe(400);
    expect((galat as ApiError).message).toBe("Produk tidak punya varian aktif.");
  });
});
