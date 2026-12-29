// Mock API stateful untuk Playwright. Guard dashboard berjalan di server Next,
// jadi page.route tidak bisa mencegatnya; server kecil ini yang menjawab.
import { randomUUID } from "node:crypto";
import { createServer } from "node:http";

const PORT = 8010;

let state;

function pesananAdminAwal() {
  const dasar = {
    kurir: "JNE Reguler",
    kurir_kode: "jne",
    layanan_kode: "reg",
    estimasi_kirim: "1 - 2 days",
    subtotal: 365000,
    ongkir: 10000,
    promo_ongkir: 0,
    diskon: 0,
    voucher_kode: "",
    status_gateway: "settlement",
    id_transaksi: "",
    perlu_refund: false,
    refund_selesai_pada: null,
    refund_diproses_oleh_email: "",
    refund_catatan: "",
    biteship_order_id: "",
    biteship_tracking_id: "",
    link_lacak: "",
    riwayat: [],
  };
  const item = [
    { nama: "Batik Parang", sku: "PARANG-M", motif: "parang", bentuk: "kemeja", warna: "soga", ukuran: "M", harga: 365000, jumlah: 1, subtotal: 365000 },
  ];
  const daftar = [
    {
      ...dasar,
      nomor: "MK-261024-00001",
      dibuat: "2026-10-24T03:00:00.000Z",
      nama_lengkap: "Rina Wulandari",
      total: 375000,
      status: "dibayar",
      status_label: "Sudah dibayar",
      status_bayar: "lunas",
      status_bayar_label: "Lunas",
      metode_bayar: "transfer_bank",
      metode_label: "Transfer Bank",
      status_pengiriman: "",
      status_pengiriman_label: "",
      status_kirim: "",
      resi: "",
      email: "rina@email.com",
      whatsapp: "081286901234",
      alamat: "Jl. Komang Raya No. 18",
      provinsi: "DI Yogyakarta",
      kota: "Yogyakarta",
      kecamatan: "Depok",
      kode_pos: "55281",
      bank: "bca",
      nomor_va: "1234567890",
      batas_bayar: "2026-10-25T03:00:00.000Z",
      dibayar_pada: "2026-10-24T03:05:00.000Z",
      item,
      riwayat: [
        { id: 1, status_sebelum: "", status_sebelum_label: "", status_sesudah: "menunggu_pembayaran", status_sesudah_label: "Menunggu pembayaran", status_kirim: "", status_kirim_label: "", catatan: "Pesanan dibuat", sumber: "pembeli", sumber_label: "Pembeli", aktor_email: "rina@email.com", dibuat: "2026-10-24T03:00:00.000Z" },
        { id: 2, status_sebelum: "menunggu_pembayaran", status_sebelum_label: "Menunggu pembayaran", status_sesudah: "dibayar", status_sesudah_label: "Sudah dibayar", status_kirim: "", status_kirim_label: "", catatan: "Status pembayaran diperbarui dari Midtrans", sumber: "midtrans", sumber_label: "Midtrans", aktor_email: "", dibuat: "2026-10-24T03:05:00.000Z" },
      ],
    },
    {
      ...dasar,
      nomor: "MK-261023-00002",
      dibuat: "2026-10-23T03:00:00.000Z",
      nama_lengkap: "Budi Santoso",
      kurir: "J&T Express EZ",
      kurir_kode: "jnt",
      layanan_kode: "ez",
      estimasi_kirim: "2 - 3 days",
      total: 385000,
      ongkir: 20000,
      status: "menunggu_pembayaran",
      status_label: "Menunggu pembayaran",
      status_bayar: "menunggu",
      status_bayar_label: "Menunggu pembayaran",
      metode_bayar: "",
      metode_label: "",
      status_pengiriman: "",
      status_pengiriman_label: "",
      status_kirim: "",
      resi: "",
      email: "budi@email.com",
      whatsapp: "081234567890",
      alamat: "Jl. Malioboro No. 5",
      provinsi: "DI Yogyakarta",
      kota: "Yogyakarta",
      kecamatan: "Gedongtengen",
      kode_pos: "55271",
      bank: "",
      nomor_va: "",
      batas_bayar: "2026-10-24T03:00:00.000Z",
      dibayar_pada: null,
      status_gateway: "",
      item,
      riwayat: [
        { id: 3, status_sebelum: "", status_sebelum_label: "", status_sesudah: "menunggu_pembayaran", status_sesudah_label: "Menunggu pembayaran", status_kirim: "", status_kirim_label: "", catatan: "Pesanan dibuat", sumber: "pembeli", sumber_label: "Pembeli", aktor_email: "budi@email.com", dibuat: "2026-10-23T03:00:00.000Z" },
      ],
    },
    {
      ...dasar,
      nomor: "MK-261020-00003",
      dibuat: "2026-10-20T03:00:00.000Z",
      nama_lengkap: "Citra Lestari",
      total: 375000,
      status: "selesai",
      status_label: "Selesai",
      status_bayar: "lunas",
      status_bayar_label: "Lunas",
      metode_bayar: "qris",
      metode_label: "QRIS",
      status_pengiriman: "delivered",
      status_pengiriman_label: "Paket sudah diterima",
      status_kirim: "delivered",
      resi: "RESI999",
      email: "citra@email.com",
      whatsapp: "081377788899",
      alamat: "Jl. Kaliurang KM 5",
      provinsi: "DI Yogyakarta",
      kota: "Sleman",
      kecamatan: "Depok",
      kode_pos: "55281",
      bank: "",
      nomor_va: "",
      batas_bayar: "2026-10-21T03:00:00.000Z",
      dibayar_pada: "2026-10-20T03:10:00.000Z",
      biteship_order_id: "bsid-mock-3",
      biteship_tracking_id: "trk-mock-3",
      link_lacak: "https://biteship.com/trk-mock-3",
      item,
      riwayat: [
        { id: 4, status_sebelum: "dikirim", status_sebelum_label: "Dalam pengiriman", status_sesudah: "selesai", status_sesudah_label: "Selesai", status_kirim: "delivered", status_kirim_label: "Paket sudah diterima", catatan: "Paket sudah diterima", sumber: "biteship", sumber_label: "Biteship", aktor_email: "", dibuat: "2026-10-22T03:00:00.000Z" },
      ],
    },
  ];
  daftar.push({
    ...dasar,
    nomor: "MK-261019-00027",
    dibuat: "2026-10-19T03:00:00.000Z",
    nama_lengkap: "Dewi Refund",
    total: 375000,
    status: "dibatalkan",
    status_label: "Dibatalkan",
    status_bayar: "batal",
    status_bayar_label: "Dibatalkan",
    metode_bayar: "qris",
    metode_label: "QRIS",
    status_pengiriman: "",
    status_pengiriman_label: "",
    status_kirim: "",
    resi: "",
    email: "dewi@email.com",
    whatsapp: "081200000001",
    alamat: "Jl. Contoh",
    provinsi: "DI Yogyakarta",
    kota: "Yogyakarta",
    kecamatan: "Depok",
    kode_pos: "55281",
    bank: "",
    nomor_va: "",
    batas_bayar: "2026-10-20T03:00:00.000Z",
    dibayar_pada: null,
    status_gateway: "",
    id_transaksi: "trx-refund-1",
    perlu_refund: true,
    item,
    riwayat: [
      { id: 5, status_sebelum: "dibatalkan", status_sebelum_label: "Dibatalkan", status_sesudah: "dibatalkan", status_sesudah_label: "Dibatalkan", status_kirim: "", status_kirim_label: "", catatan: "Pembayaran masuk setelah pesanan dibatalkan; perlu refund manual", sumber: "midtrans", sumber_label: "Midtrans", aktor_email: "", dibuat: "2026-10-19T04:00:00.000Z" },
    ],
  });
  // Pesanan lama tambahan agar pagination (25 per halaman) bisa diuji.
  for (let i = 4; i <= 26; i++) {
    const hari = String(20 - Math.floor((i - 4) / 2)).padStart(2, "0");
    daftar.push({
      ...dasar,
      nomor: `MK-2610${hari}-${String(i).padStart(5, "0")}`,
      dibuat: `2026-10-${hari}T02:00:00.000Z`,
      nama_lengkap: `Pembeli Lama ${i}`,
      total: 375000,
      status: "selesai",
      status_label: "Selesai",
      status_bayar: "lunas",
      status_bayar_label: "Lunas",
      metode_bayar: "qris",
      metode_label: "QRIS",
      status_pengiriman: "delivered",
      status_pengiriman_label: "Paket sudah diterima",
      status_kirim: "delivered",
      resi: `RESI${i}`,
      email: `lama${i}@email.com`,
      whatsapp: "081200000000",
      alamat: "Jl. Contoh",
      provinsi: "DI Yogyakarta",
      kota: "Yogyakarta",
      kecamatan: "Depok",
      kode_pos: "55281",
      bank: "",
      nomor_va: "",
      batas_bayar: null,
      dibayar_pada: `2026-10-${hari}T02:05:00.000Z`,
      biteship_order_id: `bsid-lama-${i}`,
      item,
      riwayat: [],
    });
  }
  return daftar;
}

