import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

import { describe, expect, it } from "vitest";

const sumber = readFileSync(
  fileURLToPath(new URL("./footer-situs.tsx", import.meta.url)),
  "utf8",
);

describe("FooterSitus responsif", () => {
  it("grid footer bertumpuk di mobile dan 4 kolom hanya di layar lg", () => {
    expect(sumber).toContain("grid-cols-1");
    expect(sumber).toContain("sm:grid-cols-2");
    expect(sumber).toContain("lg:grid-cols-[1.6fr_1fr_1fr_1fr]");
    // Grid 4 kolom tetap tanpa breakpoint menyebabkan overflow horizontal di 390px.
    expect(sumber).not.toMatch(/className="grid grid-cols-\[1\.6fr_1fr_1fr_1fr\]/);
  });
});
