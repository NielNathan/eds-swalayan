# Sumber dan asal dataset

Folder `data/data_eds_real/` adalah keluaran `generate_eds_data.py` dan ikut disertakan dalam repositori agar hasil dapat
direplikasi tanpa mengunduh apa pun. Isinya: 12 CSV penjualan cabang (4 gaya format), transaksi harian, target bulanan,
log setoran, 144 PDF laporan evaluasi, survei kepuasan, master cabang, dan kamus kategori. Folder `referensi/` adalah
kunci jawaban pengujian dan tidak dibaca oleh pipeline.

## Dari mana datanya
| Bagian | Asal |
|---|---|
| Penjualan per cabang dan transaksi harian | Dataset *Store Sales - Time Series Forecasting* (Corporación Favorita) di Kaggle, dipetakan ke 12 kota Indonesia dan dikonversi ke rupiah |
| Target bulanan, log setoran, PDF evaluasi, survei kepuasan | Sintetis, dibangkitkan oleh `generate_eds_data.py` dengan `--seed 42` |

Data ini fiktif untuk keperluan akademik. Jangan disajikan sebagai data nyata perusahaan.
Berkas mentah Favorita **tidak** disertakan karena tunduk pada ketentuan Kaggle; unduh sendiri bila ingin membuat ulang.

## Membuat ulang dataset (opsional)
Berkas masukan yang dipakai pada implementasi asli:

| Berkas | Baris data | Rentang tanggal | SHA-256 |
|---|---|---|---|
| `train.csv` (potongan) | 699.042 | 2013-01-01 sampai 2014-01-29 | `2107daa378a38bbb2bf749179dc9c17e28b93f0616a6354f96f5a85dfae69a7d` |
| `transactions.csv` | 83.488 | 2013-01-01 sampai 2017-08-15 | `e116384a6981af74932832436aa2f6a43121f77ca81accc44e3a5160158ca03c` |
| `stores.csv` | 54 | - | `af503b2bce11d7906d249f81cc0598f10e2addcc9f6c59aa2d95c9f2652c296b` |

```
pip install -r requirements-data.txt
python generate_eds_data.py --input-dir <folder berisi train.csv, stores.csv, transactions.csv> \
       --out-dir data/data_eds_baru --window 2013-01-07 2014-01-06 2022-08-01
```
Parameter `--window` memakai 2013-01-07 sampai 2014-01-06 sebagai sumber dan menggesernya ke 2022-08-01 (selisih 3.493 hari,
kelipatan 7, sehingga hari dalam pekan tidak berubah). Pembuatan ulang dengan masukan di atas menghasilkan berkas yang
**identik bit demi bit** untuk semua CSV dan PDF; satu-satunya perbedaan adalah `target_penjualan_bulanan.xlsx`
(Excel menyimpan cap waktu di dalam berkas, isinya sama dengan CSV-nya). Periksa dengan
`python verifikasi/cek_checksum.py --folder data/data_eds_baru`.

Bila memakai berkas `train.csv` lain yang jendelanya sama (7 Jan 2013 sampai 6 Jan 2014, 54 toko, 32 keluarga produk),
hasilnya sama; berkas dengan isi berbeda pada jendela itu akan menghasilkan angka berbeda.
