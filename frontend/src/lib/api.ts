// Dipakai di komponen client. Request lewat proxy Next.js (/api -> Django) agar cookie sesi same-origin.
export class ApiError extends Error {
  constructor(public status: number, public data: Record<string, unknown>) {
    super(pesanGalat(data) || `Permintaan gagal (${status})`);
  }
}

export function pesanGalat(data: unknown): string {
  if (!data || typeof data !== "object") return "";
  const d = data as Record<string, unknown>;
  if (typeof d.detail === "string") return d.detail;
  // Format galat bisnis backend: {"code", "message", "details"}.
  if (typeof d.message === "string") return d.message;
  const [first] = Object.values(d);
  if (Array.isArray(first)) return String(first[0]);
  if (typeof first === "string") return first;
  return "";
}

export function galatPerField(err: unknown): Record<string, string> {
  if (!(err instanceof ApiError)) return {};
  const out: Record<string, string> = {};
  for (const [k, v] of Object.entries(err.data)) {
    if (["detail", "non_field_errors", "code", "message", "details"].includes(k)) continue;
    out[k] = Array.isArray(v) ? String(v[0]) : String(v);
  }
  return out;
}

/** Pesan galat untuk aksi dasbor; 403 2FA memaksa verifikasi ulang. */
export function pesanAksi(err: unknown): string {
  if (err instanceof ApiError) {
    if (err.status === 403) {
      if (typeof window !== "undefined") location.href = "/verifikasi-2fa";
      return "";
    }
    return pesanGalat(err.data) || `Permintaan gagal (${err.status})`;
  }
  return "Terjadi kesalahan. Coba lagi.";
}

function baca(nama: string) {
  return document.cookie.split("; ").find((c) => c.startsWith(nama + "="))?.split("=")[1];
}

async function csrf(paksa = false) {
  let t = paksa ? undefined : baca("csrftoken");
  if (!t) {
    // Backend merotasi token di endpoint ini sehingga cookie basi ikut diperbarui.
    await fetch("/api/v1/auth/csrf/", { credentials: "same-origin" });
    t = baca("csrftoken");
  }
  return t ?? "";
}

function galatCsrf(data: unknown) {
  const detail = (data as { detail?: unknown } | null)?.detail;
  return typeof detail === "string" && /csrf/i.test(detail);
}

export async function api<T>(path: string, opts: { method?: string; body?: unknown; headers?: Record<string, string> } = {}): Promise<T> {
  const method = opts.method ?? "GET";
  // FormData mengatur Content-Type (termasuk boundary) sendiri.
  const multipart = opts.body instanceof FormData;
  const kirim = (token: string) => {
    const headers: Record<string, string> = { Accept: "application/json" };
    if (opts.body !== undefined && !multipart) headers["Content-Type"] = "application/json";
    if (method !== "GET") headers["X-CSRFToken"] = token;
    Object.assign(headers, opts.headers);
    return fetch(`/api/v1${path}`, {
      method,
      headers,
      credentials: "same-origin",
      body: opts.body === undefined ? undefined : multipart ? (opts.body as FormData) : JSON.stringify(opts.body),
    });
  };
  let res = await kirim(method !== "GET" ? await csrf() : "");
  if (method !== "GET" && res.status === 403) {
    const cek = await res.clone().json().catch(() => ({}));
    if (galatCsrf(cek)) {
      // Token basi: segarkan sekali saja, jangan pernah retry berulang.
      res = await kirim(await csrf(true));
    }
  }
  if (res.status === 204) return undefined as T;
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    if (res.status === 401 || (res.status === 403 && /credentials|authentication/i.test(String(data.detail)))) {
      if (typeof window !== "undefined" && !location.pathname.startsWith("/masuk")) {
        location.href = `/masuk?next=${encodeURIComponent(location.pathname + location.search)}`;
      }
    }
    throw new ApiError(res.status, data);
  }
  return data as T;
}

/** POST yang mengembalikan berkas biner (mis. PDF label). */
export async function unduhBerkas(path: string, body: unknown, nama: string): Promise<void> {
  const res = await fetch(`/api/v1${path}`, {
    method: "POST",
    // Tanpa Content-Type, fetch mengirim text/plain dan DRF menolak body JSON (415).
    headers: {
      Accept: "application/pdf",
      "Content-Type": "application/json",
      "X-CSRFToken": await csrf(),
    },
    credentials: "same-origin",
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    const data = await res.json().catch(() => ({}));
    throw new ApiError(res.status, data);
  }
  const url = URL.createObjectURL(await res.blob());
  const a = document.createElement("a");
  a.href = url;
  a.download = nama;
  a.click();
  URL.revokeObjectURL(url);
}
