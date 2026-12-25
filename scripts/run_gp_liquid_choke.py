"""Single experiment: GP on liquid rate (choke/dP physics) x last-tested water cut.

Variants compared on the same calendar, n_tests, and evaluated well-days:
  Cara Biasa, Aturan Sederhana, GP_sigma_only (mode gp_selection_only), GP_liquid_choke.

GP_liquid_choke (new):
  q_liq_fis = q_liq_lasttest * (choke / choke_lt) * sqrt(dP / dP_lt)
  q_liq_hat = q_liq_fis * exp(r_hat),  r = log(q_liq_true / q_liq_fis)  (per-well CausalWellGP)
  WC_hat    = water cut of the last revealed test (obs_date < d)
  q_oil_hat = q_liq_hat * (1 - WC_hat)
Features (existing compute_features): log choke ratio, log dP ratio, log WHP ratio,
(WHT - WHT_lt)/10, dt/30, choke/100.

Causality: scaler/GP use only revealed tests with obs_date < d (CausalWellGP asserts this);
q_liq and water cut come only from last_test records revealed strictly before d.
Baseline definitions and the 7,334-row dataset are not changed.

Stop-loss: runs once; CausalWellGP already uses n_restarts_optimizer=1 and re-optimizes
hyperparameters only every REFIT_OPTIMIZE_EVERY tests.
"""
from __future__ import annotations

import math
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from run_baselines_and_gp import (  # noqa: E402
    INTERVALS,
    CausalWellGP,
    build_daily_lookup,
    compute_features,
    simulate,
)
from validate_volve import load_and_clean_volve  # noqa: E402

PASS_THRESHOLD_PCT = 10.0
PASS_MIN_INTERVALS = 3


@dataclass
class LiquidTestRecord:
    date: pd.Timestamp
    q_oil: float
    q_liq: float
    water_cut: float
    choke: float
    dp: float
    whp: float
    wht: float


def add_liquid_columns(clean_df: pd.DataFrame) -> pd.DataFrame:
    df = clean_df.copy()
    hrs = df["ON_STREAM_HRS"]
    df["q_liq_obs"] = (df["BORE_OIL_VOL"] + df["BORE_WAT_VOL"].clip(lower=0.0)) * 24.0 / hrs
    df["water_cut_obs"] = (df["q_liq_obs"] - df["q_oil"]) / df["q_liq_obs"]
    # Consistency with the locked pipeline's q_liq definition
    assert np.allclose(df["q_liq_obs"], df["q_liq"]), "q_liq_obs berbeda dari q_liq pipeline"
    assert (df["water_cut_obs"] >= 0).all() and (df["water_cut_obs"] < 1).all()
    return df


def build_lookup(df: pd.DataFrame) -> tuple[list[pd.Timestamp], dict[pd.Timestamp, dict[str, dict[str, float]]]]:
    dates = sorted(pd.Timestamp(d) for d in df["DATEPRD"].unique())
    by_date: dict[pd.Timestamp, dict[str, dict[str, float]]] = {}
    for d, grp in df.groupby("DATEPRD"):
        by_date[pd.Timestamp(d)] = {
            str(r.NPD_WELL_BORE_NAME): {
                "q_oil": float(r.q_oil),
                "q_liq": float(r.q_liq_obs),
                "wc": float(r.water_cut_obs),
                "choke": float(r.AVG_CHOKE_SIZE_P),
                "dp": float(r.DP_CHOKE_SIZE),
                "whp": float(r.AVG_WHP_P),
                "wht": float(r.AVG_WHT_P),
            }
            for r in grp.itertuples(index=False)
        }
    return dates, by_date


def _record(d: pd.Timestamp, row: dict[str, float]) -> LiquidTestRecord:
    return LiquidTestRecord(d, row["q_oil"], row["q_liq"], row["wc"], row["choke"], row["dp"], row["whp"], row["wht"])


