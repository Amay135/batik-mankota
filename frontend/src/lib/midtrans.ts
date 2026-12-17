import type { Snap } from "@/types/skema";

interface HasilSnap { order_id?: string; transaction_status?: string }
interface SnapJs {
  pay: (token: string, opsi: {
    onSuccess?: (h: HasilSnap) => void;
    onPending?: (h: HasilSnap) => void;
    onError?: (h: HasilSnap) => void;
    onClose?: () => void;
  }) => void;
}
declare global { interface Window { snap?: SnapJs } }

// Hanya host Midtrans yang boleh dimuat sebagai script, apa pun isi respons API.
const HOST_SNAP = new Set(["app.midtrans.com", "app.sandbox.midtrans.com"]);

function muatSkrip(url: string, clientKey: string): Promise<void> {
  const u = new URL(url);
  if (u.protocol !== "https:" || !HOST_SNAP.has(u.host)) return Promise.reject(new Error("Sumber Snap tidak dikenal."));
  if (window.snap) return Promise.resolve();
  return new Promise((ok, gagal) => {
    const s = document.createElement("script");
    s.src = url;
    s.setAttribute("data-client-key", clientKey);
    s.onload = () => ok();
    s.onerror = () => gagal(new Error("Gagal memuat jendela pembayaran."));
    document.head.appendChild(s);
  });
}

/** Buka jendela Snap. Resolve saat jendela ditutup/selesai; status final tetap dari webhook/sinkron server. */
export async function bukaSnap(s: Snap): Promise<"sukses" | "pending" | "galat" | "ditutup"> {
  await muatSkrip(s.snap_js_url, s.client_key);
  return new Promise((selesai) => {
    window.snap!.pay(s.snap_token, {
      onSuccess: () => selesai("sukses"),
      onPending: () => selesai("pending"),
      onError: () => selesai("galat"),
      onClose: () => selesai("ditutup"),
    });
  });
}
