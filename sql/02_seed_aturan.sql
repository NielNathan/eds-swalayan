-- 02_seed_aturan.sql : sepuluh aturan kualitas data (ambang awal, dapat diubah steward)
INSERT INTO dwh.dq_aturan (kode_aturan, aspek, deskripsi, ambang, tipe_ambang) VALUES
('DQ-01','Completeness','Setiap cabang menyetor berkas pada setiap hari',98,'skor_min'),
('DQ-02','Completeness','Kolom omzet terisi',99.5,'skor_min'),
('DQ-03','Consistency','Kode cabang sama dengan master cabang',100,'skor_min'),
('DQ-04','Consistency','Nama kategori sama dengan kamus kategori',100,'skor_min'),
('DQ-05','Timeliness','Berkas tiba paling lambat H+1 pukul 06.00 WIB',95,'skor_min'),
('DQ-06','Validity','Tanggal ada di kalender',0,'jumlah_maks'),
('DQ-07','Validity','Omzet tidak negatif',0,'jumlah_maks'),
('DQ-08','Validity','Rating survei bernilai 1 sampai 5',0,'jumlah_maks'),
('DQ-09','Uniqueness','Kombinasi cabang, tanggal, dan kategori hanya muncul sekali',0,'jumlah_maks'),
('DQ-10','Uniqueness','survei_id hanya muncul sekali',0,'jumlah_maks')
ON CONFLICT (kode_aturan) DO UPDATE
   SET aspek=EXCLUDED.aspek, deskripsi=EXCLUDED.deskripsi;   -- ambang yang sudah diubah steward dipertahankan
