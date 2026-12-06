-- 06_query_dashboard.sql : contoh query untuk empat halaman dashboard (Metabase / Power BI)

-- Halaman 1: Ringkasan perusahaan -------------------------------------------------
-- 1a. Pencapaian target seluruh cabang bulan berjalan (ganti tahun/bulan)
SELECT sum(realisasi_rp) AS realisasi_rp, sum(target_rp) AS target_rp,
       round(100.0 * sum(realisasi_rp) / sum(target_rp), 2) AS pencapaian_pct
FROM dwh.v_kpi01_pencapaian_target WHERE tahun = 2023 AND bulan = 3;
-- 1b. Tren mingguan total
SELECT awal_minggu, sum(omzet_rp) AS omzet_rp
FROM dwh.v_kpi02_tren_mingguan GROUP BY awal_minggu HAVING max(jumlah_hari) = 7 ORDER BY awal_minggu;
-- 1c. Jumlah cabang di bawah target
SELECT count(*) FILTER (WHERE pencapaian_pct < 100) AS cabang_di_bawah_target, count(*) AS total_cabang
FROM dwh.v_kpi01_pencapaian_target WHERE tahun = 2023 AND bulan = 3;

-- Halaman 2: Perbandingan cabang ---------------------------------------------------
-- 2a. Peringkat pencapaian (juga bahan peta panas cabang x bulan)
SELECT kode_cabang, tahun, bulan, pencapaian_pct, indikator,
       rank() OVER (PARTITION BY tahun, bulan ORDER BY pencapaian_pct DESC) AS peringkat
FROM dwh.v_kpi01_pencapaian_target ORDER BY tahun, bulan, peringkat;
-- 2b. Basket size dan skor kepuasan per cabang per bulan
SELECT b.kode_cabang, b.tahun, b.bulan, round(b.basket_size_rp) AS basket_size_rp, k.skor_keseluruhan
FROM dwh.v_kpi03_basket_size_bulanan b
LEFT JOIN dwh.v_kpi05_kepuasan k USING (kode_cabang, tahun, bulan);

-- Halaman 3: Detail cabang (manajer cabang; RLS membatasi ke cabangnya sendiri) -----
-- 3a. Tren mingguan
SELECT awal_minggu, omzet_rp FROM dwh.v_kpi02_tren_mingguan ORDER BY awal_minggu;
-- 3b. Kategori dengan omzet terbesar pada satu bulan
SELECT p.nama_standar, sum(f.omzet_rp) AS omzet_rp
FROM dwh.fact_penjualan_harian f
JOIN dwh.dim_produk p USING (produk_key) JOIN dwh.dim_waktu w USING (waktu_key)
WHERE w.tahun = 2023 AND w.bulan = 3 GROUP BY p.nama_standar ORDER BY omzet_rp DESC LIMIT 10;
-- 3c. Kendala bulan itu
SELECT kode_kendala, nama_kendala, kelompok, jumlah_kendala, total_durasi_hari
FROM dwh.v_kpi06_ringkasan_kendala WHERE tahun = 2023 AND bulan = 3;
-- 3d. Komentar survei per topik
SELECT s.topik, count(*) AS jumlah, round(avg(s.rating_keseluruhan), 2) AS rata2_rating
FROM dwh.fact_survei s JOIN dwh.dim_waktu w USING (waktu_key)
WHERE w.tahun = 2023 AND w.bulan = 3 GROUP BY s.topik ORDER BY jumlah DESC;

-- Halaman 4: Mutu data (steward) ----------------------------------------------------
SELECT * FROM dwh.v_mutu_data_aspek ORDER BY bulan, kode_aturan;                 -- skor per aspek
SELECT kode_cabang, tahun, bulan, kepatuhan_pct FROM dwh.v_kpi04_kepatuhan_setoran; -- kepatuhan setoran
SELECT * FROM dwh.v_karantina_per_aturan ORDER BY kode_aturan;                   -- baris karantina per aturan