def simulate_gp_liquid_choke(
    dates: list[pd.Timestamp],
    by_date: dict[pd.Timestamp, dict[str, dict[str, float]]],
    interval: int,
) -> dict[str, Any]:
    """Same scheduling/evaluation logic as run_baselines_and_gp.simulate, liquid-rate GP."""
    last_test: dict[str, LiquidTestRecord] = {}
    risk_accum: dict[str, float] = {}
    gps: dict[str, CausalWellGP] = {}
    last_field_test_date = dates[0]
    abs_err_sum = true_sum = 0.0
    n_eval = n_tests = 0

    for d in dates:
        day = by_date[d]
        active = sorted(day)
        startup_today: set[str] = set()
        for w in active:
            if w not in last_test:
                last_test[w] = _record(d, day[w])
                risk_accum[w] = 0.0
                gps[w] = CausalWellGP()
                startup_today.add(w)
        eligible = [w for w in active if w not in startup_today]

        preds: dict[str, float] = {}
        feats: dict[str, np.ndarray] = {}
        q_liq_fis_map: dict[str, float] = {}
        for w in eligible:
            row, lt = day[w], last_test[w]
            assert lt.date < d, "Leakage: last_test tidak berasal dari tanggal sebelum d"
            q_liq_fis = lt.q_liq * (row["choke"] / lt.choke) * math.sqrt(row["dp"] / lt.dp)
            x = compute_features(lt, d, row["choke"], row["dp"], row["whp"], row["wht"])  # type: ignore[arg-type]
            r_hat, sigma = gps[w].predict(x, d)
            q_liq_hat = q_liq_fis * math.exp(r_hat)
            q_oil_hat = q_liq_hat * (1.0 - lt.water_cut)
            risk_accum[w] += sigma * q_oil_hat
            preds[w] = q_oil_hat
            feats[w] = x
            q_liq_fis_map[w] = q_liq_fis

        chosen: str | None = None
        if eligible and (d - last_field_test_date).days >= interval:
            chosen = max(eligible, key=lambda w: (risk_accum[w], w))
            row = day[chosen]
            gps[chosen].add_and_refit(feats[chosen], math.log(row["q_liq"] / q_liq_fis_map[chosen]), d)
            last_test[chosen] = _record(d, row)
            risk_accum[chosen] = 0.0
            last_field_test_date = d
            n_tests += 1

        for w, q_hat in preds.items():
            if w == chosen:
                continue
            y_true = day[w]["q_oil"]
            abs_err_sum += abs(y_true - q_hat)
            true_sum += y_true
            n_eval += 1

    return {
        "wape_pct": 100.0 * abs_err_sum / true_sum,
        "n_tests": n_tests,
        "n_eval_well_days": n_eval,
    }


def make_plot(res: pd.DataFrame, out_path: Path) -> None:
    variants = [
        ("cara_biasa_wape_pct", "Cara Biasa", "#7b8794"),
        ("aturan_sederhana_wape_pct", "Aturan Sederhana", "#2a9d8f"),
        ("gp_sigma_only_wape_pct", "GP_sigma_only", "#0f4c81"),
        ("gp_liquid_choke_wape_pct", "GP_liquid_choke", "#d97706"),
    ]
    x = np.arange(len(res))
    width = 0.2
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5.4), gridspec_kw={"width_ratios": [1.3, 1.0]})
    for i, (col, label, color) in enumerate(variants):
        bars = ax1.bar(x + (i - 1.5) * width, res[col], width, label=label, color=color)
        for b in bars:
            ax1.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.2, f"{b.get_height():.1f}",
                     ha="center", va="bottom", fontsize=7.5)
    labels = [f"{int(v)} hari" for v in res["interval_days"]]
    ax1.set_xticks(x, labels)
    ax1.set_ylabel("WAPE laju minyak (%)")
    ax1.set_xlabel("Jarak antar uji di seluruh lapangan")
    ax1.set_title("WAPE (lebih rendah lebih baik)")
    ax1.legend(fontsize=8, loc="upper left")
    ax1.grid(axis="y", linestyle="--", alpha=0.5)
    ax1.set_axisbelow(True)

    rel_cols = [
        ("rel_cara_biasa_vs_aturan_pct", "Cara Biasa", "#7b8794"),
        ("rel_gp_sigma_only_vs_aturan_pct", "GP_sigma_only", "#0f4c81"),
        ("rel_gp_liquid_choke_vs_aturan_pct", "GP_liquid_choke", "#d97706"),
    ]
    w2 = 0.26
    for i, (col, label, color) in enumerate(rel_cols):
        bars = ax2.bar(x + (i - 1) * w2, res[col], w2, label=label, color=color)
        for b in bars:
            h = b.get_height()
            ax2.text(b.get_x() + b.get_width() / 2, h + (0.4 if h >= 0 else -0.4), f"{h:+.1f}",
                     ha="center", va="bottom" if h >= 0 else "top", fontsize=7.5)
    ax2.axhline(0, color="#1f2933", linewidth=0.9)
    ax2.axhline(PASS_THRESHOLD_PCT, color="#b91c1c", linestyle="--", linewidth=1.2, label="Target 10%")
    ax2.set_xticks(x, labels)
    ax2.set_ylabel("Penurunan error vs Aturan Sederhana (%)")
    ax2.set_xlabel("Jarak antar uji di seluruh lapangan")
    ax2.set_title("Selisih relatif vs Aturan Sederhana (+ = lebih baik)")
    ax2.legend(fontsize=8, loc="best")
    ax2.grid(axis="y", linestyle="--", alpha=0.5)
    ax2.set_axisbelow(True)
    fig.suptitle("Simulasi uji sumur kausal Volve (7.334 baris): GP laju cairan + water cut", fontweight="bold")
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(out_path, dpi=130)
    plt.close(fig)


