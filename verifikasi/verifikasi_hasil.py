"""Membandingkan isi basis data eds dengan hasil acuan (verifikasi/hasil_acuan.json).

Dipakai untuk membuktikan bahwa replikasi kode dan dataset menghasilkan angka yang sama dengan implementasi asli.
  python verifikasi/verifikasi_hasil.py                 # bandingkan dengan acuan
  python verifikasi/verifikasi_hasil.py --tulis-acuan   # (hanya pembuat repositori) menulis ulang acuan dari basis data
Koneksi memakai variabel EDS_DSN, contoh:  host=localhost port=5432 dbname=eds user=postgres password=...
Kode keluar 0 bila semua pemeriksaan lulus, 1 bila ada yang berbeda."""
import argparse
import json
import os
import sys
from decimal import Decimal

import psycopg2

ACUAN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "hasil_acuan.json")

# (nama pemeriksaan, SQL). Hasil diubah menjadi daftar baris; angka pecahan dibulatkan 2 desimal.
PEMERIKSAAN = [
    ("jumlah tabel per skema (staging, karantina, dwh)",
     "SELECT table_schema, count(*) FROM information_schema.tables WHERE table_schema IN ('staging','karantina','dwh') "
     "AND table_type='BASE TABLE' GROUP BY 1 ORDER BY 1"),
    ("baris tabel staging",
     "SELECT 'stg_penjualan', count(*) FROM staging.stg_penjualan UNION ALL SELECT 'stg_transaksi', count(*) FROM staging.stg_transaksi "
     "UNION ALL SELECT 'stg_target', count(*) FROM staging.stg_target UNION ALL SELECT 'stg_log_setoran', count(*) FROM staging.stg_log_setoran "
     "UNION ALL SELECT 'stg_survei', count(*) FROM staging.stg_survei UNION ALL SELECT 'stg_laporan_pdf', count(*) FROM staging.stg_laporan_pdf ORDER BY 1"),
    ("baris dimensi (cabang, produk, waktu, kendala)",
     "SELECT (SELECT count(*) FROM dwh.dim_cabang), (SELECT count(*) FROM dwh.dim_produk), "
     "(SELECT count(*) FROM dwh.dim_waktu), (SELECT count(*) FROM dwh.dim_kendala)"),
    ("baris dan total pada tabel fakta",
     "SELECT 'penjualan', count(*), sum(omzet_rp) FROM dwh.fact_penjualan_harian UNION ALL "
     "SELECT 'kinerja', count(*), sum(omzet_total_rp) FROM dwh.fact_kinerja_cabang UNION ALL "
     "SELECT 'target', count(*), sum(target_rp) FROM dwh.fact_target_bulanan UNION ALL "
     "SELECT 'realisasi', count(*), sum(realisasi_rp) FROM dwh.fact_target_bulanan UNION ALL "
     "SELECT 'survei', count(*), sum(rating_keseluruhan) FROM dwh.fact_survei UNION ALL "
     "SELECT 'kendala', count(*), coalesce(sum(durasi_hari),0) FROM dwh.fact_kendala_bulanan ORDER BY 1"),
    ("status setoran harian",
     "SELECT status_setoran, count(*) FROM dwh.fact_kinerja_cabang GROUP BY 1 ORDER BY 1"),
    ("baris karantina per aturan",
     "SELECT kode_aturan, count(*) FROM karantina.karantina_baris GROUP BY 1 ORDER BY 1"),
    ("skor dan pelanggaran per aturan kualitas data (seluruh periode)",
     "SELECT kode_aturan, sum(baris_diperiksa), sum(baris_melanggar), "
     "round(100*(sum(baris_diperiksa)-sum(baris_melanggar))::numeric/sum(baris_diperiksa),2) "
     "FROM dwh.v_mutu_data_aspek GROUP BY 1 ORDER BY 1"),
    ("skor per aspek kualitas data (seluruh periode)",
     "SELECT aspek, sum(baris_diperiksa), sum(baris_melanggar), "
     "round(100*(sum(baris_diperiksa)-sum(baris_melanggar))::numeric/sum(baris_diperiksa),2) "
     "FROM dwh.v_mutu_data_aspek GROUP BY 1 ORDER BY 1"),
    ("KPI 1: realisasi, target, dan persen pencapaian per bulan",
     "SELECT tahun, bulan, sum(realisasi_rp), sum(target_rp), round(100*sum(realisasi_rp)/sum(target_rp),1), "
     "count(*) FILTER (WHERE pencapaian_pct < 100) FROM dwh.v_kpi01_pencapaian_target GROUP BY 1,2 ORDER BY 1,2"),
    ("KPI 1: persen pencapaian seluruh periode per cabang",
     "SELECT kode_cabang, round(100*sum(realisasi_rp)/sum(target_rp),1) FROM dwh.v_kpi01_pencapaian_target GROUP BY 1 ORDER BY 1"),
    ("KPI 3 sampai 5: basket size, kepatuhan setoran, skor kepuasan rata-rata",
     "SELECT (SELECT round(avg(basket_size_rp)) FROM dwh.v_kpi03_basket_size_bulanan), "
     "(SELECT round(avg(kepatuhan_pct),1) FROM dwh.v_kpi04_kepatuhan_setoran), "
     "(SELECT round(avg(skor_keseluruhan),2) FROM dwh.v_kpi05_kepuasan)"),
    ("KPI 6: kendala per jenis",
     "SELECT kode_kendala, count(*), coalesce(sum(total_durasi_hari),0) FROM dwh.v_kpi06_ringkasan_kendala GROUP BY 1 ORDER BY 1"),
    ("topik komentar survei",
     "SELECT coalesce(topik,'(kosong)'), count(*) FROM dwh.fact_survei GROUP BY 1 ORDER BY 1"),
    ("status tugas ETL",
     "SELECT nama_tugas, status, baris_ditolak FROM dwh.etl_log WHERE id_proses IN "
     "(SELECT max(id_proses) FROM dwh.etl_log GROUP BY nama_tugas) ORDER BY 1"),
]


