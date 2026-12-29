"use client";

import { useEffect } from "react";

export default function Galat({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  useEffect(() => {
    console.error(error);
  }, [error]);
  return (
    <main className="wadah flex min-h-[60vh] flex-col items-center justify-center gap-3 py-16 text-center">
      <h1 className="font-serif text-[32px]">Terjadi kesalahan.</h1>
      <p className="text-[12px] text-tinta-lembut">
        Halaman ini gagal dimuat. Coba muat ulang beberapa saat lagi.
      </p>
      <button type="button" onClick={reset} className="tombol-marun mt-2">
        Coba lagi
      </button>
    </main>
  );
}
