import { expect, test, type Page } from "@playwright/test";

test.beforeEach(async ({ request }) => {
  await request.post("http://127.0.0.1:8010/__reset");
});

async function masukKasir(page: Page) {
  await page.goto("/masuk");
  await page.getByLabel("Email").fill("kasir@mankota.id");
  await page.getByLabel("Kata sandi").fill("kasir12345");
  await page.getByRole("button", { name: "Masuk" }).click();
  await page.waitForURL("**/kasir");
}

test("POS memindai barcode: ditemukan, ditambahkan, tidak ditemukan, nonaktif", async ({ page }) => {
  await masukKasir(page);
  const input = page.getByLabel("Cari atau pindai barcode");

  await input.fill("1111111111");
  await input.press("Enter");
  await expect(page.getByText("PARANG-M · soga · M")).toBeVisible();
  await page.getByRole("button", { name: "Tambah", exact: true }).click();
  await expect(page.getByText("Batik Parang (PARANG-M) ditambahkan.")).toBeVisible();

  await input.fill("9999999999");
  await input.press("Enter");
  await expect(page.getByText("Barcode tidak ditemukan.")).toBeVisible();

  await input.fill("3333333333");
  await input.press("Enter");
  await expect(page.getByText("Varian tidak aktif dan tidak bisa dijual.")).toBeVisible();
});
