"""Export citation-ready tables for the abstract to results/abstract_tables.md.

Definisi utama (terkunci, tidak diubah di skrip ini):
- Dataset: pipeline `validate_volve.load_and_clean_volve` -> 7.334 baris, 5 sumur.
- WAPE: `run_baselines_and_gp.simulate` (mode cara_biasa, aturan_sederhana, gp_minimal,
  dan diagnostik gp_selection_only = "GP_sigma_only").
Semua angka dihitung ulang dari kode yang ada; tidak ada angka yang diketik manual.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from run_baselines_and_gp import INTERVALS, build_daily_lookup, simulate  # noqa: E402
from validate_volve import load_and_clean_volve, load_volve, resolve_default_path  # noqa: E402

OUT_PATH = REPO_ROOT / "results" / "abstract_tables.md"
WAPE_CSV = REPO_ROOT / "results" / "wape_comparison.csv"
LIQUID_CSV = REPO_ROOT / "results" / "wape_liquid_choke.csv"
# Angka tabel "Hasil sementara" di Rencana_Kerja_Hackathon_IPFEST_2027.md (dikutip, bukan hasil kode)
PLAN_TABLE = {
    "cara_biasa": [9.2, 12.7, 14.2, 20.3],
    "aturan_sederhana": [7.9, 10.4, 12.5, 15.8],
    "dengan_ml": [7.8, 9.8, 12.8, 15.4],
}
PLAN_REFERENCE_ROWS = 7249


def n(value: int) -> str:
    """Format integer with Indonesian thousands separator (7.334)."""
    return f"{value:,}".replace(",", ".")


def f(value: float, digits: int = 2) -> str:
    """Format float with Indonesian decimal comma."""
    return f"{value:,.{digits}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def md_table(header: list[str], rows: list[list[str]]) -> str:
    lines = ["| " + " | ".join(header) + " |", "| " + " | ".join("---" for _ in header) + " |"]
    lines += ["| " + " | ".join(r) + " |" for r in rows]
    return "\n".join(lines)


def filter_section(summary: dict) -> str:
    steps = summary["filter_steps"]
    dropped = summary["dropped_rows"]
    rec = summary["reconciliation_with_reference_7249"]
    labels = [
        ("raw", "Data mentah (sheet Daily Production Data)"),
        ("flow_kind_production", "FLOW_KIND = production"),
        ("on_stream_hrs_ge_20", "ON_STREAM_HRS >= 20"),
        ("drop_f5", "Keluarkan sumur F-5"),
        ("drop_nan_required_cols", "Buang baris NaN pada kolom wajib"),
        ("drop_non_positive_physics_cols", "Buang choke/dP/WHP/minyak <= 0 (**dataset utama**)"),
    ]
    rows, prev = [], None
    for key, label in labels:
        v = steps[key]
        rows.append([label, n(v), "-" if prev is None else f"-{n(prev - v)}"])
        prev = v
    out = ["## 1. Ringkasan filter 5 sumur Volve", "", md_table(["Langkah", "Baris", "Dibuang"], rows), ""]
    out.append(
        f"Dataset utama: **{n(summary['n_clean_rows'])} baris**, {summary['n_wells']} sumur, "
        f"{summary['clean_date_min']} s.d. {summary['clean_date_max']}. "
        f"Dibuang karena NaN: {dropped['nan_required_cols_count']} baris (F-11, DP/WHP/WHT kosong). "
        f"Dibuang karena nilai <= 0: {dropped['non_positive_physics_cols_count']} baris (AVG_WHP_P = 0)."
    )
    out.append("")
    pw_rows = []
    for w, info in summary["per_well"].items():
        pw_rows.append(
            [w, n(info["n_rows"]), f"{info['date_min']} s.d. {info['date_max']}", f(info["q_oil_median"], 1)]
        )
    out += [md_table(["Sumur", "Hari bersih", "Periode", "Median q_oil (Sm3/hari)"], pw_rows), ""]
    out += [
        "**Rekonsiliasi 7.334 -> 7.249 (hanya penjelasan selisih, bukan dataset kedua):**",
        "",
        md_table(
            ["Komponen", "Baris"],
            [
                ["Dataset utama", n(rec["final_clean_rows"])],
                ["Baris dengan 0 < DP_CHOKE_SIZE < 0,5 bar", f"-{n(rec['rows_with_dp_between_0_and_0p5_bar'])}"],
                ["Baris dengan BORE_WAT_VOL < 0", f"-{n(rec['rows_with_negative_bore_wat_vol'])}"],
                ["Baris yang berada di kedua kelompok", f"+{n(rec['rows_with_both'])}"],
                ["Hasil", n(rec["clean_minus_dp_lt_0p5_minus_neg_wat"])],
            ],
        ),
        "",
        f"Definisi utama abstrak: **{n(summary['n_clean_rows'])} baris**. Angka {n(PLAN_REFERENCE_ROWS)} hanya muncul bila dua kelompok di atas dibuang; angka itu tidak dipakai di abstrak. Simulasi WAPE berjalan pada "
        f"{n(summary['n_clean_rows'])} baris; baris dP < 0,5 bar dan BORE_WAT_VOL < 0 tetap dipertahankan "
        "(BORE_WAT_VOL negatif di-clip ke 0 pada q_wat saja).",
        "",
    ]
    return "\n".join(out)


def run_wape(clean_df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    dates, by_date = build_daily_lookup(clean_df)
    rows, diag = [], []
    for interval in INTERVALS:
        r = {m: simulate(dates, by_date, interval, m) for m in
             ("cara_biasa", "aturan_sederhana", "gp_minimal", "gp_selection_only")}
        main_modes = ("cara_biasa", "aturan_sederhana", "gp_minimal")
        assert len({r[m]["n_tests"] for m in main_modes}) == 1
        assert len({r[m]["n_eval_well_days"] for m in main_modes}) == 1
        rows.append(
            {
                "interval_days": interval,
                "cara_biasa": r["cara_biasa"]["wape_pct"],
                "aturan_sederhana": r["aturan_sederhana"]["wape_pct"],
                "gp_minimal": r["gp_minimal"]["wape_pct"],
                "n_tests": r["cara_biasa"]["n_tests"],
                "n_eval": r["cara_biasa"]["n_eval_well_days"],
            }
        )
        diag.append({"interval_days": interval, "gp_sigma_only": r["gp_selection_only"]["wape_pct"]})
    return pd.DataFrame(rows), pd.DataFrame(diag)


def check_against_csv(res: pd.DataFrame) -> str:
    if not WAPE_CSV.exists():
        return "File `results/wape_comparison.csv` tidak ditemukan; tidak ada pembanding silang."
    ref = pd.read_csv(WAPE_CSV).set_index("interval_days")
    cols = {
        "cara_biasa": "cara_biasa_wape_pct",
        "aturan_sederhana": "aturan_sederhana_wape_pct",
        "gp_minimal": "gp_minimal_wape_pct",
    }
    max_diff = 0.0
    for _, row in res.iterrows():
        for k, c in cols.items():
            max_diff = max(max_diff, abs(round(row[k], 2) - float(ref.loc[int(row["interval_days"]), c])))
    status = "cocok" if max_diff < 0.005 else f"BERBEDA (selisih maks {max_diff:.2f} poin)"
    return f"Pembanding silang dengan `results/wape_comparison.csv`: {status}."


def wape_section(res: pd.DataFrame, diag: pd.DataFrame) -> str:
    rows = []
    for _, r in res.iterrows():
        rows.append(
            [
                f"{int(r['interval_days'])} hari",
                f(r["cara_biasa"]),
                f(r["aturan_sederhana"]),
                f(r["gp_minimal"]),
                n(int(r["n_tests"])),
                n(int(r["n_eval"])),
            ]
        )
    out = [
        "## 2. WAPE laju minyak antar-uji (%)",
        "",
        md_table(
            ["Jarak antar uji", "Cara Biasa", "Aturan Sederhana", "GP Minimal", "Jumlah uji", "Hari-sumur dievaluasi"],
            rows,
        ),
        "",
        "Lebih rendah lebih baik. Ketiga metode memakai kalender uji, jumlah uji, dan hari evaluasi yang sama "
        "(dicek lewat `assert` di skrip).",
        "",
        "**Perbaikan relatif GP Minimal (positif = lebih baik):**",
        "",
    ]
    rel_rows = []
    for _, r in res.iterrows():
        vs_b = (r["cara_biasa"] - r["gp_minimal"]) / r["cara_biasa"] * 100
        vs_a = (r["aturan_sederhana"] - r["gp_minimal"]) / r["aturan_sederhana"] * 100
        rel_rows.append([f"{int(r['interval_days'])} hari", f(vs_b), f(vs_a)])
    out += [md_table(["Jarak antar uji", "GP vs Cara Biasa (%)", "GP vs Aturan Sederhana (%)"], rel_rows), ""]
    d_rows = []
    for (_, r), (_, d) in zip(res.iterrows(), diag.iterrows()):
        d_rows.append(
            [f"{int(r['interval_days'])} hari", f(d["gp_sigma_only"]), f(r["aturan_sederhana"]), f(r["gp_minimal"])]
        )
    out += [
        "**Catatan diagnostik `GP_sigma_only`** (kode: mode `gp_selection_only`). Laju prediksi memakai fisika "
        "(q_fis) tanpa koreksi GP. GP hanya mengisi skor risiko R = jumlah(sigma x q) untuk memilih sumur. "
        "Bukan metode utama.",
        "",
        md_table(["Jarak antar uji", "GP_sigma_only", "Aturan Sederhana", "GP Minimal"], d_rows),
        "",
        check_against_csv(res),
        "",
    ]
    return "\n".join(out)


def f14_section(summary: dict) -> str:
    ex = summary["f14_choke_example_check"]
    if not ex:
        return "## 3. Sanity check F-14\n\nBaris F-14 pada tanggal uji/prediksi tidak ditemukan.\n"
    rows = [
        ["Laju uji (2010-05-27)", f"{f(ex['q_test_sm3d'])} Sm3/hari"],
        ["Choke / dP saat uji", f"{f(ex['choke_test_pct'])} % / {f(ex['dp_test_bar'])} bar"],
        ["Choke / dP saat prediksi (2010-06-28)", f"{f(ex['choke_pred_pct'])} % / {f(ex['dp_pred_bar'])} bar"],
        ["Laju fisika q_fis", f"{f(ex['q_fis_sm3d'])} Sm3/hari"],
        ["Laju sebenarnya", f"{f(ex['q_true_sm3d'])} Sm3/hari"],
        ["Error fisika", f"{f(ex['err_fis_pct'])} %"],
        ["Error laju uji dianggap tetap", f"{f(ex['err_const_pct'])} %"],
    ]
    return "\n".join(
        [
            "## 3. Sanity check contoh F-14 (2010-05-27 -> 2010-06-28)",
            "",
            md_table(["Besaran", "Nilai"], rows),
            "",
            "Rumus: q_fis = q_uji x (choke / choke_uji) x sqrt(dP / dP_uji).",
            "",
        ]
    )


def liquid_section() -> str:
    head = "## 4. Eksperimen GP_liquid_choke (laju cairan x water cut terakhir)"
    if not LIQUID_CSV.exists():
        return f"{head}\n\nBelum dijalankan: `results/wape_liquid_choke.csv` tidak ditemukan.\n"
    d = pd.read_csv(LIQUID_CSV)
    rows, n_pass = [], 0
    for _, r in d.iterrows():
        rel = r["rel_gp_liquid_choke_vs_aturan_pct"]
        n_pass += int(rel >= 10.0)
        rows.append(
            [
                f"{int(r['interval_days'])} hari",
                f(r["cara_biasa_wape_pct"]),
                f(r["aturan_sederhana_wape_pct"]),
                f(r["gp_sigma_only_wape_pct"]),
                f(r["gp_liquid_choke_wape_pct"]),
                f(r["rel_gp_sigma_only_vs_aturan_pct"]),
                f(rel),
            ]
        )
    verdict = "LULUS" if n_pass >= 3 else "GAGAL"
    return "\n".join(
        [
            head,
            "",
            "Satu eksperimen (`scripts/run_gp_liquid_choke.py`) pada 7.334 baris, jadwal dan jumlah uji sama. "
            "q_oil_hat = q_liq_hat x (1 - WC_uji_terakhir). q_liq_hat = fisika choke/dP pada laju cairan x exp(residual GP). "
            "Semua masukan hanya dari uji dengan tanggal < d.",
            "",
            md_table(
                [
                    "Jarak antar uji",
                    "Cara Biasa",
                    "Aturan Sederhana",
                    "GP_sigma_only",
                    "GP_liquid_choke",
                    "sigma_only vs Aturan (%)",
                    "liquid_choke vs Aturan (%)",
                ],
                rows,
            ),
            "",
            "Selisih = (WAPE Aturan - WAPE varian) / WAPE Aturan x 100; positif berarti lebih baik. "
            f"Kriteria >= 10% pada minimal 3 dari 4 jarak: GP_liquid_choke lolos {n_pass}/4, status **{verdict}**.",
            "",
        ]
    )


def claims_section(summary: dict, res: pd.DataFrame, diag: pd.DataFrame) -> str:
    """Status klaim dari Rencana_Kerja_Hackathon_IPFEST_2027.md terhadap hasil kode saat ini."""
    steps = summary["filter_steps"]
    raw = load_volve(resolve_default_path())
    f5 = raw[raw["NPD_WELL_BORE_NAME"].astype(str).str.contains("F-5", case=False, na=False)]
    f5_prod = f5[f5["FLOW_KIND"].astype(str).str.strip().str.lower() == "production"]
    f5_prod_hrs = int((pd.to_numeric(f5_prod["ON_STREAM_HRS"], errors="coerce") >= 20).sum())

    cb = res["cara_biasa"].to_numpy()
    at = res["aturan_sederhana"].to_numpy()
    gm = res["gp_minimal"].to_numpy()
    so = diag["gp_sigma_only"].to_numpy()
    rng = lambda a: f"{f(a.min(), 1)} s.d. {f(a.max(), 1)}%"  # noqa: E731
    sigma_vs_cb = (cb - so) / cb * 100
    gm_vs_cb = (cb - gm) / cb * 100
    plan_ml_vs_cb = [(c - m) / c * 100 for c, m in zip(PLAN_TABLE["cara_biasa"], PLAN_TABLE["dengan_ml"])]
    sigma_vs_at = (at - so) / at * 100
    gm_vs_at = (at - gm) / at * 100
    n_sigma = int((sigma_vs_at >= 10).sum())
    n_gm = int((gm_vs_at >= 10).sum())
    diff_ml = [abs(a - b) for a, b in zip(PLAN_TABLE["dengan_ml"], so)]

    cmp_rows = []
    for i, r in res.iterrows():
        cmp_rows.append(
            [
                f"{int(r['interval_days'])} hari",
                f(PLAN_TABLE["cara_biasa"][i], 1) + " / " + f(r["cara_biasa"]),
                f(PLAN_TABLE["aturan_sederhana"][i], 1) + " / " + f(r["aturan_sederhana"]),
                f(PLAN_TABLE["dengan_ml"][i], 1) + " / " + f(so[i]) + " / " + f(gm[i]),
            ]
        )
    claims = [
        [
            'Label "Dengan ML" pada tabel rencana',
            "Usang. Teks rencana menyebut ML hanya memilih sumur, jadi kolom itu padanan `GP_sigma_only` "
            f"(`gp_selection_only`), bukan `GP Minimal`. Selisih angka dokumen vs kode {f(min(diff_ml))} s.d. {f(max(diff_ml))} poin.",
        ],
        [
            'Klaim "ML menurunkan error 10 sampai 24%"',
            f"Berlaku untuk angka lama dokumen ({rng(pd.Series(plan_ml_vs_cb).to_numpy())} vs Cara Biasa). "
            f"Kode saat ini: `GP_sigma_only` {rng(sigma_vs_cb)}, `GP Minimal` {rng(gm_vs_cb)}. "
            "Jangan dikutip tanpa menyebut varian. Penurunan itu hampir semuanya dari fisika (Aturan Sederhana).",
        ],
        [
            'Target ">=10% di 3 dari 4 jarak" (ML vs Aturan Sederhana)',
            f"Tidak tercapai: `GP_sigma_only` {n_sigma}/4, `GP Minimal` {n_gm}/4 jarak. "
            f"Rentang vs Aturan Sederhana: `GP_sigma_only` {rng(sigma_vs_at)}, `GP Minimal` {rng(gm_vs_at)}.",
        ],
        [
            'Catatan "F-5 hanya 160 hari"',
            f"Benar untuk baris `FLOW_KIND = production` ({n(len(f5_prod))} baris). Setelah `ON_STREAM_HRS >= 20` "
            f"tersisa {n(f5_prod_hrs)} baris; itu yang dibuang kode ({n(steps['on_stream_hrs_ge_20'] - steps['drop_f5'])} baris).",
        ],
        [
            'Klaim "hasilnya 7.249 hari data dari lima sumur"',
            f"Usang. Setelah jam alir >= 20 dan F-5 keluar, kode menghasilkan {n(steps['drop_f5'])} baris, "
            f"dan {n(summary['n_clean_rows'])} baris setelah NaN dan nilai <= 0. 7.249 adalah rekonsiliasi (bagian 1), bukan dataset.",
        ],
    ]
    return "\n".join(
        [
            "## 5. Status klaim dari rencana kerja lama",
            "",
            md_table(["Klaim", "Status terhadap kode saat ini"], claims),
            "",
            "**Angka tabel rencana lama vs kode (dokumen / kode; kolom ML: dokumen / GP_sigma_only / GP Minimal):**",
            "",
            md_table(["Jarak antar uji", "Cara Biasa", "Aturan Sederhana", "ML"], cmp_rows),
            "",
        ]
    )


def main() -> int:
    clean_df, summary = load_and_clean_volve()
    res, diag = run_wape(clean_df)
    parts = [
        "# Tabel siap kutip untuk abstrak",
        "",
        "Dihasilkan oleh `scripts/export_abstract_tables.py`. Jangan edit manual.",
        "",
        filter_section(summary),
        wape_section(res, diag),
        f14_section(summary),
        liquid_section(),
        claims_section(summary, res, diag),
    ]
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text("\n".join(parts), encoding="utf-8")
    print(f"Tersimpan: {OUT_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


