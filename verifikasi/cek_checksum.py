"""Memastikan berkas dataset di data/data_eds_real tidak berubah (SHA-256), tanpa perlu psql.
  python verifikasi/cek_checksum.py            # periksa
  python verifikasi/cek_checksum.py --folder data/data_eds_baru   # periksa hasil generate ulang
  python verifikasi/cek_checksum.py --tulis    # (pembuat repositori) tulis ulang data/CHECKSUMS.sha256
Berkas .xlsx tidak diperiksa karena Excel menyimpan cap waktu di dalam berkas; isinya sama dengan target_penjualan_bulanan.csv."""
import hashlib
import os
import sys

AKAR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(AKAR, "data", "data_eds_real")
if "--folder" in sys.argv:
    DATA = os.path.abspath(sys.argv[sys.argv.index("--folder") + 1])
FILE = os.path.join(AKAR, "data", "CHECKSUMS.sha256")


def semua():
    for d, _, fs in os.walk(DATA):
        for f in fs:
            if not f.endswith(".xlsx"):
                p = os.path.join(d, f)
                yield os.path.relpath(p, DATA).replace(os.sep, "/"), p


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for blok in iter(lambda: f.read(1 << 20), b""):
            h.update(blok)
    return h.hexdigest()


if "--tulis" in sys.argv:
    with open(FILE, "w", encoding="utf-8", newline="\n") as f:
        for rel, p in sorted(semua()):
            f.write(f"{sha(p)}  {rel}\n")
    print("Ditulis:", FILE)
    sys.exit(0)

acuan = dict(reversed(l.rstrip("\n").split("  ", 1)) for l in open(FILE, encoding="utf-8") if l.strip())
ada = dict(semua())
beda = [r for r in acuan if r not in ada or sha(ada[r]) != acuan[r]]
tambahan = [r for r in ada if r not in acuan]
print(f"{len(acuan) - len(beda)} dari {len(acuan)} berkas cocok.")
for r in beda:
    print("BEDA/HILANG:", r)
for r in tambahan:
    print("TAMBAHAN:", r)
sys.exit(1 if beda or tambahan else 0)
