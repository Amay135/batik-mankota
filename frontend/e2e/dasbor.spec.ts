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

async function masukAdmin(page: Page) {
  await masuk(page, "admin@mankota.id", "admin12345");
  await page.waitForURL("**/verifikasi-2fa");
  await page.getByLabel("Kode 6 digit").fill("123456");
  await page.getByRole("button", { name: "Verifikasi" }).click();
  await page.waitForURL("**/dashboard");
}

test("admin: login, TOTP, dashboard overview, menu admin, kelola akun", async ({ page }) => {
  await masukAdmin(page);

  await expect(page.getByRole("heading", { name: "Dashboard", exact: true })).toBeVisible();
  await expect(page.getByText(/Selamat datang, Admin Utama/)).toBeVisible();

  // KPI berasal dari endpoint ringkasan (mock e2e), bukan angka dummy.
  await expect(
    page.locator(".panel-dasbor").filter({ hasText: "Penjualan hari ini" }),
  ).toContainText("Rp0");
  await expect(
    page.locator(".panel-dasbor").filter({ hasText: "Varian stok menipis" }),
  ).toContainText("1");
  await expect(page.getByText("Aktivitas admin terbaru")).toBeVisible();

  // Menu admin sesuai ADMIN_MENU: termasuk Pesanan (ADM-33) yang sudah tersedia.
  await expect(page.locator("[data-menu-id]")).toHaveCount(17);
  const id = await page
    .locator("[data-menu-id]")
    .evaluateAll((els) => els.map((e) => e.getAttribute("data-menu-id")));
  expect(id).toEqual([
    "ADM-33",
    "ADM-10",
    "ADM-12",
    "ADM-15",
    "ADM-16",
    "ADM-21",
    "ADM-22",
    "ADM-18",
    "ADM-24",
    "ADM-23",
    "ADM-17",
    "ADM-19",
    "ADM-19",
    "ADM-19",
    "ADM-01",
    "ADM-03",
    "ADM-31",
  ]);

  // Menu Manajemen Karyawan & Manajemen Absensi (ADM-19).
  const nav = page.getByRole("navigation", { name: "Menu dashboard" });
  await expect(nav.getByText("Manajemen Karyawan", { exact: true })).toBeVisible();
  await expect(nav.getByText("Manajemen Absensi", { exact: true })).toBeVisible();
  for (const [label, href] of [
    ["Data Karyawan", "/dashboard/karyawan"],
    ["Monitoring Absensi", "/dashboard/absensi"],
    ["Rekap Absensi", "/dashboard/rekap-absensi"],
  ] as const) {
    const link = nav.getByRole("link", { name: label, exact: true });
    await expect(link).toHaveAttribute("href", href);
    await expect(link).toHaveAttribute("data-menu-id", "ADM-19");
  }

  // Semua menu sudah punya halaman; Pesanan adalah tautan aktif, bukan placeholder "Segera".
  const tautanPesanan = nav.getByRole("link", { name: "Pesanan", exact: true });
  await expect(tautanPesanan).toBeVisible();
  await expect(tautanPesanan).toHaveAttribute("href", "/dashboard/pesanan");
  await expect(tautanPesanan).toHaveAttribute("data-menu-id", "ADM-33");
  await expect(nav.getByText("Segera")).toHaveCount(0);

  await page.goto("/dashboard/akun");
  await page.getByLabel("Nama lengkap").fill("Kasir Baru");
  await page.getByLabel("Email").fill("kasir.baru@mankota.id");
  await page.getByLabel("Kata sandi").fill("sandi12345");
  await page.getByRole("button", { name: "Tambah akun" }).click();

  const baris = page.getByRole("row", { name: /kasir\.baru@mankota\.id/ });
  await expect(baris).toBeVisible();

  await baris.getByRole("button", { name: "Ubah" }).click();
  const dialogUbah = page.locator("dialog[open]");
  await dialogUbah.getByLabel("Nama lengkap").fill("Kasir Diubah");
  await dialogUbah.getByRole("button", { name: "Simpan" }).click();
  await expect(baris).toContainText("Kasir Diubah");

  await baris.getByRole("button", { name: "Nonaktifkan" }).click();
  await page.locator("dialog[open]").getByRole("button", { name: "Nonaktifkan" }).click();
  await expect(baris.locator(".lencana").first()).toHaveText("Nonaktif");

  await baris.getByRole("button", { name: "Reset sandi" }).click();
  const dialogSandi = page.locator("dialog[open]");
  await dialogSandi.getByLabel("Kata sandi baru").fill("rahasia123");
  await dialogSandi.getByRole("button", { name: "Reset" }).click();
  await expect(page.locator("dialog[open]")).toHaveCount(0);

  await page.screenshot({ path: "e2e/screenshots/adm-01.png", fullPage: true });
});

