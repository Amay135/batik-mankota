const MIDTRANS = ["https://app.midtrans.com", "https://app.sandbox.midtrans.com"];

/** Origin API eksternal bila NEXT_PUBLIC_API_URL diisi absolut (mis. kasir lintas origin). */
function originApi(): string {
  const url = process.env.NEXT_PUBLIC_API_URL;
  if (!url || !/^https?:\/\//.test(url)) return "";
  try {
    return new URL(url).origin;
  } catch {
    return "";
  }
}

export function buatCsp(nonce: string, dev = process.env.NODE_ENV !== "production"): string {
  const api = originApi();
  const apiSrc = api ? ` ${api}` : "";
  const midtrans = MIDTRANS.join(" ");
  return [
    "default-src 'self'",
    `script-src 'self' 'nonce-${nonce}' ${midtrans}${dev ? " 'unsafe-eval'" : ""}`,
    // Atribut style React (grafik, warna) dan style bawaan Snap butuh inline style.
    "style-src 'self' 'unsafe-inline'",
    `img-src 'self' data: blob:${apiSrc}`,
    "font-src 'self' data:",
    `connect-src 'self'${apiSrc} ${midtrans} https://api.midtrans.com https://api.sandbox.midtrans.com${dev ? " ws: wss:" : ""}`,
    `frame-src ${midtrans}`,
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'none'",
  ].join("; ");
}
