#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
generate_eds_data.py
Pembuat data tambahan untuk proyek Enterprise Data System
"Pemantauan Kinerja Penjualan Cabang Supermarket" (PT Swalayan Nusantara Ritel, fiktif).

Masukan : folder berisi train.csv, stores.csv, transactions.csv dari kompetisi Kaggle
          "Store Sales - Time Series Forecasting" (data Corporacion Favorita).
Keluaran: lihat README.txt yang ikut dibuat di folder keluaran.

Contoh  : python generate_eds_data.py --input-dir ./favorita --out-dir ./data_eds
"""
import argparse
import os
import shutil

import numpy as np
import pandas as pd

# ---------------------------------------------------------------- referensi

# (keluarga produk Favorita, kode, nama standar, departemen, harga rata-rata rupiah per unit)
KAMUS = [
    ("AUTOMOTIVE", "OTO", "Perlengkapan Kendaraan", "Non-Pangan", 65000),
    ("BABY CARE", "BYC", "Perlengkapan Bayi", "Perawatan", 45000),
    ("BEAUTY", "BTY", "Kecantikan", "Perawatan", 38000),
    ("BEVERAGES", "BEV", "Minuman", "Minuman", 9000),
    ("BOOKS", "BKS", "Buku", "Non-Pangan", 75000),
    ("BREAD/BAKERY", "BRD", "Roti dan Kue", "Makanan Segar", 12000),
    ("CELEBRATION", "CLB", "Perlengkapan Pesta", "Non-Pangan", 30000),
    ("CLEANING", "CLN", "Pembersih Rumah", "Rumah Tangga", 18000),
    ("DAIRY", "DRY", "Susu dan Olahannya", "Makanan Segar", 16000),
    ("DELI", "DLI", "Makanan Deli", "Makanan Segar", 25000),
    ("EGGS", "EGG", "Telur", "Makanan Segar", 28000),
    ("FROZEN FOODS", "FRZ", "Makanan Beku", "Makanan Segar", 32000),
    ("GROCERY I", "GR1", "Bahan Pokok", "Makanan Kemasan", 15000),
    ("GROCERY II", "GR2", "Makanan Kemasan Lain", "Makanan Kemasan", 13000),
    ("HARDWARE", "HRD", "Perkakas", "Non-Pangan", 55000),
    ("HOME AND KITCHEN I", "HK1", "Peralatan Dapur", "Rumah Tangga", 42000),
    ("HOME AND KITCHEN II", "HK2", "Peralatan Rumah", "Rumah Tangga", 48000),
    ("HOME APPLIANCES", "HAP", "Elektronik Rumah Tangga", "Non-Pangan", 120000),
    ("HOME CARE", "HCR", "Perawatan Rumah", "Rumah Tangga", 22000),
    ("LADIESWEAR", "LDW", "Pakaian Wanita", "Non-Pangan", 85000),
    ("LAWN AND GARDEN", "LGD", "Taman dan Kebun", "Non-Pangan", 35000),
    ("LINGERIE", "LNG", "Pakaian Dalam", "Non-Pangan", 50000),
    ("MAGAZINES", "MGZ", "Majalah", "Non-Pangan", 40000),
    ("MEATS", "MET", "Daging", "Makanan Segar", 95000),
    ("PERSONAL CARE", "PRC", "Perawatan Pribadi", "Perawatan", 24000),
    ("PET SUPPLIES", "PET", "Perlengkapan Hewan", "Non-Pangan", 36000),
    ("PLAYERS AND ELECTRONICS", "ELC", "Elektronik dan Hiburan", "Non-Pangan", 150000),
    ("POULTRY", "PLT", "Unggas", "Makanan Segar", 42000),
    ("PREPARED FOODS", "PRF", "Makanan Siap Saji", "Makanan Segar", 27000),
    ("PRODUCE", "PRD", "Sayur dan Buah", "Makanan Segar", 20000),
    ("SCHOOL AND OFFICE SUPPLIES", "SOS", "Alat Tulis dan Kantor", "Non-Pangan", 17000),
    ("SEAFOOD", "SEA", "Hasil Laut", "Makanan Segar", 60000),
]
# "LIQUOR,WINE,BEER" sengaja tidak dipakai.
KAMUS_FAM = {k[0]: k for k in KAMUS}

# kota Favorita -> (kota Indonesia, provinsi, kode kota)
KOTA = {
    "Quito": ("Jakarta", "DKI Jakarta", "JKT"),
    "Guayaquil": ("Surabaya", "Jawa Timur", "SBY"),
    "Cuenca": ("Bandung", "Jawa Barat", "BDG"),
    "Santo Domingo": ("Bogor", "Jawa Barat", "BGR"),
    "Ambato": ("Malang", "Jawa Timur", "MLG"),
    "Manta": ("Makassar", "Sulawesi Selatan", "MKS"),
    "Machala": ("Palembang", "Sumatera Selatan", "PLG"),
    "Loja": ("Yogyakarta", "DI Yogyakarta", "YOG"),
    "Esmeraldas": ("Pontianak", "Kalimantan Barat", "PTK"),
    "Riobamba": ("Surakarta", "Jawa Tengah", "SKA"),
    "Ibarra": ("Semarang", "Jawa Tengah", "SMG"),
    "Latacunga": ("Cirebon", "Jawa Barat", "CRB"),
    "Babahoyo": ("Banjarmasin", "Kalimantan Selatan", "BJM"),
    "Quevedo": ("Medan", "Sumatera Utara", "MDN"),
    "Puyo": ("Manado", "Sulawesi Utara", "MND"),
    "Guaranda": ("Mataram", "Nusa Tenggara Barat", "MTR"),
    "Cayambe": ("Padang", "Sumatera Barat", "PDG"),
    "Daule": ("Pekanbaru", "Riau", "PKU"),
    "Salinas": ("Balikpapan", "Kalimantan Timur", "BPN"),
    "Libertad": ("Denpasar", "Bali", "DPS"),
    "Playas": ("Bandar Lampung", "Lampung", "BDL"),
    "El Carmen": ("Jambi", "Jambi", "JMB"),
}

KEPALA = ["Budi Santoso", "Siti Rahayu", "Agus Prasetyo", "Dewi Lestari", "Rizky Hidayat",
          "Ratna Wulandari", "Hendra Gunawan", "Maya Kusuma", "Andi Wijaya", "Fitri Handayani",
          "Bambang Setiawan", "Yuli Permata", "Dian Anggraini", "Eko Nugroho", "Lina Marlina"]

BULAN = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus",
         "September", "Oktober", "November", "Desember"]
BULAN3 = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]

# kode kendala -> (nama, uraian, tindak lanjut)
ISSUES = {
    "antrean_kasir": (
        "Antrean kasir panjang pada jam sibuk",
        "Antrean di area kasir memanjang pada jam sibuk sore hari, terutama pada akhir pekan. "
        "Jumlah kasir yang aktif belum menyesuaikan lonjakan pengunjung dan beberapa pelanggan "
        "membatalkan belanja karena menunggu.",
        "Menambah satu lajur kasir pukul 17.00 sampai 20.00 dan menyiapkan kasir cadangan pada akhir pekan."),
    "rak_kosong": (
        "Rak kosong pada kategori {kat}",
        "Rak kategori {kat} kosong selama {hari} hari akibat keterlambatan pengiriman dari gudang pusat. "
        "Pelanggan banyak menanyakan ketersediaan barang tersebut.",
        "Meminta gudang pusat memprioritaskan pengiriman kategori {kat} dan memeriksa stok pengaman cabang."),
    "chiller_rusak": (
        "Chiller produk segar bermasalah",
        "Chiller untuk produk segar tidak mencapai suhu standar selama {hari} hari. Sebagian produk "
        "ditarik dari rak lebih awal untuk menjaga mutu.",
        "Menjadwalkan perbaikan oleh teknisi pusat dan mencatat suhu chiller dua kali sehari."),
    "ac_mati": (
        "Pendingin ruangan area belanja tidak berfungsi",
        "Pendingin ruangan di area belanja mati selama {hari} hari sehingga ruangan terasa panas. "
        "Kunjungan pada siang hari menurun dan beberapa pelanggan menyampaikan keluhan ke kasir.",
        "Mengajukan perbaikan unit pendingin dan menambah kipas portabel selama perbaikan berlangsung."),
    "kurang_kasir": (
        "Kekurangan tenaga kasir",
        "Dua kasir mengundurkan diri pada bulan ini dan penggantinya belum selesai dilatih. Jadwal kerja "
        "ditata ulang sehingga pada sebagian jam operasional hanya sebagian lajur kasir yang dilayani.",
        "Mempercepat rekrutmen dan pelatihan kasir baru serta meminjam tenaga dari cabang terdekat."),
    "parkir_penuh": (
        "Area parkir penuh saat akhir pekan",
        "Area parkir tidak mampu menampung kendaraan pada akhir pekan dan hari libur. Sebagian pelanggan "
        "memutar kembali atau memilih berbelanja di toko lain.",
        "Menambah petugas parkir dan menyiapkan lahan parkir cadangan pada hari ramai."),
    "kebersihan": (
        "Kebersihan area toko dan toilet menurun",
        "Frekuensi pembersihan lantai dan toilet belum memenuhi standar karena jumlah petugas kebersihan "
        "berkurang. Beberapa temuan kotoran di lorong produk segar dilaporkan pelanggan.",
        "Menambah jadwal pembersihan dan menempatkan daftar periksa kebersihan di setiap lorong."),
    "banjir_akses": (
        "Akses jalan menuju toko terganggu genangan air",
        "Genangan air setelah hujan deras menutup sebagian akses jalan menuju toko selama {hari} hari. "
        "Kunjungan menurun dan pengiriman barang dari pemasok sempat terlambat.",
        "Berkoordinasi dengan pengelola kawasan dan mengatur ulang jadwal pengiriman pemasok."),
}

KUNCI_ISSUE = list(ISSUES.keys())

# pengaruh kendala terhadap rating survei: (aspek, pengurangan)
ISSUE_RATING = {
    "antrean_kasir": [("pelayanan", 1.2)],
    "kurang_kasir": [("pelayanan", 1.0)],
    "ac_mati": [("pelayanan", 0.6)],
    "parkir_penuh": [("pelayanan", 0.5)],
    "kebersihan": [("kebersihan", 1.3)],
    "rak_kosong": [("ketersediaan", 1.3)],
    "chiller_rusak": [("ketersediaan", 0.8)],
    "banjir_akses": [("ketersediaan", 0.6)],
}

POS = ["Pelayanannya ramah dan cepat", "Toko bersih dan nyaman untuk belanja",
       "Barang lengkap dan harga bersaing", "Kasirnya sigap, tidak lama antre",
       "Sayur dan buahnya segar", "Lorong luas, mudah cari barang",
       "Petugas membantu dengan baik", "Promonya banyak, lumayan hemat",
       "Parkir luas dan aman", "Suka belanja di sini, selalu puas"]
NEU = ["Cukup baik, masih bisa ditingkatkan", "Biasa saja, tidak ada yang istimewa",
       "Harga standar, pelayanan lumayan", "Barangnya cukup lengkap tapi kadang kosong",
       "Lumayan, tapi kadang agak ramai"]
NEG = ["Kurang puas dengan pelayanannya", "Harus menunggu lama dan tidak ada yang membantu",
       "Toko kurang rapi, barang berantakan", "Harga tidak sesuai dengan label di rak",
       "Kecewa, mohon diperbaiki", "Pelayanan lambat dan petugas kurang ramah"]
ISSUE_PHRASE = {
    "antrean_kasir": ["Antrean kasir panjang sekali, hampir 20 menit", "Kasir cuma buka sedikit padahal ramai"],
    "rak_kosong": ["Rak {kat} kosong, barang yang dicari tidak ada", "Stok {kat} sering habis"],
    "chiller_rusak": ["Produk di chiller kurang dingin", "Daging dan susu di chiller terasa tidak dingin"],
    "ac_mati": ["AC mati, di dalam toko panas sekali", "Gerah, pendingin ruangan tidak berfungsi"],
    "kurang_kasir": ["Kasirnya kurang, antrean mengular", "Hanya satu kasir yang jaga"],
    "parkir_penuh": ["Parkiran penuh, susah cari tempat", "Sulit parkir kalau akhir pekan"],
    "kebersihan": ["Toiletnya kotor", "Lantai licin dan kurang bersih"],
    "banjir_akses": ["Jalan menuju toko banjir, sulit sampai", "Akses ke toko tergenang"],
}


# ---------------------------------------------------------------- format berkas cabang

def d_iso(y, m, d):
    return f"{y:04d}-{m:02d}-{d:02d}"


def d_slash(y, m, d):
    return f"{d:02d}/{m:02d}/{y:04d}"


def d_compact(y, m, d):
    return f"{y:04d}{m:02d}{d:02d}"


def d_idmon(y, m, d):
    return f"{d:02d}-{BULAN3[m - 1]}-{y % 100:02d}"


def a_plain(v):
    return "" if pd.isna(v) else str(int(v))


def a_rp(v):
    return "" if pd.isna(v) else "Rp " + f"{int(v):,}".replace(",", ".")


def a_komadesimal(v):
    return "" if pd.isna(v) else f"{v:.2f}".replace(".", ",")


STYLES = [
    dict(cols=["tanggal", "kode_cabang", "kategori", "penjualan_rp"], sep=",", enc="utf-8",
         date=d_iso, amt=a_plain, cat=lambda nama, fam: nama, code=lambda k: k),
    dict(cols=["Tgl", "Cabang", "Kategori Produk", "Omzet"], sep=";", enc="utf-8-sig",
         date=d_slash, amt=a_rp, cat=lambda nama, fam: nama.upper(), code=lambda k: k.replace("-", " ")),
    dict(cols=["date", "branch", "category", "sales_idr"], sep=",", enc="utf-8",
         date=d_compact, amt=a_plain, cat=lambda nama, fam: fam.title(), code=lambda k: k.lower().replace("-", "_")),
    dict(cols=["TANGGAL", "KODE", "JENIS", "PENJUALAN"], sep=";", enc="utf-8",
         date=d_idmon, amt=a_komadesimal, cat=lambda nama, fam: "  " + nama.lower() + " ",
         code=lambda k: k.replace("-", "")),
]
STYLE_NOTE = [
    "gaya 1: pemisah koma, tanggal YYYY-MM-DD, angka polos, kode seperti SMG-01",
    "gaya 2: pemisah titik koma, BOM UTF-8, tanggal DD/MM/YYYY, 'Rp 1.234.567', kategori huruf besar, kode 'SMG 01'",
    "gaya 3: pemisah koma, kolom berbahasa Inggris, tanggal YYYYMMDD, kategori nama Favorita, kode 'smg_01'",
    "gaya 4: pemisah titik koma, tanggal DD-Mon-YY, desimal koma, kategori huruf kecil dengan spasi, kode 'SMG01'",
]


def rupiah(v):
    return "Rp " + f"{int(round(v)):,}".replace(",", ".")


# ---------------------------------------------------------------- langkah-langkah

def baca_data(input_dir, months, shift_years, jendela=None):
    train = pd.read_csv(os.path.join(input_dir, "train.csv"),
                        usecols=["date", "store_nbr", "family", "sales"], parse_dates=["date"])
    stores = pd.read_csv(os.path.join(input_dir, "stores.csv"))
    trans = pd.read_csv(os.path.join(input_dir, "transactions.csv"), parse_dates=["date"])

    if jendela:
        awal, batas = pd.Timestamp(jendela[0]), pd.Timestamp(jendela[1])
        train = train[(train["date"] >= awal) & (train["date"] <= batas)]
        trans = trans[(trans["date"] >= awal) & (trans["date"] <= batas)]
        return train, stores, trans

    akhir = train["date"].max()
    bln_akhir = akhir.to_period("M")
    if akhir < bln_akhir.end_time.normalize():
        bln_akhir = bln_akhir - 1
    periode = pd.period_range(end=bln_akhir, periods=months, freq="M")
    awal, batas = periode[0].start_time, bln_akhir.end_time.normalize()

    train = train[(train["date"] >= awal) & (train["date"] <= batas)]
    trans = trans[(trans["date"] >= awal) & (trans["date"] <= batas)]
    return train, stores, trans


def pilih_cabang(stores, jumlah):
    """Satu toko per kota (kota dengan toko terbanyak lebih dulu); lanjut putaran kedua bila perlu."""
    jml_kota = stores.groupby("city").size()
    baris = []
    for kota, g in stores.groupby("city"):
        for urut, nomor in enumerate(sorted(g["store_nbr"])):
            baris.append((urut, -jml_kota[kota], kota, int(nomor)))
    baris.sort()
    terpilih = baris[:jumlah]

    master = []
    urut_kota = {}
    for _, _, kota, nomor in sorted(terpilih, key=lambda t: (-jml_kota[t[2]], t[2], t[3])):
        kota_id, prov, kode3 = KOTA.get(kota, (kota, "Tidak diketahui", kota[:3].upper()))
        urut_kota[kota] = urut_kota.get(kota, 0) + 1
        kode = f"{kode3}-{urut_kota[kota]:02d}"
        info = stores[stores["store_nbr"] == nomor].iloc[0]
        master.append(dict(kode_cabang=kode, nama_cabang=f"Supermarket {kota_id} {urut_kota[kota]}",
                           kota=kota_id, provinsi=prov, tipe_toko=info["type"], klaster=int(info["cluster"]),
                           store_nbr_asal=nomor))
    return pd.DataFrame(master)


def geser_tanggal(df, tahun):
    if isinstance(tahun, pd.Timedelta):
        df = df.copy()
        df["date"] = df["date"] + tahun
        return df
    if tahun == 0:
        return df
    tgl = pd.to_datetime(dict(year=df["date"].dt.year + tahun, month=df["date"].dt.month,
                              day=df["date"].dt.day), errors="coerce")
    df = df.copy()
    df["date"] = tgl
    return df.dropna(subset=["date"])


def buat_log(kombinasi, kode_cabang, rng):
    """kombinasi: DataFrame (kode_cabang, date). Mengembalikan log setoran harian."""
    lemah = set(rng.choice(kode_cabang, size=max(1, len(kode_cabang) // 4), replace=False))
    baris = []
    for kode, tgl in kombinasi.itertuples(index=False):
        p_hilang, p_telat = (0.03, 0.18) if kode in lemah else (0.01, 0.05)
        r = rng.random()
        tenggat = pd.Timestamp(tgl) + pd.Timedelta(days=1, hours=6)
        if r < p_hilang:
            status, waktu = "TIDAK_ADA", ""
        elif r < p_hilang + p_telat:
            status = "TERLAMBAT"
            if rng.random() < 0.7:
                w = tenggat + pd.Timedelta(minutes=int(rng.integers(5, 480)))
            else:
                w = pd.Timestamp(tgl) + pd.Timedelta(days=2, hours=int(rng.integers(7, 13)),
                                                      minutes=int(rng.integers(0, 60)))
            waktu = w.strftime("%Y-%m-%d %H:%M:%S")
        else:
            status = "TEPAT_WAKTU"
            if rng.random() < 0.3:
                w = pd.Timestamp(tgl) + pd.Timedelta(hours=int(rng.integers(20, 24)), minutes=int(rng.integers(0, 60)))
            else:
                w = pd.Timestamp(tgl) + pd.Timedelta(days=1, minutes=int(rng.integers(5, 355)))
            waktu = w.strftime("%Y-%m-%d %H:%M:%S")
        baris.append((kode, pd.Timestamp(tgl).strftime("%Y-%m-%d"), waktu, status,
                      tenggat.strftime("%Y-%m-%d %H:%M:%S")))
    log = pd.DataFrame(baris, columns=["kode_cabang", "tanggal_data", "waktu_diterima", "status", "tenggat"])
    return log, sorted(lemah)


def tulis_cabang(sales, master, out_dir, seed, cacat):
    folder = os.path.join(out_dir, "penjualan_cabang")
    os.makedirs(folder, exist_ok=True)
    catatan = []
    for i, kode in enumerate(master["kode_cabang"]):
        st = STYLES[i % len(STYLES)]
        catatan.append((kode, STYLE_NOTE[i % len(STYLES)]))
        df = sales[sales["kode_cabang"] == kode].sort_values(["date", "kategori"]).reset_index(drop=True)
        rng = np.random.default_rng([seed, i])
        n = len(df)
        df["y"], df["m"], df["d"] = df["date"].dt.year, df["date"].dt.month, df["date"].dt.day
        df["omzet_out"] = df["omzet"].astype(float)
        df["ord"] = np.arange(n)

        u = rng.random((4, n))
        m_null = u[0] < 0.003
        m_neg = (~m_null) & (u[1] < 0.001) & (df["omzet"] > 0)
        m_bad = (~m_null) & (~m_neg) & (u[2] < 0.001)
        m_dup = (~m_null) & (~m_neg) & (~m_bad) & (u[3] < 0.002)

        df.loc[m_null, "omzet_out"] = np.nan
        df.loc[m_neg, "omzet_out"] = -df.loc[m_neg, "omzet"]
        df["tgl_buruk"] = m_bad.values
        dup = df[m_dup].copy()
        df = pd.concat([df, dup]).sort_values("ord", kind="mergesort").reset_index(drop=True)

        cacat.append((kode, "omzet_kosong", int(m_null.sum()), float(sum_by_mask(sales, kode, m_null))))
        cacat.append((kode, "omzet_negatif", int(m_neg.sum()), float(sum_by_mask(sales, kode, m_neg))))
        cacat.append((kode, "tanggal_tidak_valid", int(m_bad.sum()), float(sum_by_mask(sales, kode, m_bad))))
        cacat.append((kode, "baris_ganda", int(m_dup.sum()), float(sum_by_mask(sales, kode, m_dup))))

        tgl_txt = [st["date"](r.y, 2, 30) if r.tgl_buruk else st["date"](r.y, r.m, r.d)
                   for r in df[["y", "m", "d", "tgl_buruk"]].itertuples(index=False)]
        out = pd.DataFrame({
            st["cols"][0]: tgl_txt,
            st["cols"][1]: st["code"](kode),
            st["cols"][2]: [st["cat"](nm, fm) for nm, fm in zip(df["nama"], df["family"])],
            st["cols"][3]: [st["amt"](v) for v in df["omzet_out"]],
        })
        out.to_csv(os.path.join(folder, f"penjualan_{kode}.csv"), sep=st["sep"], index=False, encoding=st["enc"])
    return catatan


def sum_by_mask(sales, kode, mask):
    """Jumlah omzet asli baris yang terkena cacat (mask sejajar dengan urutan baris cabang yang sudah diurutkan)."""
    df = sales[sales["kode_cabang"] == kode].sort_values(["date", "kategori"]).reset_index(drop=True)
    return df.loc[np.asarray(mask), "omzet"].sum()


def buat_survei(master, periode, isu, per_bulan, seed):
    rng = np.random.default_rng([seed, 999])
    baris, no = [], 0
    for kode in master["kode_cabang"]:
        for ym in periode:
            aktif = isu.get((kode, ym), [])
            for _ in range(per_bulan):
                no += 1
                hari = int(rng.integers(1, ym.days_in_month + 1))
                tgl = pd.Timestamp(year=ym.year, month=ym.month, day=hari)
                nilai = {a: rng.normal(4.2, 0.7) for a in ("pelayanan", "kebersihan", "ketersediaan")}
                for it in aktif:
                    for aspek, kurang in ISSUE_RATING[it["kode"]]:
                        nilai[aspek] -= kurang
                r = {a: int(min(5, max(1, round(v)))) for a, v in nilai.items()}
                umum = int(round(sum(r.values()) / 3))
                if umum >= 4:
                    kalimat = list(rng.choice(POS, size=int(rng.integers(1, 3)), replace=False))
                elif umum == 3:
                    kalimat = [str(rng.choice(NEU))]
                else:
                    kalimat = [str(rng.choice(NEG))]
                for it in aktif:
                    if rng.random() < 0.5:
                        kalimat.append(str(rng.choice(ISSUE_PHRASE[it["kode"]])).format(kat=it["kat"].lower()))
                teks = ". ".join(kalimat)
                if rng.random() < 0.2:
                    teks = teks.lower()
                if rng.random() < 0.15:
                    teks = ""
                baris.append(dict(id_survei=f"SRV-{no:06d}", kode_cabang=kode, tanggal_survei=tgl.strftime("%Y-%m-%d"),
                                  channel=str(rng.choice(["kiosk", "QR kasir", "QR struk"])),
                                  rating_pelayanan=r["pelayanan"], rating_kebersihan=r["kebersihan"],
                                  rating_ketersediaan=r["ketersediaan"], rating_keseluruhan=umum, komentar=teks))
    df = pd.DataFrame(baris)
    n = len(df)
    # cacat: rating di luar rentang dan baris ganda
    bad = rng.random(n) < 0.01
    kolom = rng.choice(["rating_pelayanan", "rating_kebersihan", "rating_ketersediaan"], size=n)
    for idx in np.where(bad)[0]:
        df.loc[idx, kolom[idx]] = int(rng.choice([0, 6]))
    dup = df[rng.random(n) < 0.005]
    cacat = [("survei", "rating_tidak_valid", int(bad.sum())), ("survei", "baris_ganda", int(len(dup))),
             ("survei", "komentar_kosong", int((df["komentar"] == "").sum()))]
    df = pd.concat([df, dup]).sort_values("id_survei", kind="mergesort").reset_index(drop=True)
    return df, cacat


def tulis_pdf(folder, master, periode, isu, ringkas, tanggal_lap_seed):
    from reportlab import rl_config
    rl_config.invariant = 1
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import cm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    os.makedirs(folder, exist_ok=True)
    ss = getSampleStyleSheet()
    judul = ParagraphStyle("judul", parent=ss["Title"], fontSize=15, spaceAfter=2)
    sub = ParagraphStyle("sub", parent=ss["Normal"], alignment=1, fontSize=10, spaceAfter=10)
    h = ParagraphStyle("h", parent=ss["Heading3"], fontSize=11, spaceBefore=10, spaceAfter=4)
    p = ParagraphStyle("p", parent=ss["Normal"], fontSize=10, leading=14)
    rng = np.random.default_rng([tanggal_lap_seed, 7])
    jumlah = 0
    for ci, row in master.reset_index(drop=True).iterrows():
        kode = row["kode_cabang"]
        for ym in periode:
            rk = ringkas.get((kode, ym))
            daftar = isu.get((kode, ym), [])
            nama_file = f"LAP_{kode}_{ym.year}-{ym.month:02d}.pdf"
            doc = SimpleDocTemplate(os.path.join(folder, nama_file), pagesize=A4, leftMargin=2.2 * cm,
                                    rightMargin=2.2 * cm, topMargin=2 * cm, bottomMargin=2 * cm,
                                    title=f"Laporan Evaluasi {kode} {ym}", author="PT Swalayan Nusantara Ritel")
            el = [Paragraph("PT SWALAYAN NUSANTARA RITEL", judul),
                  Paragraph("Laporan Evaluasi Bulanan Cabang", sub)]
            info = Table([["Kode cabang", f": {kode}"], ["Cabang", f": {row['nama_cabang']}"],
                          ["Periode", f": {BULAN[ym.month - 1]} {ym.year}"],
                          ["Kepala cabang", f": {KEPALA[ci % len(KEPALA)]}"]], colWidths=[3.6 * cm, 12 * cm])
            info.setStyle(TableStyle([("FONTSIZE", (0, 0), (-1, -1), 10), ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                                      ("TOPPADDING", (0, 0), (-1, -1), 2)]))
            el += [info, Paragraph("1. Ringkasan Kinerja", h)]
            if rk:
                ribu = lambda v: f"{int(v):,}".replace(",", ".")
                el.append(Paragraph(
                    f"Pada {BULAN[ym.month - 1]} {ym.year}, cabang {row['kota']} mencatat omzet "
                    f"{rupiah(rk['realisasi'])} dari target {rupiah(rk['target'])}, atau pencapaian "
                    + f"{rk['pencapaian']:.1f}%".replace(".", ",") + f". Jumlah struk sebanyak {ribu(rk['struk'])} "
                    f"dengan rata-rata nilai per struk {rupiah(rk['basket'])}.", p))
            el.append(Paragraph("2. Kendala Operasional", h))
            if daftar:
                for no, it in enumerate(daftar, 1):
                    nm, uraian, _ = ISSUES[it["kode"]]
                    nm = nm.format(kat=it["kat"].lower())
                    uraian = uraian.format(kat=it["kat"].lower(), hari=it["hari"])
                    el.append(Paragraph(f"{no}. {nm}", ParagraphStyle("b", parent=p, fontName="Helvetica-Bold",
                                                                      spaceBefore=3)))
                    el.append(Paragraph(uraian, p))
            else:
                el.append(Paragraph("Tidak terdapat kendala operasional yang berarti pada periode ini.", p))
            el.append(Paragraph("3. Rencana Tindak Lanjut", h))
            if daftar:
                for no, it in enumerate(daftar, 1):
                    tl = ISSUES[it["kode"]][2].format(kat=it["kat"].lower())
                    el.append(Paragraph(f"{no}. {tl}", p))
            else:
                el.append(Paragraph("Operasional dilanjutkan sesuai rencana kerja bulanan.", p))
            tgl_lap = int(rng.integers(3, 8))
            bln_n = ym + 1
            el += [Spacer(1, 22),
                   Paragraph(f"Disusun pada {tgl_lap} {BULAN[bln_n.month - 1]} {bln_n.year}", p),
                   Spacer(1, 30), Paragraph(f"<b>{KEPALA[ci % len(KEPALA)]}</b><br/>Kepala Cabang", p)]
            doc.build(el)
            jumlah += 1
    return jumlah


def main():
    ap = argparse.ArgumentParser(description="Pembuat data tambahan proyek Enterprise Data System")
    ap.add_argument("--input-dir", required=True, help="folder berisi train.csv, stores.csv, transactions.csv")
    ap.add_argument("--out-dir", default="data_eds")
    ap.add_argument("--branches", type=int, default=12)
    ap.add_argument("--months", type=int, default=12)
    ap.add_argument("--survey-per-month", type=int, default=25)
    ap.add_argument("--shift-years", type=int, default=6,
                    help="geser tahun; 6 membuat 2016-2017 menjadi 2022-2023 dengan hari dalam pekan tetap sama")
    ap.add_argument("--window", nargs=3, metavar=("AWAL", "AKHIR", "TARGET_AWAL"),
                    help="pakai jendela tanggal sumber (YYYY-MM-DD) dan geser dengan selisih hari kelipatan 7 "
                         "ke TARGET_AWAL; contoh: --window 2013-01-07 2014-01-06 2022-08-01")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--no-pdf", action="store_true")
    a = ap.parse_args()

    out = a.out_dir
    if os.path.isdir(out):
        shutil.rmtree(out)
    os.makedirs(os.path.join(out, "referensi"), exist_ok=True)
    rng = np.random.default_rng(a.seed)

    print("Membaca data...")
    jendela = a.window[:2] if a.window else None
    geser = pd.Timestamp(a.window[2]) - pd.Timestamp(a.window[0]) if a.window else a.shift_years
    train, stores, trans = baca_data(a.input_dir, a.months, a.shift_years, jendela)
    # hanya toko yang beroperasi sepanjang periode (sebagian toko Favorita baru buka kemudian)
    hari_total = train["date"].nunique()
    aktif = train[train["sales"] > 0].groupby("store_nbr")["date"].nunique()
    aktif = set(aktif[aktif >= 0.95 * hari_total].index)
    stores = stores[stores["store_nbr"].isin(aktif)].copy()
    master = pilih_cabang(stores, a.branches)
    peta = dict(zip(master["store_nbr_asal"], master["kode_cabang"]))

    train = train[train["store_nbr"].isin(peta) & train["family"].isin(KAMUS_FAM)].copy()
    trans = trans[trans["store_nbr"].isin(peta)].copy()
    train = geser_tanggal(train, geser)
    trans = geser_tanggal(trans, geser)
    train["kode_cabang"] = train["store_nbr"].map(peta)
    trans["kode_cabang"] = trans["store_nbr"].map(peta)
    train["kategori"] = train["family"].map(lambda f: KAMUS_FAM[f][1])
    train["nama"] = train["family"].map(lambda f: KAMUS_FAM[f][2])
    harga = train["family"].map(lambda f: KAMUS_FAM[f][4])
    train["omzet"] = (train["sales"].clip(lower=0) * harga / 100).round() * 100

    # log setoran harian dan hari yang hilang
    kombinasi = train[["kode_cabang", "date"]].drop_duplicates().sort_values(["kode_cabang", "date"])
    log, lemah = buat_log(kombinasi, list(master["kode_cabang"]), rng)
    hilang = set(zip(log.loc[log["status"] == "TIDAK_ADA", "kode_cabang"],
                     pd.to_datetime(log.loc[log["status"] == "TIDAK_ADA", "tanggal_data"])))
    kunci = list(zip(train["kode_cabang"], train["date"]))
    train = train[[k not in hilang for k in kunci]].copy()
    kunci_t = list(zip(trans["kode_cabang"], trans["date"]))
    trans = trans[[k not in hilang for k in kunci_t]].copy()

    periode = sorted(train["date"].dt.to_period("M").unique())
    train["ym"] = train["date"].dt.to_period("M")
    trans["ym"] = trans["date"].dt.to_period("M")

    # target bulanan
    nyata = train.groupby(["kode_cabang", "ym"])["omzet"].sum()
    kodes = list(master["kode_cabang"])
    n_buruk, n_unggul = max(1, len(kodes) // 4), max(1, len(kodes) // 6)
    pilihan = list(rng.permutation(kodes))
    buruk, unggul = set(pilihan[:n_buruk]), set(pilihan[n_buruk:n_buruk + n_unggul])
    empat_akhir = set(periode[-4:])
    target = []
    for (kode, ym), nilai in nyata.items():
        f = 1 + rng.normal(0.02, 0.03)
        if kode in unggul:
            f = 0.93 + rng.normal(0, 0.03)
        if kode in buruk and ym in empat_akhir:
            f = 1.10 + rng.normal(0, 0.03)
        target.append(dict(kode_cabang=kode, tahun=ym.year, bulan=ym.month,
                           target_penjualan_rp=int(round(nilai * f, -5))))
    target = pd.DataFrame(target).sort_values(["kode_cabang", "tahun", "bulan"])

    struk = trans.groupby(["kode_cabang", "ym"])["transactions"].sum()
    ringkas, ref_rows = {}, []
    for t in target.itertuples(index=False):
        ym = pd.Period(year=t.tahun, month=t.bulan, freq="M")
        real = float(nyata[(t.kode_cabang, ym)])
        s = float(struk.get((t.kode_cabang, ym), 0))
        d = dict(realisasi=real, target=t.target_penjualan_rp, pencapaian=100 * real / t.target_penjualan_rp,
                 struk=s, basket=(real / s if s else 0))
        ringkas[(t.kode_cabang, ym)] = d
        ref_rows.append(dict(kode_cabang=t.kode_cabang, tahun=t.tahun, bulan=t.bulan,
                             realisasi_rp=int(real), target_rp=t.target_penjualan_rp,
                             pencapaian_pct=round(d["pencapaian"], 2), jumlah_struk=int(s),
                             rata2_nilai_struk_rp=int(round(d["basket"]))))

    # kendala operasional per cabang per bulan
    isu = {}
    nama_kat = [k[2] for k in KAMUS]
    for kode in kodes:
        for ym in periode:
            p = 0.55 if (kode in buruk and ym in empat_akhir) else 0.28
            daftar = []
            if rng.random() < p:
                jml = 1 if rng.random() < 0.8 else 2
                for key in rng.choice(KUNCI_ISSUE, size=jml, replace=False):
                    daftar.append(dict(kode=str(key), kat=str(rng.choice(nama_kat)), hari=int(rng.integers(1, 7))))
            isu[(kode, ym)] = daftar

    # ---- tulis berkas
    print("Menulis berkas penjualan per cabang...")
    cacat = []
    catatan = tulis_cabang(train, master, out, a.seed, cacat)

    tr = trans.sort_values(["kode_cabang", "date"])
    pd.DataFrame({"tanggal": tr["date"].dt.strftime("%Y-%m-%d"), "kode_cabang": tr["kode_cabang"],
                  "jumlah_struk": tr["transactions"].astype(int)}).sort_values(["tanggal", "kode_cabang"]) \
        .to_csv(os.path.join(out, "transaksi_harian_cabang.csv"), index=False)

    target.to_csv(os.path.join(out, "target_penjualan_bulanan.csv"), index=False)
    with pd.ExcelWriter(os.path.join(out, "target_penjualan_bulanan.xlsx"), engine="openpyxl") as xw:
        target.to_excel(xw, index=False, sheet_name="Target Bulanan")
        ws = xw.sheets["Target Bulanan"]
        for col, lebar in zip("ABCD", (14, 8, 8, 22)):
            ws.column_dimensions[col].width = lebar
        for row in ws.iter_rows(min_row=2, min_col=4, max_col=4):
            for c in row:
                c.number_format = "#,##0"

    log.to_csv(os.path.join(out, "log_setoran_harian.csv"), index=False)

    survei, cacat_s = buat_survei(master, periode, isu, a.survey_per_month, a.seed)
    survei.to_csv(os.path.join(out, "survei_kepuasan.csv"), index=False)

    master["kepala_cabang"] = [KEPALA[i % len(KEPALA)] for i in range(len(master))]
    master.to_csv(os.path.join(out, "master_cabang.csv"), index=False)
    pd.DataFrame([dict(kode_kategori=k[1], nama_standar=k[2], departemen=k[3], nama_asal_favorita=k[0],
                       harga_rata_rata_rp=k[4]) for k in KAMUS]).to_csv(
        os.path.join(out, "kamus_kategori.csv"), index=False)

    n_pdf = 0
    if not a.no_pdf:
        print("Membuat laporan PDF...")
        n_pdf = tulis_pdf(os.path.join(out, "laporan_kendala"), master, periode, isu, ringkas, a.seed)

    # ---- referensi (kunci jawaban)
    ref = os.path.join(out, "referensi")
    pd.DataFrame(ref_rows).to_csv(os.path.join(ref, "ringkasan_bulanan_referensi.csv"), index=False)
    kend = []
    for (kode, ym), daftar in isu.items():
        for it in daftar:
            kend.append(dict(kode_cabang=kode, tahun=ym.year, bulan=ym.month, kode_kendala=it["kode"],
                             nama_kendala=ISSUES[it["kode"]][0].format(kat=it["kat"].lower()),
                             kategori_terkait=it["kat"] if it["kode"] == "rak_kosong" else "",
                             durasi_hari=it["hari"]))
    pd.DataFrame(kend).to_csv(os.path.join(ref, "kendala_referensi.csv"), index=False)
    pd.DataFrame(cacat, columns=["kode_cabang", "jenis_cacat", "jumlah_baris", "omzet_asli_terdampak_rp"]).to_csv(
        os.path.join(ref, "cacat_penjualan_cabang.csv"), index=False)
    pd.DataFrame(cacat_s, columns=["sumber", "jenis_cacat", "jumlah_baris"]).to_csv(
        os.path.join(ref, "cacat_survei.csv"), index=False)
    pd.DataFrame(catatan, columns=["kode_cabang", "gaya_format"]).to_csv(
        os.path.join(ref, "gaya_format_cabang.csv"), index=False)
    ringkas_log = log.groupby(["kode_cabang", "status"]).size().unstack(fill_value=0).reset_index()
    ringkas_log.to_csv(os.path.join(ref, "ringkasan_log_setoran.csv"), index=False)

    with open(os.path.join(out, "README.txt"), "w", encoding="utf-8") as f:
        f.write(README.format(cabang=len(master), bulan=len(periode), awal=str(periode[0]), akhir=str(periode[-1]),
                              pdf=n_pdf, survei=len(survei), lemah=", ".join(lemah),
                              buruk=", ".join(sorted(buruk)), unggul=", ".join(sorted(unggul))))
    print(f"Selesai. {len(master)} cabang, {len(periode)} bulan ({periode[0]} sampai {periode[-1]}), "
          f"{n_pdf} PDF, {len(survei)} baris survei. Keluaran: {out}")


README = """DATA TAMBAHAN PROYEK ENTERPRISE DATA SYSTEM (data fiktif, dibuat dengan generate_eds_data.py)

