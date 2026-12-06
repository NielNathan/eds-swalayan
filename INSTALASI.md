# Panduan Instalasi dan Menjalankan Prototipe EDS

Prototipe terdiri dari: data sumber (`data_eds`), pipeline ETL (Python), data warehouse (PostgreSQL), dan dashboard (Streamlit).
Panduan ini berlaku untuk Windows, Linux, dan macOS.

## 1. Perangkat yang dibutuhkan
| Perangkat | Versi | Keterangan |
|---|---|---|
| PostgreSQL | 14 atau lebih baru (diuji pada 16) | https://www.postgresql.org/download/ ; catat kata sandi pengguna `postgres` saat instalasi |
| Python | 3.10 atau lebih baru | Windows: centang "Add Python to PATH" saat instalasi |
| Data sumber | `data_eds_real.zip` | Ekstrak, misalnya ke `C:\eds\data_eds` (Windows) atau `~/eds/data_eds` |

`psql` harus bisa dipanggil dari terminal. Di Windows, tambahkan folder `bin` PostgreSQL (mis. `C:\Program Files\PostgreSQL\16\bin`) ke PATH.

## 2. Menyiapkan proyek
Ekstrak `eds_kode.zip`, buka terminal di dalam folder `eds_kode`, lalu:
```
python -m venv .venv
.venv\Scripts\activate            (Windows)        source .venv/bin/activate   (Linux/macOS)
pip install -r requirements.txt
```

## 3. Membuat data warehouse
**Linux/macOS/Git Bash:**
```
./buat_basis_data.sh localhost 5432 postgres
```
**Windows (PowerShell atau cmd):** jalankan baris berikut satu per satu (masukkan kata sandi `postgres` bila diminta).
```
psql -h localhost -U postgres -c "CREATE DATABASE eds"
psql -h localhost -U postgres -d eds -f sql/01_skema.sql
psql -h localhost -U postgres -d eds -f sql/02_seed_aturan.sql
psql -h localhost -U postgres -d eds -f sql/03_view_kpi.sql
psql -h localhost -U postgres -d eds -f sql/04_keamanan_rls.sql
psql -h localhost -U postgres -d eds -f sql/05_retensi.sql
```
Hasil: 3 skema (`staging`, `karantina`, `dwh`) dan 21 tabel. Tidak ada pesan ERROR (pesan NOTICE boleh diabaikan).

## 4. Mengatur koneksi
Isi kata sandi Anda pada variabel `EDS_DSN`:
| Terminal | Perintah |
|---|---|
| PowerShell | `$env:EDS_DSN="host=localhost port=5432 dbname=eds user=postgres password=KATA_SANDI"` |
| cmd | `set EDS_DSN=host=localhost port=5432 dbname=eds user=postgres password=KATA_SANDI` |
| Linux/macOS | `export EDS_DSN="host=localhost port=5432 dbname=eds user=postgres password=KATA_SANDI"` |

Variabel ini hanya berlaku di jendela terminal yang sama. Dashboard dan pipeline harus dijalankan dari terminal yang sudah diatur.

## 5. Menjalankan pipeline ETL
```
python -m etl.pipeline --input C:\eds\data_eds
```
(ganti jalur sesuai lokasi data; folder `referensi` di dalamnya tidak dibaca). Prosesnya sekitar 15 detik dan berakhir dengan
ringkasan skor kualitas data. Hasil yang benar: 137.070 baris penjualan, 972 baris karantina, 64 cabang-hari belum menyetor.

Opsi: satu hari `--tanggal 2023-03-15`; rentang `--dari 2022-08-01 --sampai 2022-08-31`. Pipeline aman diulang (idempoten).

Pemeriksaan hasil:
```
psql -h localhost -U postgres -d eds -f sql/07_cek_hasil.sql
```
Harus tampil: 21 tabel, penjualan 137070, kinerja 4368, target 144, kendala 44, survei 3550, dan tiga kontrol bernilai 0.

## 6. Membuka dashboard
```
streamlit run dashboard/app.py
```
Browser terbuka di http://localhost:8501 dengan empat halaman: Ringkasan, Perbandingan Cabang, Detail Cabang, Mutu Data.
Dashboard menyegarkan diri otomatis (atur di sidebar).

## 7. Akun manajer cabang (opsional, bukti row-level security)
```sql
CREATE ROLE mgr_bdg01 LOGIN PASSWORD 'rahasia';  GRANT eds_cabang_baca TO mgr_bdg01;
INSERT INTO dwh.akses_cabang SELECT 'mgr_bdg01', cabang_key FROM dwh.dim_cabang WHERE kode_cabang = 'BDG-01';
```
Masuk sebagai `mgr_bdg01` (`EDS_DSN_DASHBOARD` dengan `user=mgr_bdg01`): hanya cabang BDG-01 yang terlihat.

## 8. Masalah yang sering muncul
| Gejala | Penyebab dan solusi |
|---|---|
| `psql` tidak dikenali | PATH belum berisi folder `bin` PostgreSQL |
| `password authentication failed` | Kata sandi di `EDS_DSN` salah |
| `connection refused` | Layanan PostgreSQL belum berjalan |
| `ModuleNotFoundError` | Lingkungan virtual belum diaktifkan atau `pip install -r requirements.txt` belum dijalankan |
| Dashboard menampilkan "Data warehouse masih kosong" | Pipeline (langkah 5) belum dijalankan, atau `EDS_DSN` di terminal dashboard berbeda |
| `relation ... does not exist` | Skrip `sql/01` sampai `05` belum dijalankan pada database `eds` |
| Ingin mengulang dari nol | `psql -U postgres -c "DROP DATABASE eds"` lalu ulangi langkah 3 |
