import type { Metadata } from "next";
import { redirect } from "next/navigation";

import { Profil } from "@/components/fitur/profil";
import { penggunaSaatIni } from "@/lib/api-server";

export const metadata: Metadata = { title: "Profil & Alamat" };

export default async function HalamanProfil() {
  const pengguna = await penggunaSaatIni();
  if (!pengguna) redirect("/masuk");
  if (pengguna.role !== "user") redirect("/403");
  return <Profil pengguna={pengguna} />;
}
