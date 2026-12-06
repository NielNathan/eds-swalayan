# Enterprise Data System: Pemantauan Kinerja Penjualan dan Pencapaian Target Cabang Ritel

Prototipe tugas akhir mata kuliah Enterprise Data System. Ritel 12 cabang supermarket di 12 kota, data Agustus 2022 sampai Juli 2023.

Alur sistem: **sumber data (CSV, Excel, PDF) -> ETL Python -> PostgreSQL (staging, karantina, data warehouse) -> enam KPI -> dashboard Streamlit**. Kualitas data diperiksa dengan sepuluh aturan, akses dibatasi per cabang dengan row-level security, dan dashboard memperbarui diri saat data baru masuk.

## 1. Replikasi

Repositori ini menyertakan kode, dataset, dan hasil acuan. Bila langkah di bawah diikuti, basis data yang terbentuk menghasilkan angka yang sama dengan implementasi asli. Hal ini diperiksa otomatis oleh `verifikasi/verifikasi_hasil.py` terhadap `verifikasi/hasil_acuan.json` (14 kelompok pemeriksaan). Pengujian dilakukan pada salinan bersih repositori dengan lingkungan virtual baru dan versi paket di `requirements-lock.txt`.

Angka kunci yang harus sama:

| Pemeriksaan | Nilai |
|---|---|
| Baris staging: penjualan / transaksi / target / log setoran / survei / PDF | 137.976 / 4.290 / 144 / 4.368 / 3.616 / 144 |
| Baris fakta: penjualan / kinerja cabang / target / survei / kendala | 137.070 / 4.368 / 144 / 3.550 / 44 |
| Dimensi: cabang / produk / waktu / kendala | 12 / 32 / 1.096 / 8 |
| Total realisasi omzet | Rp 583.337.729.500 |
| Total target | Rp 590.921.400.000 (pencapaian 98,72%) |
| Baris karantina | 972 (DQ-02: 428, DQ-06: 144, DQ-07: 86, DQ-08: 50, DQ-09: 248, DQ-10: 16) |
| Skor kualitas data: Completeness / Consistency / Timeliness / Uniqueness / Validity | 99,65 / 100,00 / 91,12 / 99,81 / 99,90 |
| Status setoran harian: tepat waktu / terlambat / tidak ada | 3.922 / 382 / 64 |
| Juli 2023: realisasi, target, pencapaian | Rp 63.542.183.900, Rp 65.651.200.000, 96,8% (8 dari 12 cabang di bawah target) |

Menjalankan ETL dua kali menghasilkan angka yang sama (proses bersifat idempoten).

## 2. Struktur repositori

| Lokasi | Isi |
|---|---|
| `sql/` | Skrip basis data: 01 skema dan tabel, 02 aturan kualitas data, 03 view KPI, 04 keamanan (RLS), 05 retensi, 06 contoh query, 07 pemeriksaan hasil |
| `etl/` | Pipeline Python: `extract`, `transform`, `dq`, `load`, `pipeline` |
| `config/` | Konfigurasi format cabang dan jenis kendala |
| `dashboard/app.py` | Dashboard Streamlit (4 halaman) |
| `dags/eds_dag.py` | Contoh penjadwalan harian dengan Apache Airflow |
| `data/data_eds_real/` | Dataset sumber (siap dipakai) |
| `generate_eds_data.py` | Pembuat dataset dari data Favorita (opsional) |
| `verifikasi/` | Pemeriksa hasil dan checksum dataset |
| `replikasi.py` | Satu perintah: buat basis data, jalankan ETL, verifikasi |
| `INSTALASI.md` | Panduan instalasi rinci (fokus Windows) |
| `docs/RINGKASAN_KODE.md` | Penjelasan fungsi tiap berkas dan catatan pengujian |
| `TUTORIAL_GITHUB.md` | Cara mengunggah proyek ke GitHub |

## 3. Software

| Perangkat | Versi diuji | Catatan |
|---|---|---|
| Python | 3.13 (3.10 ke atas seharusnya cukup) | Centang "Add Python to PATH" saat instalasi di Windows |
| PostgreSQL | 16 (14 ke atas seharusnya cukup) | Perintah `psql` harus bisa dipanggil dari terminal |
| Git | terbaru | Hanya untuk mengunduh repositori |

Paket Python: pasang `requirements-lock.txt` (versi persis yang diuji) atau `requirements.txt` (versi minimum).

## 4. Deployment: cara cepat (satu perintah)

```bash
git clone https://github.com/<akun-anda>/eds-swalayan-nusantara.git
cd eds-swalayan-nusantara

python -m venv .venv
# Windows PowerShell : .venv\Scripts\Activate.ps1
# Windows cmd        : .venv\Scripts\activate.bat
# Linux / macOS      : source .venv/bin/activate
pip install -r requirements-lock.txt

# kata sandi PostgreSQL lewat variabel lingkungan
# Windows PowerShell : $env:PGPASSWORD="KATA_SANDI"
# Linux / macOS      : export PGPASSWORD=KATA_SANDI
python replikasi.py --reset
```

