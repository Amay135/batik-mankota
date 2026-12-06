import { describe, expect, it } from "vitest";

import { bukaSnap } from "./midtrans";

describe("bukaSnap", () => {
  it("menolak sumber script selain host Midtrans", async () => {
    const dasar = { snap_token: "t", client_key: "k" };
    await expect(bukaSnap({ ...dasar, snap_js_url: "https://evil.example/snap.js" })).rejects.toThrow();
    await expect(bukaSnap({ ...dasar, snap_js_url: "http://app.midtrans.com/snap/snap.js" })).rejects.toThrow();
  });
});
