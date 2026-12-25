"""Causal well-test scheduling simulation: baselines vs minimal Gaussian Process.

Strictly zero data leakage:
- Every prediction on day `d` uses only `last_test[w]` from strictly earlier dates (`< d`).
- Each well's feature scaler and GP model are fit strictly on revealed test observations
  with `obs_date < d` (checked by a runtime assertion before every GP prediction).
"""

from __future__ import annotations

import math
import sys
import time
import warnings
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.exceptions import ConvergenceWarning
from sklearn.gaussian_process import GaussianProcessRegressor
from sklearn.gaussian_process.kernels import RBF, ConstantKernel, WhiteKernel

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from validate_volve import load_and_clean_volve

INTERVALS = [6, 12, 20, 30]
COLD_START_MIN_OBS = 5
COLD_START_SIGMA = 0.20
REFIT_OPTIMIZE_EVERY = 5


@dataclass
class WellTestRecord:
    date: pd.Timestamp
    q_oil: float
    choke: float
    dp: float
    whp: float
    wht: float


def compute_physics_rate(lt: WellTestRecord, choke: float, dp: float) -> float:
    return float(lt.q_oil * (choke / lt.choke) * math.sqrt(dp / lt.dp))


def compute_features(
    lt: WellTestRecord,
    date: pd.Timestamp,
    choke: float,
    dp: float,
    whp: float,
    wht: float,
) -> np.ndarray:
    dt_days = (date - lt.date).days
    return np.array(
        [
            math.log(choke / lt.choke),
            math.log(dp / lt.dp),
            math.log(whp / lt.whp),
            (wht - lt.wht) / 10.0,
            dt_days / 30.0,
            choke / 100.0,
        ],
        dtype=float,
    )


class CausalWellGP:
    """Per-well online Gaussian Process over log-residuals r = log(q_true / q_fis)."""

    def __init__(self, min_obs: int = COLD_START_MIN_OBS) -> None:
        self.min_obs = min_obs
        self.X_hist: list[np.ndarray] = []
        self.y_hist: list[float] = []
        self.dates_hist: list[pd.Timestamp] = []
        self.mean: np.ndarray | None = None
        self.std: np.ndarray | None = None
        self.model: GaussianProcessRegressor | None = None
        self.learned_kernel: Any = None
        self.last_opt_n: int = 0

    def _base_kernel(self) -> Any:
        return (
            ConstantKernel(1.0, (1e-2, 10.0))
            * RBF(length_scale=1.0, length_scale_bounds=(0.1, 20.0))
            + WhiteKernel(noise_level=0.02, noise_level_bounds=(1e-4, 0.5))
        )

    def _scale(self, X: np.ndarray) -> np.ndarray:
        assert self.mean is not None and self.std is not None
        return (X - self.mean) / self.std

    def predict(self, x: np.ndarray, current_date: pd.Timestamp) -> tuple[float, float]:
        # Strict anti-leakage assertion: only observations strictly before current_date
        assert all(obs_d < current_date for obs_d in self.dates_hist), (
            f"Data leakage detected! obs_date >= {current_date}"
        )
        if self.model is None or len(self.X_hist) < self.min_obs:
            return 0.0, COLD_START_SIGMA
        x_s = self._scale(x.reshape(1, -1))
        r_arr, s_arr = self.model.predict(x_s, return_std=True)
        r_hat = float(np.clip(r_arr[0], -0.7, 0.7))
        sigma = float(np.clip(s_arr[0], 0.01, 1.0))
        return r_hat, sigma

    def add_and_refit(self, x: np.ndarray, r_obs: float, obs_date: pd.Timestamp) -> None:
        self.X_hist.append(x)
        self.y_hist.append(float(np.clip(r_obs, -1.0, 1.0)))
        self.dates_hist.append(obs_date)

        n = len(self.X_hist)
        if n < self.min_obs:
            return

        X = np.vstack(self.X_hist)
        y = np.asarray(self.y_hist, dtype=float)

        # Standardize strictly using accumulated training history (no global scaling)
        self.mean = X.mean(axis=0)
        std = X.std(axis=0)
        self.std = np.where(std < 1e-6, 1.0, std)
        X_s = self._scale(X)

        should_optimize = (
            self.learned_kernel is None
            or n == self.min_obs
            or (n - self.last_opt_n) >= REFIT_OPTIMIZE_EVERY
        )

        with warnings.catch_warnings():
            warnings.simplefilter("ignore", ConvergenceWarning)
            warnings.simplefilter("ignore", RuntimeWarning)
            if should_optimize:
                gp = GaussianProcessRegressor(
                    kernel=self._base_kernel(),
                    alpha=1e-6,
                    normalize_y=False,
                    n_restarts_optimizer=1,
                    random_state=42,
                )
                gp.fit(X_s, y)
                self.learned_kernel = gp.kernel_
                self.last_opt_n = n
                self.model = gp
            else:
                gp = GaussianProcessRegressor(
                    kernel=self.learned_kernel,
                    alpha=1e-6,
                    optimizer=None,
                    normalize_y=False,
                    random_state=42,
                )
                gp.fit(X_s, y)
                self.model = gp


