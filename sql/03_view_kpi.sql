-- 03_view_kpi.sql : enam KPI dan halaman Mutu Data sebagai view
-- security_invoker = true agar row-level security tetap berlaku bagi pengguna yang membaca view
CREATE OR REPLACE VIEW dwh.v_kpi01_pencapaian_target WITH (security_invoker = true) AS
SELECT c.kode_cabang, c.nama_cabang, c.kota, w.tahun, w.bulan,
       t.target_rp, t.realisasi_rp, t.pencapaian_pct,
       CASE WHEN t.pencapaian_pct >= 100 THEN 'hijau'
            WHEN t.pencapaian_pct >=  90 THEN 'kuning' ELSE 'merah' END AS indikator
FROM dwh.fact_target_bulanan t
JOIN dwh.dim_cabang c USING (cabang_key)
JOIN dwh.dim_waktu  w USING (waktu_key);

DROP VIEW IF EXISTS dwh.v_kpi02_tren_mingguan;
CREATE VIEW dwh.v_kpi02_tren_mingguan WITH (security_invoker = true) AS
SELECT c.kode_cabang, c.kota, date_trunc('week', w.tanggal)::date AS awal_minggu,
       min(w.nomor_minggu) AS nomor_minggu, min(w.tahun) AS tahun,
       count(DISTINCT w.tanggal) AS jumlah_hari,          -- 7 = pekan lengkap; kurang dari 7 = pekan berjalan atau batas data
       sum(k.omzet_total_rp) AS omzet_rp
FROM dwh.fact_kinerja_cabang k
JOIN dwh.dim_cabang c USING (cabang_key)
JOIN dwh.dim_waktu  w USING (waktu_key)
GROUP BY c.kode_cabang, c.kota, date_trunc('week', w.tanggal)::date;

-- Average Basket Size: jumlah omzet dibagi jumlah struk (per hari, dan per bulan sebagai rasio jumlah)
CREATE OR REPLACE VIEW dwh.v_kpi03_basket_size WITH (security_invoker = true) AS
SELECT c.kode_cabang, w.tanggal, w.tahun, w.bulan,
       k.omzet_total_rp, k.jumlah_struk,
       k.omzet_total_rp / NULLIF(k.jumlah_struk, 0) AS basket_size_rp
FROM dwh.fact_kinerja_cabang k
JOIN dwh.dim_cabang c USING (cabang_key)
JOIN dwh.dim_waktu  w USING (waktu_key);

CREATE OR REPLACE VIEW dwh.v_kpi03_basket_size_bulanan WITH (security_invoker = true) AS
SELECT c.kode_cabang, w.tahun, w.bulan,
       sum(k.omzet_total_rp) / NULLIF(sum(k.jumlah_struk) FILTER (WHERE k.omzet_total_rp IS NOT NULL), 0) AS basket_size_rp
FROM dwh.fact_kinerja_cabang k
JOIN dwh.dim_cabang c USING (cabang_key)
JOIN dwh.dim_waktu  w USING (waktu_key)
GROUP BY c.kode_cabang, w.tahun, w.bulan;

CREATE OR REPLACE VIEW dwh.v_kpi04_kepatuhan_setoran WITH (security_invoker = true) AS
SELECT c.kode_cabang, w.tahun, w.bulan,
       count(*) AS jumlah_hari,
       count(*) FILTER (WHERE k.status_setoran = 'TEPAT_WAKTU') AS hari_tepat_waktu,
       round(100.0 * count(*) FILTER (WHERE k.status_setoran = 'TEPAT_WAKTU') / count(*), 2) AS kepatuhan_pct
FROM dwh.fact_kinerja_cabang k
JOIN dwh.dim_cabang c USING (cabang_key)
JOIN dwh.dim_waktu  w USING (waktu_key)
GROUP BY c.kode_cabang, w.tahun, w.bulan;

CREATE OR REPLACE VIEW dwh.v_kpi05_kepuasan WITH (security_invoker = true) AS
SELECT c.kode_cabang, w.tahun, w.bulan, count(*) AS jumlah_tanggapan,
       round(avg(s.rating_keseluruhan), 2)  AS skor_keseluruhan,
       round(avg(s.rating_pelayanan), 2)    AS skor_pelayanan,
       round(avg(s.rating_kebersihan), 2)   AS skor_kebersihan,
       round(avg(s.rating_ketersediaan), 2) AS skor_ketersediaan
FROM dwh.fact_survei s
JOIN dwh.dim_cabang c USING (cabang_key)
JOIN dwh.dim_waktu  w USING (waktu_key)
GROUP BY c.kode_cabang, w.tahun, w.bulan;

CREATE OR REPLACE VIEW dwh.v_kpi06_ringkasan_kendala WITH (security_invoker = true) AS
SELECT c.kode_cabang, w.tahun, w.bulan, d.kode_kendala, d.nama_kendala, d.kelompok,
       count(*) AS jumlah_kendala, sum(f.durasi_hari) AS total_durasi_hari
FROM dwh.fact_kendala_bulanan f
JOIN dwh.dim_cabang  c USING (cabang_key)
JOIN dwh.dim_waktu   w USING (waktu_key)
JOIN dwh.dim_kendala d USING (kendala_key)
GROUP BY c.kode_cabang, w.tahun, w.bulan, d.kode_kendala, d.nama_kendala, d.kelompok;

-- Halaman 4 dashboard: skor per aspek per bulan, dan status terhadap ambang
CREATE OR REPLACE VIEW dwh.v_mutu_data_aspek AS
SELECT date_trunc('month', h.tanggal_data)::date AS bulan, a.aspek, h.kode_aturan,
       sum(h.baris_diperiksa) AS baris_diperiksa, sum(h.baris_melanggar) AS baris_melanggar,
       round(100.0 * (sum(h.baris_diperiksa) - sum(h.baris_melanggar)) / NULLIF(sum(h.baris_diperiksa), 0), 2) AS skor_pct,
       a.ambang, a.tipe_ambang,
       CASE WHEN a.tipe_ambang = 'skor_min'
                 THEN 100.0 * (sum(h.baris_diperiksa) - sum(h.baris_melanggar)) / NULLIF(sum(h.baris_diperiksa), 0) >= a.ambang
            ELSE sum(h.baris_melanggar) <= a.ambang END AS memenuhi_ambang
FROM dwh.dq_hasil_cek h JOIN dwh.dq_aturan a USING (kode_aturan)
GROUP BY 1, a.aspek, h.kode_aturan, a.ambang, a.tipe_ambang;

CREATE OR REPLACE VIEW dwh.v_karantina_per_aturan AS
SELECT kode_aturan, sumber, count(*) AS jumlah_baris
FROM karantina.karantina_baris GROUP BY kode_aturan, sumber;
