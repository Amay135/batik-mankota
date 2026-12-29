import type { PengaturanPublik } from "@/types/skema";

const BASE = process.env.API_INTERNAL_URL || "http://localhost:8000";

/** Ambil profil toko publik dari API; null bila gagal (storefront memakai fallback). */
export async function ambilPengaturanPublik(
  fetchImpl: typeof fetch = fetch,
): Promise<PengaturanPublik | null> {
  try {
    const res = await fetchImpl(`${BASE}/api/v1/pengaturan/publik/`, {
      headers: { Accept: "application/json" },
      cache: "no-store",
    });
    if (!res.ok) return null;
    return (await res.json()) as PengaturanPublik;
  } catch {
    return null;
  }
}
