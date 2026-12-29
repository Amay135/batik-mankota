import { expect, test, type Page } from "@playwright/test";

const PNG_1PX = Buffer.from(
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/p9sAAAAASUVORK5CYII=",
  "base64",
);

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

test("ADM-31 pengaturan: profil, operasional, dan info read-only", async ({ page }) => {
  await masukAdmin(page);
  await page
    .getByRole("navigation", { name: "Menu dashboard" })
    .getByRole("link", { name: "Pengaturan", exact: true })
    .click();
  await page.waitForURL("**/dashboard/pengaturan");

  await expect(page.getByRole("heading", { name: "Pengaturan Toko" })).toBeVisible();
  const nama = page.getByLabel("Nama toko");
  await expect(nama).toHaveValue("Batik Mankota");

  await page.getByLabel("Kota/kabupaten").fill("Klaten");
  await page.getByRole("button", { name: "Simpan pengaturan" }).click();
  await expect(page.getByText("Semua perubahan sudah tersimpan.")).toBeVisible();

  await page.reload();
  await expect(page.getByLabel("Kota/kabupaten")).toHaveValue("Klaten");

  await page.getByRole("tab", { name: "Operasional" }).click();
  await expect(page.getByLabel("Jam buka")).toHaveValue("08:00");
  await expect(page.getByLabel("Zona waktu")).toHaveValue("Asia/Jakarta");

  await page.getByRole("tab", { name: "Pengiriman" }).click();
  await expect(page.getByText("Ongkos kirim (Biteship)")).toBeVisible();
  await expect(page.getByText("JNE, JNT, SICEPAT, ANTERAJA")).toBeVisible();
  await expect(page.getByText("Rp750.000")).toBeVisible();

  await page.getByRole("tab", { name: "Pembayaran" }).click();
  await expect(page.getByText("QRIS")).toBeVisible();

  await page.getByRole("tab", { name: "Profil Toko" }).click();
  const kota = page.getByLabel("Kota/kabupaten");
  await kota.fill("Solo");
  await page.getByRole("button", { name: "Batalkan perubahan" }).click();
  await expect(kota).toHaveValue("Klaten");

  await nama.fill("");
  await page.getByRole("button", { name: "Simpan pengaturan" }).click();
  await expect(page.getByText("Nama toko wajib diisi.")).toBeVisible();
});

test("ADM-31 integrasi: pengaturan publik tampil di storefront dan fallback saat API gagal", async ({
  page,
  request,
}) => {
  await masukAdmin(page);
  await page.goto("/dashboard/pengaturan");
  await expect(page.getByLabel("Nama toko")).toHaveValue("Batik Mankota");

  await page.getByLabel("Nama toko").fill("Batik Mankota Uji");
  await page.getByLabel("Deskripsi toko").fill("Batik uji coba.");
  await page.getByLabel("Kota/kabupaten").fill("Klaten");
  await page.getByLabel("Nomor telepon").fill("0813-1111-2222");
  await page.getByLabel("Email toko").fill("toko-uji@mankota.test");
  await page.getByRole("button", { name: "Simpan pengaturan" }).click();
  await expect(page.getByText("Semua perubahan sudah tersimpan.")).toBeVisible();

  await page.goto("/koleksi");
  await expect(page.getByRole("link", { name: "Batik Mankota Uji, beranda" })).toBeVisible();
  await expect(page.getByText("Batik uji coba.")).toBeVisible();
  await expect(page.getByText(/Klaten/)).toBeVisible();
  await expect(page.getByRole("link", { name: "WhatsApp 0813-1111-2222" })).toHaveAttribute(
    "href",
    "https://wa.me/6281311112222",
  );
  await expect(page.getByRole("link", { name: "toko-uji@mankota.test" })).toHaveAttribute(
    "href",
    "mailto:toko-uji@mankota.test",
  );
  await expect(page.getByText("Senin–Sabtu, 08.00–20.00")).toBeVisible();

  // API publik gagal: storefront tetap tampil dengan fallback bawaan.
  await request.post("http://127.0.0.1:8010/__gagal-pengaturan", {
    data: { gagal: true },
  });
  await page.goto("/koleksi");
  await expect(page.getByRole("link", { name: "Mankota, beranda" })).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Temukan rupa yang Anda suka." }),
  ).toBeVisible();
});

test("ADM-31 pengaturan: loading, error/retry, unggah, ganti, dan hapus logo", async ({
  page,
}) => {
  await masukAdmin(page);

  let pertama = true;
  await page.route("**/api/v1/pengaturan/", async (route) => {
    if (!pertama) return route.continue();
    pertama = false;
    await new Promise((resolve) => setTimeout(resolve, 500));
    await route.fulfill({
      status: 500,
      contentType: "application/json",
      body: JSON.stringify({ detail: "Server sibuk." }),
    });
  });

  await page.goto("/dashboard/pengaturan");
  await expect(
    page.getByRole("status", { name: "Memuat pengaturan toko" }),
  ).toBeVisible();
  await expect(page.getByText("Server sibuk.")).toBeVisible();
  await page.getByRole("button", { name: "Coba lagi" }).click();
  await expect(page.getByLabel("Nama toko")).toHaveValue("Batik Mankota");

  const logo = page.getByLabel("Logo toko", { exact: true });
  await logo.setInputFiles({ name: "logo.png", mimeType: "image/png", buffer: PNG_1PX });
  await expect(page.getByAltText("Pratinjau logo toko")).toBeVisible();
  await page.getByRole("button", { name: "Simpan pengaturan" }).click();
  await expect(page.getByRole("button", { name: "Hapus logo" })).toBeVisible();

  // Ganti logo memakai alur yang sama; hasil tetap tersimpan setelah reload.
  await page.reload();
  await logo.setInputFiles({
    name: "logo-baru.png",
    mimeType: "image/png",
    buffer: PNG_1PX,
  });
  await page.getByRole("button", { name: "Simpan pengaturan" }).click();
  await page.reload();
  await expect(page.getByAltText("Pratinjau logo toko")).toBeVisible();
  await expect(page.getByRole("button", { name: "Hapus logo" })).toBeVisible();

  await page.getByRole("button", { name: "Hapus logo" }).click();
  await page
    .getByRole("dialog")
    .getByRole("button", { name: "Hapus logo" })
    .click();
  await expect(page.getByText("Belum ada logo")).toBeVisible();
});
