"""Konfigurasi umum pipeline EDS. Nilai dapat diganti lewat variabel lingkungan."""
import os
from pathlib import Path

RAKIT = Path(__file__).resolve().parent.parent
DSN = os.environ.get("EDS_DSN", "host=localhost port=5432 dbname=eds user=eds_bi")
KONFIG_DIR = RAKIT / "config"
LOG_DIR = Path(os.environ.get("EDS_LOG_DIR", RAKIT / "logs"))

# Batas penerimaan berkas: H+1 pukul 06.00 WIB
BATAS_JAM, BATAS_HARI = 6, 1

BULAN_ID = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "mei": 5, "jun": 6,
            "jul": 7, "agu": 8, "sep": 9, "okt": 10, "nov": 11, "des": 12}
HARI_ID = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]

# Topik komentar survei: label -> kata kunci (urutan = prioritas bila skor sama)
TOPIK = {
    "pelayanan": ["pelayanan", "ramah", "kasir", "petugas", "antre", "membantu", "lambat", "sigap"],
    "kebersihan": ["bersih", "kotor", "toilet", "lantai", "rapi", "berantakan"],
    "ketersediaan barang": ["lengkap", "kosong", "habis", "stok", "segar", "barang"],
    "fasilitas": ["parkir", "ac ", "pendingin", "gerah", "panas", "lorong", "banjir", "akses", "chiller", "dingin"],
    "harga": ["harga", "promo", "hemat", "mahal"],
}

SMTP_HOST = os.environ.get("EDS_SMTP_HOST")            # opsional: pemberitahuan lewat surel
SURAT_STEWARD = os.environ.get("EDS_SURAT_STEWARD")
SURAT_DARI = os.environ.get("EDS_SURAT_DARI", "eds@perusahaan.local")