function reset() {
  const aksi = ["price_change", "stock_adjust", "void_return", "role_change", "admin_login"];
  const sekarang = new Date().toISOString();
  state = {
    sesi: new Map(),
    users: [
      { id: 1, email: "admin@mankota.id", password: "admin12345", nama_lengkap: "Admin Utama", whatsapp: "", role: "admin", is_active: true, otp_enabled: true },
      { id: 2, email: "admin2@mankota.id", password: "admin12345", nama_lengkap: "Admin Baru", whatsapp: "", role: "admin", is_active: true, otp_enabled: false },
      { id: 3, email: "kasir@mankota.id", password: "kasir12345", nama_lengkap: "Kasir Satu", whatsapp: "", role: "kasir", is_active: true, otp_enabled: false },
      { id: 4, email: "user@mankota.id", password: "user12345", nama_lengkap: "Pelanggan", whatsapp: "", role: "user", is_active: true, otp_enabled: false },
    ],
    audit: Array.from({ length: 60 }, (_, i) => ({
      id: i + 1,
      actor_id: 1,
      actor_email: "admin@mankota.id",
      action: aksi[i % aksi.length],
      entity: "product",
      entity_id: String(100 + i),
      before: { harga: 100000 },
      after: { harga: 120000 },
      ip: "127.0.0.1",
      created_at: new Date(Date.UTC(2026, 9, 20, 3) + i * 3600_000).toISOString(),
    })),
    kategori: [
      { id: 1, nama: "Pria", slug: "pria", label_pendek: "Pria", urutan: 0 },
      { id: 2, nama: "Wanita", slug: "wanita", label_pendek: "Wanita", urutan: 1 },
    ],
    motif: [
      { id: 1, nama: "Parang", slug: "parang", deskripsi: "Motif parang." },
      { id: 2, nama: "Kawung", slug: "kawung", deskripsi: "" },
    ],
    atribut: [
      { id: 1, jenis: "teknik", nama: "Batik Tulis", slug: "tulis", urutan: 0, aktif: true },
      { id: 2, jenis: "teknik", nama: "Batik Cap", slug: "cap", urutan: 1, aktif: true },
      { id: 3, jenis: "teknik", nama: "Kombinasi", slug: "kombinasi", urutan: 2, aktif: true },
      { id: 4, jenis: "bentuk", nama: "Kemeja", slug: "kemeja", urutan: 0, aktif: true },
      { id: 5, jenis: "bentuk", nama: "Blus", slug: "blus", urutan: 1, aktif: true },
      { id: 6, jenis: "bentuk", nama: "Dress", slug: "dress", urutan: 2, aktif: true },
      { id: 7, jenis: "bentuk", nama: "Rok", slug: "rok", urutan: 3, aktif: true },
      { id: 8, jenis: "bentuk", nama: "Outer", slug: "outer", urutan: 4, aktif: true },
      { id: 9, jenis: "bentuk", nama: "Kain", slug: "kain", urutan: 5, aktif: true },
      { id: 10, jenis: "bentuk", nama: "Selendang", slug: "selendang", urutan: 6, aktif: true },
      { id: 11, jenis: "bentuk", nama: "Pouch", slug: "pouch", urutan: 7, aktif: true },
      { id: 12, jenis: "warna", nama: "Indigo", slug: "indigo", urutan: 0, aktif: true },
      { id: 13, jenis: "warna", nama: "Soga", slug: "soga", urutan: 1, aktif: true },
      { id: 14, jenis: "warna", nama: "Krem", slug: "krem", urutan: 2, aktif: true },
      { id: 15, jenis: "warna", nama: "Hitam", slug: "hitam", urutan: 3, aktif: true },
    ],
    produk: [
      {
        id: 1,
        nama: "Batik Parang",
        slug: "batik-parang",
        kategori: 1,
        teknik: "tulis",
        motif: "parang",
        bentuk: "kemeja",
        warna_utama: "soga",
        koleksi: "",
        perajin: "",
        deskripsi: "",
        bahan_detail: "",
        perawatan: "",
        cerita_judul: "",
        cerita_isi: "",
        harga: 350000,
        rating: "4.8",
        jumlah_ulasan: 1,
        terjual: 3,
        unggulan: true,
        aktif: true,
        dibuat: sekarang,
        varian: [
          { id: 1, produk: 1, warna: "soga", ukuran: "M", sku: "PARANG-M", harga_beli: 200000, qr_token: "tok-parang-m", barcode: "1111111111", aktif: true, stok: 8, status_stok: "Tersedia" },
          { id: 2, produk: 1, warna: "soga", ukuran: "L", sku: "PARANG-L", harga_beli: 200000, qr_token: "tok-parang-l", barcode: "2222222222", aktif: true, stok: 2, status_stok: "Tinggal sedikit" },
        ],
        foto: [],
      },
      {
        id: 2,
        nama: "Batik Kosong",
        slug: "batik-kosong",
        kategori: 2,
        teknik: "cap",
        motif: "kawung",
        bentuk: "kain",
        warna_utama: "indigo",
        koleksi: "",
        perajin: "",
        deskripsi: "",
        bahan_detail: "",
        perawatan: "",
        cerita_judul: "",
        cerita_isi: "",
        harga: 150000,
        rating: "0",
        jumlah_ulasan: 0,
        terjual: 0,
        unggulan: false,
        aktif: true,
        dibuat: sekarang,
        varian: [
          { id: 90, produk: 2, warna: "indigo", ukuran: "ALL", sku: "PARANG-XL", harga_beli: 100000, qr_token: "tok-parang-xl", barcode: "3333333333", aktif: false, stok: 0, status_stok: "Habis" },
        ],
        foto: [],
      },
      {
        id: 3,
        nama: "Batik Tanpa Varian",
        slug: "batik-tanpa-varian",
        kategori: 1,
        teknik: "tulis",
        motif: "parang",
        bentuk: "kemeja",
        warna_utama: "indigo",
        koleksi: "",
        perajin: "",
        deskripsi: "",
        bahan_detail: "",
        perawatan: "",
        cerita_judul: "",
        cerita_isi: "",
        harga: 100000,
        rating: "0",
        jumlah_ulasan: 0,
        terjual: 0,
        unggulan: false,
        aktif: true,
        dibuat: sekarang,
        varian: [],
        foto: [],
      },
      {
        id: 99,
        nama: "Batik Arsip",
        slug: "batik-arsip",
        kategori: 1,
        teknik: "cap",
        motif: "parang",
        bentuk: "kain",
        warna_utama: "soga",
        koleksi: "",
        perajin: "",
        deskripsi: "",
        bahan_detail: "",
        perawatan: "",
        cerita_judul: "",
        cerita_isi: "",
        harga: 90000,
        rating: "0",
        jumlah_ulasan: 0,
        terjual: 0,
        unggulan: false,
        aktif: false,
        dibuat: sekarang,
        varian: [
          { id: 98, produk: 99, warna: "soga", ukuran: "ALL", sku: "ARSIP-ALL", harga_beli: 50000, qr_token: "tok-arsip", barcode: "8888888888", aktif: true, stok: 4, status_stok: "Tinggal sedikit" },
        ],
        foto: [],
      },
    ],
    stok: [
      { varian: 1, sku: "PARANG-M", produk: "Batik Parang", ukuran: "M", warna: "soga", kategori: "pria", stok_fisik: 10, stok_terpesan: 2, stok_minimum: 5 },
      { varian: 2, sku: "PARANG-L", produk: "Batik Parang", ukuran: "L", warna: "soga", kategori: "pria", stok_fisik: 2, stok_terpesan: 0, stok_minimum: 5 },
    ],
    mutasi: [
      { id: 1, varian: 1, sku: "PARANG-M", tipe: "PURCHASE_IN", tipe_label: "Pembelian masuk", qty_delta: 10, ref_type: "purchase", ref_id: "1", pelaku: "admin@mankota.id", catatan: "Stok awal", dibuat: sekarang },
    ],
    ulasan: [
      { id: 1, produk: "batik-parang", nama_produk: "Batik Parang", pengguna: "user@mankota.id", nama_pengguna: "Pelanggan", rating: 5, teks: "Bahan nyaman.", tampil: true, dibuat: sekarang, diperbarui: sekarang },
      { id: 2, produk: "batik-kosong", nama_produk: "Batik Kosong", pengguna: "siti@mankota.id", nama_pengguna: "Siti Aminah", rating: 3, teks: "Warna agak pudar.", tampil: false, dibuat: sekarang, diperbarui: sekarang },
      ...Array.from({ length: 25 }, (_, i) => ({
        id: i + 3,
        produk: "batik-parang",
        nama_produk: "Batik Parang",
        pengguna: `pembeli${i + 1}@mankota.id`,
        nama_pengguna: `Pembeli ${i + 1}`,
        rating: 4,
        teks: `Ulasan tambahan ${i + 1}.`,
        tampil: true,
        dibuat: sekarang,
        diperbarui: sekarang,
      })),
    ],
    panduan: [
      { id: 1, kategori: 1, tabel: [["Ukuran", "Lingkar dada"], ["M", "100 cm"], ["L", "108 cm"]], diperbarui: sekarang },
    ],
    opname: new Map(),
    pelanggan: [
      { id: 1, nama: "Rina Wulandari", telepon: "081286901234", email: "rina@email.com", alamat: "Jl. Komang Raya No. 18", catatan: "", dibuat: "2026-09-01T03:00:00.000Z", diperbarui: "2026-09-01T03:00:00.000Z", jumlah_transaksi: 2, total_belanja: 730000, terakhir_belanja: "2026-10-20T03:00:00.000Z" },
      { id: 2, nama: "Budi Santoso", telepon: "081234567890", email: "", alamat: "", catatan: "", dibuat: "2026-10-01T03:00:00.000Z", diperbarui: "2026-10-01T03:00:00.000Z", jumlah_transaksi: 0, total_belanja: 0, terakhir_belanja: null },
    ],
    riwayat: {
      1: [
        { nomor: "MK-261020-00001", status: "selesai", status_label: "Selesai", dibuat: "2026-10-20T03:00:00.000Z", total: 365000, metode_bayar: "transfer_bank", metode_label: "Transfer Bank", produk: ["Batik Parang"], jumlah_item: 1 },
        { nomor: "MK-261018-00003", status: "dibayar", status_label: "Sudah dibayar", dibuat: "2026-10-18T03:00:00.000Z", total: 365000, metode_bayar: "qris", metode_label: "QRIS", produk: ["Batik Parang"], jumlah_item: 1 },
        { nomor: "MK-261015-00002", status: "dibatalkan", status_label: "Dibatalkan", dibuat: "2026-10-15T03:00:00.000Z", total: 730000, metode_bayar: "qris", metode_label: "QRIS", produk: ["Batik Parang", "Batik Kosong"], jumlah_item: 2 },
      ],
    },
    pesananAdmin: pesananAdminAwal(),
    pengaturan: {
      nama_toko: "Batik Mankota",
      logo_url: null,
      deskripsi: "Batik tulis dan cap dari Yogyakarta.",
      alamat: "Jl. Malioboro No. 1",
      kota: "Yogyakarta",
      provinsi: "DI Yogyakarta",
      kode_pos: "55271",
      telepon: "081234567890",
      email: "toko@mankota.id",
      jam_buka: "08:00:00",
      jam_tutup: "20:00:00",
      hari_operasional: ["senin", "selasa", "rabu", "kamis", "jumat", "sabtu"],
      pengumuman: "",
      zona_waktu: "Asia/Jakarta",
      pengiriman: {
        penyedia: "Biteship",
        kurir: ["JNE", "JNT", "SICEPAT", "ANTERAJA"],
        gratis_ongkir_min: 750000,
      },
      pembayaran: [
        { kode: "transfer_bank", label: "Transfer Bank" },
        { kode: "qris", label: "QRIS" },
        { kode: "dompet_digital", label: "Dompet Digital" },
      ],
      diperbarui: sekarang,
    },
    urut: { kategori: 3, motif: 3, produk: 4, varian: 3, foto: 1, ulasan: 1, panduan: 2, opname: 1, mutasi: 2, pelanggan: 3, shift: 1, transaksi: 1, notifikasi: 4 },
    gagalPengaturan: false,
    shifts: [],
    transaksiPos: [],
    transaksiKeys: new Map(),
    notifikasi: [
      { id: 1, user_id: 1, kind: "new_order", kind_label: "Pesanan online baru", title: "Pesanan online baru", message: "Pesanan MK-261024-00001 menunggu pembayaran.", link: "/dashboard/pesanan", is_read: false, created_at: sekarang },
      { id: 2, user_id: 3, kind: "pos_transaction", kind_label: "Transaksi POS", title: "Transaksi POS berhasil", message: "Transaksi POS tersimpan.", link: "/kasir/riwayat", is_read: true, created_at: sekarang },
      { id: 3, user_id: 4, kind: "payment_success", kind_label: "Pembayaran berhasil", title: "Pembayaran berhasil", message: "Pesanan MK-261024-00001 dibayar.", link: "/pesanan/MK-261024-00001", is_read: false, created_at: sekarang },
    ],
  };
}
reset();

function kirim(res, status, data) {
  if (data === undefined) {
    res.writeHead(status);
    res.end();
    return;
  }
  res.writeHead(status, { "content-type": "application/json" });
  res.end(JSON.stringify(data));
}

function cookie(req, nama) {
  return (req.headers.cookie ?? "")
    .split(/;\s*/)
    .find((c) => c.startsWith(nama + "="))
    ?.slice(nama.length + 1);
}

function bacaBody(req) {
  return new Promise((resolve) => {
    let data = "";
    req.on("data", (c) => (data += c));
    req.on("end", () => {
      try {
        resolve(JSON.parse(data || "{}"));
      } catch {
        resolve({});
      }
    });
  });
}

function bacaMentah(req) {
  return new Promise((resolve) => {
    let data = "";
    req.setEncoding("utf8");
    req.on("data", (c) => (data += c));
    req.on("end", () => resolve(data));
  });
}

/** Cukup untuk e2e: ambil field teks dan hitung berkas foto, tanpa simpan biner. */
function bacaMultipart(req) {
  return new Promise((resolve) => {
    const chunks = [];
    req.on("data", (c) => chunks.push(c));
    req.on("end", () => {
      const contentType = String(req.headers["content-type"] ?? "");
      const cocok = /boundary=(?:"([^"]+)"|([^;]+))/.exec(contentType);
      const boundary = cocok ? cocok[1] || cocok[2] : "";
      const bagian = Buffer.concat(chunks).toString("latin1").split(`--${boundary}`);
      const fields = {};
      let foto = 0;
      for (const b of bagian) {
        const nama = /name="([^"]+)"/.exec(b)?.[1];
        if (!nama) continue;
        if (nama === "foto") {
          foto += 1;
          continue;
        }
        if (!/filename="/.test(b)) {
          fields[nama] = (b.split("\r\n\r\n")[1] ?? "").replace(/\r\n$/, "");
        }
      }
      resolve({ fields, foto });
    });
  });
}

// PNG 1x1 untuk logo mock (bukan aset produksi).
const PNG_1PX =
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/p9sAAAAASUVORK5CYII=";

function setCookie(res, nilai) {
  res.setHeader("Set-Cookie", nilai);
}

function sesi(req) {
  return state.sesi.get(cookie(req, "sessionid")) ?? null;
}

function publik(u, s) {
  return {
    id: u.id,
    email: u.email,
    nama_lengkap: u.nama_lengkap,
    whatsapp: u.whatsapp,
    role: u.role,
    totp_enrolled: u.otp_enabled,
    totp_verified: Boolean(s?.verified),
  };
}

function adminAkun(u) {
  return {
    id: u.id,
    email: u.email,
    nama_lengkap: u.nama_lengkap,
    whatsapp: u.whatsapp,
    role: u.role,
    is_active: u.is_active,
    otp_enabled: u.otp_enabled,
  };
}

function butuhAdmin(req, res, wajib2fa = true) {
  const s = sesi(req);
  const u = s ? state.users.find((x) => x.id === s.userId) : null;
  if (!u || u.role !== "admin") {
    kirim(res, 403, { detail: "Hanya admin." });
    return null;
  }
  if (wajib2fa && !s.verified) {
    kirim(res, 403, { detail: "Verifikasi 2FA diperlukan." });
    return null;
  }
  return u;
}

function butuhKasir(req, res) {
  const s = sesi(req);
  const u = s ? state.users.find((x) => x.id === s.userId) : null;
  if (!u || (u.role !== "kasir" && u.role !== "admin")) {
    kirim(res, 403, { detail: "Hanya kasir atau admin." });
    return null;
  }
  if (u.role === "admin" && !s.verified) {
    kirim(res, 403, { detail: "Verifikasi 2FA diperlukan." });
    return null;
  }
  return u;
}

function cariVarianScan(token) {
  for (const produk of state.produk) {
    for (const varian of produk.varian) {
      if (varian.barcode === token || varian.qr_token === token || varian.sku === token) {
        return { produk, varian };
      }
    }
  }
  return null;
}

function statusStok(tersedia) {
  if (tersedia < 1) return "Habis";
  return tersedia <= 5 ? "Tinggal sedikit" : "Tersedia";
}

function kategoriProduk(p) {
  const k = state.kategori.find((x) => x.id === p.kategori);
  return { slug: k?.slug ?? "", nama: k?.nama ?? "", label_pendek: k?.label_pendek ?? "" };
}

function teknikLabel(p) {
  if (p.jenis === "non-batik") return "Non-batik";
  return { tulis: "Batik Tulis", cap: "Batik Cap", kombinasi: "Kombinasi" }[p.teknik] ?? p.teknik ?? "";
}

function kartuProduk(p) {
  const kat = kategoriProduk(p);
  const teknik =
    p.jenis === "non-batik"
      ? "Non-batik"
      : p.teknik === "kombinasi"
        ? "Kombinasi"
        : `Batik ${p.teknik}`;
  const deskripsi = p.deskripsi ?? "";
  return {
    id: p.id,
    slug: p.slug,
    nama: p.nama,
    kategori: kat,
    teknik: p.jenis === "non-batik" ? "" : p.teknik,
    teknik_label: teknikLabel(p),
    label: `${kat.label_pendek} · ${teknik}`,
    deskripsi_singkat: deskripsi.length > 120 ? `${deskripsi.slice(0, 120)}…` : deskripsi,
    harga: p.harga,
    unggulan: p.unggulan,
    motif: p.motif,
    bentuk: p.bentuk,
    warna_utama: p.warna_utama,
    foto_utama: p.foto?.[0]?.url ?? null,
  };
}

function detailTamu(p) {
  return {
    ...kartuProduk(p),
    deskripsi: p.deskripsi ?? "",
    foto: (p.foto ?? []).map((f) => ({ jenis: f.jenis ?? "depan", url: f.url ?? null })),
  };
}

