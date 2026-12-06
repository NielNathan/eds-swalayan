"""Koneksi basis data, pencatatan etl_log, dan utilitas COPY."""
import io
import contextlib
from datetime import datetime

import psycopg2
import psycopg2.extras

from . import config


def sambung(dsn=None):
    conn = psycopg2.connect(dsn or config.DSN)
    conn.autocommit = False
    return conn


def salin_ke_tabel(cur, tabel, kolom, baris):
    """COPY cepat dari daftar tuple; None ditulis sebagai NULL."""
    buf = io.StringIO()
    for r in baris:
        buf.write("\t".join("\\N" if v is None else str(v).replace("\\", "\\\\").replace("\t", " ")
                            .replace("\n", " ").replace("\r", " ") for v in r) + "\n")
    buf.seek(0)
    cur.copy_expert(f"COPY {tabel} ({', '.join(kolom)}) FROM STDIN WITH (FORMAT text)", buf)


@contextlib.contextmanager
def catat_tugas(conn, nama):
    """Mencatat waktu mulai/selesai dan jumlah baris tiap tugas ke dwh.etl_log.
    Pemakaian:  with catat_tugas(conn, 'extract') as t: ...; t['dibaca'] += n"""
    mulai = datetime.now()
    t = {"dibaca": 0, "dimuat": 0, "ditolak": 0, "pesan": None, "status": "BERHASIL"}
    with conn.cursor() as cur:
        cur.execute("INSERT INTO dwh.etl_log (nama_tugas, waktu_mulai, status) VALUES (%s,%s,'BERJALAN') RETURNING id_proses",
                    (nama, mulai))
        id_proses = cur.fetchone()[0]
    conn.commit()
    try:
        yield t
    except Exception as e:                      # tugas gagal: catat, lalu teruskan galatnya
        conn.rollback()
        t["status"], t["pesan"] = "GAGAL", f"{type(e).__name__}: {e}"[:500]
        raise
    finally:
        with conn.cursor() as cur:
            cur.execute("""UPDATE dwh.etl_log SET waktu_selesai=%s, baris_dibaca=%s, baris_dimuat=%s,
                           baris_ditolak=%s, status=%s, pesan=%s WHERE id_proses=%s""",
                        (datetime.now(), t["dibaca"], t["dimuat"], t["ditolak"], t["status"], t["pesan"], id_proses))
        conn.commit()
