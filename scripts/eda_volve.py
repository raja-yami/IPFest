"""Exploratory visual analysis for the 5 cleaned Volve production wells."""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from validate_volve import WELL_ORDER, load_and_clean_volve


def main() -> int:
    repo_root = SCRIPT_DIR.parent
    out_path = repo_root / "results" / "eda_volve_wells.png"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    df, summary = load_and_clean_volve()
    wells = [w for w in WELL_ORDER if w in set(df["NPD_WELL_BORE_NAME"].unique())]

    fig, axes = plt.subplots(
        nrows=len(wells),
        ncols=4,
        figsize=(18, 14),
        constrained_layout=False,
    )

    color_oil = "#0f4c81"
    color_liq = "#e07a22"
    color_choke = "#2a9d8f"
    color_dp = "#c44536"
    color_whp = "#5c4d7d"

    col_titles = [
        "Laju Minyak & Cairan (Sm³/hari)",
        "Bukaan Choke AVG_CHOKE_SIZE_P (%)",
        "Beda Tekanan DP_CHOKE_SIZE (bar)",
        "Tekanan Kepala Sumur AVG_WHP_P (bar)",
    ]

    for r_idx, well in enumerate(wells):
        g = df[df["NPD_WELL_BORE_NAME"] == well].sort_values("DATEPRD")
        dates = g["DATEPRD"]
        d_min = dates.min().strftime("%Y-%m")
        d_max = dates.max().strftime("%Y-%m")

        # Col 0: oil & liquid rates
        ax = axes[r_idx, 0]
        ax.plot(dates, g["q_liq"], color=color_liq, linewidth=0.9, alpha=0.85, label="q_liq (cairan)")
        ax.plot(dates, g["q_oil"], color=color_oil, linewidth=1.0, label="q_oil (minyak)")
        ax.set_ylabel(f"{well}\n(n={len(g):,})\n{d_min} – {d_max}", fontsize=8.5, fontweight="bold")
        if r_idx == 0:
            ax.legend(loc="upper right", fontsize=8, frameon=True, facecolor="white", framealpha=0.85)

        # Col 1: Choke
        ax = axes[r_idx, 1]
        ax.plot(dates, g["AVG_CHOKE_SIZE_P"], color=color_choke, linewidth=0.9)
        ax.set_ylim(0, max(105, float(g["AVG_CHOKE_SIZE_P"].max()) * 1.05))

        # Col 2: dP choke
        ax = axes[r_idx, 2]
        ax.plot(dates, g["DP_CHOKE_SIZE"], color=color_dp, linewidth=0.9)

        # Col 3: WHP
        ax = axes[r_idx, 3]
        ax.plot(dates, g["AVG_WHP_P"], color=color_whp, linewidth=0.9)

        for c_idx in range(4):
            ax_c = axes[r_idx, c_idx]
            if r_idx == 0:
                ax_c.set_title(col_titles[c_idx], fontsize=10, fontweight="bold", pad=8)
            ax_c.grid(True, linestyle="--", linewidth=0.45, alpha=0.55)
            ax_c.spines["top"].set_visible(False)
            ax_c.spines["right"].set_visible(False)
            ax_c.xaxis.set_major_locator(mdates.YearLocator(base=1 if len(g) < 1200 else 2))
            ax_c.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
            ax_c.tick_params(axis="both", labelsize=8)
            if r_idx == len(wells) - 1:
                ax_c.set_xlabel("Tahun", fontsize=8.5)

    fig.suptitle(
        f"EDA Produksi Harian Volve — {summary['n_clean_rows']:,} well-days bersih, "
        f"{summary['n_wells']} sumur (FLOW_KIND='production', ON_STREAM_HRS≥20, tanpa F-5, non-null & >0)",
        fontsize=13,
        fontweight="bold",
        y=0.985,
    )
    fig.subplots_adjust(left=0.095, right=0.985, top=0.935, bottom=0.05, hspace=0.32, wspace=0.20)
    fig.savefig(out_path, dpi=150)
    plt.close(fig)

    print(f"Grafik EDA disimpan ke: {out_path} ({out_path.stat().st_size / 1024:.1f} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