test("menu Tahap 7 membuka halaman admin baru", async ({ page }) => {
  await masukAdmin(page);
  const nav = page.getByRole("navigation", { name: "Menu dashboard" });

  for (const label of ["Pemasok", "Pengadaan", "Keuangan", "Pengeluaran"]) {
    await nav.getByRole("link", { name: label, exact: true }).click();
    await expect(
      page.getByRole("heading", { name: label, exact: true }),
    ).toBeVisible();
  }
});

test("navigasi mobile: drawer menu, pilih Inventaris, tanpa overflow", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await masukAdmin(page);

  await page.getByRole("button", { name: "Menu" }).click();
  const drawer = page.getByRole("dialog", { name: "Navigasi dashboard" });
  await expect(drawer).toBeVisible();

  await drawer.getByRole("link", { name: "Inventaris" }).click();
  await page.waitForURL("**/dashboard/inventaris");
  await expect(drawer).toBeHidden();
  await expect(page.getByRole("tab", { name: "Stok", exact: true })).toHaveAttribute("aria-selected", "true");

  const meluber = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
  expect(meluber).toBe(false);
});

test("admin tanpa TOTP diarahkan ke setup", async ({ page }) => {
  await masuk(page, "admin2@mankota.id", "admin12345");
  await page.waitForURL("**/verifikasi-2fa");

  await page.getByRole("button", { name: "Mulai setup 2FA" }).click();
  const qr = page.locator('svg[aria-label="Kode QR setup 2FA"]');
  await expect(qr).toBeVisible();
  await expect(qr).toHaveAttribute(
    "data-otpauth-uri",
    "otpauth://totp/Mankota:admin2%40mankota.id?secret=JBSWY3DPEHPK3PXP&issuer=Mankota",
  );
  await expect(page.getByText("JBSW Y3DP EHPK 3PXP")).toBeVisible();

  await page.screenshot({ path: "e2e/screenshots/sec-01.png", fullPage: true });
});

test("kode terkunci menampilkan pesan Indonesia", async ({ page }) => {
  await masuk(page, "admin@mankota.id", "admin12345");
  await page.waitForURL("**/verifikasi-2fa");

  await page.getByLabel("Kode 6 digit").fill("000000");
  await page.getByRole("button", { name: "Verifikasi" }).click();
  await expect(page.getByText("Terlalu banyak kode salah.")).toBeVisible();
});

for (const [email, sandi, tujuan] of [
  ["kasir@mankota.id", "kasir12345", "**/kasir"],
  ["user@mankota.id", "user12345", "**/koleksi"],
] as const) {
  test(`${email} tidak bisa membuka dashboard`, async ({ page }) => {
    await masuk(page, email, sandi);
    await page.waitForURL(tujuan);
    await page.goto("/dashboard");
    await page.waitForURL("**/403");
    await expect(page.getByRole("heading", { name: "Akses ditolak" })).toBeVisible();
  });
}

test("admin tidak bisa membuka checkout pelanggan", async ({ page }) => {
  await masukAdmin(page);
  await page.goto("/checkout");
  await page.waitForURL("**/403");
});

test("audit log tampil dan bisa difilter", async ({ page }) => {
  await masukAdmin(page);
  await page.goto("/dashboard/audit");

  await expect(page.getByRole("heading", { name: "Log Audit" })).toBeVisible();
  await expect(page.getByText("60 baris · halaman 1 dari 2")).toBeVisible();

  await page.getByLabel("Aksi").selectOption("role_change");
  await expect(page.getByText("12 baris · halaman 1 dari 1")).toBeVisible();

  await page.screenshot({ path: "e2e/screenshots/adm-03.png", fullPage: true });
});

test("tombol keluar kembali ke halaman masuk", async ({ page }) => {
  await masukAdmin(page);
  await page.getByRole("button", { name: "Keluar" }).click();
  await page.waitForURL("**/masuk");
});


test("admin tidak melihat tautan keranjang", async ({ page }) => {
  await masukAdmin(page);
  await page.goto("/koleksi");
  await expect(page.getByRole("link", { name: /^Keranjang,/ })).toHaveCount(0);
});

test("admin tidak melihat tombol beli di halaman produk", async ({ page }) => {
  await masukAdmin(page);
  await page.goto("/produk/demo");
  await expect(page.getByRole("heading", { name: "Batik Demo" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Beli Sekarang" })).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Tambah ke Keranjang" })).toHaveCount(0);
});
