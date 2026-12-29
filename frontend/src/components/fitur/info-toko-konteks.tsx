"use client";

import { createContext, useContext, type ReactNode } from "react";

import { infoToko, type InfoToko } from "@/lib/situs";

const Konteks = createContext<InfoToko>(infoToko(null));

export function InfoTokoProvider({
  toko,
  children,
}: {
  toko: InfoToko;
  children: ReactNode;
}) {
  return <Konteks.Provider value={toko}>{children}</Konteks.Provider>;
}

export function useInfoToko(): InfoToko {
  return useContext(Konteks);
}
