import type { MetadataRoute } from "next";

export default function robots(): MetadataRoute.Robots {
  return {
    rules: {
      userAgent: "*",
      allow: ["/", "/koleksi", "/produk/"],
      disallow: [
        "/dashboard",
        "/kasir",
        "/checkout",
        "/keranjang",
        "/pesanan",
        "/profil",
        "/masuk",
        "/daftar",
        "/verifikasi-2fa",
        "/q/",
      ],
    },
  };
}
