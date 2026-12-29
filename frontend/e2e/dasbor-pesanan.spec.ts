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

test("ADM-33 pesanan: daftar, ringkasan, filter, pagination, empty state", async ({ page }) => {
  await masukAdmin(page);
  await page
    .getByRole("navigation", { name: "Menu dashboard" })
    .getByRole("link", { name: "Pesanan" })
    .click();
  await page.waitForURL("**/dashboard/pesanan");

  await expect(page.getByRole("heading", { name: "Pesanan", exact: true })).toBeVisible();
  await expect(page.getByText("Total pesanan")).toBeVisible();
  await expect(page.getByText("Perlu diproses")).toBeVisible();
  await expect(page.getByRole("link", { name: "MK-261024-00001" })).toBeVisible();
  await expect(page.getByRole("row", { name: /Rina Wulandari/ })).toBeVisible();

  // Pagination server: 27 pesanan (termasuk 1 kasus refund), 25 per halaman.
  await expect(page.getByText("halaman 1 dari 2")).toBeVisible();
  await page.getByRole("button", { name: "Berikutnya" }).click();
  await expect(page.getByText("halaman 2 dari 2")).toBeVisible();
  await page.getByRole("button", { name: "Sebelumnya" }).click();
  await expect(page.getByText("halaman 1 dari 2")).toBeVisible();

  // Filter status pesanan.
  await page.getByLabel("Status pesanan").selectOption("dibayar");
  await expect(page.getByRole("row", { name: /Rina Wulandari/ })).toBeVisible();
  await expect(page.getByRole("row", { name: /Budi Santoso/ })).toHaveCount(0);
  await page.getByLabel("Status pesanan").selectOption("");

  // Filter status pembayaran.
  await page.getByLabel("Status pembayaran").selectOption("menunggu");
  await expect(page.getByRole("row", { name: /Budi Santoso/ })).toBeVisible();
  await expect(page.getByRole("row", { name: /Rina Wulandari/ })).toHaveCount(0);
  await page.getByLabel("Status pembayaran").selectOption("");

  // Pencarian nama / nomor.
  await page.getByLabel("Cari nomor pesanan atau pembeli").fill("citra");
  await expect(page.getByRole("row", { name: /Citra Lestari/ })).toBeVisible();
  await expect(page.getByRole("row", { name: /Rina Wulandari/ })).toHaveCount(0);

  await page.getByLabel("Cari nomor pesanan atau pembeli").fill("tidak-ada");
  await expect(page.getByText("Tidak ada pesanan yang cocok dengan pencarian.")).toBeVisible();
});

test("ADM-33 pesanan: detail, proses, buat pengiriman, riwayat status", async ({ page }) => {
  await masukAdmin(page);

  await page.goto("/dashboard/pesanan/MK-261024-00001");
  await expect(page.getByRole("heading", { name: "MK-261024-00001" })).toBeVisible();
  await expect(page.getByText("Informasi pembeli")).toBeVisible();
  await expect(page.getByText("Riwayat status")).toBeVisible();
  await expect(page.getByRole("row", { name: /Batik Parang/ })).toBeVisible();
  await expect(page.getByText("Rp375.000").first()).toBeVisible();

  // Pesanan dibayar: tombol proses & buat pengiriman tersedia.
  await page.getByRole("button", { name: "Proses pesanan" }).click();
  const dialogProses = page.getByRole("dialog");
  await expect(dialogProses.getByRole("heading", { name: "Proses pesanan" })).toBeVisible();
  await dialogProses.getByRole("button", { name: "Proses pesanan" }).click();
  await expect(page.getByText("Pesanan diproses.")).toBeVisible();
  await expect(page.getByText("Sedang diproses").first()).toBeVisible();
  await expect(page.getByRole("button", { name: "Proses pesanan" })).toHaveCount(0);
  await expect(page.getByText("Pesanan diproses", { exact: true })).toBeVisible();

  // Buat pengiriman Biteship lewat dialog konfirmasi.
  await page.getByRole("button", { name: "Buat pengiriman" }).click();
  const dialogKirim = page.getByRole("dialog");
  await expect(dialogKirim.getByRole("heading", { name: "Buat pengiriman Biteship" })).toBeVisible();
  await dialogKirim.getByRole("button", { name: "Buat pengiriman" }).click();
  await expect(page.getByText("Pengiriman dibuat.")).toBeVisible();
  await expect(page.getByText("RESI123")).toBeVisible();
  await expect(page.getByText("Dalam pengiriman").first()).toBeVisible();
  await expect(page.getByRole("link", { name: "Buka halaman pelacakan" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Buat pengiriman" })).toHaveCount(0);

  // Pesanan belum dibayar: tidak ada tombol tindakan.
  await page.goto("/dashboard/pesanan/MK-261023-00002");
  await expect(page.getByRole("heading", { name: "MK-261023-00002" })).toBeVisible();
  await expect(page.getByText("Belum ada pengiriman untuk pesanan ini.")).toBeVisible();
  await expect(page.getByRole("button", { name: "Proses pesanan" })).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Buat pengiriman" })).toHaveCount(0);
});

test("ADM-33 pesanan: refund manual difilter dan ditandai selesai", async ({ page }) => {
  await masukAdmin(page);
  await page.goto("/dashboard/pesanan");

  await page.getByLabel("Status refund").selectOption("perlu");
  await expect(page.getByRole("row", { name: /Dewi Refund/ })).toBeVisible();
  await expect(page.getByText("Perlu refund manual")).toBeVisible();

  await page.getByRole("link", { name: "MK-261019-00027" }).click();
  await expect(page.getByRole("heading", { name: "MK-261019-00027" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Refund manual" })).toBeVisible();
  await expect(page.getByText("trx-refund-1")).toBeVisible();

  await page
    .getByLabel("Catatan / referensi refund (opsional)")
    .fill("Refund TRX-1");
  await page.getByRole("button", { name: "Tandai refund selesai" }).click();
  const dialog = page.getByRole("dialog");
  await expect(
    dialog.getByRole("heading", { name: "Tandai refund manual selesai" }),
  ).toBeVisible();
  await dialog.getByRole("button", { name: "Tandai selesai" }).click();

  await expect(page.getByText("Refund manual ditandai selesai.")).toBeVisible();
  await expect(page.getByText("Refund manual selesai").first()).toBeVisible();
  await expect(page.getByText("Refund TRX-1").first()).toBeVisible();
});
