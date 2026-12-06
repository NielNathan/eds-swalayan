"""Tugas 3: pembacaan dan penyeragaman nilai (tanggal ISO, rupiah angka, kode dan kategori terpetakan)."""
import re

import numpy as np
import pandas as pd

from . import config


def parse_tanggal(seri, fmt):
    """Mengubah teks tanggal sesuai gaya cabang ke Timestamp; tanggal mustahil (30 Februari) menjadi NaT."""
    s = seri.astype(str).str.strip()
    if fmt == "iso":
        return pd.to_datetime(s, format="%Y-%m-%d", errors="coerce")
    if fmt == "dmy_garis_miring":
        return pd.to_datetime(s, format="%d/%m/%Y", errors="coerce")
    if fmt == "ymd_rapat":
        return pd.to_datetime(s, format="%Y%m%d", errors="coerce")
    if fmt == "dmy_singkatan":                              # 01-Agu-22
        def ubah(t):
            m = re.fullmatch(r"(\d{1,2})-([A-Za-z]{3})-(\d{2})", t)
            if not m or m.group(2).lower() not in config.BULAN_ID:
                return ""
            return f"{m.group(1)}-{config.BULAN_ID[m.group(2).lower()]:02d}-{m.group(3)}"
        return pd.to_datetime(s.map(ubah), format="%d-%m-%y", errors="coerce")
    raise ValueError(f"format tanggal tidak dikenal: {fmt}")


def parse_rupiah(seri, fmt):
    """Awalan Rp dan pemisah ribuan dibuang, koma desimal menjadi titik. Kosong atau tak terbaca -> NaN."""
    s = seri.astype(str).str.replace(r"(?i)rp|\s", "", regex=True)
    if fmt == "rp_titik":
        s = s.str.replace(".", "", regex=False)
    elif fmt == "desimal_koma":
        s = s.str.replace(".", "", regex=False).str.replace(",", ".", regex=False)
    return pd.to_numeric(s.replace("", np.nan), errors="coerce")


def norm_kode(x):
    """Spasi, garis bawah, dan tanda hubung dibuang, huruf dibesarkan: 'smg_01' -> 'SMG01'."""
    return re.sub(r"[\s_\-]", "", str(x)).upper()


def norm_kategori(x):
    return re.sub(r"\s+", " ", str(x)).strip().lower()


def bersihkan_komentar(x):
    x = re.sub(r"\s+", " ", str(x or "")).strip().lower()
    return x if x else "tidak ada komentar"


def label_topik(komentar):
    """Topik berdasarkan kata kunci; topik dengan kecocokan terbanyak menang (seri -> urutan di config.TOPIK)."""
    if komentar == "tidak ada komentar":
        return None
    k = komentar + " "
    skor = {t: sum(1 for kw in kws if kw in k) for t, kws in config.TOPIK.items()}
    terbaik = max(skor.values())
    if terbaik == 0:
        return "umum"
    return next(t for t, v in skor.items() if v == terbaik)


def status_setoran(waktu_diterima, tenggat):
    """TIDAK_ADA bila belum diterima; TERLAMBAT bila melewati tenggat H+1 pukul 06.00."""
    if pd.isna(waktu_diterima):
        return "TIDAK_ADA"
    return "TERLAMBAT" if waktu_diterima > tenggat else "TEPAT_WAKTU"


def pecah_kendala(teks, kendala_kunci, produk_nama):
    """Mengambil butir bernomor di antara judul 'Kendala Operasional' dan 'Rencana Tindak Lanjut'.
    Mengembalikan (daftar butir, status) dengan status 'ok' | 'tidak_terbaca'.
    Tiap butir: dict(kode_kendala, kategori_terkait, durasi_hari)."""
    m = re.search(r"Kendala Operasional\s*\n(.*?)\n\s*\d+\.\s*Rencana Tindak Lanjut", teks, re.S)
    if not m:
        return [], "tidak_terbaca"
    bagian = m.group(1).strip()
    if re.search(r"tidak terdapat kendala", bagian, re.I):
        return [], "ok"
    # butir = baris berawalan "n. judul"; baris sesudahnya = uraian sampai butir berikutnya
    butir, judul, uraian = [], None, []
    for baris in bagian.splitlines():
        h = re.match(r"^\s*(\d+)\.\s+(.+)$", baris)
        if h:
            if judul:
                butir.append((judul, " ".join(uraian)))
            judul, uraian = h.group(2).strip(), []
        else:
            uraian.append(baris.strip())
    if judul:
        butir.append((judul, " ".join(uraian)))
    hasil = {}
    for judul, isi in butir:
        kode = next((k for k, kws in kendala_kunci.items() if any(kw in judul.lower() for kw in kws)), None)
        if kode is None:
            continue                                        # jenis tidak dikenal: dilewati dan dilaporkan pemanggil
        kat = "UMUM"
        if kode == "rak_kosong":
            c = re.search(r"kategori\s+(.+?)\s*$", judul, re.I)
            if c:
                kat = produk_nama.get(c.group(1).strip().lower(), c.group(1).strip().title())
        d = re.search(r"selama (\d+) hari", isi)
        hasil[(kode, kat)] = dict(kode_kendala=kode, kategori_terkait=kat,
                                  durasi_hari=int(d.group(1)) if d else None)
    return list(hasil.values()), "ok"
