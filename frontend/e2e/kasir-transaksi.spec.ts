import { expect, test, type Page } from "@playwright/test";

test.beforeEach(async ({ request }) => {
  await request.post("http://127.0.0.1:8010/__reset");
});

async function masuk(page: Page, email: string, sandi: string) {
  await page.goto("/masuk");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Kata sandi").fill(sandi);
  await page.getByRole("button", { name: "Masuk" }).click();
}

async function masukKasir(page: Page) {
  await masuk(page, "kasir@mankota.id", "kasir12345");
  await page.waitForURL("**/kasir");
}

async function bukaShift(page: Page) {
  await expect(page.getByText("Belum ada shift aktif.")).toBeVisible();
  await page.getByLabel("Pemegang shift").selectOption("1");
  await page.getByRole("button", { name: "Buka shift" }).click();
  await expect(page.getByText("Shift aktif")).toBeVisible();
}

test("POS terintegrasi backend: katalog → pelanggan → tunai → struk → riwayat → shift → laporan admin", async ({
  page,
}) => {
  await masukKasir(page);
  await bukaShift(page);

  // Katalog dari GET /kasir/produk/ (produk & varian aktif, stok tersedia).
  await expect(page.getByText("Batik Parang").first()).toBeVisible();
  await expect(page.getByText("Stok 10")).toBeVisible();

  // Tambah varian: produk dengan beberapa varian memunculkan pilihan varian.
  await page.getByRole("button", { name: "Tambah Batik Parang" }).click();
  const pilihVarian = page.getByRole("dialog", {
    name: "Pilih varian Batik Parang",
  });
  await expect(pilihVarian).toBeVisible();
  await pilihVarian.getByRole("button", { name: /Soga · M/ }).click();
  const keranjang = page.locator("aside");
  await expect(keranjang.getByText("Soga · M")).toBeVisible();
  await expect(keranjang.getByText("PARANG-M")).toBeVisible();

  // Pilih pelanggan dari CRM (opsional; pembelian tamu tetap didukung).
  await keranjang
    .getByRole("button", { name: /Pelanggan umum/ })
    .click();
  const pilihPelanggan = page.getByRole("dialog", { name: "Pilih pelanggan" });
  await pilihPelanggan
    .getByLabel("Cari nama, nomor telepon, atau email")
    .fill("Rina");
  await pilihPelanggan.getByRole("button", { name: /Rina Wulandari/ }).click();
  await expect(keranjang.getByText(/Rina Wulandari · 081286901234/)).toBeVisible();

  // Pembayaran tunai: total & kembalian dihitung server.
  await keranjang.getByRole("button", { name: "Tunai", exact: true }).click();
  await page.getByLabel("Uang diterima").fill("500000");
  await expect(keranjang.getByText("Kembalian")).toBeVisible();
  await page.getByRole("button", { name: "Bayar & Cetak Struk" }).click();

  const konfirmasi = page.getByRole("dialog", {
    name: "Konfirmasi pembayaran",
  });
  await expect(konfirmasi).toContainText("Rp350.000");
  await expect(konfirmasi).toContainText("Rp150.000");
  await expect(konfirmasi).toContainText("Rina Wulandari");
  await konfirmasi
    .getByRole("button", { name: "Konfirmasi & simpan transaksi" })
    .click();

  // Struk diambil dari GET /kasir/transaksi/{nomor}/struk/.
  const dialogStruk = page.getByRole("dialog", { name: /^Struk POS-/ });
  await expect(dialogStruk).toBeVisible();
  await expect(dialogStruk.getByText("Transaksi tersimpan")).toBeVisible();
  await expect(dialogStruk.getByText("Batik Parang")).toBeVisible();
  await expect(dialogStruk.getByText("Rp150.000")).toBeVisible();
  const nomor = (
    await dialogStruk.getAttribute("aria-label")
  )!.replace("Struk ", "");
  await dialogStruk.getByRole("button", { name: "Selesai" }).click();

  // Keranjang kosong, stok katalog berkurang dari backend (10 → 9).
  await expect(
    page.getByText("Keranjang masih kosong. Pilih produk atau pindai barcode."),
  ).toBeVisible();
  await expect(page.getByText("Stok 9")).toBeVisible();

  // Rekap shift ikut berubah: tunai 300.000 + 350.000, kas seharusnya 1.100.000.
  await expect(page.getByText("Rp1.100.000")).toBeVisible();

  // Notifikasi internal kasir dari transaksi POS (lonceng di header).
  const loncengKasir = page
    .locator("header")
    .getByRole("button", { name: /Notifikasi/ });
  await loncengKasir.click();
  const panelKasir = page.getByRole("dialog", { name: "Daftar notifikasi" });
  await expect(panelKasir).toContainText("Transaksi POS berhasil");
  await panelKasir.getByRole("button", { name: "Tandai semua dibaca" }).click();
  await expect(loncengKasir).toHaveAttribute("aria-label", "Notifikasi");
  await loncengKasir.click();

  // Riwayat transaksi dari backend: baris tampil, detail dan struk bisa dibuka.
  await page
    .getByRole("link", { name: "Riwayat transaksi", exact: true })
    .click();
  await page.waitForURL("**/kasir/riwayat");
  const baris = page.getByText(nomor, { exact: true });
  await expect(baris).toBeVisible();
  await expect(page.getByText("Rina Wulandari").first()).toBeVisible();
  await baris.click();
  await expect(page.getByText(/PARANG-M/).first()).toBeVisible();
  await page.getByRole("button", { name: "Struk" }).first().click();
  const strukRiwayat = page.getByRole("dialog", { name: `Struk ${nomor}` });
  await expect(strukRiwayat.getByText("Rp350.000").first()).toBeVisible();
  await strukRiwayat.getByRole("button", { name: "Selesai" }).click();

  // Tutup shift.
  await page.goto("/kasir");
  await expect(page.getByText("Shift aktif")).toBeVisible();
  await page.getByRole("button", { name: "Tutup shift →" }).click();
  await page
    .getByLabel("Uang aktual di laci (hitung fisik)")
    .fill("1100000");
  await page.getByRole("button", { name: "Tutup shift", exact: true }).click();
  const dialogTutup = page.getByRole("alertdialog", {
    name: "Konfirmasi tutup shift",
  });
  await dialogTutup.getByRole("button", { name: "Ya, tutup shift" }).click();
  await expect(page.getByText(/Shift Dewi ditutup/)).toBeVisible();
  await expect(page.getByText("Belum ada shift aktif.")).toBeVisible();

  // Admin melihat transaksi POS tersebut di laporan gabungan.
  await page.getByRole("button", { name: "Keluar" }).click();
  await page.waitForURL("**/masuk**");
  await masuk(page, "admin@mankota.id", "admin12345");
  await page.waitForURL("**/verifikasi-2fa");
  await page.getByLabel("Kode 6 digit").fill("123456");
  await page.getByRole("button", { name: "Verifikasi" }).click();
  await page.waitForURL("**/dashboard");
  // Notifikasi admin: pesanan baru terlihat di lonceng dashboard.
  await page.goto("/dashboard");
  const loncengAdmin = page.getByRole("button", {
    name: /Notifikasi, 1 belum dibaca/,
  });
  await expect(loncengAdmin).toBeVisible();
  await loncengAdmin.click();
  await expect(
    page.getByRole("dialog", { name: "Daftar notifikasi" }),
  ).toContainText("Pesanan online baru");

  await page.goto("/dashboard/laporan");
  await page.getByRole("tab", { name: "POS & Online" }).click();
  await expect(page.getByRole("row", { name: new RegExp(nomor) })).toBeVisible();
  await expect(
    page.getByRole("link", { name: "Unduh Excel" }).first(),
  ).toHaveAttribute("href", /format=xlsx/);
  await expect(
    page.getByRole("link", { name: "Unduh PDF" }).first(),
  ).toHaveAttribute("href", /format=pdf/);
});

