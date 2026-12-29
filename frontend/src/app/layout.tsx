import type { Metadata } from "next";
import { headers } from "next/headers";

import "./globals.css";

const SITUS = process.env.NEXT_PUBLIC_SITE_URL;

export const metadata: Metadata = {
  metadataBase: SITUS ? new URL(SITUS) : undefined,
  title: { default: "Mankota — Batik Warisan Nusantara", template: "%s | Mankota" },
  description: "Batik autentik karya perajin Laweyan, Surakarta. Koleksi batik tulis, cap, dan kombinasi.",
};

export default async function RootLayout({ children }: { children: React.ReactNode }) {
  // Nonce CSP dibuat middleware per request; render dinamis agar script Next memakai nonce.
  await headers();
  return (
    <html lang="id">
      <body>{children}</body>
    </html>
  );
}