Cabang: {cabang} | Periode: {awal} sampai {akhir} ({bulan} bulan)

Isi folder
- penjualan_cabang/        : satu CSV per cabang dengan 4 gaya format berbeda (lihat referensi/gaya_format_cabang.csv)
- transaksi_harian_cabang.csv : jumlah struk per cabang per hari
- target_penjualan_bulanan.xlsx / .csv : target bulanan per cabang (sintetis)
- log_setoran_harian.csv   : waktu berkas harian tiap cabang diterima; tenggat = H+1 pukul 06.00
- laporan_kendala/         : {pdf} PDF laporan evaluasi bulanan cabang
- survei_kepuasan.csv      : {survei} baris tanggapan survei (rating dan komentar bebas)
- master_cabang.csv, kamus_kategori.csv : data referensi untuk dimensi
- referensi/               : kunci jawaban untuk memeriksa hasil ETL dan Data Quality

Catatan penting
- Penjualan dan transaksi berasal dari dataset Corporacion Favorita (Ekuador). Toko dipetakan ke kota Indonesia,
  keluarga produk dipetakan ke kategori Indonesia, nilai dikonversi ke rupiah dengan harga rata-rata perkiraan,
  dan tanggal digeser ke Agu 2022–Jul 2023 (kelipatan 7 hari, sehingga hari dalam pekan tetap sama). Selebihnya sintetis. Jangan disajikan sebagai data nyata perusahaan.
- Cacat data sengaja disisipkan: omzet kosong, omzet negatif, tanggal tidak valid, baris ganda (berkas cabang);
  rating di luar rentang, baris ganda, komentar kosong (survei). Jumlahnya ada di folder referensi.
- Hari dengan status TIDAK_ADA pada log setoran tidak memiliki baris pada berkas penjualan dan transaksi.
- Cabang dengan koneksi lemah (sering terlambat): {lemah}
- Cabang dengan target tinggi pada 4 bulan terakhir (cenderung di bawah target): {buruk}
- Cabang dengan target rendah (cenderung melampaui target): {unggul}
- ringkasan_bulanan_referensi.csv dihitung dari data bersih sebelum cacat disisipkan. Total hasil ETL akan sedikit
  lebih rendah karena baris berisi omzet kosong, negatif, atau tanggal tidak valid ditolak. Selisihnya tercatat
  di referensi/cacat_penjualan_cabang.csv.
"""

if __name__ == "__main__":
    main()
