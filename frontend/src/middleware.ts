import { NextResponse, type NextRequest } from "next/server";

import { buatCsp } from "@/lib/csp";

const JAGA = ["/checkout", "/profil", "/pesanan", "/kasir"];

// Gerbang kasar: tanpa cookie sesi -> /masuk. Validasi sesi sebenarnya di layout/page dan API.
// Katalog (/koleksi, /produk) publik; /produk/[slug]/ulasan dijaga di halamannya sendiri.
export function middleware(req: NextRequest) {
  const { pathname } = req.nextUrl;
  if (JAGA.some((p) => pathname === p || pathname.startsWith(`${p}/`))) {
    if (!req.cookies.get("sessionid")) {
      const url = req.nextUrl.clone();
      const next = pathname + req.nextUrl.search;
      url.pathname = "/masuk";
      url.search = `?next=${encodeURIComponent(next)}`;
      return NextResponse.redirect(url);
    }
  }

  const nonce = Buffer.from(crypto.randomUUID()).toString("base64");
  const csp = buatCsp(nonce);
  const requestHeaders = new Headers(req.headers);
  requestHeaders.set("x-nonce", nonce);
  requestHeaders.set("Content-Security-Policy", csp);
  const response = NextResponse.next({ request: { headers: requestHeaders } });
  response.headers.set("Content-Security-Policy", csp);
  return response;
}

export const config = {
  matcher: ["/((?!_next/|api/|media/|favicon.ico).*)"],
};