def main() -> int:
    t0 = time.perf_counter()
    repo_root = SCRIPT_DIR.parent
    csv_out = repo_root / "results" / "wape_liquid_choke.csv"
    png_out = repo_root / "results" / "wape_liquid_choke.png"

    clean_df, summary = load_and_clean_volve()
    assert summary["n_clean_rows"] == 7334, "Dataset terkunci harus 7.334 baris"
    df = add_liquid_columns(clean_df)
    dates, by_date = build_lookup(df)
    by_date_base = build_daily_lookup(df)[1]  # format untuk simulate() eksisting
    print(f"Dataset terkunci: {len(df):,} baris, {summary['n_wells']} sumur")

    rows = []
    for interval in INTERVALS:
        t1 = time.perf_counter()
        r_biasa = simulate(dates, by_date_base, interval, "cara_biasa")
        r_aturan = simulate(dates, by_date_base, interval, "aturan_sederhana")
        r_sigma = simulate(dates, by_date_base, interval, "gp_selection_only")
        r_liq = simulate_gp_liquid_choke(dates, by_date, interval)
        results = [r_biasa, r_aturan, r_sigma, r_liq]
        assert len({r["n_tests"] for r in results}) == 1, "n_tests tidak sama"
        assert len({r["n_eval_well_days"] for r in results}) == 1, "hari evaluasi tidak sama"
        a = r_aturan["wape_pct"]

        def rel(v: float) -> float:
            return round((a - v) / a * 100.0, 2)

        rows.append(
            {
                "interval_days": interval,
                "cara_biasa_wape_pct": round(r_biasa["wape_pct"], 2),
                "aturan_sederhana_wape_pct": round(a, 2),
                "gp_sigma_only_wape_pct": round(r_sigma["wape_pct"], 2),
                "gp_liquid_choke_wape_pct": round(r_liq["wape_pct"], 2),
                "rel_cara_biasa_vs_aturan_pct": rel(r_biasa["wape_pct"]),
                "rel_gp_sigma_only_vs_aturan_pct": rel(r_sigma["wape_pct"]),
                "rel_gp_liquid_choke_vs_aturan_pct": rel(r_liq["wape_pct"]),
                "n_tests": r_aturan["n_tests"],
                "n_eval_well_days": r_aturan["n_eval_well_days"],
            }
        )
        print(f"  interval {interval:2d} hari selesai ({time.perf_counter() - t1:.1f} s)")

    res = pd.DataFrame(rows)
    res.to_csv(csv_out, index=False)
    make_plot(res, png_out)

    print("\n=== WAPE laju minyak (%) ===")
    print(res.to_string(index=False))
    n_pass = int((res["rel_gp_liquid_choke_vs_aturan_pct"] >= PASS_THRESHOLD_PCT).sum())
    verdict = "LULUS" if n_pass >= PASS_MIN_INTERVALS else "GAGAL"
    print(
        f"\nGP_liquid_choke vs Aturan Sederhana: >= {PASS_THRESHOLD_PCT:.0f}% pada {n_pass}/4 jarak uji "
        f"(syarat >= {PASS_MIN_INTERVALS}/4) -> {verdict}"
    )
    print(f"CSV: {csv_out}\nPNG: {png_out} ({png_out.stat().st_size / 1024:.1f} KB)")
    print(f"Durasi: {time.perf_counter() - t0:.1f} detik")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
