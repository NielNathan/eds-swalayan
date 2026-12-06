"""Tugas 4: aturan kualitas data DQ-01 sampai DQ-10. Baris yang gagal dipindahkan ke karantina,
hasil hitung per aturan, cabang, dan hari disimpan ke dwh.dq_hasil_cek."""
import json

import numpy as np
import pandas as pd

from . import transform as T

URUT = ["DQ-06", "DQ-02", "DQ-07", "DQ-03", "DQ-04", "DQ-09"]          # aturan yang dicatat bila beberapa gagal
ALASAN = {
    "DQ-02": "omzet kosong atau tidak dapat dibaca", "DQ-03": "kode cabang tidak ada di master cabang",
    "DQ-04": "nama kategori tidak ada di kamus kategori", "DQ-06": "tanggal tidak ada di kalender",
    "DQ-07": "omzet negatif", "DQ-09": "baris ganda (cabang, tanggal, kategori)",
    "DQ-08": "rating di luar rentang 1 sampai 5", "DQ-10": "survei_id ganda",
}


def _karantina(sumber, df, pelanggaran, urut, kolom_isi):
    """pelanggaran: dict kode_aturan -> Series boolean. Satu baris karantina per baris sumber."""
    rows = []
    gagal = np.zeros(len(df), dtype=bool)
    for v in pelanggaran.values():
        gagal |= v.to_numpy()
    for pos in np.flatnonzero(gagal):
        kena = [k for k in urut if pelanggaran[k].iloc[pos]]
        r = df.iloc[pos]
        rows.append(dict(sumber=sumber, sumber_file=r["sumber_file"], nomor_baris=int(r["nomor_baris"]),
                         kode_aturan=kena[0], alasan="; ".join(ALASAN[k] for k in kena),
                         isi_baris=json.dumps({c: str(r[c]) for c in kolom_isi}, ensure_ascii=False)))
    return pd.DataFrame(rows, columns=["sumber", "sumber_file", "nomor_baris", "kode_aturan", "alasan", "isi_baris"])


def periksa_penjualan(stg, konf, peta_cabang, peta_kategori, dari=None, sampai=None):
    """stg: isi staging.stg_penjualan. konf: dict kode_file -> (format_tanggal, format_rupiah).
    peta_cabang: kode normal -> kode_cabang. peta_kategori: nama normal -> kode_kategori.
    Mengembalikan (bersih, karantina, hasil)."""
    bersih, kar, hasil = [], [], []
    for sumber_file, df in stg.groupby("sumber_file", sort=False):
        df = df.sort_values("nomor_baris").reset_index(drop=True)
        kode_file = sumber_file.removeprefix("penjualan_").removesuffix(".csv")
        f_tgl, f_rp = konf[kode_file]
        tgl = T.parse_tanggal(df["tanggal"], f_tgl)
        nilai = T.parse_rupiah(df["omzet"], f_rp)
        kode = df["cabang"].map(T.norm_kode).map(peta_cabang)
        kat = df["kategori"].map(T.norm_kategori).map(peta_kategori)
        v = {"DQ-06": tgl.isna(), "DQ-02": nilai.isna(), "DQ-07": nilai < 0,
             "DQ-03": kode.isna(), "DQ-04": kat.isna()}
        kunci_ok = ~(v["DQ-06"] | v["DQ-03"] | v["DQ-04"])
        ganda = pd.Series(False, index=df.index)
        ganda[kunci_ok] = pd.DataFrame({"k": kode, "t": tgl, "c": kat})[kunci_ok].duplicated(keep="first")
        v["DQ-09"] = ganda
        acuan = tgl.ffill().bfill()                         # baris bertanggal rusak dikaitkan ke hari di sekitarnya
        if dari is not None:
            dalam = (acuan >= pd.Timestamp(dari)) & (acuan <= pd.Timestamp(sampai))
            df, tgl, nilai, kode, kat, acuan = [x[dalam].reset_index(drop=True) for x in (df, tgl, nilai, kode, kat, acuan)]
            v = {k: s[dalam].reset_index(drop=True) for k, s in v.items()}
        gagal = pd.concat(v.values(), axis=1).any(axis=1)
        ok = ~gagal
        bersih.append(pd.DataFrame({"kode_cabang": kode[ok], "tanggal": tgl[ok].dt.date, "kode_kategori": kat[ok],
                                    "omzet_rp": nilai[ok].round(0).astype("int64"), "sumber_file": sumber_file}))
        kar.append(_karantina("penjualan", df, v, URUT, ["tanggal", "cabang", "kategori", "omzet"]))
        hari = acuan.dt.date
        agg = pd.DataFrame({"tanggal_data": hari, "kode_cabang": kode_file, "baris_diperiksa": 1,
                            **{k: s.astype(int) for k, s in v.items()}}).groupby(["tanggal_data", "kode_cabang"]).sum().reset_index()
        for k in v:
            hasil.append(agg.assign(kode_aturan=k, baris_melanggar=agg[k])[
                ["tanggal_data", "kode_cabang", "kode_aturan", "baris_diperiksa", "baris_melanggar"]])
    return (pd.concat(bersih, ignore_index=True) if bersih else pd.DataFrame(),
            pd.concat(kar, ignore_index=True) if kar else pd.DataFrame(),
            pd.concat(hasil, ignore_index=True) if hasil else pd.DataFrame())


