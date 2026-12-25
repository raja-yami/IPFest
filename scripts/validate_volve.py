"""Validate and clean Equinor Volve daily production data for IPFEST 2027 Hackathon."""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

REQUIRED_COLUMNS = [
    "DATEPRD",
    "NPD_WELL_BORE_NAME",
    "FLOW_KIND",
    "ON_STREAM_HRS",
    "AVG_CHOKE_SIZE_P",
    "DP_CHOKE_SIZE",
    "AVG_WHP_P",
    "AVG_WHT_P",
    "BORE_OIL_VOL",
    "BORE_WAT_VOL",
    "BORE_GAS_VOL",
]

NUMERIC_COLUMNS = [
    "ON_STREAM_HRS",
    "AVG_CHOKE_SIZE_P",
    "DP_CHOKE_SIZE",
    "AVG_WHP_P",
    "AVG_WHT_P",
    "BORE_OIL_VOL",
    "BORE_WAT_VOL",
    "BORE_GAS_VOL",
]

POSITIVE_COLUMNS = [
    "AVG_CHOKE_SIZE_P",
    "DP_CHOKE_SIZE",
    "AVG_WHP_P",
    "BORE_OIL_VOL",
]

STAT_COLUMNS = [
    "q_oil",
    "q_wat",
    "q_liq",
    "AVG_CHOKE_SIZE_P",
    "DP_CHOKE_SIZE",
    "AVG_WHP_P",
    "AVG_WHT_P",
    "ON_STREAM_HRS",
]

DEFAULT_CANDIDATES = [
    Path("data/raw/Volve production data.xlsx"),
    Path("wellbywell/Volve production data.xlsx"),
]

REFERENCE_ROWS = 7249
REFERENCE_WELLS = 5
WELL_ORDER = ["15/9-F-12", "15/9-F-14", "15/9-F-11", "15/9-F-15 D", "15/9-F-1 C"]


def resolve_default_path() -> Path:
    repo_root = Path(__file__).resolve().parent.parent
    for rel in DEFAULT_CANDIDATES:
        candidate = repo_root / rel
        if candidate.exists():
            return candidate
    raise FileNotFoundError(
        "File Volve tidak ditemukan di lokasi default: "
        + ", ".join(str(repo_root / p) for p in DEFAULT_CANDIDATES)
    )


def load_volve(path: Path, sheet: str = "Daily Production Data") -> pd.DataFrame:
    suffix = path.suffix.lower()
    if suffix in {".xlsx", ".xls"}:
        return pd.read_excel(path, sheet_name=sheet)
    if suffix == ".csv":
        try:
            return pd.read_csv(path, encoding="utf-8")
        except UnicodeDecodeError:
            print("[info] UTF-8 gagal; fallback ke encoding latin1.")
            return pd.read_csv(path, encoding="latin1")
    raise ValueError(f"Format file tidak didukung: {suffix} (gunakan .xlsx atau .csv)")


def coerce_numeric(series: pd.Series) -> pd.Series:
    if pd.api.types.is_numeric_dtype(series):
        return pd.to_numeric(series, errors="coerce")
    cleaned = series.astype(str).str.strip().str.replace(",", "", regex=False)
    cleaned = cleaned.replace({"": pd.NA, "nan": pd.NA, "None": pd.NA})
    return pd.to_numeric(cleaned, errors="coerce")


def _compute_stats(df: pd.DataFrame, columns: list[str]) -> dict[str, dict[str, float]]:
    stats: dict[str, dict[str, float]] = {}
    for col in columns:
        s = df[col].dropna().astype(float)
        if s.empty:
            continue
        stats[col] = {
            "min": round(float(s.min()), 4),
            "median": round(float(s.median()), 4),
            "mean": round(float(s.mean()), 4),
            "p95": round(float(s.quantile(0.95)), 4),
            "max": round(float(s.max()), 4),
        }
    return stats


