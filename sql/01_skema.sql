-- ============================================================
-- EDS Pemantauan Kinerja Penjualan Cabang Supermarket
-- 01_skema.sql : skema, 21 tabel, indeks, dan komentar kolom
-- Jalankan sebagai pemilik basis data:  psql -d eds -f sql/01_skema.sql
-- ============================================================
CREATE SCHEMA IF NOT EXISTS staging;
CREATE SCHEMA IF NOT EXISTS karantina;
CREATE SCHEMA IF NOT EXISTS dwh;

-- ---------------------------------------------------------- STAGING (6 tabel, semua teks)
CREATE TABLE IF NOT EXISTS staging.stg_penjualan (
    sumber_file  varchar(100) NOT NULL,
    nomor_baris  integer      NOT NULL,
    tanggal      text, cabang text, kategori text, omzet text,
    waktu_muat   timestamp    NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS staging.stg_transaksi (
    sumber_file  varchar(100) NOT NULL,
    nomor_baris  integer      NOT NULL,
    tanggal text, kode_cabang text, jumlah_struk text,
    waktu_muat   timestamp    NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS staging.stg_target (
    sumber_file  varchar(100) NOT NULL,
    nomor_baris  integer      NOT NULL,
    kode_cabang text, tahun text, bulan text, target_penjualan_rp text,
    waktu_muat   timestamp    NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS staging.stg_log_setoran (
    sumber_file  varchar(100) NOT NULL,
    nomor_baris  integer      NOT NULL,
    kode_cabang text, tanggal_data text, waktu_diterima text, status text, tenggat text,
    waktu_muat   timestamp    NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS staging.stg_laporan_pdf (
    sumber_file  varchar(100) NOT NULL,
    kode_cabang  text, periode text,          -- diambil dari nama berkas LAP_<kode>_<yyyy>-<mm>.pdf
    teks_penuh   text,
    waktu_muat   timestamp    NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS staging.stg_survei (
    sumber_file  varchar(100) NOT NULL,
    nomor_baris  integer      NOT NULL,
    id_survei text, kode_cabang text, tanggal_survei text, channel text,
    rating_pelayanan text, rating_kebersihan text, rating_ketersediaan text, rating_keseluruhan text,
    komentar text,
    waktu_muat   timestamp    NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_stg_penjualan_file ON staging.stg_penjualan (sumber_file);
CREATE INDEX IF NOT EXISTS ix_stg_transaksi_file ON staging.stg_transaksi (sumber_file);
CREATE INDEX IF NOT EXISTS ix_stg_survei_file    ON staging.stg_survei (sumber_file);

-- ---------------------------------------------------------- KARANTINA (1 tabel)
CREATE TABLE IF NOT EXISTS karantina.karantina_baris (
    id           bigserial PRIMARY KEY,
    sumber       varchar(30)  NOT NULL,             -- penjualan, survei, ...
    sumber_file  varchar(100) NOT NULL,
    nomor_baris  integer,
    kode_aturan  varchar(8)   NOT NULL,
    alasan       text         NOT NULL,
    isi_baris    jsonb        NOT NULL,
    waktu_masuk  timestamp    NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_karantina_aturan ON karantina.karantina_baris (kode_aturan);

-- ---------------------------------------------------------- DWH: DIMENSI (4 tabel)
CREATE TABLE IF NOT EXISTS dwh.dim_cabang (
    cabang_key    serial PRIMARY KEY,
    kode_cabang   varchar(10) NOT NULL UNIQUE,
    nama_cabang   varchar(60) NOT NULL,
    kota          varchar(40) NOT NULL,
    provinsi      varchar(40) NOT NULL,
    tipe_toko     char(1),
    klaster       smallint,
    kepala_cabang varchar(60)
);
CREATE TABLE IF NOT EXISTS dwh.dim_produk (
    produk_key    serial PRIMARY KEY,
    kode_kategori varchar(5)  NOT NULL UNIQUE,
    nama_standar  varchar(60) NOT NULL,
    departemen    varchar(30) NOT NULL
);
CREATE TABLE IF NOT EXISTS dwh.dim_waktu (
    waktu_key    integer  PRIMARY KEY,              -- YYYYMMDD
    tanggal      date     NOT NULL UNIQUE,
    hari_pekan   varchar(10) NOT NULL,
    nomor_minggu smallint NOT NULL,
    bulan        smallint NOT NULL,
    kuartal      smallint NOT NULL,
    tahun        smallint NOT NULL
);
CREATE TABLE IF NOT EXISTS dwh.dim_kendala (
    kendala_key  serial PRIMARY KEY,
    kode_kendala varchar(30)  NOT NULL UNIQUE,
    nama_kendala varchar(100) NOT NULL,
    kelompok     varchar(30)  NOT NULL CHECK (kelompok IN ('Layanan','Fasilitas','Pasokan'))
);

-- ---------------------------------------------------------- DWH: FAKTA (5 tabel)
CREATE TABLE IF NOT EXISTS dwh.fact_penjualan_harian (
    cabang_key  integer NOT NULL REFERENCES dwh.dim_cabang,
    produk_key  integer NOT NULL REFERENCES dwh.dim_produk,
    waktu_key   integer NOT NULL REFERENCES dwh.dim_waktu,
    omzet_rp    numeric(14,0) NOT NULL CHECK (omzet_rp >= 0),
    sumber_file varchar(100),
    waktu_muat  timestamp NOT NULL DEFAULT now(),
    PRIMARY KEY (cabang_key, produk_key, waktu_key)
);
CREATE TABLE IF NOT EXISTS dwh.fact_kinerja_cabang (
    cabang_key  integer NOT NULL REFERENCES dwh.dim_cabang,
    waktu_key   integer NOT NULL REFERENCES dwh.dim_waktu,
    omzet_total_rp       numeric(14,0),             -- kosong bila TIDAK_ADA
    jumlah_struk         integer,
    rata2_nilai_struk_rp numeric(12,0),             -- omzet_total_rp / NULLIF(jumlah_struk,0)
    status_setoran       varchar(12) NOT NULL CHECK (status_setoran IN ('TEPAT_WAKTU','TERLAMBAT','TIDAK_ADA')),
    waktu_diterima       timestamp,
    sumber_file varchar(100),
    waktu_muat  timestamp NOT NULL DEFAULT now(),
    PRIMARY KEY (cabang_key, waktu_key)
);
CREATE TABLE IF NOT EXISTS dwh.fact_target_bulanan (
    cabang_key  integer NOT NULL REFERENCES dwh.dim_cabang,
    waktu_key   integer NOT NULL REFERENCES dwh.dim_waktu,   -- hari pertama bulan
    target_rp     numeric(14,0) NOT NULL,
    realisasi_rp  numeric(14,0),
    pencapaian_pct numeric(6,2),
    sumber_file varchar(100),
    waktu_muat  timestamp NOT NULL DEFAULT now(),
    PRIMARY KEY (cabang_key, waktu_key)
);
CREATE TABLE IF NOT EXISTS dwh.fact_kendala_bulanan (
    cabang_key  integer NOT NULL REFERENCES dwh.dim_cabang,
    waktu_key   integer NOT NULL REFERENCES dwh.dim_waktu,   -- hari pertama bulan
    kendala_key integer NOT NULL REFERENCES dwh.dim_kendala,
    kategori_terkait varchar(60) NOT NULL DEFAULT 'UMUM',
    durasi_hari smallint,
    sumber_file varchar(100),
    waktu_muat  timestamp NOT NULL DEFAULT now(),
    PRIMARY KEY (cabang_key, waktu_key, kendala_key, kategori_terkait)
);
CREATE TABLE IF NOT EXISTS dwh.fact_survei (
    survei_id   varchar(15) PRIMARY KEY,
    cabang_key  integer NOT NULL REFERENCES dwh.dim_cabang,
    waktu_key   integer NOT NULL REFERENCES dwh.dim_waktu,
    channel     varchar(10),
    rating_pelayanan    smallint CHECK (rating_pelayanan    BETWEEN 1 AND 5),
    rating_kebersihan   smallint CHECK (rating_kebersihan   BETWEEN 1 AND 5),
    rating_ketersediaan smallint CHECK (rating_ketersediaan BETWEEN 1 AND 5),
    rating_keseluruhan  smallint CHECK (rating_keseluruhan  BETWEEN 1 AND 5),
    komentar    text,
    topik       varchar(30),
    sumber_file varchar(100),
    waktu_muat  timestamp NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_fsurvei_cabang_waktu ON dwh.fact_survei (cabang_key, waktu_key);
CREATE INDEX IF NOT EXISTS ix_fpenj_waktu ON dwh.fact_penjualan_harian (waktu_key);

-- ---------------------------------------------------------- DWH: PENDUKUNG (5 tabel)
CREATE TABLE IF NOT EXISTS dwh.konfigurasi_format_cabang (
    kode_cabang    varchar(10) PRIMARY KEY,
    gaya           smallint    NOT NULL,
    pemisah        varchar(1)  NOT NULL,
    penyandian     varchar(15) NOT NULL DEFAULT 'utf-8',
    nama_kolom     text[]      NOT NULL,            -- urutan: tanggal, cabang, kategori, omzet
    format_tanggal varchar(20) NOT NULL,            -- iso | dmy_garis_miring | ymd_rapat | dmy_singkatan
    format_rupiah  varchar(15) NOT NULL             -- polos | rp_titik | desimal_koma
);
CREATE TABLE IF NOT EXISTS dwh.dq_aturan (
    kode_aturan varchar(8) PRIMARY KEY,
    aspek       varchar(20) NOT NULL,
    deskripsi   text        NOT NULL,
    ambang      numeric     NOT NULL,
    tipe_ambang varchar(12) NOT NULL CHECK (tipe_ambang IN ('skor_min','jumlah_maks'))
);
CREATE TABLE IF NOT EXISTS dwh.dq_hasil_cek (
    tanggal_data    date        NOT NULL,
    kode_cabang     varchar(10) NOT NULL,
    kode_aturan     varchar(8)  NOT NULL REFERENCES dwh.dq_aturan,
    baris_diperiksa integer     NOT NULL,
    baris_melanggar integer     NOT NULL,
    skor_pct        numeric(6,2),
    waktu_cek       timestamp   NOT NULL DEFAULT now(),
    PRIMARY KEY (tanggal_data, kode_cabang, kode_aturan)
);
CREATE TABLE IF NOT EXISTS dwh.etl_log (
    id_proses     bigserial PRIMARY KEY,
    nama_tugas    varchar(60) NOT NULL,
    waktu_mulai   timestamp   NOT NULL,
    waktu_selesai timestamp,
    baris_dibaca  integer DEFAULT 0,
    baris_dimuat  integer DEFAULT 0,
    baris_ditolak integer DEFAULT 0,
    status        varchar(12) NOT NULL,             -- BERJALAN | BERHASIL | GAGAL | PERINGATAN
    pesan         text
);
CREATE TABLE IF NOT EXISTS dwh.akses_cabang (
    username   name    NOT NULL,
    cabang_key integer NOT NULL REFERENCES dwh.dim_cabang,
    PRIMARY KEY (username, cabang_key)
);

-- ---------------------------------------------------------- METADATA TEKNIS (6.4)
COMMENT ON TABLE  dwh.fact_penjualan_harian IS 'Omzet satu kategori di satu cabang pada satu hari';
COMMENT ON TABLE  dwh.fact_kinerja_cabang   IS 'Ringkasan satu cabang pada satu hari; hari TIDAK_ADA tetap punya baris dengan omzet kosong';
COMMENT ON TABLE  dwh.fact_target_bulanan   IS 'Target dan realisasi satu cabang pada satu bulan (waktu_key = hari pertama bulan)';
COMMENT ON TABLE  dwh.fact_kendala_bulanan  IS 'Satu jenis kendala, per kategori bila ada, di satu cabang pada satu bulan';
COMMENT ON TABLE  dwh.fact_survei           IS 'Satu tanggapan survei kepuasan';
COMMENT ON COLUMN dwh.fact_kinerja_cabang.rata2_nilai_struk_rp IS 'omzet_total_rp dibagi NULLIF(jumlah_struk,0)';
COMMENT ON COLUMN dwh.fact_kinerja_cabang.status_setoran IS 'TEPAT_WAKTU, TERLAMBAT, atau TIDAK_ADA';
COMMENT ON COLUMN dwh.fact_target_bulanan.pencapaian_pct IS 'realisasi_rp dibagi target_rp, dikali 100';
COMMENT ON COLUMN dwh.fact_kendala_bulanan.kategori_terkait IS 'Kategori untuk kendala rak_kosong; UMUM untuk kendala lain';
COMMENT ON COLUMN dwh.dim_waktu.waktu_key IS 'Kunci berbentuk YYYYMMDD';
COMMENT ON COLUMN dwh.dq_hasil_cek.skor_pct IS '(baris_diperiksa - baris_melanggar) / baris_diperiksa * 100';
