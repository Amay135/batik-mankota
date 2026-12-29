import { describe, expect, it } from "vitest";

import { buatCsp } from "./csp";

function direktif(csp: string, nama: string): string {
  return csp.split("; ").find((d) => d.startsWith(`${nama} `)) ?? "";
}

describe("buatCsp", () => {
  it("produksi: script memakai nonce + host Midtrans tanpa unsafe-inline/eval", () => {
    const csp = buatCsp("abc123", false);
    const script = direktif(csp, "script-src");
    expect(script).toContain("'nonce-abc123'");
    expect(script).toContain("https://app.midtrans.com");
    expect(script).toContain("https://app.sandbox.midtrans.com");
    expect(script).not.toContain("unsafe-inline");
    expect(script).not.toContain("unsafe-eval");
    expect(direktif(csp, "connect-src")).not.toContain("ws:");
    expect(direktif(csp, "frame-src")).toContain("https://app.midtrans.com");
    expect(direktif(csp, "object-src")).toBe("object-src 'none'");
    expect(direktif(csp, "frame-ancestors")).toBe("frame-ancestors 'none'");
  });

  it("dev: mengizinkan eval dan websocket HMR", () => {
    const csp = buatCsp("dev-nonce", true);
    expect(direktif(csp, "script-src")).toContain("'unsafe-eval'");
    expect(direktif(csp, "connect-src")).toContain("ws:");
  });

  it("memuat origin API absolut dari NEXT_PUBLIC_API_URL bila ada", () => {
    process.env.NEXT_PUBLIC_API_URL = "https://api.mankota.test/api/v1";
    try {
      expect(direktif(buatCsp("n", false), "connect-src")).toContain("https://api.mankota.test");
      expect(direktif(buatCsp("n", false), "img-src")).toContain("https://api.mankota.test");
    } finally {
      delete process.env.NEXT_PUBLIC_API_URL;
    }
  });
});
