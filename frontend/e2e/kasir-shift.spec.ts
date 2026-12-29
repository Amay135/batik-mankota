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

async function bukaShift(page: Page) {
  await expect(page.getByText("Belum ada shift aktif.")).toBeVisible();
  await page.getByLabel("Pemegang shift").selectOption("1");
  await page.getByRole("button", { name: "Buka shift" }).click();
  await expect(page.getByText("Shift aktif")).toBeVisible();
}

test("kasir: rekap dari backend, konfirmasi tutup, dan selisih setelah ditutup", async ({
  page,
}) => {
  await masukKasir(page);
  await bukaShift(page);

  await expect(page.getByText("Rp300.000")).toBeVisible();
  await expect(page.getByText("Rp200.000")).toBeVisible();
  await expect(page.getByText("Rp100.000")).toBeVisible();
  await expect(page.getByText("Rp750.000")).toBeVisible();

  await page.getByRole("button", { name: "Tutup shift →" }).click();
  await page.getByLabel("Uang aktual di laci (hitung fisik)").fill("740000");
  await page.getByRole("button", { name: "Tutup shift", exact: true }).click();

  const dialog = page.getByRole("alertdialog", { name: "Konfirmasi tutup shift" });
  await expect(dialog).toBeVisible();
  await expect(dialog).toContainText("Setelah ditutup, shift tidak dapat diubah");
  await page.getByRole("button", { name: "Ya, tutup shift" }).click();

  await expect(page.getByText(/Shift Dewi ditutup/)).toContainText("selisih −Rp10.000");
  await expect(page.getByText("Belum ada shift aktif.")).toBeVisible();
});

test("kasir: gagal tutup shift menampilkan error dan shift tetap aktif", async ({
  page,
}) => {
  await masukKasir(page);
  await bukaShift(page);

  await page.route("**/api/v1/kasir/shift/*/tutup/", (route) =>
    route.fulfill({
      status: 500,
      contentType: "application/json",
      body: JSON.stringify({ code: "GALAT", message: "Server sedang gangguan." }),
    }),
  );

  await page.getByRole("button", { name: "Tutup shift →" }).click();
  await page.getByLabel("Uang aktual di laci (hitung fisik)").fill("740000");
  await page.getByRole("button", { name: "Tutup shift", exact: true }).click();
  await page.getByRole("button", { name: "Ya, tutup shift" }).click();

  await expect(page.getByText("Server sedang gangguan.")).toBeVisible();
  await expect(page.getByText("Shift aktif")).toBeVisible();
});
