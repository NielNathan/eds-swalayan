"""Dashboard EDS (Streamlit): empat halaman sesuai desain: Ringkasan, Perbandingan Cabang, Detail Cabang, Mutu Data.
Membaca view dan tabel di PostgreSQL; menyegarkan diri otomatis sehingga hasil pipeline langsung terlihat.

Jalankan:  streamlit run dashboard/app.py
Koneksi :  variabel EDS_DSN (atau EDS_DSN_DASHBOARD bila ingin akun baca-saja, misalnya role eds_pusat_baca)."""
import calendar
import os
from datetime import datetime
from decimal import Decimal

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import psycopg2
import streamlit as st

DSN = os.environ.get("EDS_DSN_DASHBOARD") or os.environ.get("EDS_DSN") or "host=localhost port=5432 dbname=eds user=postgres"
NAMA_BULAN = ["", "Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]
WARNA = {"hijau": "#2E9E6B", "kuning": "#E0A800", "merah": "#D64545"}

st.set_page_config(page_title="EDS PT Swalayan Nusantara Ritel", layout="wide", page_icon="📊")


@st.cache_data(ttl=3, show_spinner=False)
def q(sql, params=None):
    """Satu koneksi pendek per query; hasil di-cache 3 detik supaya penyegaran otomatis tetap ringan."""
    conn = psycopg2.connect(DSN)
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            df = pd.DataFrame(cur.fetchall(), columns=[c[0] for c in cur.description])
            # kolom numeric PostgreSQL datang sebagai Decimal (dtype object); ubah ke angka biasa
            for kol in df.columns:
                if df[kol].dtype == object and df[kol].map(lambda v: isinstance(v, Decimal)).any():
                    df[kol] = df[kol].map(lambda v: float(v) if isinstance(v, Decimal) else v).astype(float)
            return df
    finally:
        conn.close()


def rp(x, satuan=True):
    """Format rupiah gaya Indonesia: 1.234,56"""
    if x is None or pd.isna(x):
        return "-"
    x = float(x)
    if satuan and abs(x) >= 1e9:
        s, suf = f"{x / 1e9:,.2f}", " miliar"
    elif satuan and abs(x) >= 1e6:
        s, suf = f"{x / 1e6:,.1f}", " juta"
    else:
        s, suf = f"{x:,.0f}", ""
    return "Rp " + s.translate(str.maketrans(",.", ".,")) + suf


def rp_ringkas(x):
    """Rp 63,5 M (M = miliar), muat di kartu metrik"""
    if x is None or pd.isna(x):
        return "-"
    return "Rp " + f"{float(x) / 1e9:,.2f}".translate(str.maketrans(",.", ".,")) + " M"


def pct(x):
    return "-" if x is None or pd.isna(x) else f"{x:.1f}%".replace(".", ",")


def label_bulan(t, b):
    return f"{NAMA_BULAN[int(b)]} {int(t)}"


# ------------------------------------------------------------------ sidebar
st.sidebar.title("EDS Swalayan Nusantara")
halaman = st.sidebar.radio("Halaman", ["1. Ringkasan", "2. Perbandingan Cabang", "3. Detail Cabang", "4. Mutu Data"])

periode = q("""SELECT DISTINCT w.tahun, w.bulan FROM dwh.fact_kinerja_cabang f JOIN dwh.dim_waktu w USING (waktu_key)
               ORDER BY 1 DESC, 2 DESC""")
if periode.empty:
    st.warning("Data warehouse masih kosong. Jalankan pipeline ETL terlebih dahulu (lihat INSTALASI.md).")
    st.stop()
opsi = [(int(r.tahun), int(r.bulan)) for r in periode.itertuples()]
tahun, bulan = st.sidebar.selectbox("Periode", opsi, format_func=lambda x: label_bulan(*x))
auto = st.sidebar.toggle("Segarkan otomatis", value=True)
jeda = st.sidebar.slider("Setiap (detik)", 3, 30, 5, disabled=not auto)


# ------------------------------------------------------------------ insight otomatis
def insight(tahun, bulan):
    hasil = []
    k = q("SELECT * FROM dwh.v_kpi01_pencapaian_target WHERE tahun=%s AND bulan=%s ORDER BY pencapaian_pct DESC", (tahun, bulan))
    if not k.empty:
        a, b = k.iloc[0], k.iloc[-1]
        hasil.append(f"Pencapaian target tertinggi **{a.nama_cabang}** ({pct(a.pencapaian_pct)}), terendah **{b.nama_cabang}** "
                     f"({pct(b.pencapaian_pct)}). {int((k.indikator == 'merah').sum())} dari {len(k)} cabang berstatus merah (di bawah 90%).")
    kat = q("""SELECT p.nama_standar, sum(f.omzet_rp) AS omzet FROM dwh.fact_penjualan_harian f
               JOIN dwh.dim_produk p USING (produk_key) JOIN dwh.dim_waktu w USING (waktu_key)
               WHERE w.tahun=%s AND w.bulan=%s GROUP BY 1 ORDER BY 2 DESC""", (tahun, bulan))
    if not kat.empty:
        top3 = kat.head(3)
        hasil.append(f"Tiga kategori terbesar ({', '.join(top3.nama_standar)}) menyumbang **{100 * top3.omzet.sum() / kat.omzet.sum():.0f}%** omzet bulan ini.")
    # hubungan kendala dan kepuasan, memakai seluruh riwayat
    d = q("""SELECT s.kode_cabang, s.tahun, s.bulan, s.skor_pelayanan, s.skor_ketersediaan,
                    EXISTS (SELECT 1 FROM dwh.v_kpi06_ringkasan_kendala v WHERE v.kode_cabang=s.kode_cabang AND v.tahun=s.tahun
                            AND v.bulan=s.bulan AND v.kode_kendala IN ('antrean_kasir','kurang_kasir')) AS kendala_kasir,
                    EXISTS (SELECT 1 FROM dwh.v_kpi06_ringkasan_kendala v WHERE v.kode_cabang=s.kode_cabang AND v.tahun=s.tahun
                            AND v.bulan=s.bulan AND v.kode_kendala='rak_kosong') AS rak_kosong
             FROM dwh.v_kpi05_kepuasan s""")
    for kolom, flag, teks in [("skor_pelayanan", "kendala_kasir", "kendala kasir (antrean atau kekurangan tenaga)"),
                              ("skor_ketersediaan", "rak_kosong", "rak kosong")]:
        if d[flag].any() and (~d[flag]).any():
            ada, tdk = d.loc[d[flag], kolom].mean(), d.loc[~d[flag], kolom].mean()
            hasil.append(f"Pada cabang-bulan dengan {teks}, skor {kolom.replace('skor_', '')} rata-rata **{ada:.2f}** "
                         f"dibanding **{tdk:.2f}** tanpa kendala (selisih {tdk - ada:.2f} poin).")
    s = q("SELECT kode_cabang, kepatuhan_pct FROM dwh.v_kpi04_kepatuhan_setoran WHERE tahun=%s AND bulan=%s ORDER BY 2 LIMIT 1", (tahun, bulan))
    if not s.empty:
        hasil.append(f"Kepatuhan setoran terendah: **{s.kode_cabang.iloc[0]}** ({pct(s.kepatuhan_pct.iloc[0])} hari tepat waktu).")
    w = q("""SELECT awal_minggu, sum(omzet_rp) AS omzet FROM dwh.v_kpi02_tren_mingguan
             GROUP BY 1 HAVING max(jumlah_hari) = 7 ORDER BY 1 DESC LIMIT 2""")
    if len(w) == 2:
        hasil.append(f"Omzet pekan lengkap terakhir (mulai {w.awal_minggu.iloc[0]:%d %b}) dibanding pekan sebelumnya: "
                     f"**{100 * (w.omzet.iloc[0] / w.omzet.iloc[1] - 1):+.1f}%**.")
    return hasil


# ------------------------------------------------------------------ halaman
def hal_ringkasan():
    st.header(f"Ringkasan Perusahaan: {label_bulan(tahun, bulan)}")
    k = q("SELECT * FROM dwh.v_kpi01_pencapaian_target WHERE tahun=%s AND bulan=%s", (tahun, bulan))
    kep = q("SELECT avg(skor_keseluruhan) AS skor, sum(jumlah_tanggapan) AS n FROM dwh.v_kpi05_kepuasan WHERE tahun=%s AND bulan=%s", (tahun, bulan))
    pat = q("SELECT avg(kepatuhan_pct) AS p FROM dwh.v_kpi04_kepatuhan_setoran WHERE tahun=%s AND bulan=%s", (tahun, bulan))
    real, tgt = k.realisasi_rp.sum(), k.target_rp.sum()
    # laju: bila bulan belum lengkap, bandingkan dengan target sebanding hari yang sudah berjalan
    akhir_data = q("""SELECT max(w.tanggal) AS t FROM dwh.fact_kinerja_cabang f JOIN dwh.dim_waktu w USING (waktu_key)
                      WHERE w.tahun=%s AND w.bulan=%s""", (tahun, bulan))["t"].iloc[0]
    hari_bulan = calendar.monthrange(tahun, bulan)[1]
    hari = akhir_data.day
    c = st.columns(5)
    c[0].metric("Realisasi (M = miliar)", rp_ringkas(real))
    c[1].metric("Target bulan", rp_ringkas(tgt))
    c[2].metric("Pencapaian", pct(100 * real / tgt) if tgt else "-")
    c[3].metric("Cabang di bawah target", f"{int((k.pencapaian_pct < 100).sum())} dari {len(k)}")
    c[4].metric("Skor kepuasan", f"{kep.skor.iloc[0]:.2f} / 5".replace(".", ",") if pd.notna(kep.skor.iloc[0]) else "-")
    if hari < hari_bulan:
        laju = 100 * real / (tgt * hari / hari_bulan)
        st.caption(f"Bulan berjalan: baru {hari} dari {hari_bulan} hari. Terhadap target sebanding hari berjalan, laju pencapaian **{pct(laju)}**.")
    st.caption(f"Kepatuhan setoran rata-rata cabang: {pct(pat.p.iloc[0])}")

    kiri, kanan = st.columns([3, 2])
    with kiri:
        mode = st.radio("Tren omzet", ["Mingguan", "Harian"], horizontal=True, key="tren1")
        if mode == "Mingguan":
            t = q("""SELECT awal_minggu AS waktu, sum(omzet_rp) AS omzet FROM dwh.v_kpi02_tren_mingguan
                     GROUP BY 1 HAVING max(jumlah_hari) = 7 ORDER BY 1""")
        else:
            t = q("""SELECT w.tanggal AS waktu, sum(f.omzet_total_rp) AS omzet FROM dwh.fact_kinerja_cabang f
                     JOIN dwh.dim_waktu w USING (waktu_key) GROUP BY 1 ORDER BY 1""")
        fig = px.line(t, x="waktu", y="omzet", markers=(mode == "Harian" and len(t) < 60))
        fig.update_layout(height=340, margin=dict(l=0, r=0, t=10, b=0), yaxis_title="Omzet (Rp)", xaxis_title=None)
        st.plotly_chart(fig, use_container_width=True)
        if mode == "Mingguan":
            st.caption("Hanya pekan lengkap (7 hari). Pilih Harian untuk melihat hari terbaru.")
    with kanan:
        kk = k.sort_values("pencapaian_pct")
        fig = go.Figure(go.Bar(x=kk.pencapaian_pct, y=kk.kode_cabang, orientation="h",
                               marker_color=[WARNA[i] for i in kk.indikator],
                               text=[pct(v) for v in kk.pencapaian_pct], textposition="outside"))
        fig.add_vline(x=100, line_dash="dash")
        fig.update_layout(height=340, margin=dict(l=0, r=30, t=10, b=0), xaxis_title="Pencapaian target (%)")
        st.plotly_chart(fig, use_container_width=True)
    st.subheader("Insight")
    for teks in insight(tahun, bulan):
        st.markdown(f"- {teks}")


def hal_perbandingan():
    st.header("Perbandingan Cabang")
    h = q("SELECT kode_cabang, tahun, bulan, pencapaian_pct FROM dwh.v_kpi01_pencapaian_target ORDER BY tahun, bulan")
    h["bulan_label"] = [label_bulan(t, b) for t, b in zip(h.tahun, h.bulan)]
    pivot = h.pivot(index="kode_cabang", columns="bulan_label", values="pencapaian_pct")[list(dict.fromkeys(h.bulan_label))]
    fig = px.imshow(pivot, text_auto=".0f", aspect="auto", color_continuous_scale=["#D64545", "#E0A800", "#2E9E6B"],
                    zmin=85, zmax=110, labels=dict(color="% target"))
    fig.update_layout(height=420, margin=dict(l=0, r=0, t=30, b=0), title="Pencapaian target: cabang x bulan")
    st.plotly_chart(fig, use_container_width=True)
    kiri, kanan = st.columns(2)
    with kiri:
        st.subheader(f"Peringkat {label_bulan(tahun, bulan)}")
        r = q("""SELECT k.kode_cabang AS cabang, k.kota, k.pencapaian_pct AS "pencapaian (persen)", k.indikator,
                        round(b.basket_size_rp) AS "basket size (Rp)", s.skor_keseluruhan AS kepuasan
                 FROM dwh.v_kpi01_pencapaian_target k
                 LEFT JOIN dwh.v_kpi03_basket_size_bulanan b ON b.kode_cabang=k.kode_cabang AND b.tahun=k.tahun AND b.bulan=k.bulan
                 LEFT JOIN dwh.v_kpi05_kepuasan s ON s.kode_cabang=k.kode_cabang AND s.tahun=k.tahun AND s.bulan=k.bulan
                 WHERE k.tahun=%s AND k.bulan=%s ORDER BY k.pencapaian_pct DESC""", (tahun, bulan))
        r.index = range(1, len(r) + 1)
        st.dataframe(r, use_container_width=True, height=440)
    with kanan:
        st.subheader("Basket size dan kepuasan")
        sc = q("""SELECT k.kode_cabang, b.basket_size_rp, s.skor_keseluruhan, k.realisasi_rp
                  FROM dwh.v_kpi01_pencapaian_target k
                  JOIN dwh.v_kpi03_basket_size_bulanan b ON b.kode_cabang=k.kode_cabang AND b.tahun=k.tahun AND b.bulan=k.bulan
                  JOIN dwh.v_kpi05_kepuasan s ON s.kode_cabang=k.kode_cabang AND s.tahun=k.tahun AND s.bulan=k.bulan
                  WHERE k.tahun=%s AND k.bulan=%s""", (tahun, bulan))
        fig = px.scatter(sc, x="basket_size_rp", y="skor_keseluruhan", size="realisasi_rp", text="kode_cabang")
        fig.update_traces(textposition="top center")
        fig.update_layout(height=440, margin=dict(l=0, r=0, t=10, b=0), xaxis_title="Rata-rata nilai per struk (Rp)", yaxis_title="Skor kepuasan")
        st.plotly_chart(fig, use_container_width=True)


def hal_detail():
    st.header("Detail Cabang")
    cab = q("SELECT kode_cabang, nama_cabang FROM dwh.dim_cabang ORDER BY 1")
    pilih = st.selectbox("Cabang", cab.kode_cabang, format_func=lambda c: f"{c}  {cab.set_index('kode_cabang').nama_cabang[c]}")
    k = q("SELECT * FROM dwh.v_kpi01_pencapaian_target WHERE kode_cabang=%s AND tahun=%s AND bulan=%s", (pilih, tahun, bulan))
    b = q("SELECT basket_size_rp FROM dwh.v_kpi03_basket_size_bulanan WHERE kode_cabang=%s AND tahun=%s AND bulan=%s", (pilih, tahun, bulan))
    s = q("SELECT * FROM dwh.v_kpi05_kepuasan WHERE kode_cabang=%s AND tahun=%s AND bulan=%s", (pilih, tahun, bulan))
    p = q("SELECT * FROM dwh.v_kpi04_kepatuhan_setoran WHERE kode_cabang=%s AND tahun=%s AND bulan=%s", (pilih, tahun, bulan))
    c = st.columns(5)
    if not k.empty:
        c[0].metric("Realisasi (M = miliar)", rp_ringkas(k.realisasi_rp.iloc[0]))
        c[1].metric("Pencapaian", pct(k.pencapaian_pct.iloc[0]))
    c[2].metric("Basket size", rp(b.basket_size_rp.iloc[0], satuan=False) if not b.empty else "-")
    c[3].metric("Skor kepuasan", f"{s.skor_keseluruhan.iloc[0]:.2f}".replace(".", ",") if not s.empty else "-")
    c[4].metric("Kepatuhan setoran", pct(p.kepatuhan_pct.iloc[0]) if not p.empty else "-")

    kiri, kanan = st.columns(2)
    with kiri:
        t = q("""SELECT w.tanggal, f.omzet_total_rp AS omzet, f.status_setoran FROM dwh.fact_kinerja_cabang f
                 JOIN dwh.dim_waktu w USING (waktu_key) JOIN dwh.dim_cabang c USING (cabang_key)
                 WHERE c.kode_cabang=%s AND w.tahun=%s AND w.bulan=%s ORDER BY 1""", (pilih, tahun, bulan))
        fig = px.bar(t, x="tanggal", y="omzet", color="status_setoran",
                     color_discrete_map={"TEPAT_WAKTU": "#2E9E6B", "TERLAMBAT": "#E0A800", "TIDAK_ADA": "#D64545"})
        fig.update_layout(height=330, margin=dict(l=0, r=0, t=30, b=0), title="Omzet harian dan status setoran", yaxis_title="Omzet (Rp)")
        st.plotly_chart(fig, use_container_width=True)
    with kanan:
        kat = q("""SELECT p.nama_standar AS kategori, sum(f.omzet_rp) AS omzet FROM dwh.fact_penjualan_harian f
                   JOIN dwh.dim_produk p USING (produk_key) JOIN dwh.dim_waktu w USING (waktu_key)
                   JOIN dwh.dim_cabang c USING (cabang_key)
                   WHERE c.kode_cabang=%s AND w.tahun=%s AND w.bulan=%s GROUP BY 1 ORDER BY 2 DESC LIMIT 10""", (pilih, tahun, bulan))
        fig = px.bar(kat.iloc[::-1], x="omzet", y="kategori", orientation="h")
        fig.update_layout(height=330, margin=dict(l=0, r=0, t=30, b=0), title="Sepuluh kategori terbesar", xaxis_title="Omzet (Rp)")
        st.plotly_chart(fig, use_container_width=True)
    kiri, kanan = st.columns(2)
    with kiri:
        st.subheader("Kendala operasional bulan ini")
        kd = q("""SELECT kode_kendala AS kendala, kelompok, total_durasi_hari AS "durasi (hari)" FROM dwh.v_kpi06_ringkasan_kendala
                  WHERE kode_cabang=%s AND tahun=%s AND bulan=%s""", (pilih, tahun, bulan))
        if kd.empty:
            st.success("Tidak ada kendala dilaporkan.")
        else:
            st.dataframe(kd, use_container_width=True, hide_index=True)
    with kanan:
        st.subheader("Topik komentar pelanggan")
        tp = q("""SELECT coalesce(s.topik, 'tanpa komentar') AS topik, count(*) AS jumlah, round(avg(s.rating_keseluruhan), 2) AS rating
                  FROM dwh.fact_survei s JOIN dwh.dim_waktu w USING (waktu_key) JOIN dwh.dim_cabang c USING (cabang_key)
                  WHERE c.kode_cabang=%s AND w.tahun=%s AND w.bulan=%s GROUP BY 1 ORDER BY 2 DESC""", (pilih, tahun, bulan))
        st.dataframe(tp, use_container_width=True, hide_index=True)


def hal_mutu():
    st.header("Mutu Data")
    try:
        m = q("SELECT * FROM dwh.v_mutu_data_aspek ORDER BY bulan, kode_aturan")
    except psycopg2.errors.InsufficientPrivilege:
        st.info("Halaman ini hanya untuk pusat dan data steward. Akun cabang tidak memiliki akses ke data mutu dan log pipeline.")
        return
    if m.empty:
        st.info("Belum ada hasil pengecekan.")
        return
    skr = m[m.bulan == pd.Timestamp(year=tahun, month=bulan, day=1).date()]
    if skr.empty:
        skr = m[m.bulan == m.bulan.max()]
    tampil = skr.assign(status=skr.memenuhi_ambang.map({True: "memenuhi", False: "DI BAWAH AMBANG"}))
    cols = st.columns(5)
    for col, (aspek, g) in zip(cols, tampil.groupby("aspek")):
        col.metric(aspek, pct(100 * (g.baris_diperiksa.sum() - g.baris_melanggar.sum()) / g.baris_diperiksa.sum()))
    kiri, kanan = st.columns([3, 2])
    with kiri:
        st.subheader("Aturan terhadap ambang")
        t = tampil[["kode_aturan", "aspek", "baris_diperiksa", "baris_melanggar", "skor_pct", "ambang", "tipe_ambang", "status"]]
        st.dataframe(t, use_container_width=True, hide_index=True)
    with kanan:
        st.subheader("Baris karantina per aturan")
        kar = q("SELECT kode_aturan, sum(jumlah_baris) AS baris FROM dwh.v_karantina_per_aturan GROUP BY 1 ORDER BY 1")
        st.plotly_chart(px.bar(kar, x="kode_aturan", y="baris").update_layout(height=300, margin=dict(l=0, r=0, t=10, b=0)),
                        use_container_width=True)
    st.subheader("Tren skor per aturan")
    tr = m.pivot(index="bulan", columns="kode_aturan", values="skor_pct")
    st.plotly_chart(px.line(tr, markers=True).update_layout(height=320, margin=dict(l=0, r=0, t=10, b=0), yaxis_title="Skor (%)"),
                    use_container_width=True)
    st.subheader("Proses pipeline terakhir")
    st.dataframe(q("""SELECT nama_tugas AS tugas, status, baris_dibaca AS dibaca, baris_dimuat AS dimuat, baris_ditolak AS ditolak,
                             waktu_selesai FROM dwh.etl_log ORDER BY id_proses DESC LIMIT 10"""), use_container_width=True, hide_index=True)


HALAMAN = {"1. Ringkasan": hal_ringkasan, "2. Perbandingan Cabang": hal_perbandingan,
           "3. Detail Cabang": hal_detail, "4. Mutu Data": hal_mutu}


@st.fragment(run_every=f"{jeda}s" if auto else None)
def isi():
    terakhir = q("""SELECT max(w.tanggal) AS hari FROM dwh.fact_kinerja_cabang f JOIN dwh.dim_waktu w USING (waktu_key)
                    WHERE f.status_setoran <> 'TIDAK_ADA'""")["hari"].iloc[0]
    try:
        proses = q("SELECT max(waktu_selesai) AS t FROM dwh.etl_log WHERE status IN ('BERHASIL','PERINGATAN')")["t"].iloc[0]
        info_proses = f" | Pipeline terakhir selesai: **{proses:%d %b %Y %H:%M:%S}**"
    except psycopg2.errors.InsufficientPrivilege:  # akun cabang memang tidak boleh membaca etl_log
        info_proses = ""
    st.caption(f"Data terakhir masuk: **{terakhir}**{info_proses} | Layar diperbarui {datetime.now():%H:%M:%S}")
    HALAMAN[halaman]()


isi()
