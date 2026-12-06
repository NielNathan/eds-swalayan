# Prototipe EDS: Pemantauan Kinerja Penjualan Cabang Supermarket

Panduan pemasangan lengkap ada di **INSTALASI.md**. Kode ini mengikuti Dokumen Desain Sistem (skema bintang di PostgreSQL, ETL Python, 10 aturan kualitas data,
6 KPI, row-level security, retensi). Sudah diuji pada PostgreSQL 16 dengan data `data_eds_real`.

## Isi folder
| Berkas | Fungsi | Bab desain |
|---|---|---|
| `sql/01_skema.sql` | Skema `staging`, `karantina`, `dwh`; 21 tabel; komentar kolom | 4, 6.4 |
| `sql/02_seed_aturan.sql` | 10 aturan DQ beserta ambang awal | 5.1 |
| `sql/03_view_kpi.sql` | View enam KPI dan halaman Mutu Data | 5.2 |
| `sql/04_keamanan_rls.sql` | Role, hak akses, row-level security | 6.2 |
| `sql/05_retensi.sql` | Fungsi `dwh.terapkan_retensi()` | 6.3 |
| `sql/06_query_dashboard.sql` | Contoh query empat halaman dashboard | 5.3 |
| `sql/07_cek_hasil.sql` | Pemeriksaan cepat setelah pipeline | - |
| `etl/extract.py` | Tugas 1-2: log setoran dan salin berkas ke staging | 3.1, 3.2 |
| `etl/transform.py` | Tugas 3: tanggal ISO, rupiah angka, kode, kategori, PDF, topik komentar | 3.4 |
| `etl/dq.py` | Tugas 4: aturan DQ-01 sampai DQ-10, karantina, hasil cek | 5.1 |
| `etl/load.py` | Tugas 5-6: dimensi, fakta, agregasi harian dan bulanan | 3.5 |
| `etl/pipeline.py` | Orkestrasi tujuh tugas, ringkasan untuk steward | 3.1, 3.6 |
| `config/` | Gaya format per cabang, daftar jenis kendala beserta kata kunci | 3.3 |
| `dags/eds_dag.py` | DAG Airflow (belum diuji di Airflow) | 3.1 |
| `dashboard/app.py` | Dashboard Streamlit empat halaman, insight otomatis, penyegaran otomatis | 5.3 |
| `INSTALASI.md` | Panduan instalasi | - |

## Cara menjalankan
```bash
pip install -r requirements.txt
./buat_basis_data.sh localhost 5432 postgres        # membuat basis data eds dan menjalankan sql/01-05
export EDS_DSN="host=localhost port=5432 dbname=eds user=postgres"   # atau akun eds_etl (role eds_bi)
python -m etl.pipeline --input /jalur/ke/data_eds                    # semua hari yang ada
python -m etl.pipeline --input /jalur/ke/data_eds --tanggal 2023-03-15   # satu hari (mode harian)
psql -d eds -f sql/07_cek_hasil.sql
```
Folder `--input` berisi isi `data_eds` (folder `referensi/` di dalamnya tidak dibaca; itu kunci jawaban pengujian).
Jadwal harian lewat cron (06.10 WIB):
`10 6 * * *  cd /opt/eds && python -m etl.pipeline --input /data/eds_masuk --tanggal $(date -d yesterday +\%F)`

## Akun manajer cabang
```sql
CREATE ROLE mgr_bdg01 LOGIN PASSWORD '...';  GRANT eds_cabang_baca TO mgr_bdg01;
INSERT INTO dwh.akses_cabang SELECT 'mgr_bdg01', cabang_key FROM dwh.dim_cabang WHERE kode_cabang = 'BDG-01';
```
Bila Metabase atau Power BI memakai satu akun layanan, `current_user` tidak membedakan manajer; gunakan
row-level sandboxing (Metabase) atau RLS (Power BI) di sisi alat BI (lihat Bab 6.2).

## Hasil uji pada data_eds_real
- Tabel: 21. Baris dimuat: fakta penjualan 137.070, kinerja 4.368, target 144, kendala 44, survei 3.550.
- Baris karantina 972 = persis kunci jawaban: omzet kosong 428, tanggal tidak valid 144, omzet negatif 86,
  baris ganda 248, rating tidak valid 50, survei ganda 16.
- Dijalankan dua kali: jumlah baris dan total omzet sama (idempoten). Hari `TIDAK_ADA` (64) beromzet kosong, bukan nol.
- Target bulanan sama dengan kunci jawaban; realisasi lebih rendah 0,44% karena baris karantina tidak dimuat.
- Kendala dari PDF: 44 dari 44 cocok (jenis dan kategori). Durasi kosong pada 23 kendala karena teks PDF tidak menyebut jumlah hari.
- RLS: manajer cabang hanya melihat 1 cabang dan tidak bisa membaca staging, karantina, atau etl_log; pusat melihat 12 cabang.
- Berkas dengan kolom salah dipindahkan ke `galat/` tanpa menghentikan cabang lain; PDF tanpa bagian kendala dicatat sebagai peringatan.

## Batasan
- Aspek accuracy tidak diukur (lihat Bab 5.1). Pemberitahuan surel aktif hanya bila `EDS_SMTP_HOST` dan `EDS_SURAT_STEWARD` diisi.
- `dags/eds_dag.py` hanya diperiksa sintaksnya. Metabase/Power BI tidak termasuk; query di `sql/06` dapat disalin ke sana.

## Pemetaan ke ketentuan prototipe dosen
| Ketentuan | Bukti di prototipe |
|---|---|
| Data source | `data_eds`: 12 CSV cabang (4 format), transaksi, target Excel, log setoran, 144 PDF, survei |
| Data berhasil diambil | `etl/extract.py` mengisi enam tabel staging; terlihat di `etl_log` dan halaman Mutu Data |
| Data berhasil ditransformasikan | `etl/transform.py` dan `etl/dq.py`: format seragam, 972 baris cacat ke karantina |
| Data tersimpan (repository) | PostgreSQL skema bintang: 21 tabel, `sql/07_cek_hasil.sql` |
| Analitik tersaji otomatis | Dashboard Streamlit yang menyegarkan diri |
| Dashboard menghasilkan insight | `dashboard/app.py`: KPI, perbandingan cabang, bagian Insight otomatis, mutu data |
| Dokumentasi instalasi | `INSTALASI.md` |