test("POS: klik ganda dan retry Idempotency-Key tidak membuat transaksi ganda", async ({
  page,
}) => {
  await masukKasir(page);
  await bukaShift(page);

  await page.getByRole("button", { name: "Tambah Batik Parang" }).click();
  await page
    .getByRole("dialog", { name: "Pilih varian Batik Parang" })
    .getByRole("button", { name: /Soga · L/ })
    .click();

  const keranjang = page.locator("aside");
  await keranjang.getByRole("button", { name: "QRIS", exact: true }).click();
  await page.getByRole("button", { name: "Bayar & Cetak Struk" }).click();
  const konfirmasi = page.getByRole("dialog", { name: "Konfirmasi pembayaran" });
  await expect(konfirmasi).toContainText("belum tersedia untuk POS");

  // Percobaan pertama gagal di server; kunci idempotensi dipertahankan untuk retry.
  const kunciTerkirim: string[] = [];
  let panggilan = 0;
  await page.route("**/api/v1/kasir/transaksi/", async (route) => {
    const req = route.request();
    if (req.method() !== "POST") {
      await route.continue();
      return;
    }
    kunciTerkirim.push(req.headers()["idempotency-key"] ?? "");
    panggilan += 1;
    if (panggilan === 1) {
      await route.fulfill({
        status: 500,
        contentType: "application/json",
        body: JSON.stringify({
          code: "GALAT",
          message: "Server sedang gangguan.",
        }),
      });
      return;
    }
    await route.continue();
  });

  // Klik ganda pada tombol konfirmasi: hanya satu permintaan terkirim.
  await page.evaluate(() => {
    const tombol = Array.from(document.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("Konfirmasi & simpan transaksi"),
    );
    tombol?.click();
    tombol?.click();
  });
  await expect(konfirmasi).toContainText("Server sedang gangguan.");
  await expect.poll(() => kunciTerkirim.length).toBe(1);

  // Retry payload sama memakai Idempotency-Key yang sama dan berhasil.
  await konfirmasi
    .getByRole("button", { name: "Konfirmasi & simpan transaksi" })
    .click();
  const dialogStruk = page.getByRole("dialog", { name: /^Struk POS-/ });
  await expect(dialogStruk).toBeVisible();
  expect(kunciTerkirim).toHaveLength(2);
  expect(kunciTerkirim[0]).toBe(kunciTerkirim[1]);
  expect(kunciTerkirim[0].length).toBeGreaterThan(8);
  await dialogStruk.getByRole("button", { name: "Selesai" }).click();

  await page.goto("/kasir/riwayat");
  await expect(page.getByText(/Jumlah transaksi/)).toContainText("1");
  await expect(page.locator("main")).toContainText("QRIS");
});

