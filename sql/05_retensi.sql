-- 05_retensi.sql : kebijakan retensi (Bab 6.3). Jalankan terjadwal, misalnya sebulan sekali.
-- Penjualan dan transaksi 5 tahun -> DIARSIPKAN (dipindah ke dwh.arsip_*), bukan dihapus.
CREATE TABLE IF NOT EXISTS dwh.arsip_penjualan_harian (LIKE dwh.fact_penjualan_harian);
CREATE TABLE IF NOT EXISTS dwh.arsip_kinerja_cabang   (LIKE dwh.fact_kinerja_cabang);

CREATE OR REPLACE FUNCTION dwh.terapkan_retensi(p_tanggal date DEFAULT current_date)
RETURNS TABLE (objek text, jumlah_baris bigint) LANGUAGE plpgsql AS $$
DECLARE n bigint;
BEGIN
  -- penjualan dan transaksi cabang: 5 tahun, diarsipkan
  WITH x AS (DELETE FROM dwh.fact_penjualan_harian f USING dwh.dim_waktu w
             WHERE f.waktu_key = w.waktu_key AND w.tanggal < p_tanggal - interval '5 years' RETURNING f.*)
  INSERT INTO dwh.arsip_penjualan_harian SELECT * FROM x;
  GET DIAGNOSTICS n = ROW_COUNT; objek := 'penjualan diarsipkan'; jumlah_baris := n; RETURN NEXT;

  WITH x AS (DELETE FROM dwh.fact_kinerja_cabang f USING dwh.dim_waktu w
             WHERE f.waktu_key = w.waktu_key AND w.tanggal < p_tanggal - interval '5 years' RETURNING f.*)
  INSERT INTO dwh.arsip_kinerja_cabang SELECT * FROM x;
  GET DIAGNOSTICS n = ROW_COUNT; objek := 'kinerja diarsipkan'; jumlah_baris := n; RETURN NEXT;

  -- laporan evaluasi PDF: 3 tahun, dihapus
  DELETE FROM staging.stg_laporan_pdf WHERE waktu_muat < p_tanggal - interval '3 years';
  GET DIAGNOSTICS n = ROW_COUNT; objek := 'stg_laporan_pdf dihapus'; jumlah_baris := n; RETURN NEXT;

  -- survei kepuasan: 2 tahun, dihapus
  DELETE FROM dwh.fact_survei s USING dwh.dim_waktu w
   WHERE s.waktu_key = w.waktu_key AND w.tanggal < p_tanggal - interval '2 years';
  GET DIAGNOSTICS n = ROW_COUNT; objek := 'fact_survei dihapus'; jumlah_baris := n; RETURN NEXT;

  -- log setoran dan hasil cek kualitas: 1 tahun, dihapus
  DELETE FROM dwh.dq_hasil_cek WHERE tanggal_data < p_tanggal - interval '1 year';
  GET DIAGNOSTICS n = ROW_COUNT; objek := 'dq_hasil_cek dihapus'; jumlah_baris := n; RETURN NEXT;
  DELETE FROM staging.stg_log_setoran WHERE waktu_muat < p_tanggal - interval '1 year';
  GET DIAGNOSTICS n = ROW_COUNT; objek := 'stg_log_setoran dihapus'; jumlah_baris := n; RETURN NEXT;

  -- baris karantina: 6 bulan, dihapus
  DELETE FROM karantina.karantina_baris WHERE waktu_masuk < p_tanggal - interval '6 months';
  GET DIAGNOSTICS n = ROW_COUNT; objek := 'karantina dihapus'; jumlah_baris := n; RETURN NEXT;
END $$;