def periksa_transaksi(stg, peta_cabang, dari=None, sampai=None):
    """Transaksi harian: tanggal harus valid dan jumlah struk bilangan bulat tidak negatif."""
    df = stg.sort_values("nomor_baris").reset_index(drop=True)
    tgl = T.parse_tanggal(df["tanggal"], "iso")
    n = pd.to_numeric(df["jumlah_struk"].str.strip().replace("", np.nan), errors="coerce")
    kode = df["kode_cabang"].map(T.norm_kode).map(peta_cabang)
    v = {"DQ-06": tgl.isna(), "DQ-02": n.isna(), "DQ-07": n < 0, "DQ-03": kode.isna()}
    if dari is not None:
        dalam = (tgl >= pd.Timestamp(dari)) & (tgl <= pd.Timestamp(sampai)) | tgl.isna()
        df, tgl, n, kode = [x[dalam].reset_index(drop=True) for x in (df, tgl, n, kode)]
        v = {k: s[dalam].reset_index(drop=True) for k, s in v.items()}
    gagal = pd.concat(v.values(), axis=1).any(axis=1)
    ok = ~gagal
    bersih = pd.DataFrame({"kode_cabang": kode[ok], "tanggal": tgl[ok].dt.date, "jumlah_struk": n[ok].astype(int)})
    bersih = bersih.drop_duplicates(["kode_cabang", "tanggal"], keep="first")
    return bersih, _karantina("transaksi", df, v, ["DQ-06", "DQ-02", "DQ-07", "DQ-03"], ["tanggal", "kode_cabang", "jumlah_struk"])


def periksa_survei(stg, peta_cabang, dari=None, sampai=None):
    """DQ-08 rating 1 sampai 5; DQ-10 survei_id unik (baris pertama dipakai)."""
    df = stg.sort_values("nomor_baris").reset_index(drop=True)
    tgl = T.parse_tanggal(df["tanggal_survei"], "iso")
    kode = df["kode_cabang"].map(T.norm_kode).map(peta_cabang)
    nilai = pd.concat([pd.to_numeric(df[c].str.strip().replace("", np.nan), errors="coerce")
                       for c in ["rating_pelayanan", "rating_kebersihan", "rating_ketersediaan", "rating_keseluruhan"]], axis=1)
    rating_salah = nilai.isna().any(axis=1) | (nilai < 1).any(axis=1) | (nilai > 5).any(axis=1) | ((nilai % 1) != 0).any(axis=1)
    id_ = df["id_survei"].str.strip()
    ganda = id_.duplicated(keep="first")
    v = {"DQ-06": tgl.isna(), "DQ-03": kode.isna(), "DQ-08": rating_salah, "DQ-10": ganda}
    acuan = tgl.ffill().bfill()
    if dari is not None:
        dalam = (acuan >= pd.Timestamp(dari)) & (acuan <= pd.Timestamp(sampai))
        df, tgl, kode, nilai, id_, acuan = [x[dalam].reset_index(drop=True) for x in (df, tgl, kode, nilai, id_, acuan)]
        v = {k: s[dalam].reset_index(drop=True) for k, s in v.items()}
    gagal = pd.concat(v.values(), axis=1).any(axis=1)
    ok = ~gagal
    bersih = pd.DataFrame({
        "survei_id": id_[ok], "kode_cabang": kode[ok], "tanggal": tgl[ok].dt.date, "channel": df["channel"][ok].str.strip(),
        "rating_pelayanan": nilai.iloc[:, 0][ok].astype(int), "rating_kebersihan": nilai.iloc[:, 1][ok].astype(int),
        "rating_ketersediaan": nilai.iloc[:, 2][ok].astype(int), "rating_keseluruhan": nilai.iloc[:, 3][ok].astype(int),
        "komentar": df["komentar"][ok].map(T.bersihkan_komentar), "sumber_file": df["sumber_file"][ok]})
    bersih["topik"] = bersih["komentar"].map(T.label_topik)
    kar = _karantina("survei", df, v, ["DQ-06", "DQ-03", "DQ-08", "DQ-10"],
                     ["id_survei", "kode_cabang", "tanggal_survei", "rating_pelayanan", "rating_kebersihan",
                      "rating_ketersediaan", "rating_keseluruhan", "komentar"])
    kode_asal = df["kode_cabang"].map(T.norm_kode).map(peta_cabang).fillna(df["kode_cabang"])
    agg = pd.DataFrame({"tanggal_data": acuan.dt.date, "kode_cabang": kode_asal, "baris_diperiksa": 1,
                        "DQ-08": v["DQ-08"].astype(int), "DQ-10": v["DQ-10"].astype(int)}
                       ).groupby(["tanggal_data", "kode_cabang"]).sum().reset_index()
    hasil = pd.concat([agg.assign(kode_aturan=k, baris_melanggar=agg[k])[
        ["tanggal_data", "kode_cabang", "kode_aturan", "baris_diperiksa", "baris_melanggar"]] for k in ("DQ-08", "DQ-10")])
    return bersih, kar, hasil


def periksa_log(log, dari=None, sampai=None):
    """DQ-01 kelengkapan setoran dan DQ-05 ketepatan waktu, dihitung per cabang per hari dari log setoran.
    log: kolom kode_cabang, tanggal (date), status (hasil status_setoran)."""
    if dari is not None:
        log = log[(log["tanggal"] >= pd.Timestamp(dari).date()) & (log["tanggal"] <= pd.Timestamp(sampai).date())]
    d1 = pd.DataFrame({"tanggal_data": log["tanggal"], "kode_cabang": log["kode_cabang"], "kode_aturan": "DQ-01",
                       "baris_diperiksa": 1, "baris_melanggar": (log["status"] == "TIDAK_ADA").astype(int)})
    ada = log[log["status"] != "TIDAK_ADA"]
    d5 = pd.DataFrame({"tanggal_data": ada["tanggal"], "kode_cabang": ada["kode_cabang"], "kode_aturan": "DQ-05",
                       "baris_diperiksa": 1, "baris_melanggar": (ada["status"] == "TERLAMBAT").astype(int)})
    return pd.concat([d1, d5], ignore_index=True)
