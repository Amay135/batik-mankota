import { expect, test } from "@playwright/test";

test.beforeEach(async ({ request }) => {
  await request.post("http://127.0.0.1:8010/__reset");
});

test("pengunjung: beranda redirect ke koleksi, daftar produk tampil tanpa login", async ({ page }) => {
  const keranjang: string[] = [];
  page.on("request", (r) => {
    if (r.url().includes("/api/v1/keranjang")) keranjang.push(r.url());
  });

  await page.goto("/");
  await page.waitForURL("**/koleksi");
  await expect(page.getByRole("heading", { name: "Temukan rupa yang Anda suka." })).toBeVisible();
  await expect(page.getByRole("link", { name: /Batik Parang/ })).toBeVisible();
  await expect(page.getByRole("link", { name: "Masuk" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Daftar" })).toBeVisible();
  await expect(page.getByRole("link", { name: /^Keranjang,/ })).toHaveCount(0);
  expect(keranjang).toEqual([]);
});

test("pengunjung: filter kategori dan pencarian katalog berfungsi", async ({ page }) => {
  await page.goto("/koleksi");
  await page.getByRole("button", { name: /Wanita/ }).click();
  await page.waitForURL((u) => u.searchParams.get("kategori") === "wanita");
  await expect(page.getByRole("link", { name: /Batik Kosong/ })).toBeVisible();
  await expect(page.getByRole("link", { name: /Batik Parang/ })).toHaveCount(0);

  await page.getByPlaceholder("Cari motif atau nama produk...").fill("parang");
  await page.waitForURL(
    (u) => u.searchParams.get("kategori") === "wanita" && u.searchParams.get("q") === "parang",
  );
  await expect(page.getByText("Belum ada yang cocok.")).toBeVisible();
});

test("pengunjung: detail produk tampil tanpa data internal dan CTA login", async ({ page }) => {
  const keranjang: string[] = [];
  page.on("request", (r) => {
    if (r.url().includes("/api/v1/keranjang")) keranjang.push(r.url());
  });

  await page.goto("/produk/batik-parang");
  await expect(page.getByRole("heading", { name: "Batik Parang" })).toBeVisible();
  await expect(page.getByText("Rp350.000")).toBeVisible();
  await expect(page.getByText("Motif")).toBeVisible();
  await expect(page.getByText("Soga").first()).toBeVisible();

  await expect(page.getByRole("button", { name: "Tambah ke Keranjang" })).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Beli Sekarang" })).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Simpan ke favorit" })).toHaveCount(0);
  await expect(page.getByText("Pilih Ukuran:")).toHaveCount(0);
  await expect(page.locator("details", { hasText: "Bahan & Detail" })).toHaveCount(0);
  await expect(page.locator("details", { hasText: "Cara Perawatan" })).toHaveCount(0);
  await expect(page.getByRole("heading", { name: "Ulasan Pelanggan" })).toHaveCount(0);
  await expect(page.getByText(/SKU/)).toHaveCount(0);
  await expect(page.getByText(/harga beli/i)).toHaveCount(0);
  expect(keranjang).toEqual([]);

  const cta = page.getByRole("link", { name: "Masuk untuk membeli" });
  await expect(cta).toBeVisible();
  const href = await cta.getAttribute("href");
  expect(new URL(href ?? "", "http://127.0.0.1:3100").searchParams.get("next")).toBe("/produk/batik-parang");
});

test("pengunjung: CTA login mengembalikan ke produk dan tombol beli muncul", async ({ page }) => {
  await page.goto("/produk/batik-parang");
  await page.getByRole("link", { name: "Masuk untuk membeli" }).click();
  await page.waitForURL("**/masuk?next=*");
  await page.getByLabel("Email").fill("user@mankota.id");
  await page.getByLabel("Kata sandi").fill("user12345");
  await page.getByRole("button", { name: "Masuk" }).click();

  await page.waitForURL("**/produk/batik-parang");
  await expect(page.getByRole("heading", { name: "Batik Parang" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Tambah ke Keranjang" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Beli Sekarang" })).toBeVisible();
  await expect(page.getByText("Pilih Ukuran:")).toBeVisible();
  await expect(page.getByText("Ulasan Pelanggan")).toBeVisible();
});

test("pengunjung: ulasan produk tetap meminta login", async ({ page }) => {
  await page.goto("/produk/batik-parang/ulasan");
  await page.waitForURL("**/masuk?next=*");
  const next = new URL(page.url()).searchParams.get("next");
  expect(next).toBe("/produk/batik-parang/ulasan");
});

test("pengunjung: QR valid mengarah ke detail produk", async ({ page }) => {
  await page.goto("/q/tok-parang-m");
  await page.waitForURL("**/produk/batik-parang");
  await expect(page.getByRole("heading", { name: "Batik Parang" })).toBeVisible();
});

test("pengunjung: QR tidak valid, varian nonaktif, dan produk nonaktif 404", async ({ page }) => {
  for (const token of ["tidak-ada", "tok-parang-xl", "tok-arsip"]) {
    const res = await page.goto(`/q/${token}`);
    expect(res?.status()).toBe(404);
    expect(page.url()).not.toContain("/masuk");
  }
});

test("pengunjung: produk tidak ditemukan menampilkan not-found", async ({ page }) => {
  const res = await page.goto("/produk/tidak-ada");
  expect(res?.status()).toBe(404);
  await expect(page.getByRole("heading", { name: "Produk tidak ditemukan." })).toBeVisible();
});

test("pengunjung: halaman checkout dan kasir tetap terlindungi", async ({ page }) => {
  await page.goto("/checkout");
  await page.waitForURL("**/masuk?next=*");
  expect(new URL(page.url()).searchParams.get("next")).toBe("/checkout");

  await page.goto("/kasir");
  await page.waitForURL("**/masuk?next=*");
  expect(new URL(page.url()).searchParams.get("next")).toBe("/kasir");
});
