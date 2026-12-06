"""Tugas 5 dan 6: muat dimensi, lalu tabel fakta, lalu hitung agregasi harian dan bulanan.
Pemuatan per hari data dilakukan dalam satu transaksi; kegagalan membatalkan (rollback) hari itu saja.
Idempotensi: fakta harian dihapus dan dimasukkan ulang per (cabang_key, tanggal);
fakta bulanan per (cabang_key, awal_bulan)."""
import csv
from datetime import date, datetime, timedelta

import pandas as pd
import psycopg2.extras

from . import config
from .db import salin_ke_tabel


def wk(d):
    """waktu_key berbentuk YYYYMMDD"""
    return d.year * 10000 + d.month * 100 + d.day


# ---------------------------------------------------------------- dimensi
def muat_dimensi(conn, input_dir, awal=date(2022, 1, 1), akhir=date(2024, 12, 31)):
    from pathlib import Path
    with conn.cursor() as cur:
        with open(Path(input_dir) / "master_cabang.csv", encoding="utf-8-sig") as f:
            for r in csv.DictReader(f):
                cur.execute("""INSERT INTO dwh.dim_cabang (kode_cabang,nama_cabang,kota,provinsi,tipe_toko,klaster,kepala_cabang)
                               VALUES (%(kode_cabang)s,%(nama_cabang)s,%(kota)s,%(provinsi)s,%(tipe_toko)s,%(klaster)s,%(kepala_cabang)s)
                               ON CONFLICT (kode_cabang) DO UPDATE SET nama_cabang=EXCLUDED.nama_cabang, kota=EXCLUDED.kota,
                                 provinsi=EXCLUDED.provinsi, tipe_toko=EXCLUDED.tipe_toko, klaster=EXCLUDED.klaster,
                                 kepala_cabang=EXCLUDED.kepala_cabang""", r)
        with open(Path(input_dir) / "kamus_kategori.csv", encoding="utf-8-sig") as f:
            for r in csv.DictReader(f):
                cur.execute("""INSERT INTO dwh.dim_produk (kode_kategori,nama_standar,departemen)
                               VALUES (%(kode_kategori)s,%(nama_standar)s,%(departemen)s)
                               ON CONFLICT (kode_kategori) DO UPDATE SET nama_standar=EXCLUDED.nama_standar,
                                 departemen=EXCLUDED.departemen""", r)
        with open(config.KONFIG_DIR / "dim_kendala.csv", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                cur.execute("""INSERT INTO dwh.dim_kendala (kode_kendala,nama_kendala,kelompok)
                               VALUES (%(kode_kendala)s,%(nama_kendala)s,%(kelompok)s)
                               ON CONFLICT (kode_kendala) DO UPDATE SET nama_kendala=EXCLUDED.nama_kendala,
                                 kelompok=EXCLUDED.kelompok""", r)
        # dim_waktu: kolom turunan hari dalam pekan, nomor minggu, bulan, kuartal
        baris, d = [], awal
        while d <= akhir:
            baris.append((wk(d), d, config.HARI_ID[d.weekday()], d.isocalendar()[1], d.month, (d.month - 1) // 3 + 1, d.year))
            d += timedelta(days=1)
        psycopg2.extras.execute_values(cur, """INSERT INTO dwh.dim_waktu (waktu_key,tanggal,hari_pekan,nomor_minggu,bulan,kuartal,tahun)
                                               VALUES %s ON CONFLICT (waktu_key) DO NOTHING""", baris)
    conn.commit()


def muat_konfigurasi_format(conn):
    gaya = {}
    with open(config.KONFIG_DIR / "gaya_format.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            gaya[int(r["gaya"])] = r
    with conn.cursor() as cur, open(config.KONFIG_DIR / "konfigurasi_format_cabang.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            g = gaya[int(r["gaya"])]
            cur.execute("""INSERT INTO dwh.konfigurasi_format_cabang (kode_cabang,gaya,pemisah,penyandian,nama_kolom,format_tanggal,format_rupiah)
                           VALUES (%s,%s,%s,%s,%s,%s,%s)
                           ON CONFLICT (kode_cabang) DO UPDATE SET gaya=EXCLUDED.gaya, pemisah=EXCLUDED.pemisah,
                             penyandian=EXCLUDED.penyandian, nama_kolom=EXCLUDED.nama_kolom,
                             format_tanggal=EXCLUDED.format_tanggal, format_rupiah=EXCLUDED.format_rupiah""",
                        (r["kode_cabang"], int(r["gaya"]), g["pemisah"], g["penyandian"], g["nama_kolom"].split("|"),
                         g["format_tanggal"], g["format_rupiah"]))
    conn.commit()


# ---------------------------------------------------------------- karantina dan hasil cek
def simpan_karantina(conn, kar):
    """Idempoten: baris yang dievaluasi ulang menggantikan catatan karantina lamanya."""
    if kar is None or kar.empty:
        return 0
    with conn.cursor() as cur:
        for (sumber, sumber_file), g in kar.groupby(["sumber", "sumber_file"]):
            cur.execute("DELETE FROM karantina.karantina_baris WHERE sumber=%s AND sumber_file=%s AND nomor_baris = ANY(%s)",
                        (sumber, sumber_file, [int(x) for x in g["nomor_baris"]]))
        salin_ke_tabel(cur, "karantina.karantina_baris",
                       ["sumber", "sumber_file", "nomor_baris", "kode_aturan", "alasan", "isi_baris"],
                       kar[["sumber", "sumber_file", "nomor_baris", "kode_aturan", "alasan", "isi_baris"]].itertuples(index=False, name=None))
    conn.commit()
    return len(kar)


def simpan_hasil_cek(conn, hasil):
    if hasil.empty:
        return
    h = hasil.groupby(["tanggal_data", "kode_cabang", "kode_aturan"], as_index=False)[["baris_diperiksa", "baris_melanggar"]].sum()
    h["skor_pct"] = ((h["baris_diperiksa"] - h["baris_melanggar"]) / h["baris_diperiksa"] * 100).round(2)
    with conn.cursor() as cur:
        psycopg2.extras.execute_values(cur, """INSERT INTO dwh.dq_hasil_cek
            (tanggal_data,kode_cabang,kode_aturan,baris_diperiksa,baris_melanggar,skor_pct) VALUES %s
            ON CONFLICT (tanggal_data,kode_cabang,kode_aturan) DO UPDATE SET baris_diperiksa=EXCLUDED.baris_diperiksa,
              baris_melanggar=EXCLUDED.baris_melanggar, skor_pct=EXCLUDED.skor_pct, waktu_cek=now()""",
            [(r.tanggal_data, r.kode_cabang, r.kode_aturan, int(r.baris_diperiksa), int(r.baris_melanggar), float(r.skor_pct))
             for r in h.itertuples()], page_size=2000)
    conn.commit()


# ---------------------------------------------------------------- fakta harian
def siap_agregasi(tanggal, log_hari, sekarang):
    """Agregasi harian dihitung setelah semua cabang menyetor, atau setelah batas waktu (H+1 06.00) terlewat."""
    batas = datetime.combine(tanggal, datetime.min.time()) + timedelta(days=config.BATAS_HARI, hours=config.BATAS_JAM)
    semua_masuk = (log_hari["status"] != "TIDAK_ADA").all() and len(log_hari) > 0
    return semua_masuk or sekarang >= batas


def muat_hari(conn, tanggal, penjualan, transaksi, log_hari, survei, key_cabang, key_produk, sumber_log, sekarang):
    """Satu transaksi basis data untuk satu hari data. Mengembalikan jumlah baris fakta yang dimuat."""
    if not siap_agregasi(tanggal, log_hari, sekarang):
        return 0
    k_waktu = wk(tanggal)
    cabang_keys = [key_cabang[c] for c in log_hari["kode_cabang"] if c in key_cabang]
    dimuat = 0
    try:
        with conn.cursor() as cur:
            # fakta penjualan: hapus lalu masukkan ulang untuk (cabang_key, tanggal)
            cur.execute("DELETE FROM dwh.fact_penjualan_harian WHERE waktu_key=%s AND cabang_key = ANY(%s)", (k_waktu, cabang_keys))
            if not penjualan.empty:
                baris = [(key_cabang[r.kode_cabang], key_produk[r.kode_kategori], k_waktu, int(r.omzet_rp), r.sumber_file)
                         for r in penjualan.itertuples()]
                psycopg2.extras.execute_values(cur, """INSERT INTO dwh.fact_penjualan_harian
                    (cabang_key,produk_key,waktu_key,omzet_rp,sumber_file) VALUES %s""", baris, page_size=2000)
                dimuat += len(baris)
            # fakta kinerja harian (agregasi): semua cabang di log tetap punya baris, termasuk TIDAK_ADA
            cur.execute("DELETE FROM dwh.fact_kinerja_cabang WHERE waktu_key=%s AND cabang_key = ANY(%s)", (k_waktu, cabang_keys))
            struk = dict(zip(transaksi["kode_cabang"], transaksi["jumlah_struk"])) if not transaksi.empty else {}
            kin = [(key_cabang[r.kode_cabang], k_waktu, struk.get(r.kode_cabang), r.status,
                    None if pd.isna(r.waktu_diterima) else r.waktu_diterima.to_pydatetime(), sumber_log)
                   for r in log_hari.itertuples() if r.kode_cabang in key_cabang]
            cur.execute("CREATE TEMP TABLE IF NOT EXISTS tmp_kinerja (cabang_key int, waktu_key int, jumlah_struk int, "
                        "status text, waktu_diterima timestamp, sumber_file text) ON COMMIT DELETE ROWS")
            if kin:
                psycopg2.extras.execute_values(cur, "INSERT INTO tmp_kinerja VALUES %s", kin)
            cur.execute("""
                INSERT INTO dwh.fact_kinerja_cabang
                  (cabang_key,waktu_key,omzet_total_rp,jumlah_struk,rata2_nilai_struk_rp,status_setoran,waktu_diterima,sumber_file)
                SELECT t.cabang_key, t.waktu_key,
                       CASE WHEN t.status='TIDAK_ADA' THEN NULL ELSE p.omzet END,
                       t.jumlah_struk,
                       round(CASE WHEN t.status='TIDAK_ADA' THEN NULL ELSE p.omzet END / NULLIF(t.jumlah_struk,0)),
                       t.status, t.waktu_diterima, t.sumber_file
                FROM tmp_kinerja t
                LEFT JOIN (SELECT cabang_key, waktu_key, sum(omzet_rp) AS omzet FROM dwh.fact_penjualan_harian
                           WHERE waktu_key=%s GROUP BY 1,2) p USING (cabang_key, waktu_key)""", (k_waktu,))
            dimuat += len(kin)
            # survei pada hari itu
            if not survei.empty:
                cur.execute("DELETE FROM dwh.fact_survei WHERE survei_id = ANY(%s)", (list(survei["survei_id"]),))
                sv = [(r.survei_id, key_cabang[r.kode_cabang], k_waktu, r.channel, r.rating_pelayanan, r.rating_kebersihan,
                       r.rating_ketersediaan, r.rating_keseluruhan, r.komentar, None if pd.isna(r.topik) else r.topik, r.sumber_file)
                      for r in survei.itertuples()]
                psycopg2.extras.execute_values(cur, """INSERT INTO dwh.fact_survei
                    (survei_id,cabang_key,waktu_key,channel,rating_pelayanan,rating_kebersihan,rating_ketersediaan,
                     rating_keseluruhan,komentar,topik,sumber_file) VALUES %s""", sv)
                dimuat += len(sv)
        conn.commit()
    except Exception:
        conn.rollback()                                     # data dwh kembali ke kondisi sebelumnya; pipeline dapat diulang
        raise
    return dimuat


# ---------------------------------------------------------------- fakta bulanan
def muat_target_bulanan(conn, target, key_cabang, bulan_awal_list):
    """Target dari stg_target; realisasi = jumlah omzet_total_rp bulan itu dari fact_kinerja_cabang."""
    dimuat = 0
    with conn.cursor() as cur:
        for awal in bulan_awal_list:
            k = wk(awal)
            sub = target[(target["tahun"] == awal.year) & (target["bulan"] == awal.month) & target["kode_cabang"].isin(key_cabang)]
            keys = [key_cabang[c] for c in sub["kode_cabang"]]
            cur.execute("DELETE FROM dwh.fact_target_bulanan WHERE waktu_key=%s AND cabang_key = ANY(%s)", (k, keys))
            for r in sub.itertuples():
                cur.execute("""
                    INSERT INTO dwh.fact_target_bulanan (cabang_key,waktu_key,target_rp,realisasi_rp,pencapaian_pct,sumber_file)
                    SELECT %(c)s, %(k)s, %(t)s, r.real, round(100.0 * r.real / NULLIF(%(t)s,0), 2), %(f)s
                    FROM (SELECT sum(f.omzet_total_rp) AS real FROM dwh.fact_kinerja_cabang f
                          JOIN dwh.dim_waktu w USING (waktu_key)
                          WHERE f.cabang_key=%(c)s AND w.tahun=%(y)s AND w.bulan=%(m)s) r""",
                    dict(c=key_cabang[r.kode_cabang], k=k, t=int(r.target_penjualan_rp), f=r.sumber_file, y=awal.year, m=awal.month))
                dimuat += 1
    conn.commit()
    return dimuat


def muat_kendala_bulanan(conn, kendala_per_laporan, key_cabang):
    """kendala_per_laporan: list (kode_cabang, periode 'yyyy-mm', sumber_file, [butir]). Hapus dan isi ulang per (cabang, awal_bulan)."""
    with conn.cursor() as cur:
        cur.execute("SELECT kode_kendala, kendala_key FROM dwh.dim_kendala")
        key_kendala = dict(cur.fetchall())
        dimuat = 0
        for kode, periode, sumber_file, butir in kendala_per_laporan:
            if kode not in key_cabang:
                continue
            y, m = map(int, periode.split("-"))
            k = wk(date(y, m, 1))
            cur.execute("DELETE FROM dwh.fact_kendala_bulanan WHERE waktu_key=%s AND cabang_key=%s", (k, key_cabang[kode]))
            for b in butir:
                cur.execute("""INSERT INTO dwh.fact_kendala_bulanan (cabang_key,waktu_key,kendala_key,kategori_terkait,durasi_hari,sumber_file)
                               VALUES (%s,%s,%s,%s,%s,%s)""",
                            (key_cabang[kode], k, key_kendala[b["kode_kendala"]], b["kategori_terkait"], b["durasi_hari"], sumber_file))
                dimuat += 1
    conn.commit()
    return dimuat