test("POS: stok tidak cukup ditolak backend dengan pesan jelas, keranjang tetap", async ({
  page,
}) => {
  await masukKasir(page);
  await bukaShift(page);

  // Varian PARANG-L hanya tersedia 2; server menolak bila minta 3.
  await page.getByRole("button", { name: "Tambah Batik Parang" }).click();
  const pilihVarian = page.getByRole("dialog", {
    name: "Pilih varian Batik Parang",
  });
  await pilihVarian.getByRole("button", { name: /Soga · L/ }).click();
  await page.getByRole("button", { name: "Tambah Batik Parang" }).click();
  await pilihVarian.getByRole("button", { name: /Soga · L/ }).click();
  const keranjang = page.locator("aside");
  // Tombol tambah jumlah terkunci saat qty = stok.
  await expect(
    keranjang.getByRole("button", { name: "Tambah jumlah Batik Parang" }),
  ).toBeDisabled();
  await expect(keranjang.getByText("Maks. stok")).toBeVisible();

  // Server menolak stok kurang (mis. stok berubah setelah katalog dimuat).
  await page.route("**/api/v1/kasir/transaksi/", (route) =>
    route.fulfill({
      status: 409,
      contentType: "application/json",
      body: JSON.stringify({
        code: "INSUFFICIENT_STOCK",
        message: "Stok Batik Parang (soga/L) tidak mencukupi.",
      }),
    }),
  );
  await keranjang.getByRole("button", { name: "Tunai", exact: true }).click();
  await page.getByLabel("Uang diterima").fill("800000");
  await page.getByRole("button", { name: "Bayar & Cetak Struk" }).click();
  const konfirmasi = page.getByRole("dialog", { name: "Konfirmasi pembayaran" });
  await konfirmasi
    .getByRole("button", { name: "Konfirmasi & simpan transaksi" })
    .click();
  await expect(konfirmasi).toContainText(
    "Stok Batik Parang (soga/L) tidak mencukupi.",
  );
  // Transaksi gagal: keranjang tidak dibersihkan dan struk tidak muncul.
  await expect(page.getByRole("dialog", { name: /^Struk POS-/ })).toHaveCount(0);
  await konfirmasi.getByRole("button", { name: "Batal" }).click();
  await expect(keranjang.getByText("Soga · L")).toBeVisible();
});

test("POS: tombol bayar nonaktif saat belum ada shift aktif", async ({ page }) => {
  await masukKasir(page);
  await expect(page.getByText("Belum ada shift aktif.")).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Bayar & Cetak Struk" }),
  ).toBeDisabled();
});

test("POS: tambah pelanggan baru dari kasir dan hapus item keranjang", async ({
  page,
}) => {
  await masukKasir(page);
  await bukaShift(page);

  await page.getByRole("button", { name: "Tambah Batik Parang" }).click();
  await page
    .getByRole("dialog", { name: "Pilih varian Batik Parang" })
    .getByRole("button", { name: /Soga · M/ })
    .click();
  const keranjang = page.locator("aside");
  await expect(keranjang.getByText("Soga · M")).toBeVisible();

  // Hapus item dari keranjang.
  await keranjang.getByRole("button", { name: "Hapus Batik Parang" }).click();
  await expect(
    page.getByText("Keranjang masih kosong. Pilih produk atau pindai barcode."),
  ).toBeVisible();

  // Daftarkan pelanggan baru dari layar kasir (POST /pelanggan/).
  await keranjang.getByRole("button", { name: /Pelanggan umum/ }).click();
  const dialog = page.getByRole("dialog", { name: "Pilih pelanggan" });
  await dialog.getByRole("button", { name: "+ Tambah pelanggan baru" }).click();
  await dialog.getByLabel("Nama pelanggan *").fill("Tamu Setia");
  await dialog.getByLabel("Nomor telepon").fill("0812 9999 8888");
  await dialog.getByRole("button", { name: "Simpan & pilih" }).click();
  await expect(keranjang.getByText(/Tamu Setia · 081299998888/)).toBeVisible();
});
