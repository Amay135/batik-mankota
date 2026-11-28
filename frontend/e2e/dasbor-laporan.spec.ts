import { expect, test, type Page } from "@playwright/test";

test.beforeEach(async ({ request }) => {
  await request.post("http://127.0.0.1:8010/__reset");
});

async function masukAdmin(page: Page) {
  await page.goto("/masuk");
  await page.getByLabel("Email").fill("admin@mankota.id");
  await page.getByLabel("Kata sandi").fill("admin12345");
  await page.getByRole("button", { name: "Masuk" }).click();
  await page.waitForURL("**/verifikasi-2fa");
  await page.getByLabel("Kode 6 digit").fill("123456");
  await page.getByRole("button", { name: "Verifikasi" }).click();
  await page.waitForURL("**/dashboard");
}

test("ADM-17 laporan: empat tab, filter periode, grafik, dan ekspor", async ({ page }) => {
  await masukAdmin(page);
  await page.goto("/dashboard/laporan");

  await expect(page.getByRole("heading", { name: "Laporan", exact: true })).toBeVisible();
  await expect(
    page.getByRole("link", { name: "Laporan", exact: true }),
  ).toHaveAttribute("aria-current", "page");

  // Tab Penjualan: KPI dan grafik dari API, bukan angka hardcode di UI.
  await expect(
    page.locator(".panel-dasbor").filter({ hasText: "Total omzet" }),
  ).toContainText("Rp365.000");
  await expect(page.getByRole("img", { name: /Grafik omzet/ })).toBeVisible();
  await expect(page.getByRole("link", { name: "Unduh CSV" })).toHaveAttribute(
    "href",
    /\/laporan\/penjualan\/ekspor\/\?periode=30-hari/,
  );

  // Filter periode ikut dikirim ke API; periode kosong menampilkan empty state.
  await page.getByLabel("Periode", { exact: true }).selectOption("bulan-lalu");
  await expect(page.getByText(/Belum ada penjualan pada periode ini/)).toBeVisible();

  await page.getByRole("tab", { name: "Produk Terlaris" }).click();
  await expect(page.getByRole("row", { name: /PARANG-M/ })).toBeVisible();
  await expect(page.getByText("70%")).toBeVisible();
  await expect(page.getByRole("link", { name: "Unduh CSV" })).toHaveAttribute(
    "href",
    /\/laporan\/produk-terlaris\/ekspor\//,
  );

  await page.getByRole("tab", { name: "Nilai Stok" }).click();
  await expect(page.getByText("Total nilai persediaan")).toBeVisible();
  await expect(page.getByText(/belum memiliki harga modal/)).toBeVisible();
  await page.getByLabel("Cari").fill("PARANG-L");
  await expect(page.getByRole("row", { name: /PARANG-L/ })).toBeVisible();
  await expect(page.getByRole("row", { name: /PARANG-M/ })).toHaveCount(0);

  await page.getByRole("tab", { name: "Stok Menipis" }).click();
  const baris = page.getByRole("row", { name: /PARANG-L/ });
  await expect(baris).toBeVisible();
  await expect(baris).toContainText("Menipis");
  await page.getByLabel("Status").selectOption("habis");
  await expect(page.getByText("Tidak ada varian di bawah batas minimum stok.")).toBeVisible();
});
