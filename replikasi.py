"""Menjalankan seluruh replikasi dalam satu perintah: buat basis data, ETL, lalu verifikasi terhadap hasil acuan.

Contoh (Windows PowerShell, kata sandi lewat variabel lingkungan):
    $env:PGPASSWORD="KATA_SANDI"
    python replikasi.py --reset
Contoh (Linux/macOS):
    PGPASSWORD=KATA_SANDI python replikasi.py --reset
Syarat: psql ada di PATH, PostgreSQL berjalan, paket pada requirements.txt sudah terpasang."""
import argparse
import os
import subprocess
import sys

AKAR = os.path.dirname(os.path.abspath(__file__))
SKRIP_SQL = ["01_skema", "02_seed_aturan", "03_view_kpi", "04_keamanan_rls", "05_retensi"]


def jalankan(perintah, env=None):
    print(">>", " ".join(perintah))
    r = subprocess.run(perintah, cwd=AKAR, env=env)
    if r.returncode != 0:
        sys.exit(f"Gagal (kode {r.returncode}): {' '.join(perintah)}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="localhost")
    ap.add_argument("--port", default="5432")
    ap.add_argument("--user", default="postgres")
    ap.add_argument("--db", default="eds")
    ap.add_argument("--data", default=os.path.join("data", "data_eds_real"), help="folder data sumber")
    ap.add_argument("--reset", action="store_true", help="hapus basis data lama sebelum membuat yang baru")
    a = ap.parse_args()

    psql = ["psql", "-h", a.host, "-p", a.port, "-U", a.user, "-v", "ON_ERROR_STOP=1", "-q"]
    if a.reset:
        jalankan(psql + ["-d", "postgres", "-c", f"DROP DATABASE IF EXISTS {a.db}"])
    jalankan(psql + ["-d", "postgres", "-c", f"CREATE DATABASE {a.db}"])
    for nama in SKRIP_SQL:
        jalankan(psql + ["-d", a.db, "-f", os.path.join("sql", nama + ".sql")])

    dsn = f"host={a.host} port={a.port} dbname={a.db} user={a.user}"
    if os.environ.get("PGPASSWORD"):
        dsn += f" password={os.environ['PGPASSWORD']}"
    env = dict(os.environ, EDS_DSN=dsn)
    jalankan([sys.executable, "-m", "etl.pipeline", "--input", a.data], env=env)
    jalankan([sys.executable, os.path.join("verifikasi", "verifikasi_hasil.py")], env=env)
    print("\nReplikasi selesai: semua angka sama dengan hasil acuan.")


if __name__ == "__main__":
    main()
