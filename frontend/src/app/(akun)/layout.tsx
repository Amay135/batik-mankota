import { FooterSitus } from "@/components/fitur/footer-situs";
import { HeaderSitus, PengumumanBar } from "@/components/fitur/header-situs";
import { InfoTokoProvider } from "@/components/fitur/info-toko-konteks";
import { KeranjangProvider } from "@/components/fitur/keranjang-konteks";
import { penggunaSaatIni } from "@/lib/api-server";
import { ambilPengaturanPublik } from "@/lib/pengaturan-publik";
import { infoToko } from "@/lib/situs";

// Layout marketplace dipakai katalog publik dan halaman akun; halaman akun menjaga sesinya sendiri.
export default async function LayoutAkun({ children }: { children: React.ReactNode }) {
  const [pengguna, publik] = await Promise.all([
    penggunaSaatIni(),
    ambilPengaturanPublik(),
  ]);
  const toko = infoToko(publik);

  return (
    <InfoTokoProvider toko={toko}>
      <KeranjangProvider role={pengguna?.role ?? null}>
        <PengumumanBar />
        <HeaderSitus pengguna={pengguna} />
        <main>{children}</main>
        <FooterSitus toko={toko} />
      </KeranjangProvider>
    </InfoTokoProvider>
  );
}