def _f14_sanity_check(clean_df: pd.DataFrame) -> dict[str, Any] | None:
    d_test = pd.Timestamp("2010-05-27")
    d_pred = pd.Timestamp("2010-06-28")
    f14 = clean_df[clean_df["NPD_WELL_BORE_NAME"] == "15/9-F-14"]
    r_test = f14[f14["DATEPRD"] == d_test]
    r_pred = f14[f14["DATEPRD"] == d_pred]
    if r_test.empty or r_pred.empty:
        return None
    t = r_test.iloc[0]
    p = r_pred.iloc[0]
    q_fis = float(t["q_oil"] * (p["AVG_CHOKE_SIZE_P"] / t["AVG_CHOKE_SIZE_P"]) * math.sqrt(p["DP_CHOKE_SIZE"] / t["DP_CHOKE_SIZE"]))
    q_true = float(p["q_oil"])
    err_fis_pct = abs(q_fis - q_true) / q_true * 100.0
    err_const_pct = abs(float(t["q_oil"]) - q_true) / q_true * 100.0
    return {
        "well": "15/9-F-14",
        "test_date": "2010-05-27",
        "pred_date": "2010-06-28",
        "q_test_sm3d": round(float(t["q_oil"]), 2),
        "choke_test_pct": round(float(t["AVG_CHOKE_SIZE_P"]), 2),
        "dp_test_bar": round(float(t["DP_CHOKE_SIZE"]), 2),
        "choke_pred_pct": round(float(p["AVG_CHOKE_SIZE_P"]), 2),
        "dp_pred_bar": round(float(p["DP_CHOKE_SIZE"]), 2),
        "q_fis_sm3d": round(q_fis, 2),
        "q_true_sm3d": round(q_true, 2),
        "err_fis_pct": round(err_fis_pct, 2),
        "err_const_pct": round(err_const_pct, 2),
    }


