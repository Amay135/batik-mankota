import { ChevronDown } from "lucide-react";

export function Medan({ label, galat, children }: { label: string; galat?: string; children: React.ReactNode }) {
  return (
    <label className="block">
      <span className="label-mk">{label}</span>
      {children}
      {galat && <span role="alert" className="mt-1 block text-[10.5px] text-marun">{galat}</span>}
    </label>
  );
}

export function Pilihan({ children, ...rest }: React.SelectHTMLAttributes<HTMLSelectElement>) {
  return (
    <span className="relative block">
      <select {...rest} className="input-mk appearance-none pr-8 disabled:opacity-60">{children}</select>
      <ChevronDown size={13} className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 text-tinta-lembut" />
    </span>
  );
}
