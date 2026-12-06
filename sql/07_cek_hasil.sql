-- 07_cek_hasil.sql : pemeriksaan cepat setelah pipeline pertama selesai
SELECT 'jumlah tabel (harus 21)' AS cek, count(*) AS nilai
FROM information_schema.tables
WHERE table_schema IN ('staging','karantina','dwh') AND table_type = 'BASE TABLE' AND table_name NOT LIKE 'arsip%';
SELECT 'baris per fakta' AS cek, 'penjualan' AS nama, count(*) FROM dwh.fact_penjualan_harian
UNION ALL SELECT 'baris per fakta','kinerja', count(*) FROM dwh.fact_kinerja_cabang
UNION ALL SELECT 'baris per fakta','target',  count(*) FROM dwh.fact_target_bulanan
UNION ALL SELECT 'baris per fakta','kendala', count(*) FROM dwh.fact_kendala_bulanan
UNION ALL SELECT 'baris per fakta','survei',  count(*) FROM dwh.fact_survei;
-- hari TIDAK_ADA harus beromzet kosong, bukan nol
SELECT 'TIDAK_ADA berisi omzet (harus 0)' AS cek, count(*) FROM dwh.fact_kinerja_cabang
WHERE status_setoran = 'TIDAK_ADA' AND omzet_total_rp IS NOT NULL;
-- tidak boleh ada omzet negatif di dwh
SELECT 'omzet negatif di dwh (harus 0)' AS cek, count(*) FROM dwh.fact_penjualan_harian WHERE omzet_rp < 0;
-- realisasi target harus sama dengan jumlah omzet harian
SELECT 'selisih realisasi vs kinerja (harus 0)' AS cek, count(*)
FROM dwh.fact_target_bulanan t JOIN dwh.dim_waktu w USING (waktu_key)
WHERE t.realisasi_rp IS DISTINCT FROM (SELECT sum(f.omzet_total_rp) FROM dwh.fact_kinerja_cabang f
      JOIN dwh.dim_waktu v USING (waktu_key) WHERE f.cabang_key = t.cabang_key AND v.tahun = w.tahun AND v.bulan = w.bulan);
-- proses terakhir
SELECT nama_tugas, status, baris_dibaca, baris_dimuat, baris_ditolak FROM dwh.etl_log ORDER BY id_proses DESC LIMIT 7;
