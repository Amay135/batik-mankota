"use client";

import type { ReactNode } from "react";

import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";

export const LABEL_FILTER = "mb-1.5 block text-[11px] text-dash-text-muted";

export function KartuKpi({
  label,
  nilai,
  catatan,
}: {
  label: string;
  nilai: string;
  catatan?: ReactNode;
}) {
  return (
    <div className="panel-dasbor">
      <p className="text-[11px] uppercase tracking-wide text-dash-text-muted">{label}</p>
      <p className="mt-1 break-words font-serif text-[22px] leading-tight">{nilai}</p>
      {catatan && <p className="mt-1 text-[11px] text-dash-text-muted">{catatan}</p>}
    </div>
  );
}

function urlFormat(href: string, format: string): string {
  const [path, query = ""] = href.split("?");
  const params = new URLSearchParams(query);
  params.set("format", format);
  return `${path}?${params.toString()}`;
}

/** Unduh CSV/Excel/PDF memakai sesi cookie yang sama; backend memvalidasi role + 2FA. */
export function TombolUnduh({ href }: { href: string }) {
  return (
    <span className="inline-flex flex-wrap gap-1.5">
      <a
        href={href}
        download
        className="tombol-sekunder h-8 px-2.5 text-[11.5px]"
      >
        Unduh CSV
      </a>
      <a
        href={urlFormat(href, "xlsx")}
        download
        className="tombol-sekunder h-8 px-2.5 text-[11.5px]"
      >
        Unduh Excel
      </a>
      <a
        href={urlFormat(href, "pdf")}
        download
        className="tombol-sekunder h-8 px-2.5 text-[11.5px]"
      >
        Unduh PDF
      </a>
    </span>
  );
}

export function GalatUlang({ pesan, onUlang }: { pesan: string; onUlang: () => void }) {
  return (
    <div className="space-y-2 py-2">
      <p role="alert" className="galat-dasbor">
        {pesan}
      </p>
      <Button type="button" variant="outline" size="sm" onClick={onUlang}>
        Coba lagi
      </Button>
    </div>
  );
}

export function MemuatTabel({ label }: { label: string }) {
  return (
    <div role="status" aria-label={label} className="space-y-2">
      {Array.from({ length: 5 }, (_, i) => (
        <Skeleton key={i} className="h-9 w-full" />
      ))}
    </div>
  );
}
