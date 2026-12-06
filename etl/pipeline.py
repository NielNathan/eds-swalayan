"""Pipeline ETL harian EDS. Tujuh tugas berurutan; tiap tugas hanya jalan bila tugas sebelumnya berhasil.

Contoh:
  python -m etl.pipeline --input /data/eds_masuk                       # semua hari yang ada di berkas
  python -m etl.pipeline --input /data/eds_masuk --dari 2022-08-01 --sampai 2022-08-31
  python -m etl.pipeline --input /data/eds_masuk --tanggal 2023-07-31   # satu hari data (mode harian/cron)
"""
import argparse
import csv
import smtplib
import sys
from datetime import datetime, date, timedelta
from email.message import EmailMessage
from pathlib import Path

import pandas as pd

from . import config, dq, extract, load
from . import transform as T
from .db import sambung, catat_tugas


def ambil(conn, sql, params=None):
    with conn.cursor() as cur:
        cur.execute(sql, params)
        kol = [c[0] for c in cur.description]
        return pd.DataFrame(cur.fetchall(), columns=kol)


def jalankan(args):
    input_dir = Path(args.input)
    sekarang = datetime.fromisoformat(args.sekarang) if args.sekarang else datetime.now()
    dari, sampai = args.dari, args.sampai
    if args.tanggal:
        dari = sampai = args.tanggal
    catatan = []                                              # peringatan untuk ringkasan steward
    conn = sambung(args.dsn)

    # ---- Tugas 1: periksa folder penerimaan dan catat status setoran
    with catat_tugas(conn, "1_periksa_penerimaan") as t:
        load.muat_konfigurasi_format(conn)
        t["dibaca"] = t["dimuat"] = extract.muat_log_setoran(conn, input_dir)

    # ---- Tugas 2: salin semua berkas ke staging tanpa mengubah isinya
    with catat_tugas(conn, "2_extract_staging") as t:
        n = extract.muat_penjualan(conn, input_dir, catatan)
        n += extract.muat_transaksi(conn, input_dir)
        n += extract.muat_target(conn, input_dir)
        n += extract.muat_survei(conn, input_dir)
        if not args.lewati_pdf:
            n += extract.muat_pdf(conn, input_dir, catatan)
        t["dibaca"] = t["dimuat"] = n
        if any(c.startswith("GALAT") for c in catatan):
            t["status"], t["pesan"] = "PERINGATAN", "; ".join(c for c in catatan if c.startswith("GALAT"))[:500]

    # ---- Tugas 3 dan 4: transformasi dan aturan kualitas data
    with catat_tugas(conn, "3_4_transform_dan_dq") as t:
        with open(input_dir / "master_cabang.csv", encoding="utf-8-sig") as f:
            peta_cabang = {T.norm_kode(r["kode_cabang"]): r["kode_cabang"] for r in csv.DictReader(f)}
        peta_kategori = {}
        with open(input_dir / "kamus_kategori.csv", encoding="utf-8-sig") as f:
            for r in csv.DictReader(f):
                peta_kategori[T.norm_kategori(r["nama_standar"])] = r["kode_kategori"]
                peta_kategori[T.norm_kategori(r["nama_asal_favorita"])] = r["kode_kategori"]
        konf = {r.kode_cabang: (r.format_tanggal, r.format_rupiah)
                for r in ambil(conn, "SELECT * FROM dwh.konfigurasi_format_cabang").itertuples()}

        stg_p = ambil(conn, "SELECT sumber_file, nomor_baris, tanggal, cabang, kategori, omzet FROM staging.stg_penjualan")
        stg_t = ambil(conn, "SELECT nomor_baris, tanggal, kode_cabang, jumlah_struk FROM staging.stg_transaksi")
        stg_s = ambil(conn, "SELECT sumber_file, nomor_baris, id_survei, kode_cabang, tanggal_survei, channel, rating_pelayanan,"
                            " rating_kebersihan, rating_ketersediaan, rating_keseluruhan, komentar FROM staging.stg_survei")
        stg_l = ambil(conn, "SELECT sumber_file, kode_cabang, tanggal_data, waktu_diterima, tenggat FROM staging.stg_log_setoran")
        stg_target = ambil(conn, "SELECT sumber_file, kode_cabang, tahun, bulan, target_penjualan_rp FROM staging.stg_target")
        t["dibaca"] = len(stg_p) + len(stg_t) + len(stg_s) + len(stg_l)

        penjualan, kar_p, hasil_p = dq.periksa_penjualan(stg_p, konf, peta_cabang, peta_kategori, dari, sampai)
        transaksi, kar_t = dq.periksa_transaksi(stg_t, peta_cabang, dari, sampai)
        survei, kar_s, hasil_s = dq.periksa_survei(stg_s, peta_cabang, dari, sampai)

        log = pd.DataFrame({"kode_cabang": stg_l["kode_cabang"].map(T.norm_kode).map(peta_cabang),
                            "tanggal": pd.to_datetime(stg_l["tanggal_data"]).dt.date,
                            "waktu_diterima": pd.to_datetime(stg_l["waktu_diterima"].replace("", None)),
                            "tenggat": pd.to_datetime(stg_l["tenggat"]), "sumber_file": stg_l["sumber_file"]})
        log["status"] = [T.status_setoran(w, g) for w, g in zip(log["waktu_diterima"], log["tenggat"])]
        log = log.dropna(subset=["kode_cabang"])
        hasil_l = dq.periksa_log(log, dari, sampai)

        t["ditolak"] = load.simpan_karantina(conn, pd.concat([kar_p, kar_t, kar_s], ignore_index=True))
        load.simpan_hasil_cek(conn, pd.concat([hasil_p, hasil_s, hasil_l], ignore_index=True))

    # ---- Tugas 5: muat dimensi, lalu tabel fakta (satu transaksi per hari data)
    with catat_tugas(conn, "5_muat_dimensi_dan_fakta") as t:
        load.muat_dimensi(conn, input_dir)
        key_cabang = dict(ambil(conn, "SELECT kode_cabang, cabang_key FROM dwh.dim_cabang").values)
        key_produk = dict(ambil(conn, "SELECT kode_kategori, produk_key FROM dwh.dim_produk").values)
        log_f = log if dari is None else log[(log["tanggal"] >= pd.Timestamp(dari).date()) & (log["tanggal"] <= pd.Timestamp(sampai).date())]
        hari = sorted(set(log_f["tanggal"]) | set(survei["tanggal"] if not survei.empty else []))
        gp = {d: g for d, g in penjualan.groupby("tanggal")} if not penjualan.empty else {}
        gt = {d: g for d, g in transaksi.groupby("tanggal")} if not transaksi.empty else {}
        gs = {d: g for d, g in survei.groupby("tanggal")} if not survei.empty else {}
        gl = {d: g for d, g in log_f.groupby("tanggal")}
        kosong = pd.DataFrame()
        dilewati = []
        for d in hari:
            n = load.muat_hari(conn, d, gp.get(d, kosong), gt.get(d, kosong), gl.get(d, log_f.iloc[0:0]), gs.get(d, kosong),
                               key_cabang, key_produk, "log_setoran_harian.csv", sekarang)
            if n == 0 and d not in gp and d not in gs and not load.siap_agregasi(d, gl.get(d, log_f.iloc[0:0]), sekarang):
                dilewati.append(d)
            t["dimuat"] += n
        t["dibaca"] = len(hari)
        if dilewati:
            catatan.append(f"{len(dilewati)} hari belum diagregasi karena batas penerimaan belum lewat: {dilewati[0]} dst.")

    # ---- Tugas 6: agregasi bulanan (target dan realisasi, kendala dari PDF)
    with catat_tugas(conn, "6_agregasi_bulanan") as t:
        bulan = sorted({date(d.year, d.month, 1) for d in hari})
        tg = stg_target.assign(tahun=lambda x: x["tahun"].astype(int), bulan=lambda x: x["bulan"].astype(int))
        t["dimuat"] += load.muat_target_bulanan(conn, tg, key_cabang, bulan)
        if not args.lewati_pdf:
            kunci = {r.kode_kendala: r.kata_kunci.split("|") for r in
                     pd.read_csv(config.KONFIG_DIR / "dim_kendala.csv", dtype=str).itertuples()}
            nama_produk = {k: v for k, v in
                           ambil(conn, "SELECT lower(nama_standar), nama_standar FROM dwh.dim_produk").values}
            pdf = ambil(conn, "SELECT sumber_file, kode_cabang, periode, teks_penuh FROM staging.stg_laporan_pdf")
            hasil_pdf = []
            for r in pdf.itertuples():
                y, m = map(int, r.periode.split("-"))
                if date(y, m, 1) not in bulan:
                    continue
                butir, status = T.pecah_kendala(r.teks_penuh, kunci, nama_produk)
                if status == "tidak_terbaca":                # PDF tanpa bagian Kendala Operasional
                    catatan.append(f"PDF tidak terbaca: {r.sumber_file}; kendala bulan itu ditandai kosong")
                    t["status"] = "PERINGATAN"
                hasil_pdf.append((r.kode_cabang, r.periode, r.sumber_file, butir))
            t["dibaca"] = len(hasil_pdf)
            t["dimuat"] += load.muat_kendala_bulanan(conn, hasil_pdf, key_cabang)

    # ---- Tugas 7: ringkasan dan pemberitahuan ke data steward
    with catat_tugas(conn, "7_ringkasan_steward") as t:
        teks = ringkasan(conn, dari, sampai, catatan)
        config.LOG_DIR.mkdir(parents=True, exist_ok=True)
        (config.LOG_DIR / f"ringkasan_{sekarang:%Y%m%d_%H%M%S}.txt").write_text(teks, encoding="utf-8")
        kirim_surel(teks)
        print(teks)
    conn.close()


