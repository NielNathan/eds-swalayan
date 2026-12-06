DATA TAMBAHAN PROYEK ENTERPRISE DATA SYSTEM (data fiktif, dibuat dengan generate_eds_data.py)

Cabang: 12 | Periode: 2022-08 sampai 2023-07 (12 bulan)

Isi folder
- penjualan_cabang/        : satu CSV per cabang dengan 4 gaya format berbeda (lihat referensi/gaya_format_cabang.csv)
- transaksi_harian_cabang.csv : jumlah struk per cabang per hari
- target_penjualan_bulanan.xlsx / .csv : target bulanan per cabang (sintetis)
- log_setoran_harian.csv   : waktu berkas harian tiap cabang diterima; tenggat = H+1 pukul 06.00
- laporan_kendala/         : 144 PDF laporan evaluasi bulanan cabang
- survei_kepuasan.csv      : 3616 baris tanggapan survei (rating dan komentar bebas)
- master_cabang.csv, kamus_kategori.csv : data referensi untuk dimensi
- referensi/               : kunci jawaban untuk memeriksa hasil ETL dan Data Quality

Catatan penting
- Penjualan dan transaksi berasal dari dataset Corporacion Favorita (Ekuador). Toko dipetakan ke kota Indonesia,
  keluarga produk dipetakan ke kategori Indonesia, nilai dikonversi ke rupiah dengan harga rata-rata perkiraan,
  dan tanggal digeser ke Agu 2022–Jul 2023 (kelipatan 7 hari, sehingga hari dalam pekan tetap sama). Selebihnya sintetis. Jangan disajikan sebagai data nyata perusahaan.
- Cacat data sengaja disisipkan: omzet kosong, omzet negatif, tanggal tidak valid, baris ganda (berkas cabang);
  rating di luar rentang, baris ganda, komentar kosong (survei). Jumlahnya ada di folder referensi.
- Hari dengan status TIDAK_ADA pada log setoran tidak memiliki baris pada berkas penjualan dan transaksi.
- Cabang dengan koneksi lemah (sering terlambat): BJM-01, JKT-01, PDG-01
- Cabang dengan target tinggi pada 4 bulan terakhir (cenderung di bawah target): BGR-01, CRB-01, PKU-01
- Cabang dengan target rendah (cenderung melampaui target): MLG-01, PLG-01
- ringkasan_bulanan_referensi.csv dihitung dari data bersih sebelum cacat disisipkan. Total hasil ETL akan sedikit
  lebih rendah karena baris berisi omzet kosong, negatif, atau tanggal tidak valid ditolak. Selisihnya tercatat
  di referensi/cacat_penjualan_cabang.csv.