function detailLengkap(p, u) {
  const daftarUlasan = state.ulasan
    .filter((x) => x.produk === p.slug && x.tampil)
    .map((x) => ({ id: x.id, nama: x.nama_pengguna, rating: x.rating, teks: x.teks, dibuat: x.dibuat }));
  const bolehAngka = Boolean(u) && u.role !== "user";
  const varianAktif = p.varian
    .filter((v) => v.aktif)
    .map((v) => {
      const tersedia = v.stok ?? 0;
      return {
        id: v.id,
        warna: v.warna,
        ukuran: v.ukuran,
        sku: v.sku,
        ...(bolehAngka ? { stok: tersedia } : { status_stok: statusStok(tersedia) }),
      };
    });
  return {
    ...kartuProduk(p),
    deskripsi: p.deskripsi ?? "",
    bahan_detail: p.bahan_detail ?? "",
    perawatan: p.perawatan ?? "",
    koleksi: p.koleksi ?? "",
    perajin: p.perajin ?? "",
    cerita_judul: p.cerita_judul ?? "",
    cerita_isi: p.cerita_isi ?? "",
    rating: p.rating ?? "0",
    jumlah_ulasan: daftarUlasan.length,
    terjual: p.terjual ?? 0,
    varian: varianAktif,
    foto: (p.foto ?? []).map((f) => ({ jenis: f.jenis ?? "depan", url: f.url ?? null })),
    tersedia: p.varian.some((v) => v.aktif && (v.stok ?? 0) > 0),
    terkait: [],
    ulasan: daftarUlasan,
  };
}

const LABEL_AKSI = {
  price_change: "Ubah harga",
  stock_adjust: "Penyesuaian stok",
  min_stock_change: "Ubah stok minimum",
  void_return: "Void/retur",
  role_change: "Ubah role",
  admin_login: "Login admin",
  otp_reset: "Reset 2FA",
  review_moderate: "Moderasi ulasan",
  size_guide_change: "Ubah panduan ukuran",
};

function stokPublik(s) {
  const tersedia = s.stok_fisik - s.stok_terpesan;
  return {
    varian: s.varian,
    sku: s.sku,
    produk: s.produk,
    ukuran: s.ukuran,
    warna: s.warna,
    stok_fisik: s.stok_fisik,
    stok_terpesan: s.stok_terpesan,
    stok_tersedia: tersedia,
    stok_minimum: s.stok_minimum,
    status_stok: statusStok(tersedia),
  };
}

function halaman(data, url, ukuran = 50) {
  const perHalaman = Math.min(
    200,
    Math.max(1, Number(url.searchParams.get("per_halaman") ?? ukuran) || ukuran),
  );
  const page = Math.max(1, Number(url.searchParams.get("page") ?? "1"));
  const mulai = (page - 1) * perHalaman;
  return {
    count: data.length,
    next: mulai + perHalaman < data.length ? `?page=${page + 1}` : null,
    previous: page > 1 ? `?page=${page - 1}` : null,
    results: data.slice(mulai, mulai + perHalaman),
  };
}

function cariVarian(id) {
  for (const p of state.produk) {
    const v = p.varian.find((x) => x.id === id);
    if (v) return { produk: p, varian: v };
  }
  return null;
}

