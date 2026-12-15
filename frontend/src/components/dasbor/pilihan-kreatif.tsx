"use client";

import { useId } from "react";

import { Input } from "@/components/ui/input";

export type OpsiKreatif = { nilai: string; label: string };

type Props = {
  id?: string;
  opsi: OpsiKreatif[];
  nilai: string;
  onUbah: (teks: string) => void;
  required?: boolean;
  placeholder?: string;
  disabled?: boolean;
};

/** Input teks bebas dengan saran autocomplete; nilai ketikan langsung dianggap valid. */
export function PilihanKreatif({
  id,
  opsi,
  nilai,
  onUbah,
  required,
  placeholder,
  disabled,
}: Props) {
  const autoId = useId();
  const inputId = id ?? autoId;
  return (
    <div>
      <Input
        id={inputId}
        list={`${inputId}-opsi`}
        value={nilai}
        onChange={(e) => onUbah(e.target.value)}
        placeholder={placeholder}
        required={required}
        disabled={disabled}
        autoComplete="off"
      />
      <datalist id={`${inputId}-opsi`}>
        {opsi.map((o) => (
          <option key={o.nilai} value={o.label} />
        ))}
      </datalist>
    </div>
  );
}