def load_and_clean_volve(
    path: Path | None = None,
    sheet: str = "Daily Production Data",
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Load Volve Excel/CSV and apply the single locked cleaning pipeline."""
    data_path = path.resolve() if path is not None else resolve_default_path()
    if not data_path.exists():
        raise FileNotFoundError(f"File tidak ditemukan: {data_path}")

    raw_df = load_volve(data_path, sheet=sheet)
    missing_cols = [col for col in REQUIRED_COLUMNS if col not in raw_df.columns]
    if missing_cols:
        raise ValueError(f"Kolom wajib tidak ditemukan: {missing_cols}")

    work = raw_df.copy()
    work["DATEPRD"] = pd.to_datetime(work["DATEPRD"], errors="coerce")
    for col in NUMERIC_COLUMNS:
        work[col] = coerce_numeric(work[col])

    # Step counts
    n_raw = int(len(work))
    raw_cols = int(work.shape[1])

    missing_before = {col: int(work[col].isna().sum()) for col in REQUIRED_COLUMNS}

    # Step 1: FLOW_KIND == 'production'
    flow_mask = work["FLOW_KIND"].astype(str).str.strip().str.lower() == "production"
    step_prod = work[flow_mask].copy()
    n_prod = int(len(step_prod))

    # Step 2: ON_STREAM_HRS >= 20
    step_hrs = step_prod[step_prod["ON_STREAM_HRS"] >= 20].copy()
    n_hrs = int(len(step_hrs))

    # Step 3: drop F-5
    not_f5_mask = ~step_hrs["NPD_WELL_BORE_NAME"].astype(str).str.contains(
        "F-5", case=False, na=False
    )
    step_no_f5 = step_hrs[not_f5_mask].copy()
    n_no_f5 = int(len(step_no_f5))

    missing_after_well_filter = {
        col: int(step_no_f5[col].isna().sum()) for col in REQUIRED_COLUMNS
    }

    # Step 4: drop rows with NaN in REQUIRED_COLUMNS
    nan_mask = step_no_f5[REQUIRED_COLUMNS].isna().any(axis=1)
    dropped_nan_df = step_no_f5[nan_mask].copy()
    step_non_null = step_no_f5[~nan_mask].copy()
    n_non_null = int(len(step_non_null))

    dropped_nan_records: list[dict[str, Any]] = []
    for _, row in dropped_nan_df.sort_values(["NPD_WELL_BORE_NAME", "DATEPRD"]).iterrows():
        null_cols = [c for c in REQUIRED_COLUMNS if pd.isna(row[c])]
        dropped_nan_records.append(
            {
                "well": str(row["NPD_WELL_BORE_NAME"]),
                "date": row["DATEPRD"].strftime("%Y-%m-%d") if pd.notna(row["DATEPRD"]) else None,
                "reason": "NaN in required columns",
                "missing_columns": null_cols,
            }
        )

    # Step 5: drop rows with non-positive (<= 0) choke, dP, WHP, or oil vol
    pos_mask = pd.Series(True, index=step_non_null.index)
    for col in POSITIVE_COLUMNS:
        pos_mask &= step_non_null[col] > 0

    dropped_nonpos_df = step_non_null[~pos_mask].copy()
    clean_df = step_non_null[pos_mask].copy()
    n_clean = int(len(clean_df))

    dropped_nonpos_records: list[dict[str, Any]] = []
    for _, row in dropped_nonpos_df.sort_values(["NPD_WELL_BORE_NAME", "DATEPRD"]).iterrows():
        bad_cols = {c: float(row[c]) for c in POSITIVE_COLUMNS if row[c] <= 0}
        dropped_nonpos_records.append(
            {
                "well": str(row["NPD_WELL_BORE_NAME"]),
                "date": row["DATEPRD"].strftime("%Y-%m-%d") if pd.notna(row["DATEPRD"]) else None,
                "reason": "Non-positive value (<= 0)",
                "columns": bad_cols,
            }
        )

    # Check reconciliation against 7,249 reference rows
    dp_lt_05_mask = clean_df["DP_CHOKE_SIZE"] < 0.5
    wat_lt_0_mask = clean_df["BORE_WAT_VOL"] < 0
    n_dp_lt_05 = int(dp_lt_05_mask.sum())
    n_wat_lt_0 = int(wat_lt_0_mask.sum())
    n_both_extra = int((dp_lt_05_mask & wat_lt_0_mask).sum())
    wat_lt_0_records = [
        {
            "well": str(row["NPD_WELL_BORE_NAME"]),
            "date": row["DATEPRD"].strftime("%Y-%m-%d"),
            "bore_wat_vol": float(row["BORE_WAT_VOL"]),
        }
        for _, row in clean_df[wat_lt_0_mask].sort_values(["NPD_WELL_BORE_NAME", "DATEPRD"]).iterrows()
    ]

    # Derived 24-hour normalized rates
    clean_df["q_oil"] = clean_df["BORE_OIL_VOL"] * 24.0 / clean_df["ON_STREAM_HRS"]
    clean_df["q_wat"] = clean_df["BORE_WAT_VOL"].clip(lower=0.0) * 24.0 / clean_df["ON_STREAM_HRS"]
    clean_df["q_liq"] = clean_df["q_oil"] + clean_df["q_wat"]
    clean_df["water_cut"] = np.where(clean_df["q_liq"] > 0, clean_df["q_wat"] / clean_df["q_liq"], 0.0)

    clean_df = clean_df.sort_values(["DATEPRD", "NPD_WELL_BORE_NAME"]).reset_index(drop=True)

    missing_after_clean = {col: int(clean_df[col].isna().sum()) for col in REQUIRED_COLUMNS}

    well_counts = clean_df["NPD_WELL_BORE_NAME"].value_counts()
    ordered_wells = [w for w in WELL_ORDER if w in well_counts.index] + [
        w for w in well_counts.index if w not in WELL_ORDER
    ]

    per_well: dict[str, dict[str, Any]] = {}
    for w in ordered_wells:
        g = clean_df[clean_df["NPD_WELL_BORE_NAME"] == w]
        per_well[w] = {
            "n_rows": int(len(g)),
            "date_min": g["DATEPRD"].min().strftime("%Y-%m-%d"),
            "date_max": g["DATEPRD"].max().strftime("%Y-%m-%d"),
            "q_oil_mean": round(float(g["q_oil"].mean()), 2),
            "q_oil_median": round(float(g["q_oil"].median()), 2),
            "water_cut_mean": round(float(g["water_cut"].mean()), 4),
            "choke_mean_pct": round(float(g["AVG_CHOKE_SIZE_P"].mean()), 2),
            "dp_mean_bar": round(float(g["DP_CHOKE_SIZE"].mean()), 2),
            "whp_mean_bar": round(float(g["AVG_WHP_P"].mean()), 2),
        }

    summary: dict[str, Any] = {
        "source_file": str(data_path),
        "sheet": sheet,
        "file_size_mb": round(data_path.stat().st_size / (1024 * 1024), 2),
        "raw_rows": n_raw,
        "raw_columns": raw_cols,
        "raw_date_min": work["DATEPRD"].min().strftime("%Y-%m-%d"),
        "raw_date_max": work["DATEPRD"].max().strftime("%Y-%m-%d"),
        "filter_steps": {
            "raw": n_raw,
            "flow_kind_production": n_prod,
            "on_stream_hrs_ge_20": n_hrs,
            "drop_f5": n_no_f5,
            "drop_nan_required_cols": n_non_null,
            "drop_non_positive_physics_cols": n_clean,
        },
        "n_clean_rows": n_clean,
        "n_wells": int(clean_df["NPD_WELL_BORE_NAME"].nunique()),
        "clean_date_min": clean_df["DATEPRD"].min().strftime("%Y-%m-%d"),
        "clean_date_max": clean_df["DATEPRD"].max().strftime("%Y-%m-%d"),
        "dropped_rows": {
            "nan_required_cols_count": int(len(dropped_nan_records)),
            "nan_required_cols": dropped_nan_records,
            "non_positive_physics_cols_count": int(len(dropped_nonpos_records)),
            "non_positive_physics_cols": dropped_nonpos_records,
        },
        "reconciliation_with_reference_7249": {
            "reference_rows": REFERENCE_ROWS,
            "reference_wells": REFERENCE_WELLS,
            "after_drop_f5_rows": n_no_f5,
            "after_drop_f5_delta": n_no_f5 - REFERENCE_ROWS,
            "final_clean_rows": n_clean,
            "final_clean_delta": n_clean - REFERENCE_ROWS,
            "rows_with_dp_between_0_and_0p5_bar": n_dp_lt_05,
            "rows_with_negative_bore_wat_vol": n_wat_lt_0,
            "rows_with_both": n_both_extra,
            "negative_bore_wat_vol_records": wat_lt_0_records,
            "clean_minus_dp_lt_0p5_minus_neg_wat": n_clean - n_dp_lt_05 - n_wat_lt_0 + n_both_extra,
            "note": (
                "Aturan filter terkunci mempertahankan baris 0 < DP_CHOKE_SIZE < 0.5 bar (83 baris) "
                "dan men-clip BORE_WAT_VOL negatif menjadi 0 (2 baris) pada q_wat agar tidak "
                "menghapus data minyak valid secara sewenang-wenang. 7.334 - 83 - 2 = 7.249 tepat."
            ),
        },
        "missing_values": {
            "before_filter_raw": missing_before,
            "after_well_filter_7339": missing_after_well_filter,
            "after_clean_7334": missing_after_clean,
        },
        "per_well": per_well,
        "descriptive_stats": _compute_stats(clean_df, STAT_COLUMNS),
        "f14_choke_example_check": _f14_sanity_check(clean_df),
    }

    return clean_df, summary


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validasi kolom, kunci aturan filter, dan simpan ringkasan dataset Volve."
    )
    parser.add_argument(
        "--path",
        type=Path,
        default=None,
        help="Path ke file .xlsx atau .csv (default: auto-detect data/raw lalu wellbywell).",
    )
    parser.add_argument(
        "--sheet",
        type=str,
        default="Daily Production Data",
        help="Nama sheet jika input berupa Excel (default: 'Daily Production Data').",
    )
    parser.add_argument(
        "--summary-out",
        type=Path,
        default=Path("results/volve_summary.json"),
        help="Lokasi output JSON ringkasan statistik & audit filter.",
    )
    args = parser.parse_args()

    try:
        _, summary = load_and_clean_volve(path=args.path, sheet=args.sheet)
    except Exception as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1

    steps = summary["filter_steps"]
    rec = summary["reconciliation_with_reference_7249"]

    print(f"=== Validasi Volve (Locked Pipeline) ===")
    print(f"Sumber : {summary['source_file']} ({summary['file_size_mb']:.2f} MB)")
    print(f"Sheet  : {summary['sheet']}")
    print(f"Mentah : {steps['raw']:,} baris x {summary['raw_columns']} kolom ({summary['raw_date_min']} s.d. {summary['raw_date_max']})")
    print(f"1. FLOW_KIND == 'production'             : {steps['flow_kind_production']:,} baris")
    print(f"2. + ON_STREAM_HRS >= 20                 : {steps['on_stream_hrs_ge_20']:,} baris")
    print(f"3. + drop F-5                            : {steps['drop_f5']:,} baris (selisih vs 7.249: {rec['after_drop_f5_delta']:+,})")
    print(f"4. + drop NaN kolom wajib                : {steps['drop_nan_required_cols']:,} baris (-{summary['dropped_rows']['nan_required_cols_count']})")
    print(f"5. + drop choke/dP/WHP/oil <= 0          : {steps['drop_non_positive_physics_cols']:,} baris (-{summary['dropped_rows']['non_positive_physics_cols_count']})")
    print(f"\nRekonsiliasi terhadap acuan {REFERENCE_ROWS:,} baris:")
    print(f"  - Final clean      : {rec['final_clean_rows']:,} baris (selisih: {rec['final_clean_delta']:+,})")
    print(f"  - 0 < dP < 0.5 bar : {rec['rows_with_dp_between_0_and_0p5_bar']} baris")
    print(f"  - BORE_WAT_VOL < 0 : {rec['rows_with_negative_bore_wat_vol']} baris (di-clip ke 0 untuk q_wat)")
    print(f"  - Cek exact match  : {rec['final_clean_rows']} - {rec['rows_with_dp_between_0_and_0p5_bar']} - {rec['rows_with_negative_bore_wat_vol']} = {rec['clean_minus_dp_lt_0p5_minus_neg_wat']}")

    print("\nBaris didrop karena NaN:")
    for r in summary["dropped_rows"]["nan_required_cols"]:
        print(f"  - {r['well']} | {r['date']} | missing={r['missing_columns']}")

    print("\nBaris didrop karena nilai <= 0:")
    for r in summary["dropped_rows"]["non_positive_physics_cols"]:
        print(f"  - {r['well']} | {r['date']} | values={r['columns']}")

    print("\nJumlah hari bersih per sumur:")
    for w, info in summary["per_well"].items():
        print(f"  - {w:12s}: {info['n_rows']:4,d} baris ({info['date_min']} s.d. {info['date_max']}) | q_oil_med={info['q_oil_median']:,.1f}")

    ex = summary["f14_choke_example_check"]
    if ex:
        print(
            f"\nSanity check contoh F-14 ({ex['test_date']} -> {ex['pred_date']}): "
            f"q_fis={ex['q_fis_sm3d']:,.1f} Sm3/d (true={ex['q_true_sm3d']:,.1f}, "
            f"err_fis={ex['err_fis_pct']:.1f}%, err_const={ex['err_const_pct']:.1f}%)"
        )

    out_path = args.summary_out
    if not out_path.is_absolute():
        out_path = Path(__file__).resolve().parent.parent / out_path
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nRingkasan disimpan ke: {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