const server = createServer(async (req, res) => {
  const url = new URL(req.url, "http://127.0.0.1");
  const path = url.pathname.replace(/\/+$/, "");
  const method = req.method ?? "GET";

  if (path === "/__reset") {
    if (method === "POST") reset();
    kirim(res, 200, { ok: true });
    return;
  }

  if (path === "/__gagal-pengaturan" && method === "POST") {
    const data = await bacaBody(req);
    state.gagalPengaturan = Boolean(data.gagal);
    kirim(res, 200, { ok: true });
    return;
  }

  if (path === "/media/toko/logo-mock.png" && method === "GET") {
    res.writeHead(200, { "content-type": "image/png" });
    res.end(Buffer.from(PNG_1PX, "base64"));
    return;
  }

  if (path === "/api/v1/auth/csrf" && method === "GET") {
    setCookie(res, "csrftoken=mock; Path=/; SameSite=Lax");
    kirim(res, 200, { csrf: "mock" });
    return;
  }

  if (path === "/api/v1/auth/masuk" && method === "POST") {
    const data = await bacaBody(req);
    const u = state.users.find((x) => x.email === String(data.email ?? "").toLowerCase());
    if (!u || u.password !== data.password) {
      kirim(res, 400, { non_field_errors: ["Email atau kata sandi salah."] });
      return;
    }
    const token = randomUUID();
    const s = { userId: u.id, verified: false };
    state.sesi.set(token, s);
    setCookie(res, `sessionid=${token}; Path=/; HttpOnly; SameSite=Lax`);
    kirim(res, 200, publik(u, s));
    return;
  }

  if (path === "/api/v1/auth/keluar" && method === "POST") {
    const token = cookie(req, "sessionid");
    if (token) state.sesi.delete(token);
    setCookie(res, "sessionid=; Path=/; Max-Age=0; HttpOnly; SameSite=Lax");
    kirim(res, 204);
    return;
  }

  if (path === "/api/v1/auth/saya" && method === "GET") {
    const s = sesi(req);
    const u = s ? state.users.find((x) => x.id === s.userId) : null;
    if (!u) {
      kirim(res, 401, { detail: "Belum masuk." });
      return;
    }
    kirim(res, 200, publik(u, s));
    return;
  }

  if (path === "/api/v1/auth/2fa/setup" && method === "POST") {
    const u = butuhAdmin(req, res, false);
    if (!u) return;
    kirim(res, 200, {
      secret: "JBSWY3DPEHPK3PXP",
      otpauth_uri: `otpauth://totp/Mankota:${encodeURIComponent(u.email)}?secret=JBSWY3DPEHPK3PXP&issuer=Mankota`,
    });
    return;
  }

  if (path === "/api/v1/auth/2fa/verify" && method === "POST") {
    const u = butuhAdmin(req, res, false);
    if (!u) return;
    const data = await bacaBody(req);
    const s = sesi(req);
    if (String(data.code) === "000000") {
      kirim(res, 429, { code: "TOTP_LOCKED", message: "Terlalu banyak kode salah. Coba lagi nanti." });
      return;
    }
    s.verified = true;
    kirim(res, 200, { otp_enabled: true });
    return;
  }

  if (path === "/api/v1/auth/akun" && method === "GET") {
    if (!butuhAdmin(req, res)) return;
    kirim(res, 200, state.users.filter((u) => u.role !== "user").map(adminAkun));
    return;
  }

  if (path === "/api/v1/auth/akun" && method === "POST") {
    if (!butuhAdmin(req, res)) return;
    const data = await bacaBody(req);
    if (state.users.some((u) => u.email === String(data.email ?? "").toLowerCase())) {
      kirim(res, 400, { email: ["Email ini sudah terdaftar."] });
      return;
    }
    const u = {
      id: Math.max(...state.users.map((x) => x.id)) + 1,
      email: String(data.email ?? "").toLowerCase(),
      password: String(data.password ?? ""),
      nama_lengkap: String(data.nama_lengkap ?? ""),
      whatsapp: String(data.whatsapp ?? ""),
      role: data.role === "admin" ? "admin" : "kasir",
      is_active: true,
      otp_enabled: false,
    };
    state.users.push(u);
    kirim(res, 201, adminAkun(u));
    return;
  }

  const detail = path.match(/^\/api\/v1\/auth\/akun\/(\d+)$/);
  if (detail && method === "PATCH") {
    if (!butuhAdmin(req, res)) return;
    const u = state.users.find((x) => x.id === Number(detail[1]));
    if (!u) {
      kirim(res, 404, { detail: "Tidak ditemukan." });
      return;
    }
    const data = await bacaBody(req);
    for (const k of ["nama_lengkap", "whatsapp", "role", "is_active"]) {
      if (k in data) u[k] = data[k];
    }
    kirim(res, 200, adminAkun(u));
    return;
  }

  const sandi = path.match(/^\/api\/v1\/auth\/akun\/(\d+)\/reset-password$/);
  if (sandi && method === "POST") {
    if (!butuhAdmin(req, res)) return;
    kirim(res, 204);
    return;
  }

  if (path === "/api/v1/audit" && method === "GET") {
    if (!butuhAdmin(req, res)) return;
    const tanggalJakarta = (iso) =>
      new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Jakarta" }).format(new Date(iso));
    const dari = url.searchParams.get("dari");
    const sampai = url.searchParams.get("sampai");
    const pelaku = url.searchParams.get("pelaku");
    const aksi = url.searchParams.get("aksi");
    let baris = state.audit;
    if (dari) baris = baris.filter((b) => tanggalJakarta(b.created_at) >= dari);
    if (sampai) baris = baris.filter((b) => tanggalJakarta(b.created_at) <= sampai);
    if (pelaku) baris = baris.filter((b) => b.actor_email.toLowerCase().includes(pelaku.toLowerCase()));
    if (aksi) baris = baris.filter((b) => b.action === aksi);

    const halaman = Math.max(1, Number(url.searchParams.get("page") ?? "1"));
    const ukuran = 50;
    const mulai = (halaman - 1) * ukuran;
    const potong = baris.slice(mulai, mulai + ukuran);
    kirim(res, 200, {
      count: baris.length,
      next: mulai + ukuran < baris.length ? `/api/v1/audit/?page=${halaman + 1}` : null,
      previous: halaman > 1 ? `/api/v1/audit/?page=${halaman - 1}` : null,
      results: potong,
    });
    return;
  }

  const produkDetail = path.match(/^\/api\/v1\/katalog\/produk\/([\w-]+)$/);
  if (produkDetail && method === "GET") {
    const slug = produkDetail[1];
    const s = sesi(req);
    const p = state.produk.find((x) => x.slug === slug);
    if (p && !p.aktif) {
      kirim(res, 404, { detail: "Tidak ditemukan." });
      return;
    }
    if (!s) {
      if (!p) {
        kirim(res, 404, { detail: "Tidak ditemukan." });
        return;
      }
      kirim(res, 200, detailTamu(p));
      return;
    }
    if (!p) {
      kirim(res, 200, {
        id: 1,
        slug,
        nama: "Batik Demo",
        kategori: { slug: "tulis", nama: "Batik Tulis", label_pendek: "Tulis" },
        teknik: "tulis",
        teknik_label: "Batik Tulis",
        label: "Baru",
        deskripsi_singkat: "Batik demo untuk pengujian.",
        harga: 350000,
        unggulan: true,
        motif: "parang",
        bentuk: "kain",
        warna_utama: "soga",
        foto_utama: null,
        deskripsi: "Batik demo untuk pengujian.",
        bahan_detail: "Katun primisima.",
        perawatan: "Cuci tangan dengan sabun lembut.",
        koleksi: "Sogan Klasik",
        perajin: "Bu Siti",
        cerita_judul: "Cerita demo",
        cerita_isi: "Cerita singkat untuk pengujian.",
        rating: "4.8",
        jumlah_ulasan: 12,
        terjual: 30,
        varian: [{ id: 1, warna: "soga", ukuran: "L", sku: "DEMO-L", stok: 5 }],
        foto: [{ jenis: "depan", url: null }],
        tersedia: true,
        terkait: [],
      });
      return;
    }
    const u = state.users.find((x) => x.id === s.userId);
    kirim(res, 200, detailLengkap(p, u));
    return;
  }

  if (path === "/api/v1/katalog/produk" && method === "GET") {
    const q = (url.searchParams.get("q") ?? "").toLowerCase();
    const kategori = url.searchParams.get("kategori") ?? "";
    const urut = url.searchParams.get("urut") ?? "populer";
    let daftar = state.produk.filter(
      (p) =>
        p.aktif &&
        (!kategori || state.kategori.find((k) => k.id === p.kategori)?.slug === kategori) &&
        (!q || p.nama.toLowerCase().includes(q) || (p.motif ?? "").includes(q) || p.deskripsi.toLowerCase().includes(q)),
    );
    if (urut === "harga-terendah") daftar = [...daftar].sort((a, b) => a.harga - b.harga);
    if (urut === "harga-tertinggi") daftar = [...daftar].sort((a, b) => b.harga - a.harga);
    const perHalaman = Number(url.searchParams.get("per_halaman") ?? 6) || 6;
    const halaman = Math.max(1, Number(url.searchParams.get("page") ?? 1) || 1);
    const mulai = (halaman - 1) * perHalaman;
    const potong = daftar.slice(mulai, mulai + perHalaman);
    const harga = daftar.map((p) => p.harga);
    kirim(res, 200, {
      jumlah: daftar.length,
      halaman,
      per_halaman: perHalaman,
      total_halaman: Math.max(1, Math.ceil(daftar.length / perHalaman)),
      dari: potong.length ? mulai + 1 : 0,
      sampai: potong.length ? mulai + potong.length : 0,
      hasil: potong.map(kartuProduk),
      meta: {
        total_produk: daftar.length,
        total_perajin: new Set(daftar.map((p) => p.perajin).filter(Boolean)).size,
        harga_min: harga.length ? Math.min(...harga) : 0,
        harga_maks: harga.length ? Math.max(...harga) : 0,
      },
    });
    return;
  }

  if (path === "/api/v1/katalog/kategori" && method === "GET") {
    const aktif = state.produk.filter((p) => p.aktif);
    kirim(res, 200, {
      total: aktif.length,
      kategori: state.kategori.map((k) => ({
        slug: k.slug,
        nama: k.nama,
        label_pendek: k.label_pendek,
        jumlah: aktif.filter((p) => p.kategori === k.id).length,
      })),
    });
    return;
  }

  const qrPublik = path.match(/^\/api\/v1\/katalog\/qr\/([^/]+)$/);
  if (qrPublik && method === "GET") {
    const token = decodeURIComponent(qrPublik[1]);
    const p = state.produk.find(
      (x) => x.aktif && x.varian.some((v) => v.aktif && v.qr_token === token),
    );
    if (!p) {
      kirim(res, 404, { code: "QR_TIDAK_DITEMUKAN", message: "QR tidak ditemukan atau produk sudah tidak tersedia." });
      return;
    }
    kirim(res, 200, { slug: p.slug });
    return;
  }

  if (path === "/api/v1/keranjang" && method === "GET") {
    if (!sesi(req)) {
      kirim(res, 401, { detail: "Authentication credentials were not provided." });
      return;
    }
    kirim(res, 200, {
      item: [],
      ringkasan: { jumlah_produk: 0, jumlah_barang: 0, subtotal: 0, ongkir: 0, promo_ongkir: 0, diskon_voucher: 0, kode_voucher: "", voucher_galat: null, total: 0, gratis_ongkir_min: 0 },
    });
    return;
  }

  // ---- Fase 1: katalog admin ----

  if (path === "/api/v1/katalog/kelola/kategori" || path === "/api/v1/katalog/kelola/motif") {
    if (!butuhAdmin(req, res)) return;
    const jenis = path.endsWith("kategori") ? "kategori" : "motif";
    if (method === "GET") {
      kirim(res, 200, state[jenis]);
      return;
    }
    if (method === "POST") {
      const data = await bacaBody(req);
      if (state[jenis].some((x) => x.slug === data.slug)) {
        kirim(res, 400, { slug: ["Slug sudah dipakai."] });
        return;
      }
      const baru =
        jenis === "kategori"
          ? { id: state.urut.kategori++, nama: data.nama, slug: data.slug, label_pendek: data.label_pendek ?? "", urutan: Number(data.urutan ?? 0) }
          : { id: state.urut.motif++, nama: data.nama, slug: data.slug, deskripsi: data.deskripsi ?? "" };
      state[jenis].push(baru);
      kirim(res, 201, baru);
      return;
    }
  }

  if (path === "/api/v1/katalog/kelola/atribut") {
    if (!butuhAdmin(req, res)) return;
    if (method === "GET") {
      const jenis = url.searchParams.get("jenis");
      kirim(res, 200, jenis ? state.atribut.filter((a) => a.jenis === jenis) : state.atribut);
      return;
    }
    if (method === "POST") {
      const data = await bacaBody(req);
      const nama = String(data.nama ?? "").trim().replace(/\s+/g, " ");
      const jenis = data.jenis;
      const ada = state.atribut.find(
        (a) => a.jenis === jenis && a.nama.toLowerCase() === nama.toLowerCase(),
      );
      if (ada) {
        kirim(res, 200, ada);
        return;
      }
      const slug =
        String(data.slug ?? "").trim().toLowerCase() ||
        nama.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "");
      if (state.atribut.some((a) => a.jenis === jenis && a.slug === slug)) {
        kirim(res, 400, { slug: ["Slug ini sudah digunakan."] });
        return;
      }
      const baru = {
        id: Math.max(0, ...state.atribut.map((a) => a.id)) + 1,
        jenis,
        nama,
        slug,
        urutan: 0,
        aktif: true,
      };
      state.atribut.push(baru);
      kirim(res, 201, baru);
      return;
    }
  }

  const masterDetail = path.match(/^\/api\/v1\/katalog\/kelola\/(kategori|motif)\/(\d+)$/);
  if (masterDetail) {
    if (!butuhAdmin(req, res)) return;
    const jenis = masterDetail[1];
    const id = Number(masterDetail[2]);
    const item = state[jenis].find((x) => x.id === id);
    if (!item) {
      kirim(res, 404, { detail: "Tidak ditemukan." });
      return;
    }
    if (method === "PATCH") {
      Object.assign(item, await bacaBody(req));
      kirim(res, 200, item);
      return;
    }
    if (method === "DELETE") {
      if (jenis === "kategori" && state.produk.some((p) => p.kategori === id)) {
        kirim(res, 409, { code: "MASIH_DIPAKAI", message: "Kategori masih dipakai produk." });
        return;
      }
      if (jenis === "motif" && state.produk.some((p) => p.motif === item.slug)) {
        kirim(res, 409, { code: "MASIH_DIPAKAI", message: "Motif masih dipakai produk." });
        return;
      }
      state[jenis] = state[jenis].filter((x) => x.id !== id);
      kirim(res, 204);
      return;
    }
  }

  if (path === "/api/v1/katalog/kelola/produk") {
    if (!butuhAdmin(req, res)) return;
    if (method === "GET") {
      kirim(res, 200, state.produk);
      return;
    }
    if (method === "POST") {
      let data;
      let jumlahFoto = 0;
      if (String(req.headers["content-type"] ?? "").startsWith("multipart/form-data")) {
        const hasil = await bacaMultipart(req);
        data = hasil.fields;
        jumlahFoto = hasil.foto;
        data.kategori = Number(data.kategori);
        data.harga = Number(data.harga);
        data.unggulan = data.unggulan === "true";
        data.aktif = data.aktif === "true";
      } else {
        data = await bacaBody(req);
      }
      let daftarVarian = [];
      try {
        if (data.varian) daftarVarian = JSON.parse(data.varian);
      } catch {
        daftarVarian = [];
      }
      const produk = {
        id: state.urut.produk++,
        ...data,
        rating: "0",
        jumlah_ulasan: 0,
        terjual: 0,
        dibuat: new Date().toISOString(),
        varian: [],
        foto: [],
      };
      for (const v of daftarVarian) {
        const varianId = state.urut.varian++;
        produk.varian.push({
          id: varianId,
          produk: produk.id,
          warna: v.warna,
          ukuran: v.ukuran,
          sku: v.sku || `AUTO-${varianId}`,
          harga_beli: Number(v.harga_beli ?? 0),
          qr_token: `tok-auto-${varianId}`,
          barcode: `900000000${varianId}`,
          aktif: v.aktif ?? true,
          stok: 0,
          status_stok: "Habis",
        });
      }
      for (let i = 0; i < jumlahFoto; i += 1) {
        produk.foto.push({
          id: state.urut.foto++,
          jenis: "depan",
          alt: "",
          urutan: i,
          url: "/media/toko/logo-mock.png",
        });
      }
      state.produk.push(produk);
      kirim(res, 201, produk);
      return;
    }
  }

  const produkAdmin = path.match(/^\/api\/v1\/katalog\/kelola\/produk\/(\d+)$/);
  if (produkAdmin) {
    if (!butuhAdmin(req, res)) return;
    const produk = state.produk.find((p) => p.id === Number(produkAdmin[1]));
    if (!produk) {
      kirim(res, 404, { detail: "Tidak ditemukan." });
      return;
    }
    if (method === "PATCH") {
      Object.assign(produk, await bacaBody(req));
      kirim(res, 200, produk);
      return;
    }
  }

  const varianBaru = path.match(/^\/api\/v1\/katalog\/kelola\/produk\/(\d+)\/varian$/);
  if (varianBaru && method === "POST") {
    if (!butuhAdmin(req, res)) return;
    const produk = state.produk.find((p) => p.id === Number(varianBaru[1]));
    if (!produk) {
      kirim(res, 404, { detail: "Tidak ditemukan." });
      return;
    }
    const data = await bacaBody(req);
    if (state.produk.some((p) => p.varian.some((v) => v.sku === data.sku))) {
      kirim(res, 400, { sku: ["SKU sudah dipakai."] });
      return;
    }
    const varian = {
      id: state.urut.varian++,
      produk: produk.id,
      warna: data.warna,
      ukuran: data.ukuran,
      sku: data.sku,
      harga_beli: Number(data.harga_beli ?? 0),
      qr_token: `tok-${data.sku}`,
      barcode: `100000000${state.urut.varian}`,
      aktif: data.aktif ?? true,
      stok: 0,
      status_stok: "Habis",
    };
    produk.varian.push(varian);
    state.stok.push({
      varian: varian.id,
      sku: varian.sku,
      produk: produk.nama,
      ukuran: varian.ukuran,
      warna: varian.warna,
      kategori: state.kategori.find((k) => k.id === produk.kategori)?.slug ?? "",
      stok_fisik: 0,
      stok_terpesan: 0,
      stok_minimum: 0,
    });
    kirim(res, 201, varian);
    return;
  }

  const varianAdmin = path.match(/^\/api\/v1\/katalog\/kelola\/varian\/(\d+)$/);
  if (varianAdmin && method === "PATCH") {
    if (!butuhAdmin(req, res)) return;
    const found = cariVarian(Number(varianAdmin[1]));
    if (!found) {
      kirim(res, 404, { detail: "Tidak ditemukan." });
      return;
    }
    const data = await bacaBody(req);
    if (
      data.sku &&
      state.produk.some((p) => p.varian.some((v) => v.sku === data.sku && v.id !== found.varian.id))
    ) {
      kirim(res, 400, { sku: ["SKU sudah dipakai."] });
      return;
    }
    Object.assign(found.varian, data);
    const stok = state.stok.find((s) => s.varian === found.varian.id);
    if (stok) Object.assign(stok, { sku: found.varian.sku, ukuran: found.varian.ukuran, warna: found.varian.warna });
    kirim(res, 200, found.varian);
    return;
  }

  const fotoBaru = path.match(/^\/api\/v1\/katalog\/kelola\/produk\/(\d+)\/foto$/);
  if (fotoBaru && method === "POST") {
    if (!butuhAdmin(req, res)) return;
    const produk = state.produk.find((p) => p.id === Number(fotoBaru[1]));
    if (!produk) {
      kirim(res, 404, { detail: "Tidak ditemukan." });
      return;
    }
    // Multipart tidak diurai; cukup kembalikan foto dengan URL gambar mock.
    const foto = {
      id: state.urut.foto++,
      jenis: "depan",
      alt: "",
      urutan: produk.foto.length,
      url: "/api/v1/katalog/varian/1/qr/",
    };
    produk.foto.push(foto);
    kirim(res, 201, foto);
    return;
  }

  const fotoHapus = path.match(/^\/api\/v1\/katalog\/kelola\/foto\/(\d+)$/);
  if (fotoHapus && method === "PATCH") {
    if (!butuhAdmin(req, res)) return;
    const data = await bacaBody(req);
    for (const p of state.produk) {
      const foto = p.foto.find((f) => f.id === Number(fotoHapus[1]));
      if (!foto) continue;
      if (data.utama === true) {
        for (const lain of p.foto) if (lain.id !== foto.id) lain.urutan += 1;
        foto.urutan = 0;
        p.foto.sort((a, b) => a.urutan - b.urutan || a.id - b.id);
      }
      if (data.alt !== undefined) foto.alt = data.alt;
      kirim(res, 200, foto);
      return;
    }
    kirim(res, 404, { detail: "Tidak ditemukan." });
    return;
  }
  if (fotoHapus && method === "DELETE") {
    if (!butuhAdmin(req, res)) return;
    for (const p of state.produk) p.foto = p.foto.filter((f) => f.id !== Number(fotoHapus[1]));
    kirim(res, 204);
    return;
  }

  if (path === "/api/v1/katalog/kelola/ulasan" && method === "GET") {
    if (!butuhAdmin(req, res)) return;
    const q = (url.searchParams.get("q") ?? "").trim().toLowerCase();
    const produk = url.searchParams.get("produk");
    const rating = url.searchParams.get("rating");
    const tampil = url.searchParams.get("tampil");
    const data = state.ulasan.filter(
      (u) =>
        (!q ||
          [u.nama_pengguna, u.pengguna, u.teks, u.nama_produk].some((v) =>
            String(v ?? "").toLowerCase().includes(q),
          )) &&
        (!produk || u.produk === produk) &&
        (!rating || String(u.rating) === rating) &&
        (!tampil || String(u.tampil) === tampil),
    );
    kirim(res, 200, halaman(data, url, 25));
    return;
  }

  const ulasanAdmin = path.match(/^\/api\/v1\/katalog\/kelola\/ulasan\/(\d+)$/);
  if (ulasanAdmin && method === "PATCH") {
    if (!butuhAdmin(req, res)) return;
    const ulasan = state.ulasan.find((u) => u.id === Number(ulasanAdmin[1]));
    if (!ulasan) {
      kirim(res, 404, { detail: "Tidak ditemukan." });
      return;
    }
    const tampilLama = ulasan.tampil;
    Object.assign(ulasan, await bacaBody(req), { diperbarui: new Date().toISOString() });
    if (ulasan.tampil !== tampilLama) {
      const produk = state.produk.find((p) => p.slug === ulasan.produk);
      if (produk) {
        const tampil = state.ulasan.filter((u) => u.produk === ulasan.produk && u.tampil);
        produk.jumlah_ulasan = tampil.length;
        const rata = tampil.length
          ? tampil.reduce((n, u) => n + u.rating, 0) / tampil.length
          : 0;
        produk.rating = (Math.round(rata * 10) / 10).toFixed(1);
      }
    }
    kirim(res, 200, ulasan);
    return;
  }

  if (path === "/api/v1/katalog/kelola/panduan-ukuran") {
    if (!butuhAdmin(req, res)) return;
    if (method === "GET") {
      kirim(res, 200, state.panduan);
      return;
    }
    if (method === "POST") {
      const data = await bacaBody(req);
      if (state.panduan.some((p) => p.kategori === Number(data.kategori))) {
        kirim(res, 400, { kategori: ["Panduan kategori ini sudah ada."] });
        return;
      }
      const baru = {
        id: state.urut.panduan++,
        kategori: Number(data.kategori),
        tabel: data.tabel,
        diperbarui: new Date().toISOString(),
      };
      state.panduan.push(baru);
      kirim(res, 201, baru);
      return;
    }
  }

  const panduanAdmin = path.match(/^\/api\/v1\/katalog\/kelola\/panduan-ukuran\/(\d+)$/);
  if (panduanAdmin) {
    if (!butuhAdmin(req, res)) return;
    const item = state.panduan.find((p) => p.id === Number(panduanAdmin[1]));
    if (!item) {
      kirim(res, 404, { detail: "Tidak ditemukan." });
      return;
    }
    if (method === "PATCH") {
      Object.assign(item, await bacaBody(req), { diperbarui: new Date().toISOString() });
      kirim(res, 200, item);
      return;
    }
    if (method === "DELETE") {
      state.panduan = state.panduan.filter((p) => p.id !== item.id);
      kirim(res, 204);
      return;
    }
  }

  const qrVarian = path.match(/^\/api\/v1\/katalog\/varian\/(\d+)\/qr$/);
  if (qrVarian && method === "GET") {
    if (!butuhAdmin(req, res)) return;
    res.writeHead(200, { "content-type": "image/svg+xml" });
    res.end('<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48"><rect width="48" height="48" fill="#fff"/><rect x="4" y="4" width="40" height="40" fill="#262120"/></svg>');
    return;
  }

  const barcodeVarian = path.match(/^\/api\/v1\/katalog\/varian\/(\d+)\/barcode$/);
  if (barcodeVarian && method === "GET") {
    if (!butuhAdmin(req, res)) return;
    res.writeHead(200, { "content-type": "image/svg+xml" });
    res.end('<svg xmlns="http://www.w3.org/2000/svg" width="96" height="36"><rect width="96" height="36" fill="#fff"/><g fill="#000"><rect x="4" width="3" height="36"/><rect x="12" width="2" height="36"/><rect x="20" width="4" height="36"/><rect x="30" width="2" height="36"/><rect x="38" width="3" height="36"/></g></svg>');
    return;
  }

  // ---- Katalog & transaksi POS (tahap 6) ----
  const LABEL_WARNA = { indigo: "Indigo", soga: "Soga", krem: "Krem", hitam: "Hitam" };
  const stokVarian = (v) => {
    const baris = state.stok.find((x) => x.varian === v.id);
    return baris ? baris.stok_fisik - baris.stok_terpesan : (v.stok ?? 0);
  };
  const namaPengguna = (u) => u.nama_lengkap || u.email;
  const transaksiPublik = (t) => {
    const { _kunci, _signature, ...sisa } = t;
    return sisa;
  };
  const labelMetodePos = { tunai: "Tunai", qris: "QRIS", transfer_bank: "Transfer/Debit" };

  if (path === "/api/v1/kasir/produk" && method === "GET") {
    if (!butuhKasir(req, res)) return;
    const q = (url.searchParams.get("q") ?? "").trim().toLowerCase();
    const kategori = url.searchParams.get("kategori") ?? "";
    const perHalaman = Math.min(100, Number(url.searchParams.get("per_halaman") ?? 24) || 24);
    const halaman = Math.max(1, Number(url.searchParams.get("page") ?? 1) || 1);
    const daftar = state.produk
      .filter((p) => p.aktif)
      .map((p) => {
        const kat = state.kategori.find((k) => k.id === p.kategori);
        const varian = p.varian
          .filter((v) => v.aktif)
          .map((v) => ({
            id: v.id,
            warna: v.warna,
            warna_label: LABEL_WARNA[v.warna] ?? v.warna,
            ukuran: v.ukuran,
            ukuran_label: v.ukuran === "ALL" ? "Satu ukuran" : v.ukuran,
            sku: v.sku,
            barcode: v.barcode,
            stok: stokVarian(v),
          }));
        return {
          id: p.id,
          slug: p.slug,
          nama: p.nama,
          kategori: { slug: kat?.slug ?? "", nama: kat?.nama ?? "" },
          harga: p.harga,
          foto_utama: p.foto?.[0]?.url ?? null,
          varian,
          stok_total: varian.reduce((a, v) => a + v.stok, 0),
        };
      })
      .filter((p) => p.varian.length > 0)
      .filter((p) => !kategori || p.kategori.slug === kategori)
      .filter(
        (p) =>
          !q ||
          p.nama.toLowerCase().includes(q) ||
          p.varian.some((v) => v.sku.toLowerCase().includes(q) || String(v.barcode).includes(q)),
      )
      .sort((a, b) => a.nama.localeCompare(b.nama) || a.id - b.id);
    const totalHalaman = Math.max(1, Math.ceil(daftar.length / perHalaman));
    const mulai = (halaman - 1) * perHalaman;
    kirim(res, 200, {
      count: daftar.length,
      next: halaman < totalHalaman ? "next" : null,
      previous: halaman > 1 ? "prev" : null,
      results: daftar.slice(mulai, mulai + perHalaman),
    });
    return;
  }

  if (path === "/api/v1/kasir/transaksi" && method === "GET") {
    const u = butuhKasir(req, res);
    if (!u) return;
    const q = (url.searchParams.get("q") ?? "").trim().toLowerCase();
    const metode = url.searchParams.get("metode_bayar") ?? "";
    const perHalaman = Math.min(200, Number(url.searchParams.get("per_halaman") ?? 25) || 25);
    const halaman = Math.max(1, Number(url.searchParams.get("page") ?? 1) || 1);
    const daftar = state.transaksiPos.filter(
      (t) =>
        (!q || t.nomor.toLowerCase().includes(q)) &&
        (!metode || t.metode_bayar === metode) &&
        (u.role === "admin" || t._kasir_id === u.id),
    );
    const totalHalaman = Math.max(1, Math.ceil(daftar.length / perHalaman));
    const mulai = (halaman - 1) * perHalaman;
    kirim(res, 200, {
      count: daftar.length,
      next: halaman < totalHalaman ? "next" : null,
      previous: halaman > 1 ? "prev" : null,
      results: daftar.slice(mulai, mulai + perHalaman).map(transaksiPublik),
    });
    return;
  }

  if (path === "/api/v1/kasir/transaksi" && method === "POST") {
    const u = butuhKasir(req, res);
    if (!u) return;
    const key = String(req.headers["idempotency-key"] ?? "").trim();
    if (!key || key.length > 64) {
      kirim(res, 400, { code: "IDEMPOTENCY_KEY_TIDAK_VALID", message: "Header Idempotency-Key wajib diisi (maksimal 64 karakter)." });
      return;
    }
    const body = await bacaBody(req);
    if (!Array.isArray(body.item) || body.item.length === 0) {
      kirim(res, 400, { code: "ITEM_KOSONG", message: "Transaksi harus berisi minimal satu item." });
      return;
    }
    if (!["tunai", "qris", "transfer_bank"].includes(body.metode_bayar)) {
      kirim(res, 400, { code: "METODE_TIDAK_VALID", message: "Metode pembayaran tidak didukung." });
      return;
    }
    const gabung = new Map();
    for (const i of body.item) {
      if (!Number.isInteger(i.varian_id) || !Number.isInteger(i.jumlah) || i.jumlah <= 0) {
        kirim(res, 400, { code: "JUMLAH_TIDAK_VALID", message: "Jumlah harus bilangan bulat minimal 1." });
        return;
      }
      gabung.set(i.varian_id, (gabung.get(i.varian_id) ?? 0) + i.jumlah);
    }
    const itemGabung = [...gabung.entries()].sort((a, b) => a[0] - b[0]);
    const tunai = body.metode_bayar === "tunai";
    if (tunai && (body.uang_diterima === null || body.uang_diterima === undefined)) {
      kirim(res, 400, { code: "UANG_DITERIMA_WAJIB", message: "Uang diterima wajib diisi untuk pembayaran tunai." });
      return;
    }
    const pelangganId = body.pelanggan_id ?? null;
    const signature = JSON.stringify({
      item: itemGabung,
      metode_bayar: body.metode_bayar,
      uang_diterima: tunai ? body.uang_diterima : null,
      ...(pelangganId !== null ? { pelanggan_id: pelangganId } : {}),
    });
    const adaKey = state.transaksiKeys.get(key);
    if (adaKey) {
      if (adaKey.signature !== signature) {
        kirim(res, 409, { code: "IDEMPOTENCY_KEY_KONFLIK", message: "Idempotency-Key sudah dipakai untuk transaksi yang berbeda." });
        return;
      }
      const lama = state.transaksiPos.find((t) => t.nomor === adaKey.nomor);
      kirim(res, 200, transaksiPublik(lama));
      return;
    }
    const shift = state.shifts.find((s) => s.ditutup === null);
    if (!shift) {
      kirim(res, 409, { code: "SHIFT_TIDAK_AKTIF", message: "Kasir tidak memiliki shift aktif. Buka shift terlebih dahulu." });
      return;
    }
    let pelanggan = null;
    if (pelangganId !== null) {
      pelanggan = state.pelanggan.find((p) => p.id === pelangganId);
      if (!pelanggan) {
        kirim(res, 404, { code: "PELANGGAN_TIDAK_DITEMUKAN", message: "Pelanggan tidak ditemukan." });
        return;
      }
    }
    const item = [];
    let total = 0;
    for (const [varianId, jumlah] of itemGabung) {
      let ketemu = null;
      for (const p of state.produk) {
        const v = p.varian.find((x) => x.id === varianId);
        if (v) ketemu = { p, v };
      }
      if (!ketemu) {
        kirim(res, 404, { code: "VARIAN_TIDAK_DITEMUKAN", message: "Varian tidak ditemukan." });
        return;
      }
      if (!ketemu.p.aktif || !ketemu.v.aktif) {
        kirim(res, 409, { code: "VARIAN_NONAKTIF", message: "Varian tidak aktif dan tidak bisa dijual." });
        return;
      }
      if (stokVarian(ketemu.v) < jumlah) {
        kirim(res, 409, { code: "INSUFFICIENT_STOCK", message: `Stok ${ketemu.p.nama} (${ketemu.v.warna}/${ketemu.v.ukuran}) tidak mencukupi.` });
        return;
      }
      item.push({ nama: ketemu.p.nama, sku: ketemu.v.sku, warna: ketemu.v.warna, ukuran: ketemu.v.ukuran, harga: ketemu.p.harga, jumlah, subtotal: ketemu.p.harga * jumlah });
      total += ketemu.p.harga * jumlah;
    }
    if (tunai && Number(body.uang_diterima) < total) {
      kirim(res, 400, { code: "UANG_DITERIMA_KURANG", message: "Uang diterima kurang dari total transaksi." });
      return;
    }
    for (const [varianId, jumlah] of itemGabung) {
      for (const p of state.produk) {
        const v = p.varian.find((x) => x.id === varianId);
        if (!v) continue;
        const baris = state.stok.find((x) => x.varian === varianId);
        if (baris) baris.stok_fisik -= jumlah;
        v.stok = Math.max(0, stokVarian(v));
      }
    }
    const nomorUrut = state.urut.transaksi++;
    const hari = new Date();
    const nomor = `POS-${String(hari.getUTCFullYear()).slice(-2)}${String(hari.getUTCMonth() + 1).padStart(2, "0")}${String(hari.getUTCDate()).padStart(2, "0")}-${String(nomorUrut).padStart(5, "0")}`;
    const waktu = new Date().toISOString();
    const trx = {
      nomor,
      channel: "POS",
      status: "dibayar",
      status_label: "Sudah dibayar",
      dibuat: waktu,
      dibayar_pada: waktu,
      kasir: { id: u.id, nama: namaPengguna(u) },
      shift: { id: shift.id, pemegang: shift.pemegang },
      pelanggan: pelanggan ? { id: pelanggan.id, nama: pelanggan.nama, telepon: pelanggan.telepon } : null,
      item,
      subtotal: total,
      diskon: 0,
      ongkir: 0,
      total,
      metode_bayar: body.metode_bayar,
      metode_label: labelMetodePos[body.metode_bayar],
      uang_diterima: tunai ? Number(body.uang_diterima) : null,
      kembalian: tunai ? Number(body.uang_diterima) - total : null,
      _kasir_id: u.id,
      _kunci: key,
      _signature: signature,
    };
    state.transaksiPos.unshift(trx);
    state.transaksiKeys.set(key, { signature, nomor });
    shift.jumlah_transaksi = (shift.jumlah_transaksi ?? 0) + 1;
    if (body.metode_bayar === "tunai") shift.penjualan_tunai = (shift.penjualan_tunai ?? 0) + total;
    else if (body.metode_bayar === "qris") shift.penjualan_qris = (shift.penjualan_qris ?? 0) + total;
    else shift.penjualan_transfer = (shift.penjualan_transfer ?? 0) + total;
    shift.total_penjualan = (shift.total_penjualan ?? 0) + total;
    hitungUlangShift(shift);
    state.notifikasi.unshift({
      id: state.urut.notifikasi++,
      user_id: u.id,
      kind: "pos_transaction",
      kind_label: "Transaksi POS",
      title: "Transaksi POS berhasil",
      message: `Transaksi ${nomor} sebesar Rp${total.toLocaleString("id-ID")} tersimpan.`,
      link: "/kasir/riwayat",
      is_read: false,
      created_at: waktu,
    });
    kirim(res, 201, transaksiPublik(trx));
    return;
  }

  const strukDetail = path.match(/^\/api\/v1\/kasir\/transaksi\/([^/]+)\/struk$/);
  if (strukDetail && method === "GET") {
    const u = butuhKasir(req, res);
    if (!u) return;
    const nomor = decodeURIComponent(strukDetail[1]);
    const trx = state.transaksiPos.find(
      (t) => t.nomor === nomor && (u.role === "admin" || t._kasir_id === u.id),
    );
    if (!trx) {
      kirim(res, 404, { code: "TRANSAKSI_TIDAK_DITEMUKAN", message: "Transaksi tidak ditemukan." });
      return;
    }
    const toko = state.pengaturan;
    kirim(res, 200, {
      nomor: trx.nomor,
      waktu: trx.dibuat,
      toko: {
        nama_toko: toko.nama_toko,
        alamat: toko.alamat,
        kota: toko.kota,
        provinsi: toko.provinsi,
        telepon: toko.telepon,
        email: toko.email,
      },
      kasir: trx.kasir?.nama ?? "",
      item: trx.item,
      subtotal: trx.subtotal,
      diskon: trx.diskon,
      total: trx.total,
      metode_bayar: trx.metode_bayar,
      metode_label: trx.metode_label,
      uang_diterima: trx.uang_diterima,
      kembalian: trx.kembalian,
    });
    return;
  }

  const detailTransaksi = path.match(/^\/api\/v1\/kasir\/transaksi\/([^/]+)$/);
  if (detailTransaksi && method === "GET") {
    const u = butuhKasir(req, res);
    if (!u) return;
    const nomor = decodeURIComponent(detailTransaksi[1]);
    const trx = state.transaksiPos.find(
      (t) => t.nomor === nomor && (u.role === "admin" || t._kasir_id === u.id),
    );
    if (!trx) {
      kirim(res, 404, { code: "TRANSAKSI_TIDAK_DITEMUKAN", message: "Transaksi tidak ditemukan." });
      return;
    }
    kirim(res, 200, transaksiPublik(trx));
    return;
  }

  // ---- Notifikasi internal ----
  if (path === "/api/v1/notifikasi" && method === "GET") {
    const s = sesi(req);
    const u = s ? state.users.find((x) => x.id === s.userId) : null;
    if (!u) {
      kirim(res, 403, { detail: "Autentikasi diperlukan." });
      return;
    }
    const milik = state.notifikasi.filter((n) => n.user_id === u.id);
    const perHalaman = Math.min(100, Number(url.searchParams.get("per_halaman") ?? 20) || 20);
    const halaman = Math.max(1, Number(url.searchParams.get("page") ?? 1) || 1);
    const totalHalaman = Math.max(1, Math.ceil(milik.length / perHalaman));
    const mulai = (halaman - 1) * perHalaman;
    kirim(res, 200, {
      count: milik.length,
      next: halaman < totalHalaman ? "next" : null,
      previous: halaman > 1 ? "prev" : null,
      jumlah_belum_dibaca: milik.filter((n) => !n.is_read).length,
      results: milik.slice(mulai, mulai + perHalaman).map(({ user_id, ...sisa }) => sisa),
    });
    return;
  }

  if (path === "/api/v1/notifikasi/baca-semua" && method === "POST") {
    const s = sesi(req);
    const u = s ? state.users.find((x) => x.id === s.userId) : null;
    if (!u) {
      kirim(res, 403, { detail: "Autentikasi diperlukan." });
      return;
    }
    let jumlah = 0;
    for (const n of state.notifikasi) {
      if (n.user_id === u.id && !n.is_read) {
        n.is_read = true;
        jumlah += 1;
      }
    }
    kirim(res, 200, { jumlah_dibaca: jumlah });
    return;
  }

  const notifBaca = path.match(/^\/api\/v1\/notifikasi\/(\d+)\/baca$/);
  if (notifBaca && method === "POST") {
    const s = sesi(req);
    const u = s ? state.users.find((x) => x.id === s.userId) : null;
    if (!u) {
      kirim(res, 403, { detail: "Autentikasi diperlukan." });
      return;
    }
    const n = state.notifikasi.find((x) => x.id === Number(notifBaca[1]) && x.user_id === u.id);
    if (!n) {
      kirim(res, 404, { detail: "Data tidak ditemukan." });
      return;
    }
    n.is_read = true;
    const { user_id, ...sisa } = n;
    kirim(res, 200, sisa);
    return;
  }

  const scanVarian = path.match(/^\/api\/v1\/kasir\/varian\/([^/]+)$/);
  if (scanVarian && method === "GET") {
    if (!butuhKasir(req, res)) return;
    const token = decodeURIComponent(scanVarian[1]);
    const hasil = cariVarianScan(token);
    if (!hasil) {
      kirim(res, 404, { code: "VARIAN_TIDAK_DITEMUKAN", message: "Varian tidak ditemukan." });
      return;
    }
    if (!hasil.varian.aktif || !hasil.produk.aktif) {
      kirim(res, 409, { code: "VARIAN_NONAKTIF", message: "Varian tidak aktif dan tidak bisa dijual." });
      return;
    }
    const stok = state.stok.find((s) => s.varian === hasil.varian.id);
    kirim(res, 200, {
      id: hasil.varian.id,
      nama: hasil.produk.nama,
      sku: hasil.varian.sku,
      barcode: hasil.varian.barcode,
      warna: hasil.varian.warna,
      ukuran: hasil.varian.ukuran,
      harga: hasil.produk.harga,
      stok: (stok?.stok_fisik ?? 0) - (stok?.stok_terpesan ?? 0),
    });
    return;
  }

  // ---- Kasir: karyawan & shift (rekap dihitung mock seperti backend) ----
  if (path === "/api/v1/kasir/karyawan" && method === "GET") {
    if (!butuhKasir(req, res)) return;
    kirim(res, 200, [{ id: 1, nama: "Dewi" }]);
    return;
  }

  function hitungUlangShift(shift) {
    shift.pengeluaran_kas = (shift.pengeluaran ?? []).reduce((a, p) => a + p.jumlah, 0);
    shift.kas_seharusnya = shift.saldo_awal + shift.penjualan_tunai - shift.pengeluaran_kas;
    shift.selisih = shift.uang_aktual === null ? null : shift.uang_aktual - shift.kas_seharusnya;
  }

  if (path === "/api/v1/kasir/shift" && method === "GET") {
    if (!butuhKasir(req, res)) return;
    kirim(res, 200, state.shifts);
    return;
  }

  if (path === "/api/v1/kasir/shift" && method === "POST") {
    if (!butuhKasir(req, res)) return;
    if (state.shifts.some((s) => s.ditutup === null)) {
      kirim(res, 409, { code: "SHIFT_MASIH_AKTIF", message: "Masih ada shift aktif. Tutup shift itu dulu." });
      return;
    }
    const data = await bacaBody(req);
    const shift = {
      id: state.urut.shift++,
      pemegang: "Dewi",
      saldo_awal: Number(data.saldo_awal ?? 0),
      uang_aktual: null,
      dibuka: new Date().toISOString(),
      ditutup: null,
      pengeluaran: [
        { id: 1, waktu: new Date().toISOString(), jumlah: 50000, keterangan: "plastik" },
      ],
      jumlah_transaksi: 4,
      penjualan_tunai: 300000,
      penjualan_qris: 200000,
      penjualan_transfer: 100000,
      total_penjualan: 600000,
      pengeluaran_kas: 0,
      kas_seharusnya: 0,
      selisih: null,
    };
    hitungUlangShift(shift);
    state.shifts.unshift(shift);
    kirim(res, 201, shift);
    return;
  }

  const shiftAksi = path.match(/^\/api\/v1\/kasir\/shift\/(\d+)(?:\/(tutup|pengeluaran))?$/);
  if (shiftAksi) {
    if (!butuhKasir(req, res)) return;
    const shift = state.shifts.find((s) => s.id === Number(shiftAksi[1]));
    if (!shift) {
      kirim(res, 404, { code: "SHIFT_TIDAK_DITEMUKAN", message: "Shift tidak ditemukan." });
      return;
    }
    if (shift.ditutup !== null) {
      kirim(res, 409, { code: "SHIFT_SUDAH_DITUTUP", message: "Shift ini sudah ditutup." });
      return;
    }
    const data = await bacaBody(req);
    if (method === "PATCH" && !shiftAksi[2]) {
      shift.saldo_awal = Number(data.saldo_awal ?? shift.saldo_awal);
      hitungUlangShift(shift);
      kirim(res, 200, shift);
      return;
    }
    if (method === "POST" && shiftAksi[2] === "pengeluaran") {
      shift.pengeluaran.push({
        id: Math.max(0, ...shift.pengeluaran.map((p) => p.id)) + 1,
        waktu: new Date().toISOString(),
        jumlah: Number(data.jumlah ?? 0),
        keterangan: String(data.keterangan ?? ""),
      });
      hitungUlangShift(shift);
      kirim(res, 201, shift);
      return;
    }
    if (method === "POST" && shiftAksi[2] === "tutup") {
      shift.uang_aktual = Number(data.uang_aktual ?? 0);
      shift.ditutup = new Date().toISOString();
      hitungUlangShift(shift);
      kirim(res, 200, shift);
      return;
    }
  }

  if (path === "/api/v1/katalog/label" && method === "POST") {
    if (!butuhAdmin(req, res)) return;
    // Tiru content negotiation Django: PDF wajib Accept application/pdf, body wajib JSON.
    if (!String(req.headers.accept ?? "").includes("application/pdf")) {
      kirim(res, 406, { detail: "Permintaan dengan header Accept ini tidak dapat dipenuhi." });
      return;
    }
    if (!String(req.headers["content-type"] ?? "").includes("application/json")) {
      kirim(res, 415, { detail: "Tipe media yang dikirim tidak didukung." });
      return;
    }
    const data = await bacaBody(req);
    if (data.produk) {
      const produk = state.produk.find((p) => p.id === Number(data.produk));
      if (!produk || produk.varian.filter((v) => v.aktif).length === 0) {
        kirim(res, 400, { varian: ["Produk tidak punya varian aktif."] });
        return;
      }
    }
    res.writeHead(200, { "content-type": "application/pdf" });
    res.end(Buffer.from("%PDF-1.4\n% mock label\n%%EOF"));
    return;
  }

  // ---- Fase 1: stok ----

  if (path === "/api/v1/stok" && method === "GET") {
    if (!butuhAdmin(req, res)) return;
    const q = (url.searchParams.get("q") ?? "").toLowerCase();
    const kategori = url.searchParams.get("kategori");
    const ukuran = url.searchParams.get("ukuran");
    const warna = url.searchParams.get("warna");
    let data = state.stok;
    if (q) data = data.filter((s) => s.sku.toLowerCase().includes(q) || s.produk.toLowerCase().includes(q));
    if (kategori) data = data.filter((s) => s.kategori === kategori);
    if (ukuran) data = data.filter((s) => s.ukuran === ukuran);
    if (warna) data = data.filter((s) => s.warna === warna);
    kirim(res, 200, halaman(data.map(stokPublik), url));
    return;
  }

  if (path === "/api/v1/stok/menipis" && method === "GET") {
    if (!butuhAdmin(req, res)) return;
    const q = (url.searchParams.get("q") ?? "").toLowerCase();
    let data = state.stok.filter((s) => s.stok_fisik - s.stok_terpesan <= s.stok_minimum);
    if (q) data = data.filter((s) => s.sku.toLowerCase().includes(q) || s.produk.toLowerCase().includes(q));
    kirim(res, 200, halaman(data.map(stokPublik), url));
    return;
  }

  if (path === "/api/v1/stok/mutasi" && method === "GET") {
    if (!butuhAdmin(req, res)) return;
    const varianId = url.searchParams.get("varian_id");
    const tipe = url.searchParams.get("tipe");
    const dari = url.searchParams.get("dari");
    const sampai = url.searchParams.get("sampai");
    let data = state.mutasi;
    if (varianId) data = data.filter((m) => m.varian === Number(varianId));
    if (tipe) data = data.filter((m) => m.tipe === tipe);
    if (dari) data = data.filter((m) => m.dibuat.slice(0, 10) >= dari);
    if (sampai) data = data.filter((m) => m.dibuat.slice(0, 10) <= sampai);
    kirim(res, 200, halaman(data, url));
    return;
  }

  if (path === "/api/v1/stok/penyesuaian" && method === "POST") {
    if (!butuhAdmin(req, res)) return;
    const data = await bacaBody(req);
    const stok = state.stok.find((s) => s.varian === Number(data.varian_id));
    if (!stok) {
      kirim(res, 409, { code: "STOCK_NOT_FOUND", message: "Stok varian tidak ditemukan." });
      return;
    }
    const baru = stok.stok_fisik + Number(data.qty_delta);
    if (baru < stok.stok_terpesan) {
      kirim(res, 409, { code: "INSUFFICIENT_STOCK", message: "Stok tidak mencukupi." });
      return;
    }
    stok.stok_fisik = baru;
    const mutasi = {
      id: state.urut.mutasi++,
      varian: stok.varian,
      sku: stok.sku,
      tipe: "ADJUST",
      tipe_label: "Penyesuaian",
      qty_delta: Number(data.qty_delta),
      ref_type: "adjustment",
      ref_id: "",
      pelaku: "admin@mankota.id",
      catatan: String(data.alasan ?? ""),
      dibuat: new Date().toISOString(),
    };
    state.mutasi.unshift(mutasi);
    kirim(res, 201, mutasi);
    return;
  }

  const minimumStok = path.match(/^\/api\/v1\/stok\/(\d+)\/minimum$/);
  if (minimumStok && method === "PATCH") {
    if (!butuhAdmin(req, res)) return;
    const stok = state.stok.find((s) => s.varian === Number(minimumStok[1]));
    if (!stok) {
      kirim(res, 404, { code: "STOCK_NOT_FOUND", message: "Stok varian tidak ditemukan." });
      return;
    }
    const data = await bacaBody(req);
    if (!String(data.alasan ?? "").trim()) {
      kirim(res, 400, { alasan: ["Alasan wajib diisi."] });
      return;
    }
    stok.stok_minimum = Number(data.min_stock);
    kirim(res, 200, stokPublik(stok));
    return;
  }

  if (path === "/api/v1/stok/opname" && method === "GET") {
    if (!butuhAdmin(req, res)) return;
    const daftar = [...state.opname.values()]
      .sort((a, b) => b.created_at.localeCompare(a.created_at) || b.id - a.id)
      .map(({ items, ...sesi }) => ({
        ...sesi,
        jumlah_varian: items.length,
        jumlah_selisih: items.filter((i) => i.selisih !== 0).length,
      }));
    kirim(res, 200, halaman(daftar, url));
    return;
  }

  if (path === "/api/v1/stok/opname" && method === "POST") {
    if (!butuhAdmin(req, res)) return;
    const data = await bacaBody(req);
    const items = [];
    for (const item of data.items ?? []) {
      const stok = state.stok.find((s) => s.varian === Number(item.varian_id));
      if (!stok) {
        kirim(res, 409, { code: "STOCK_NOT_FOUND", message: "Stok varian tidak ditemukan." });
        return;
      }
      items.push({
        varian: stok.varian,
        sku: stok.sku,
        produk: stok.produk,
        ukuran: stok.ukuran,
        warna: stok.warna,
        system_qty: stok.stok_fisik,
        counted_qty: Number(item.qty_fisik),
        selisih: Number(item.qty_fisik) - stok.stok_fisik,
      });
    }
    if (new Set(items.map((i) => i.varian)).size !== items.length) {
      kirim(res, 400, { code: "INVALID_OPNAME", message: "Varian opname tidak boleh duplikat." });
      return;
    }
    const sesi = {
      id: state.urut.opname++,
      status: "DRAFT",
      status_label: "Draf",
      catatan: String(data.catatan ?? ""),
      dibuat_oleh: "admin@mankota.id",
      created_at: new Date().toISOString(),
      applied_at: null,
      items,
    };
    state.opname.set(sesi.id, sesi);
    kirim(res, 201, sesi);
    return;
  }

  const opnameDetail = path.match(/^\/api\/v1\/stok\/opname\/(\d+)$/);
  if (opnameDetail && method === "GET") {
    if (!butuhAdmin(req, res)) return;
    const sesi = state.opname.get(Number(opnameDetail[1]));
    if (!sesi) {
      kirim(res, 404, { detail: "Tidak ditemukan." });
      return;
    }
    kirim(res, 200, sesi);
    return;
  }

  const opnameTerapkan = path.match(/^\/api\/v1\/stok\/opname\/(\d+)\/terapkan$/);
  if (opnameTerapkan && method === "POST") {
    if (!butuhAdmin(req, res)) return;
    const sesi = state.opname.get(Number(opnameTerapkan[1]));
    if (!sesi) {
      kirim(res, 404, { detail: "Tidak ditemukan." });
      return;
    }
    if (sesi.status === "APPLIED") {
      kirim(res, 409, { code: "OPNAME_ALREADY_APPLIED", message: "Opname sudah diterapkan." });
      return;
    }
    for (const item of sesi.items) {
      const stok = state.stok.find((s) => s.varian === item.varian);
      if (stok) stok.stok_fisik = item.counted_qty;
    }
    sesi.status = "APPLIED";
    sesi.status_label = "Diterapkan";
    sesi.applied_at = new Date().toISOString();
    kirim(res, 200, sesi);
    return;
  }

  // ---- Fase 2: ringkasan dashboard ----

  if (path === "/api/v1/laporan/ringkasan" && method === "GET") {
    if (!butuhAdmin(req, res)) return;
    const tersedia = (s) => s.stok_fisik - s.stok_terpesan;
    kirim(res, 200, {
      tanggal: new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Jakarta" }).format(new Date()),
      penjualan_hari_ini: 0,
      pesanan_hari_ini: 0,
      pesanan_menunggu_pembayaran: 0,
      produk_terjual_hari_ini: 0,
      varian_stok_menipis: state.stok.filter((s) => tersedia(s) > 0 && tersedia(s) <= s.stok_minimum).length,
      varian_stok_habis: state.stok.filter((s) => tersedia(s) <= 0).length,
      aktivitas: [...state.audit]
        .sort((a, b) => b.created_at.localeCompare(a.created_at) || b.id - a.id)
        .slice(0, 5)
        .map((a) => ({
          id: a.id,
          action: a.action,
          aksi_label: LABEL_AKSI[a.action] ?? a.action,
          pelaku: a.actor_email,
          entity: a.entity,
          entity_id: a.entity_id,
          created_at: a.created_at,
        })),
    });
    return;
  }

  // ---- Fase 5: pengaturan toko ----
  if (path === "/api/v1/pengaturan/publik" && method === "GET") {
    if (state.gagalPengaturan) {
      kirim(res, 500, { detail: "Server sibuk." });
      return;
    }
    const p = state.pengaturan;
    kirim(res, 200, {
      nama_toko: p.nama_toko,
      logo_url: p.logo_url,
      deskripsi: p.deskripsi,
      alamat: p.alamat,
      kota: p.kota,
      provinsi: p.provinsi,
      kode_pos: p.kode_pos,
      telepon: p.telepon,
      email: p.email,
      jam_buka: p.jam_buka,
      jam_tutup: p.jam_tutup,
      hari_operasional: p.hari_operasional,
      pengumuman: p.pengumuman,
    });
    return;
  }

  if (path === "/api/v1/pengaturan" && method === "GET") {
    if (!butuhAdmin(req, res)) return;
    kirim(res, 200, state.pengaturan);
    return;
  }

  if (path === "/api/v1/pengaturan" && method === "PATCH") {
    if (!butuhAdmin(req, res)) return;
    if (String(req.headers["content-type"]).startsWith("multipart/form-data")) {
      const mentah = await bacaMentah(req);
      if (mentah.includes('name="logo"')) {
        state.pengaturan.logo_url = "/media/toko/logo-mock.png";
      }
      kirim(res, 200, state.pengaturan);
      return;
    }
    const body = await bacaBody(req);
    if (body.nama_toko !== undefined && !String(body.nama_toko).trim()) {
      kirim(res, 400, { nama_toko: ["Nama toko wajib diisi."] });
      return;
    }
    Object.assign(state.pengaturan, body, { diperbarui: new Date().toISOString() });
    kirim(res, 200, state.pengaturan);
    return;
  }

  if (path === "/api/v1/pengaturan/logo" && method === "DELETE") {
    if (!butuhAdmin(req, res)) return;
    state.pengaturan.logo_url = null;
    kirim(res, 204);
    return;
  }

  // ---- Fase 3: pelanggan & riwayat pembelian ----

  const statistikPelanggan = (p) => {
    const riwayat = state.riwayat[p.id] ?? [];
    return {
      jumlah_transaksi: p.jumlah_transaksi,
      total_belanja: p.total_belanja,
      rata_rata_transaksi: p.jumlah_transaksi
        ? Math.floor(p.total_belanja / p.jumlah_transaksi)
        : 0,
      transaksi_selesai: riwayat.filter((o) => o.status === "selesai").length,
      terakhir_belanja: p.terakhir_belanja,
    };
  };

  const normalTelepon = (nilai) =>
    String(nilai ?? "").replace(/\D/g, "").replace(/^62/, "0");

  const bisaDiproses = (p) => p.status === "dibayar";
  const bisaDikirim = (p) =>
    (p.status === "dibayar" || p.status === "diproses") &&
    !p.biteship_order_id &&
    Boolean(p.kurir_kode && p.layanan_kode);
  const detailPesananAdmin = (p) => ({
    ...p,
    bisa_diproses: bisaDiproses(p),
    bisa_dikirim: bisaDikirim(p),
  });
  const ringkasPesananAdmin = (p) => {
    const { item, riwayat, bisa_diproses, bisa_dikirim, ...sisa } = detailPesananAdmin(p);
    return sisa;
  };
  const tambahRiwayat = (p, data) => {
    const id = Math.max(0, ...state.pesananAdmin.flatMap((x) => x.riwayat.map((r) => r.id))) + 1;
    p.riwayat.push({ id, aktor_email: "", dibuat: new Date().toISOString(), ...data });
  };

  if (path === "/api/v1/admin/pesanan/ringkasan" && method === "GET") {
    if (!butuhAdmin(req, res)) return;
    const hitung = (status) => state.pesananAdmin.filter((p) => p.status === status).length;
    kirim(res, 200, {
      total: state.pesananAdmin.length,
      menunggu_pembayaran: hitung("menunggu_pembayaran"),
      perlu_diproses: hitung("dibayar") + hitung("diproses"),
      dalam_pengiriman: hitung("dikirim"),
      selesai: hitung("selesai"),
    });
    return;
  }

  if (path === "/api/v1/admin/pesanan" && method === "GET") {
    if (!butuhAdmin(req, res)) return;
    const q = (url.searchParams.get("q") ?? "").toLowerCase();
    const status = url.searchParams.get("status") ?? "";
    const statusBayar = url.searchParams.get("status_bayar") ?? "";
    const statusRefund = url.searchParams.get("status_refund") ?? "";
    const dari = url.searchParams.get("dari") ?? "";
    const sampai = url.searchParams.get("sampai") ?? "";
    const baris = state.pesananAdmin
      .filter(
        (p) =>
          (!q ||
            p.nomor.toLowerCase().includes(q) ||
            (p.nama_lengkap ?? "").toLowerCase().includes(q)) &&
          (!status || p.status === status) &&
          (!statusBayar || p.status_bayar === statusBayar) &&
          (!statusRefund ||
            (p.perlu_refund &&
              (statusRefund === "selesai" ? Boolean(p.refund_selesai_pada) : !p.refund_selesai_pada))) &&
          (!dari || p.dibuat.slice(0, 10) >= dari) &&
          (!sampai || p.dibuat.slice(0, 10) <= sampai),
      )
      .map(ringkasPesananAdmin);
    kirim(res, 200, halaman(baris, url, 25));
    return;
  }

  const prosesPesanan = path.match(/^\/api\/v1\/admin\/pesanan\/([^/]+)\/proses$/);
  if (prosesPesanan && method === "POST") {
    const admin = butuhAdmin(req, res);
    if (!admin) return;
    const p = state.pesananAdmin.find((x) => x.nomor === decodeURIComponent(prosesPesanan[1]));
    if (!p) {
      kirim(res, 404, { detail: "Tidak ditemukan." });
      return;
    }
    if (!bisaDiproses(p)) {
      kirim(res, 400, { detail: "Hanya pesanan yang sudah dibayar yang dapat diproses." });
      return;
    }
    p.status = "diproses";
    p.status_label = "Sedang diproses";
    tambahRiwayat(p, {
      status_sebelum: "dibayar",
      status_sebelum_label: "Sudah dibayar",
      status_sesudah: "diproses",
      status_sesudah_label: "Sedang diproses",
      status_kirim: "",
      status_kirim_label: "",
      catatan: "Pesanan diproses",
      sumber: "admin",
      sumber_label: "Admin",
      aktor_email: admin.email,
    });
    kirim(res, 200, detailPesananAdmin(p));
    return;
  }

  const refundPesanan = path.match(/^\/api\/v1\/admin\/pesanan\/([^/]+)\/refund$/);
  if (refundPesanan && method === "POST") {
    const admin = butuhAdmin(req, res);
    if (!admin) return;
    const p = state.pesananAdmin.find((x) => x.nomor === decodeURIComponent(refundPesanan[1]));
    if (!p) {
      kirim(res, 404, { detail: "Tidak ditemukan." });
      return;
    }
    if (p.status !== "dibatalkan" || !p.perlu_refund) {
      kirim(res, 409, { code: "BUKAN_KASUS_REFUND", message: "Pesanan ini tidak ditandai perlu refund manual.", details: {} });
      return;
    }
    const body = await bacaBody(req);
    if (!p.refund_selesai_pada) {
      p.refund_selesai_pada = new Date().toISOString();
      p.refund_diproses_oleh_email = admin.email;
      p.refund_catatan = String(body.catatan ?? "").trim().slice(0, 300);
      tambahRiwayat(p, {
        status_sebelum: p.status,
        status_sebelum_label: p.status_label,
        status_sesudah: p.status,
        status_sesudah_label: p.status_label,
        status_kirim: p.status_kirim ?? "",
        status_kirim_label: p.status_pengiriman_label ?? "",
        catatan: `Refund manual ditandai selesai oleh admin${p.refund_catatan ? `: ${p.refund_catatan}` : ""}`,
        sumber: "admin",
        sumber_label: "Admin",
        aktor_email: admin.email,
      });
    }
    kirim(res, 200, detailPesananAdmin(p));
    return;
  }

  const detailAdmin = path.match(/^\/api\/v1\/admin\/pesanan\/([^/]+)$/);
  if (detailAdmin && method === "GET") {
    if (!butuhAdmin(req, res)) return;
    const p = state.pesananAdmin.find((x) => x.nomor === decodeURIComponent(detailAdmin[1]));
    if (!p) {
      kirim(res, 404, { detail: "Tidak ditemukan." });
      return;
    }
    kirim(res, 200, detailPesananAdmin(p));
    return;
  }

  const kirimPesanan = path.match(/^\/api\/v1\/pesanan\/([^/]+)\/pengiriman$/);
  if (kirimPesanan && method === "POST") {
    const admin = butuhAdmin(req, res);
    if (!admin) return;
    const p = state.pesananAdmin.find((x) => x.nomor === decodeURIComponent(kirimPesanan[1]));
    if (!p) {
      kirim(res, 404, { detail: "Tidak ditemukan." });
      return;
    }
    if (p.biteship_order_id) {
      kirim(res, 400, { detail: "Pengiriman untuk pesanan ini sudah dibuat." });
      return;
    }
    if (!bisaDikirim(p)) {
      kirim(res, 400, { detail: "Hanya pesanan yang sudah dibayar yang bisa dikirim." });
      return;
    }
    p.status = "dikirim";
    p.status_label = "Dalam pengiriman";
    p.status_kirim = "confirmed";
    p.status_pengiriman = "confirmed";
    p.status_pengiriman_label = "Dikonfirmasi";
    p.resi = "RESI123";
    p.biteship_order_id = "bsid-mock-1";
    p.biteship_tracking_id = "trk-mock-1";
    p.link_lacak = "https://biteship.com/trk-mock-1";
    tambahRiwayat(p, {
      status_sebelum: "dibayar",
      status_sebelum_label: "Sudah dibayar",
      status_sesudah: "dikirim",
      status_sesudah_label: "Dalam pengiriman",
      status_kirim: "confirmed",
      status_kirim_label: "Dikonfirmasi",
      catatan: "Pengiriman dibuat via Biteship",
      sumber: "admin",
      sumber_label: "Admin",
      aktor_email: admin.email,
    });
    kirim(res, 200, { nomor: p.nomor, status: p.status, resi: p.resi });
    return;
  }

  if (path === "/api/v1/pelanggan/ringkasan" && method === "GET") {
    if (!butuhAdmin(req, res)) return;
    kirim(res, 200, {
      total_pelanggan: state.pelanggan.length,
      pelanggan_dengan_transaksi: state.pelanggan.filter((p) => p.jumlah_transaksi > 0).length,
      total_transaksi: state.pelanggan.reduce((n, p) => n + p.jumlah_transaksi, 0),
      total_nilai_transaksi: state.pelanggan.reduce((n, p) => n + p.total_belanja, 0),
    });
    return;
  }

  if (path === "/api/v1/pelanggan" && method === "GET") {
    if (!butuhKasir(req, res)) return;
    const q = (url.searchParams.get("q") ?? "").toLowerCase();
    const kunci = { nama: "nama", dibuat: "dibuat", transaksi: "jumlah_transaksi", belanja: "total_belanja", terakhir: "terakhir_belanja" };
    const field = kunci[url.searchParams.get("sortir")] ?? "nama";
    const arah = url.searchParams.get("arah") === "desc" ? -1 : 1;
    const baris = state.pelanggan
      .filter(
        (p) =>
          !q ||
          p.nama.toLowerCase().includes(q) ||
          p.telepon.includes(q) ||
          p.email.toLowerCase().includes(q),
      )
      .sort((a, b) => {
        const x = a[field];
        const y = b[field];
        if (x === y) return a.id - b.id;
        if (x === null) return 1;
        if (y === null) return -1;
        return (x > y ? 1 : -1) * arah;
      });
    kirim(res, 200, halaman(baris, url, 25));
    return;
  }

  if (path === "/api/v1/pelanggan" && method === "POST") {
    if (!butuhKasir(req, res)) return;
    const body = await bacaBody(req);
    const nama = String(body.nama ?? "").trim();
    if (!nama) {
      kirim(res, 400, { nama: ["Nama pelanggan wajib diisi."] });
      return;
    }
    const telepon = normalTelepon(body.telepon);
    if (telepon && state.pelanggan.some((p) => p.telepon === telepon)) {
      kirim(res, 400, { telepon: ["Nomor telepon sudah terdaftar pada pelanggan lain."] });
      return;
    }
    const sekarang = new Date().toISOString();
    const baru = {
      id: state.urut.pelanggan++,
      nama,
      telepon,
      email: String(body.email ?? "").trim().toLowerCase(),
      alamat: String(body.alamat ?? "").trim(),
      catatan: String(body.catatan ?? "").trim(),
      dibuat: sekarang,
      diperbarui: sekarang,
      jumlah_transaksi: 0,
      total_belanja: 0,
      terakhir_belanja: null,
    };
    state.pelanggan.push(baru);
    kirim(res, 201, baru);
    return;
  }

  const pelangganDetail = path.match(/^\/api\/v1\/pelanggan\/(\d+)$/);
  if (pelangganDetail) {
    if (!butuhAdmin(req, res)) return;
    const id = Number(pelangganDetail[1]);
    const pelanggan = state.pelanggan.find((p) => p.id === id);
    if (!pelanggan) {
      kirim(res, 404, { detail: "Tidak ditemukan." });
      return;
    }
    if (method === "GET") {
      kirim(res, 200, { ...pelanggan, statistik: statistikPelanggan(pelanggan) });
      return;
    }
    if (method === "PATCH" || method === "PUT") {
      const body = await bacaBody(req);
      if (body.telepon !== undefined) {
        const telepon = normalTelepon(body.telepon);
        if (telepon && state.pelanggan.some((p) => p.id !== id && p.telepon === telepon)) {
          kirim(res, 400, { telepon: ["Nomor telepon sudah terdaftar pada pelanggan lain."] });
          return;
        }
        pelanggan.telepon = telepon;
      }
      for (const k of ["nama", "email", "alamat", "catatan"]) {
        if (body[k] !== undefined) pelanggan[k] = String(body[k]).trim();
      }
      pelanggan.diperbarui = new Date().toISOString();
      kirim(res, 200, { ...pelanggan, statistik: statistikPelanggan(pelanggan) });
      return;
    }
    if (method === "DELETE") {
      if ((state.riwayat[id] ?? []).length > 0) {
        kirim(res, 409, {
          code: "PELANGGAN_PUNYA_TRANSAKSI",
          message: "Pelanggan sudah memiliki transaksi dan tidak dapat dihapus.",
        });
        return;
      }
      state.pelanggan = state.pelanggan.filter((p) => p.id !== id);
      kirim(res, 204);
      return;
    }
  }

  const pelangganRiwayat = path.match(/^\/api\/v1\/pelanggan\/(\d+)\/pesanan$/);
  if (pelangganRiwayat && method === "GET") {
    if (!butuhAdmin(req, res)) return;
    const id = Number(pelangganRiwayat[1]);
    if (!state.pelanggan.some((p) => p.id === id)) {
      kirim(res, 404, { detail: "Tidak ditemukan." });
      return;
    }
    kirim(res, 200, halaman(state.riwayat[id] ?? [], url, 25));
    return;
  }

  // ---- Fase 4: laporan admin (read-only) ----

  const stokLaporan = () =>
    state.stok.map((s) => {
      const tersedia = s.stok_fisik - s.stok_terpesan;
      // Satu varian sengaja tanpa harga modal untuk menguji keterbatasan valuasi.
      const hargaBeli = s.sku === "PARANG-L" ? 0 : 200000;
      return {
        varian: s.varian,
        produk: s.produk,
        sku: s.sku,
        ukuran: s.ukuran,
        warna: s.warna,
        stok_fisik: s.stok_fisik,
        stok_terpesan: s.stok_terpesan,
        stok_tersedia: tersedia,
        stok_minimum: s.stok_minimum,
        harga_beli: hargaBeli,
        nilai_stok: s.stok_fisik * hargaBeli,
        status: s.stok_fisik === 0 ? "habis" : tersedia <= 0 ? "kritis" : "menipis",
      };
    });

  if (path === "/api/v1/laporan/penjualan" && method === "GET") {
    if (!butuhAdmin(req, res)) return;
    const kosong = url.searchParams.get("periode") === "bulan-lalu";
    kirim(res, 200, {
      periode: url.searchParams.get("periode") ?? "30-hari",
      dari: "2026-10-01",
      sampai: "2026-10-20",
      omzet: kosong ? 0 : 365000,
      jumlah_transaksi: kosong ? 0 : 1,
      rata_rata_transaksi: kosong ? 0 : 365000,
      total_item: kosong ? 0 : 1,
      granularitas: "harian",
      grafik: kosong
        ? []
        : [{ tanggal: "2026-10-20", omzet: 365000, jumlah_transaksi: 1 }],
    });
    return;
  }

  if (path === "/api/v1/laporan/produk-terlaris" && method === "GET") {
    if (!butuhAdmin(req, res)) return;
    const data = [
      { varian: 1, produk: "Batik Parang", sku: "PARANG-M", ukuran: "M", warna: "soga", gambar: null, jumlah_terjual: 2, omzet: 700000, kontribusi_persen: 70 },
      { varian: 2, produk: "Batik Parang", sku: "PARANG-L", ukuran: "L", warna: "soga", gambar: null, jumlah_terjual: 1, omzet: 300000, kontribusi_persen: 30 },
    ];
    kirim(res, 200, halaman(data, url, 25));
    return;
  }

  if (path === "/api/v1/laporan/nilai-stok" && method === "GET") {
    if (!butuhAdmin(req, res)) return;
    const q = (url.searchParams.get("q") ?? "").toLowerCase();
    const baris = stokLaporan().filter(
      (b) => !q || b.sku.toLowerCase().includes(q) || b.produk.toLowerCase().includes(q),
    );
    kirim(res, 200, {
      ...halaman(baris, url, 25),
      ringkasan: {
        jumlah_sku: baris.length,
        total_unit: baris.reduce((n, b) => n + b.stok_fisik, 0),
        total_nilai: baris.reduce((n, b) => n + b.nilai_stok, 0),
        varian_tanpa_harga_modal: baris.filter((b) => b.harga_beli === 0).length,
      },
    });
    return;
  }

  if (path === "/api/v1/laporan/stok-menipis" && method === "GET") {
    if (!butuhAdmin(req, res)) return;
    const q = (url.searchParams.get("q") ?? "").toLowerCase();
    const status = url.searchParams.get("status");
    const baris = stokLaporan().filter(
      (b) =>
        b.stok_tersedia <= b.stok_minimum &&
        (!status || b.status === status) &&
        (!q || b.sku.toLowerCase().includes(q) || b.produk.toLowerCase().includes(q)),
    );
    kirim(res, 200, halaman(baris, url, 25));
    return;
  }

  if (path === "/api/v1/laporan/penjualan-gabungan" && method === "GET") {
    if (!butuhAdmin(req, res)) return;
    const kosong = url.searchParams.get("periode") === "bulan-lalu";
    const baris = kosong
      ? []
      : [
          {
            nomor: "POS-261024-00001",
            channel: "POS",
            channel_label: "Kasir",
            status: "dibayar",
            status_label: "Sudah dibayar",
            status_bayar: "lunas",
            status_bayar_label: "Lunas",
            metode_bayar: "tunai",
            metode_label: "Tunai",
            dibuat: "2026-10-24T03:00:00.000Z",
            dibayar_pada: "2026-10-24T03:00:00.000Z",
            kasir: "Dewi",
            subtotal: 365000,
            diskon: 0,
            ongkir: 0,
            promo_ongkir: 0,
            total: 365000,
            jumlah_item: 1,
            hpp_lengkap: true,
          },
        ];
    if (!kosong) {
      baris.unshift(
        ...state.transaksiPos.map((t) => ({
          nomor: t.nomor,
          channel: "POS",
          channel_label: "Kasir",
          status: t.status,
          status_label: t.status_label,
          status_bayar: "lunas",
          status_bayar_label: "Lunas",
          metode_bayar: t.metode_bayar,
          metode_label: t.metode_label,
          dibuat: t.dibuat,
          dibayar_pada: t.dibayar_pada,
          kasir: t.kasir?.nama ?? "",
          subtotal: t.subtotal,
          diskon: 0,
          ongkir: 0,
          promo_ongkir: 0,
          total: t.total,
          jumlah_item: t.item.reduce((a, i) => a + i.jumlah, 0),
          hpp_lengkap: true,
        })),
      );
    }
    kirim(res, 200, {
      ...halaman(baris, url, 25),
      ringkasan: {
        total_transaksi: kosong ? 0 : 1,
        jumlah_transaksi_pos: kosong ? 0 : 1,
        jumlah_transaksi_online: 0,
        omzet: kosong ? 0 : 365000,
        omzet_pos: kosong ? 0 : 365000,
        omzet_online: 0,
        jumlah_belum_dibayar: 0,
        jumlah_dibatalkan: 0,
        total_item: kosong ? 0 : 1,
        omzet_produk: kosong ? 0 : 365000,
        total_diskon: 0,
        total_ongkir: 0,
        total_promo_ongkir: 0,
        ongkir_bersih: 0,
        total_hpp: kosong ? 0 : 200000,
        laba_kotor: kosong ? 0 : 165000,
        margin_persen: kosong ? null : "45.21",
        hpp_lengkap: true,
        item_tanpa_hpp: 0,
        transaksi_tanpa_hpp: 0,
      },
      grafik: kosong
        ? []
        : [
            {
              tanggal: "2026-10-24",
              omzet_pos: 365000,
              omzet_online: 0,
              jumlah_transaksi_pos: 1,
              jumlah_transaksi_online: 0,
            },
          ],
      metode_pembayaran: [
        { channel: "POS", metode_bayar: "tunai", label: "Tunai POS", jumlah_berhasil: kosong ? 0 : 1, total_nominal: kosong ? 0 : 365000, jumlah_belum_dibayar: 0, jumlah_dibatalkan: 0 },
        { channel: "POS", metode_bayar: "qris", label: "QRIS POS", jumlah_berhasil: 0, total_nominal: 0, jumlah_belum_dibayar: 0, jumlah_dibatalkan: 0 },
        { channel: "POS", metode_bayar: "transfer_bank", label: "Transfer Bank POS", jumlah_berhasil: 0, total_nominal: 0, jumlah_belum_dibayar: 0, jumlah_dibatalkan: 0 },
        { channel: "ONLINE", metode_bayar: "midtrans", label: "Online (Midtrans)", jumlah_berhasil: 0, total_nominal: 0, jumlah_belum_dibayar: 0, jumlah_dibatalkan: 0 },
      ],
    });
    return;
  }

  if (path === "/api/v1/laporan/shift" && method === "GET") {
    if (!butuhAdmin(req, res)) return;
    const baris = [
      {
        id: 1,
        kasir: "Dewi",
        status: "tertutup",
        status_label: "Ditutup",
        dibuka: "2026-10-24T01:00:00.000Z",
        ditutup: "2026-10-24T10:00:00.000Z",
        saldo_awal: 500000,
        jumlah_transaksi: 1,
        total_tunai: 365000,
        total_qris: 0,
        total_transfer: 0,
        total_penjualan: 365000,
        pengeluaran_kas: 35000,
        kas_seharusnya: 830000,
        kas_aktual: 825000,
        selisih: -5000,
      },
    ];
    kirim(res, 200, halaman(baris, url, 25));
    return;
  }

  if (/^\/api\/v1\/laporan\/shift\/\d+$/.test(path) && method === "GET") {
    if (!butuhAdmin(req, res)) return;
    kirim(res, 200, {
      id: 1,
      kasir: "Dewi",
      status: "tertutup",
      status_label: "Ditutup",
      dibuka: "2026-10-24T01:00:00.000Z",
      ditutup: "2026-10-24T10:00:00.000Z",
      saldo_awal: 500000,
      jumlah_transaksi: 1,
      total_tunai: 365000,
      total_qris: 0,
      total_transfer: 0,
      total_penjualan: 365000,
      pengeluaran_kas: 35000,
      kas_seharusnya: 830000,
      kas_aktual: 825000,
      selisih: -5000,
      transaksi: [
        { nomor: "POS-261024-00001", dibuat: "2026-10-24T03:00:00.000Z", metode_bayar: "tunai", metode_label: "Tunai", total: 365000 },
      ],
      pengeluaran: [
        { id: 1, waktu: "2026-10-24T04:00:00.000Z", jumlah: 35000, keterangan: "plastik" },
      ],
    });
    return;
  }

  const ekspor = path.match(
    /^\/api\/v1\/laporan\/(penjualan|penjualan-gabungan|produk-terlaris|nilai-stok|stok-menipis|pengadaan|supplier|pengeluaran|keuangan|shift|absensi)\/ekspor$/,
  );
  if (ekspor && method === "GET") {
    if (!butuhAdmin(req, res)) return;
    const format = url.searchParams.get("format") ?? "csv";
    if (format === "xlsx") {
      res.writeHead(200, { "content-type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" });
      res.end("PK-mock-xlsx");
      return;
    }
    if (format === "pdf") {
      res.writeHead(200, { "content-type": "application/pdf" });
      res.end("%PDF-1.4 mock");
      return;
    }
    res.writeHead(200, { "content-type": "text/csv; charset=utf-8" });
    res.end(`﻿Toko,Batik Mankota\nLaporan ${ekspor[1]}\nPARANG-M,365000\n`);
    return;
  }

  kirim(res, 404, { detail: `Tidak ada rute mock: ${method} ${path}` });
});

server.listen(PORT, "127.0.0.1", () => {
  console.log(`mock api di http://127.0.0.1:${PORT}`);
});