Skrip ini (1) menghapus dan membuat ulang basis data `eds`, (2) menjalankan `sql/01` sampai `sql/05`, (3) menjalankan ETL pada `data/data_eds_real`, dan (4) memverifikasi hasil. Keluaran akhir yang benar:

```
14 dari 14 pemeriksaan lulus.
Replikasi selesai: semua angka sama dengan hasil acuan.
```

Opsi: `--host`, `--port`, `--user`, `--db`, `--data`. Bila PostgreSQL ada di komputer lain atau memakai port berbeda, atur opsi tersebut. `--reset` menghapus basis data bernama sama.

## 5. Deployment: langkah manual

1. **Buat basis data dan skema**
   ```bash
   psql -h localhost -U postgres -c "CREATE DATABASE eds"
   for f in 01_skema 02_seed_aturan 03_view_kpi 04_keamanan_rls 05_retensi; do
     psql -h localhost -U postgres -d eds -v ON_ERROR_STOP=1 -f sql/$f.sql
   done
   ```
   Di Windows, jalankan kelima `psql ... -f sql\0X_....sql` itu satu per satu. Pesan NOTICE boleh diabaikan; pesan ERROR tidak boleh ada.
2. **Atur koneksi** (ganti `KATA_SANDI`):
   ```
   Windows PowerShell : $env:EDS_DSN="host=localhost port=5432 dbname=eds user=postgres password=KATA_SANDI"
   Linux / macOS      : export EDS_DSN="host=localhost port=5432 dbname=eds user=postgres password=KATA_SANDI"
   ```
   Variabel ini hanya berlaku di jendela terminal yang sama. Jangan menuliskan kata sandi ke dalam berkas yang di-commit.
3. **Jalankan ETL**
   ```
   python -m etl.pipeline --input data/data_eds_real
   ```
   Opsi: `--tanggal YYYY-MM-DD` (satu hari), `--dari/--sampai` (rentang), `--lewati-pdf`.
4. **Periksa hasil**
   ```
   psql -h localhost -U postgres -d eds -f sql/07_cek_hasil.sql
   python verifikasi/verifikasi_hasil.py
   ```

## 6. Dashboard

Dari folder repositori, dengan `EDS_DSN` terisi dan lingkungan virtual aktif:

```
streamlit run dashboard/app.py
```

Buka `http://localhost:8501`. Empat halaman: Ringkasan, Perbandingan Cabang, Detail Cabang, Mutu Data. Sidebar mengatur periode dan penyegaran otomatis.

### Akun manajer cabang (bukti row-level security)

```sql
CREATE ROLE mgr_bdg01 LOGIN PASSWORD 'password123';
GRANT eds_cabang_baca TO mgr_bdg01;
INSERT INTO dwh.akses_cabang SELECT 'mgr_bdg01', cabang_key FROM dwh.dim_cabang WHERE kode_cabang = 'BDG-01';
```

Lalu, di jendela terminal lain:

```
$env:EDS_DSN_DASHBOARD="host=localhost port=5432 dbname=eds user=mgr_bdg01 password=password123"
streamlit run dashboard/app.py --server.port 8502
```

Dashboard ini hanya menampilkan Bandung. Halaman Mutu Data menampilkan pesan bahwa akses ditolak, sesuai rancangan, karena data mutu dan log pipeline hanya untuk pusat. `EDS_DSN_DASHBOARD` didahulukan daripada `EDS_DSN`.

## 7. Penjadwalan produksi

- **Cron (Linux)**: `10 6 * * *  cd /opt/eds && .venv/bin/python -m etl.pipeline --input /data/masuk --tanggal $(date -d yesterday +\%F)`
- **Airflow**: salin `dags/eds_dag.py` ke folder DAG. Jadwal `10 6 * * *` (Asia/Jakarta). Berkas ini baru diperiksa sintaksnya, belum dijalankan pada server Airflow.
- Retensi data: jalankan `SELECT * FROM dwh.terapkan_retensi();` sebulan sekali.

## 8. Pemecahan masalah

| Gejala | Penyebab dan perbaikan |
|---|---|
| `No module named 'etl'` | Terminal tidak berada di folder repositori. `cd` ke folder yang berisi `etl/` |
| `no password supplied` | `EDS_DSN` belum terisi di jendela terminal ini |
| `No module named 'pdfplumber'` | Paket belum terpasang. `pip install -r requirements-lock.txt` dengan lingkungan virtual aktif |
| `database "eds" does not exist` | Langkah 1 (membuat basis data) belum dijalankan |
| `psql` tidak dikenali | Tambahkan folder `bin` PostgreSQL ke PATH, lalu buka terminal baru |
| `permission denied for table etl_log` pada akun manajer | Akun cabang memang tidak boleh membaca log. Gunakan `app.py` versi repositori ini |
| Verifikasi `GAGAL` | Basis data berisi data lain atau pernah dimuat sebagian. Jalankan `python replikasi.py --reset` |
| File `.xlsx` berbeda checksum | Diabaikan. Excel menyimpan cap waktu, isinya sama dengan `.csv` |

## 9. Sumber data

Data penjualan dan transaksi berasal dari dataset *Store Sales - Time Series Forecasting* (Corporación Favorita) di Kaggle: 
https://www.kaggle.com/competitions/store-sales-time-series-forecasting/data