def normal(v):
    if isinstance(v, Decimal):
        return float(round(v, 2))
    if isinstance(v, float):
        return round(v, 2)
    return v


def jalankan(dsn):
    hasil = {}
    conn = psycopg2.connect(dsn)
    try:
        with conn.cursor() as cur:
            for nama, sql in PEMERIKSAAN:
                cur.execute(sql)
                hasil[nama] = [[normal(x) for x in baris] for baris in cur.fetchall()]
    finally:
        conn.close()
    return hasil


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dsn", default=os.environ.get("EDS_DSN"))
    ap.add_argument("--tulis-acuan", action="store_true")
    a = ap.parse_args()
    if not a.dsn:
        sys.exit("Atur variabel EDS_DSN atau berikan --dsn.")
    sekarang = jalankan(a.dsn)
    if a.tulis_acuan:
        with open(ACUAN, "w", encoding="utf-8") as f:
            json.dump(sekarang, f, ensure_ascii=False, indent=1)
        print("Acuan ditulis:", ACUAN)
        return
    with open(ACUAN, encoding="utf-8") as f:
        acuan = json.load(f)
    gagal = 0
    for nama, _ in PEMERIKSAAN:
        ok = json.loads(json.dumps(sekarang[nama])) == acuan.get(nama)
        print(("LULUS  " if ok else "GAGAL  ") + nama)
        if not ok:
            gagal += 1
            print("   acuan :", acuan.get(nama))
            print("   sekarang:", sekarang[nama])
    print(f"\n{len(PEMERIKSAAN) - gagal} dari {len(PEMERIKSAAN)} pemeriksaan lulus.")
    sys.exit(1 if gagal else 0)


if __name__ == "__main__":
    main()
