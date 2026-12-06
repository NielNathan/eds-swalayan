-- 04_keamanan_rls.sql : role, hak akses, dan row-level security (Bab 6.2)
-- Jalankan sebagai pemilik basis data / superuser setelah 01-03.
DO $$
DECLARE r text;
BEGIN
  FOREACH r IN ARRAY ARRAY['eds_pusat_baca','eds_bi','eds_cabang_baca','eds_admin'] LOOP
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = r) THEN
      EXECUTE format('CREATE ROLE %I NOLOGIN', r);
    END IF;
  END LOOP;
END $$;

GRANT USAGE ON SCHEMA dwh, staging, karantina TO eds_pusat_baca, eds_bi, eds_cabang_baca, eds_admin;

-- eds_pusat_baca : baca dwh, semua cabang
GRANT SELECT ON ALL TABLES IN SCHEMA dwh TO eds_pusat_baca;
-- eds_cabang_baca: baca dwh, hanya cabangnya (dibatasi RLS di bawah)
GRANT SELECT ON ALL TABLES IN SCHEMA dwh TO eds_cabang_baca;
REVOKE SELECT ON dwh.etl_log, dwh.dq_hasil_cek, dwh.dq_aturan, dwh.konfigurasi_format_cabang,
                 dwh.v_mutu_data_aspek, dwh.v_karantina_per_aturan FROM eds_cabang_baca;
-- eds_bi : baca dan tulis di staging, karantina, dwh
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA staging, karantina, dwh TO eds_bi;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA staging, karantina, dwh TO eds_bi;
-- eds_admin: kelola
GRANT ALL ON ALL TABLES IN SCHEMA staging, karantina, dwh TO eds_admin;
GRANT ALL ON ALL SEQUENCES IN SCHEMA staging, karantina, dwh TO eds_admin;
-- pusat dan cabang tidak punya hak apa pun di staging dan karantina

-- ---------------------------------------------------------- Row-level security
-- Tabel akses_cabang (username, cabang_key) menyimpan cabang yang boleh dilihat tiap manajer.
DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['fact_penjualan_harian','fact_kinerja_cabang','fact_target_bulanan',
                           'fact_kendala_bulanan','fact_survei'] LOOP
    EXECUTE format('ALTER TABLE dwh.%I ENABLE ROW LEVEL SECURITY', t);
    EXECUTE format('DROP POLICY IF EXISTS p_cabang ON dwh.%I', t);
    EXECUTE format('DROP POLICY IF EXISTS p_pusat ON dwh.%I', t);
    EXECUTE format($f$CREATE POLICY p_cabang ON dwh.%I FOR SELECT TO eds_cabang_baca
                      USING (cabang_key IN (SELECT cabang_key FROM dwh.akses_cabang
                                            WHERE username = current_user))$f$, t);
    EXECUTE format('CREATE POLICY p_pusat ON dwh.%I FOR ALL TO eds_pusat_baca, eds_bi, eds_admin USING (true) WITH CHECK (true)', t);
  END LOOP;
END $$;

-- dim_cabang dan akses_cabang ikut dibatasi agar manajer tidak melihat cabang lain
ALTER TABLE dwh.dim_cabang ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS p_cabang ON dwh.dim_cabang;
DROP POLICY IF EXISTS p_pusat  ON dwh.dim_cabang;
CREATE POLICY p_cabang ON dwh.dim_cabang FOR SELECT TO eds_cabang_baca
   USING (cabang_key IN (SELECT cabang_key FROM dwh.akses_cabang WHERE username = current_user));
CREATE POLICY p_pusat ON dwh.dim_cabang FOR ALL TO eds_pusat_baca, eds_bi, eds_admin USING (true) WITH CHECK (true);

ALTER TABLE dwh.akses_cabang ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS p_cabang ON dwh.akses_cabang;
DROP POLICY IF EXISTS p_pusat  ON dwh.akses_cabang;
CREATE POLICY p_cabang ON dwh.akses_cabang FOR SELECT TO eds_cabang_baca USING (username = current_user);
CREATE POLICY p_pusat  ON dwh.akses_cabang FOR ALL TO eds_pusat_baca, eds_bi, eds_admin USING (true) WITH CHECK (true);
REVOKE ALL ON dwh.akses_cabang FROM eds_pusat_baca;   -- daftar akun hanya untuk custodian, steward, dan admin

-- ---------------------------------------------------------- Contoh pembuatan akun manajer (custodian)
-- CREATE ROLE mgr_bdg01 LOGIN PASSWORD '...';  GRANT eds_cabang_baca TO mgr_bdg01;
-- INSERT INTO dwh.akses_cabang SELECT 'mgr_bdg01', cabang_key FROM dwh.dim_cabang WHERE kode_cabang = 'BDG-01';
