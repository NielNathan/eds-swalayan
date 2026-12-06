"""Tugas 1 dan 2: catat status setoran, lalu salin semua berkas sumber ke staging tanpa mengubah isinya.
Semua nilai disimpan sebagai teks supaya nilai aneh tidak hilang saat dibaca."""
import re
import shutil
from datetime import datetime
from pathlib import Path

import pandas as pd

from .db import salin_ke_tabel


def _baca_csv(path, sep=",", enc="utf-8"):
    return pd.read_csv(path, sep=sep, encoding=enc, dtype=str, keep_default_na=False,
                       na_filter=False, skipinitialspace=False)


def _pindah_ke_galat(path, input_dir):
    galat = Path(input_dir) / "galat"
    galat.mkdir(exist_ok=True)
    shutil.move(str(path), str(galat / Path(path).name))


def _ganti_isi(cur, tabel, sumber_file, kolom, baris):
    """Idempoten: baris lama dari berkas yang sama dihapus dulu, lalu diisi ulang."""
    cur.execute(f"DELETE FROM {tabel} WHERE sumber_file = %s", (sumber_file,))
    salin_ke_tabel(cur, tabel, kolom, baris)


def muat_log_setoran(conn, input_dir):
    """Tugas 1: log setoran = catatan waktu berkas harian tiap cabang diterima."""
    path = Path(input_dir) / "log_setoran_harian.csv"
    df = _baca_csv(path)
    baris = [(path.name, i + 2, r.kode_cabang, r.tanggal_data, r.waktu_diterima, r.status, r.tenggat)
             for i, r in enumerate(df.itertuples())]
    with conn.cursor() as cur:
        _ganti_isi(cur, "staging.stg_log_setoran", path.name,
                   ["sumber_file", "nomor_baris", "kode_cabang", "tanggal_data", "waktu_diterima", "status", "tenggat"], baris)
    conn.commit()
    return len(baris)


def muat_penjualan(conn, input_dir, laporan):
    """Satu CSV per cabang; pemisah, penyandian, dan nama kolom diambil dari dwh.konfigurasi_format_cabang."""
    with conn.cursor() as cur:
        cur.execute("SELECT kode_cabang, pemisah, penyandian, nama_kolom FROM dwh.konfigurasi_format_cabang")
        konf = {r[0]: r[1:] for r in cur.fetchall()}
    total = 0
    for path in sorted((Path(input_dir) / "penjualan_cabang").glob("penjualan_*.csv")):
        kode = re.match(r"penjualan_(.+)\.csv", path.name).group(1)
        try:
            sep, enc, kolom = konf[kode]                       # KeyError bila cabang belum dikonfigurasi
            df = _baca_csv(path, sep, enc)
            if list(df.columns) != list(kolom):
                raise ValueError(f"kolom {list(df.columns)} tidak sama dengan konfigurasi {list(kolom)}")
        except Exception as e:                                  # berkas rusak: pindah ke galat, cabang lain tetap jalan
            laporan.append(f"GALAT {path.name}: {e}")
            _pindah_ke_galat(path, input_dir)
            continue
        baris = [(path.name, i + 2, a, b, c, d) for i, (a, b, c, d) in enumerate(df.itertuples(index=False, name=None))]
        with conn.cursor() as cur:
            _ganti_isi(cur, "staging.stg_penjualan", path.name,
                       ["sumber_file", "nomor_baris", "tanggal", "cabang", "kategori", "omzet"], baris)
        conn.commit()
        total += len(baris)
    return total


def muat_transaksi(conn, input_dir):
    path = Path(input_dir) / "transaksi_harian_cabang.csv"
    df = _baca_csv(path)
    baris = [(path.name, i + 2, r.tanggal, r.kode_cabang, r.jumlah_struk) for i, r in enumerate(df.itertuples())]
    with conn.cursor() as cur:
        _ganti_isi(cur, "staging.stg_transaksi", path.name,
                   ["sumber_file", "nomor_baris", "tanggal", "kode_cabang", "jumlah_struk"], baris)
    conn.commit()
    return len(baris)


def muat_target(conn, input_dir):
    """openpyxl untuk berkas Excel; CSV sebagai cadangan."""
    xlsx = Path(input_dir) / "target_penjualan_bulanan.xlsx"
    csv = Path(input_dir) / "target_penjualan_bulanan.csv"
    try:
        from openpyxl import load_workbook
        ws = load_workbook(xlsx, read_only=True, data_only=True).active
        rows = list(ws.iter_rows(values_only=True))
        sumber = xlsx.name
        data = [tuple("" if v is None else str(v) for v in r[:4]) for r in rows[1:] if any(v is not None for v in r)]
    except Exception:
        df = _baca_csv(csv)
        sumber = csv.name
        data = [tuple(r) for r in df.itertuples(index=False, name=None)]
    baris = [(sumber, i + 2, *r) for i, r in enumerate(data)]
    with conn.cursor() as cur:
        cur.execute("DELETE FROM staging.stg_target")           # satu versi target berlaku pada satu waktu
        salin_ke_tabel(cur, "staging.stg_target",
                       ["sumber_file", "nomor_baris", "kode_cabang", "tahun", "bulan", "target_penjualan_rp"], baris)
    conn.commit()
    return len(baris)


def muat_survei(conn, input_dir):
    path = Path(input_dir) / "survei_kepuasan.csv"
    df = _baca_csv(path)
    kol = ["id_survei", "kode_cabang", "tanggal_survei", "channel", "rating_pelayanan", "rating_kebersihan",
           "rating_ketersediaan", "rating_keseluruhan", "komentar"]
    baris = [(path.name, i + 2, *r) for i, r in enumerate(df[kol].itertuples(index=False, name=None))]
    with conn.cursor() as cur:
        _ganti_isi(cur, "staging.stg_survei", path.name, ["sumber_file", "nomor_baris", *kol], baris)
    conn.commit()
    return len(baris)


def muat_pdf(conn, input_dir, laporan):
    """pdfplumber membaca teks per halaman; teks utuh disimpan beserta nama berkas."""
    import pdfplumber
    total = 0
    for path in sorted((Path(input_dir) / "laporan_kendala").glob("LAP_*.pdf")):
        m = re.match(r"LAP_(.+)_(\d{4}-\d{2})\.pdf", path.name)
        try:
            with pdfplumber.open(path) as pdf:
                teks = "\n".join((p.extract_text() or "") for p in pdf.pages)
            if not m:
                raise ValueError("nama berkas tidak sesuai pola LAP_<kode>_<yyyy>-<mm>.pdf")
        except Exception as e:
            laporan.append(f"GALAT {path.name}: {e}")
            _pindah_ke_galat(path, input_dir)
            continue
        with conn.cursor() as cur:
            cur.execute("DELETE FROM staging.stg_laporan_pdf WHERE sumber_file=%s", (path.name,))
            cur.execute("INSERT INTO staging.stg_laporan_pdf (sumber_file, kode_cabang, periode, teks_penuh) VALUES (%s,%s,%s,%s)",
                        (path.name, m.group(1), m.group(2), teks))
        total += 1
    conn.commit()
    return total