def ringkasan(conn, dari, sampai, catatan):
    d0, d1 = dari or "0001-01-01", sampai or "9999-12-31"
    baris = ["RINGKASAN PEMROSESAN EDS", f"Rentang data: {dari or 'semua'} sampai {sampai or 'semua'}", ""]
    tdk = ambil(conn, """SELECT k.kode_cabang, count(*) AS hari FROM dwh.fact_kinerja_cabang f
                         JOIN dwh.dim_cabang k USING (cabang_key) JOIN dwh.dim_waktu w USING (waktu_key)
                         WHERE f.status_setoran='TIDAK_ADA' AND w.tanggal BETWEEN %s AND %s
                         GROUP BY 1 ORDER BY 2 DESC""", (d0, d1))
    baris.append(f"Cabang yang belum menyetor: {int(tdk['hari'].sum())} cabang-hari")
    baris += [f"  - {r.kode_cabang}: {r.hari} hari" for r in tdk.itertuples()]
    sk = ambil(conn, """SELECT h.kode_aturan, a.aspek, a.ambang, a.tipe_ambang, sum(h.baris_diperiksa) AS diperiksa,
                               sum(h.baris_melanggar) AS melanggar
                        FROM dwh.dq_hasil_cek h JOIN dwh.dq_aturan a USING (kode_aturan)
                        WHERE h.tanggal_data BETWEEN %s AND %s GROUP BY 1,2,3,4 ORDER BY 1""", (d0, d1))
    baris += ["", "Skor kualitas data per aturan:"]
    for r in sk.itertuples():
        skor = 100 * (r.diperiksa - r.melanggar) / r.diperiksa if r.diperiksa else 100
        ok = skor >= float(r.ambang) if r.tipe_ambang == "skor_min" else r.melanggar <= float(r.ambang)
        baris.append(f"  {r.kode_aturan} {r.aspek:<13} skor {skor:6.2f}%  melanggar {int(r.melanggar):>5}  "
                     f"{'memenuhi ambang' if ok else 'DI BAWAH AMBANG'}")
    kr = ambil(conn, "SELECT kode_aturan, count(*) AS n FROM karantina.karantina_baris GROUP BY 1 ORDER BY 1")
    baris += ["", f"Baris karantina: {int(kr['n'].sum()) if not kr.empty else 0}"]
    baris += [f"  - {r.kode_aturan}: {r.n}" for r in kr.itertuples()]
    if catatan:
        baris += ["", "Catatan:"] + [f"  - {c}" for c in catatan]
    return "\n".join(baris) + "\n"


def kirim_surel(teks):
    if not (config.SMTP_HOST and config.SURAT_STEWARD):
        return
    m = EmailMessage()
    m["Subject"], m["From"], m["To"] = "Ringkasan harian EDS", config.SURAT_DARI, config.SURAT_STEWARD
    m.set_content(teks)
    with smtplib.SMTP(config.SMTP_HOST) as s:
        s.send_message(m)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Pipeline ETL EDS")
    ap.add_argument("--input", required=True, help="folder penerimaan berkas (isi data_eds)")
    ap.add_argument("--dsn", help="string koneksi PostgreSQL (default: variabel EDS_DSN)")
    ap.add_argument("--tanggal", help="satu hari data, YYYY-MM-DD")
    ap.add_argument("--dari"), ap.add_argument("--sampai")
    ap.add_argument("--sekarang", help="waktu acuan YYYY-MM-DDTHH:MM (untuk uji atau pemrosesan ulang)")
    ap.add_argument("--lewati-pdf", action="store_true")
    jalankan(ap.parse_args(argv))


if __name__ == "__main__":
    main()