def build_daily_lookup(clean_df: pd.DataFrame) -> tuple[list[pd.Timestamp], dict[pd.Timestamp, dict[str, dict[str, float]]]]:
    dates = sorted(pd.Timestamp(d) for d in clean_df["DATEPRD"].unique())
    by_date: dict[pd.Timestamp, dict[str, dict[str, float]]] = {}
    for d, grp in clean_df.groupby("DATEPRD"):
        dt = pd.Timestamp(d)
        records: dict[str, dict[str, float]] = {}
        for _, row in grp.iterrows():
            records[str(row["NPD_WELL_BORE_NAME"])] = {
                "q_oil": float(row["q_oil"]),
                "choke": float(row["AVG_CHOKE_SIZE_P"]),
                "dp": float(row["DP_CHOKE_SIZE"]),
                "whp": float(row["AVG_WHP_P"]),
                "wht": float(row["AVG_WHT_P"]),
            }
        by_date[dt] = records
    return dates, by_date


def simulate(
    dates: list[pd.Timestamp],
    by_date: dict[pd.Timestamp, dict[str, dict[str, float]]],
    interval: int,
    mode: str,
) -> dict[str, Any]:
    """Run one causal simulation for a given field test interval and method."""
    last_test: dict[str, WellTestRecord] = {}
    risk_accum: dict[str, float] = {}
    gps: dict[str, CausalWellGP] = {}
    last_field_test_date = dates[0]

    abs_err_sum = 0.0
    true_sum = 0.0
    n_eval = 0
    n_scheduled_tests = 0
    n_startup_tests = 0

    for d in dates:
        day_wells = by_date[d]
        active = sorted(day_wells.keys())

        # Initial calibration test on first appearance of any well (same for all methods)
        startup_today: set[str] = set()
        for w in active:
            if w not in last_test:
                row = day_wells[w]
                last_test[w] = WellTestRecord(
                    date=d,
                    q_oil=row["q_oil"],
                    choke=row["choke"],
                    dp=row["dp"],
                    whp=row["whp"],
                    wht=row["wht"],
                )
                risk_accum[w] = 0.0
                if mode in {"gp_minimal", "gp_selection_only"}:
                    gps[w] = CausalWellGP()
                startup_today.add(w)
                n_startup_tests += 1

        eligible = [w for w in active if w not in startup_today]

        # Step 1: Strictly causal predictions for all eligible active wells
        preds: dict[str, float] = {}
        feats: dict[str, np.ndarray] = {}
        q_fis_map: dict[str, float] = {}
        scores: dict[str, float] = {}

        for w in eligible:
            row = day_wells[w]
            lt = last_test[w]
            dt_days = (d - lt.date).days

            if mode == "cara_biasa":
                q_hat = lt.q_oil
                scores[w] = float(dt_days)
            elif mode == "aturan_sederhana":
                q_fis = compute_physics_rate(lt, row["choke"], row["dp"])
                q_hat = q_fis
                scores[w] = q_fis * float(dt_days)
            elif mode in {"gp_minimal", "gp_selection_only"}:
                q_fis = compute_physics_rate(lt, row["choke"], row["dp"])
                x = compute_features(lt, d, row["choke"], row["dp"], row["whp"], row["wht"])
                r_hat, sigma = gps[w].predict(x, d)
                q_gp = q_fis * math.exp(r_hat)
                q_hat = q_gp if mode == "gp_minimal" else q_fis
                # Accumulate risk R = sum(sigma * q_hat) since last test
                risk_accum[w] += sigma * q_gp
                scores[w] = risk_accum[w]
                feats[w] = x
                q_fis_map[w] = q_fis
            else:
                raise ValueError(f"Unknown mode: {mode}")

            preds[w] = q_hat

        # Step 2: Shared scheduled test trigger (same calendar dates & count across methods)
        chosen: str | None = None
        if eligible and (d - last_field_test_date).days >= interval:
            chosen = max(eligible, key=lambda w: (scores[w], w))
            row = day_wells[chosen]

            # Update GP using transition from OLD last_test[chosen] to today's revealed test
            if mode in {"gp_minimal", "gp_selection_only"}:
                r_obs = math.log(row["q_oil"] / q_fis_map[chosen])
                gps[chosen].add_and_refit(feats[chosen], r_obs, d)

            # Reveal today's test & reset risk score
            last_test[chosen] = WellTestRecord(
                date=d,
                q_oil=row["q_oil"],
                choke=row["choke"],
                dp=row["dp"],
                whp=row["whp"],
                wht=row["wht"],
            )
            risk_accum[chosen] = 0.0
            last_field_test_date = d
            n_scheduled_tests += 1

        # Step 3: Evaluate WAPE on active wells not tested today
        for w, q_hat in preds.items():
            if w == chosen:
                continue
            y_true = day_wells[w]["q_oil"]
            abs_err_sum += abs(y_true - q_hat)
            true_sum += y_true
            n_eval += 1

    wape_pct = 100.0 * abs_err_sum / true_sum if true_sum > 0 else float("nan")
    return {
        "mode": mode,
        "interval_days": interval,
        "wape_pct": wape_pct,
        "n_tests": n_scheduled_tests,
        "n_startup_tests": n_startup_tests,
        "n_eval_well_days": n_eval,
    }


def make_comparison_plot(res_df: pd.DataFrame, out_path: Path) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 5.4), gridspec_kw={"width_ratios": [1.25, 1.0]})

    intervals = res_df["interval_days"].to_numpy()
    x = np.arange(len(intervals))
    width = 0.25

    c_biasa = "#7b8794"
    c_aturan = "#2a9d8f"
    c_gp = "#0f4c81"

    b1 = ax1.bar(x - width, res_df["cara_biasa_wape_pct"], width, label="Cara Biasa (RR + Laju Tetap)", color=c_biasa)
    b2 = ax1.bar(x, res_df["aturan_sederhana_wape_pct"], width, label="Aturan Sederhana (Fisika + q×dt)", color=c_aturan)
    b3 = ax1.bar(x + width, res_df["gp_minimal_wape_pct"], width, label="GP Minimal (Fisika×exp(r) + R)", color=c_gp)

    for bars in (b1, b2, b3):
        for bar in bars:
            h = bar.get_height()
            ax1.text(
                bar.get_x() + bar.get_width() / 2.0,
                h + 0.25,
                f"{h:.1f}",
                ha="center",
                va="bottom",
                fontsize=8.2,
                fontweight="bold",
                color="#1f2933",
            )

    ax1.set_xticks(x)
    ax1.set_xticklabels([f"{int(v)} hari" for v in intervals], fontsize=9.5)
    ax1.set_ylabel("WAPE Laju Minyak (%)", fontsize=10, fontweight="bold")
    ax1.set_xlabel("Jarak Antar Uji di Seluruh Lapangan", fontsize=10, fontweight="bold")
    ax1.set_title("Perbandingan Error WAPE (Lebih Rendah Lebih Baik)", fontsize=11, fontweight="bold", pad=10)
    ax1.set_ylim(0, max(res_df[["cara_biasa_wape_pct", "aturan_sederhana_wape_pct", "gp_minimal_wape_pct"]].to_numpy().max() * 1.22, 10))
    ax1.grid(axis="y", linestyle="--", linewidth=0.5, alpha=0.6)
    ax1.set_axisbelow(True)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    ax1.legend(loc="upper left", fontsize=8.3, frameon=True, facecolor="white")

    # Right panel: Relative improvement (%) of GP Minimal (positive = GP better)
    w2 = 0.34
    r1 = ax2.bar(
        x - w2 / 2,
        res_df["gp_vs_cara_biasa_rel_pct"],
        w2,
        label="GP vs Cara Biasa",
        color=c_gp,
    )
    r2 = ax2.bar(
        x + w2 / 2,
        res_df["gp_vs_aturan_sederhana_rel_pct"],
        w2,
        label="GP vs Aturan Sederhana",
        color="#d97706",
    )
    ax2.axhline(0.0, color="#1f2933", linewidth=0.9)
    ax2.axhline(10.0, color="#b91c1c", linewidth=1.2, linestyle="--", label="Target keputusan 10%")

    for bars in (r1, r2):
        for bar in bars:
            h = bar.get_height()
            offset = 0.55 if h >= 0 else -0.55
            va = "bottom" if h >= 0 else "top"
            ax2.text(
                bar.get_x() + bar.get_width() / 2.0,
                h + offset,
                f"{h:+.1f}%",
                ha="center",
                va=va,
                fontsize=7.8,
                fontweight="bold",
                color="#1f2933",
            )

    vals = np.concatenate(
        [
            res_df["gp_vs_cara_biasa_rel_pct"].to_numpy(),
            res_df["gp_vs_aturan_sederhana_rel_pct"].to_numpy(),
            np.array([10.0, 0.0]),
        ]
    )
    pad = max(3.5, (vals.max() - vals.min()) * 0.16)
    ax2.set_ylim(vals.min() - pad, vals.max() + pad)
    ax2.set_xticks(x)
    ax2.set_xticklabels([f"{int(v)} hari" for v in intervals], fontsize=9.5)
    ax2.set_ylabel("Penurunan Error Relatif (%)", fontsize=10, fontweight="bold")
    ax2.set_xlabel("Jarak Antar Uji di Seluruh Lapangan", fontsize=10, fontweight="bold")
    ax2.set_title("Perbaikan Relatif GP Minimal (+ = Lebih Baik)", fontsize=11, fontweight="bold", pad=10)
    ax2.grid(axis="y", linestyle="--", linewidth=0.5, alpha=0.6)
    ax2.set_axisbelow(True)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    ax2.legend(loc="best", fontsize=8.3, frameon=True, facecolor="white")

    fig.suptitle(
        "Simulasi Uji Sumur Kausal Volve (Tanpa Leakage) — Baseline vs GP Minimal",
        fontsize=13,
        fontweight="bold",
        y=0.98,
    )
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def main() -> int:
    t0 = time.perf_counter()
    repo_root = SCRIPT_DIR.parent
    csv_out = repo_root / "results" / "wape_comparison.csv"
    png_out = repo_root / "results" / "wape_comparison.png"
    csv_out.parent.mkdir(parents=True, exist_ok=True)

    clean_df, summary = load_and_clean_volve()
    print(f"Dataset terkunci: {summary['n_clean_rows']:,} baris, {summary['n_wells']} sumur "
          f"({summary['clean_date_min']} s.d. {summary['clean_date_max']})")

    dates, by_date = build_daily_lookup(clean_df)

    rows: list[dict[str, Any]] = []
    diag_lines: list[str] = []

    for interval in INTERVALS:
        r_biasa = simulate(dates, by_date, interval, "cara_biasa")
        r_aturan = simulate(dates, by_date, interval, "aturan_sederhana")
        r_gp = simulate(dates, by_date, interval, "gp_minimal")
        r_gp_sel = simulate(dates, by_date, interval, "gp_selection_only")

        # Sanity check: all methods must get identical scheduled test count & eval count
        assert r_biasa["n_tests"] == r_aturan["n_tests"] == r_gp["n_tests"]
        assert r_biasa["n_eval_well_days"] == r_aturan["n_eval_well_days"] == r_gp["n_eval_well_days"]

        w_biasa = r_biasa["wape_pct"]
        w_aturan = r_aturan["wape_pct"]
        w_gp = r_gp["wape_pct"]

        rel_aturan_vs_biasa = (w_biasa - w_aturan) / w_biasa * 100.0
        rel_gp_vs_biasa = (w_biasa - w_gp) / w_biasa * 100.0
        rel_gp_vs_aturan = (w_aturan - w_gp) / w_aturan * 100.0

        rows.append(
            {
                "interval_days": interval,
                "cara_biasa_wape_pct": round(w_biasa, 2),
                "aturan_sederhana_wape_pct": round(w_aturan, 2),
                "gp_minimal_wape_pct": round(w_gp, 2),
                "aturan_vs_cara_biasa_rel_pct": round(rel_aturan_vs_biasa, 2),
                "gp_vs_cara_biasa_rel_pct": round(rel_gp_vs_biasa, 2),
                "gp_vs_aturan_sederhana_rel_pct": round(rel_gp_vs_aturan, 2),
                "n_tests": r_biasa["n_tests"],
                "n_eval_well_days": r_biasa["n_eval_well_days"],
            }
        )
        diag_lines.append(
            f"  [diag] {interval:2d}d | gp_selection_only (q_fis + R_GP): {r_gp_sel['wape_pct']:.2f}% "
            f"(vs aturan: {w_aturan:.2f}%, vs gp_minimal: {w_gp:.2f}%)"
        )

    res_df = pd.DataFrame(rows)
    res_df.to_csv(csv_out, index=False)
    make_comparison_plot(res_df, png_out)

    print("\n=== Hasil WAPE Laju Minyak (%) — Simulasi Kausal ===")
    print(res_df.to_string(index=False))

    print("\nCatatan diagnostik (tidak masuk tabel utama CSV/PNG):")
    for line in diag_lines:
        print(line)

    n_beats_aturan = int((res_df["gp_minimal_wape_pct"] < res_df["aturan_sederhana_wape_pct"]).sum())
    n_beats_10pct = int((res_df["gp_vs_aturan_sederhana_rel_pct"] >= 10.0).sum())
    print(
        f"\nRingkasan ML vs Aturan Sederhana: GP unggul pada {n_beats_aturan}/4 jarak uji; "
        f"mencapai >=10% perbaikan relatif pada {n_beats_10pct}/4 jarak uji."
    )
    print(f"CSV disimpan ke : {csv_out}")
    print(f"PNG disimpan ke : {png_out} ({png_out.stat().st_size / 1024:.1f} KB)")
    print(f"Durasi eksekusi : {time.perf_counter() - t0:.1f} detik")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
