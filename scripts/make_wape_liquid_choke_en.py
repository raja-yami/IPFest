"""Redraw results/wape_liquid_choke.png with English labels (Appendix 2 diagnostic).

Reads results/wape_liquid_choke.csv (written by run_gp_liquid_choke.py); no simulation is rerun
and no numbers are changed. Run from the repo root: python scripts/make_wape_liquid_choke_en.py
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
CSV = ROOT / "results" / "wape_liquid_choke.csv"
OUT = ROOT / "results" / "wape_liquid_choke.png"

VARIANTS = [
    ("cara_biasa_wape_pct", "Common Workflow", "#7b8794"),
    ("aturan_sederhana_wape_pct", "Simple Rule (No ML)", "#2a9d8f"),
    ("gp_sigma_only_wape_pct", "ML-Guided Selection (GP σ)", "#0f4c81"),
    ("gp_liquid_choke_wape_pct", "GP Rate Correction", "#d97706"),
]
REL = [
    ("rel_cara_biasa_vs_aturan_pct", 0),
    ("rel_gp_sigma_only_vs_aturan_pct", 2),
    ("rel_gp_liquid_choke_vs_aturan_pct", 3),
]


def main() -> None:
    res = pd.read_csv(CSV)
    x = np.arange(len(res))
    ticks = [f"{int(v)} days" for v in res["interval_days"]]
    plt.rcParams.update({"font.size": 11})
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15, 6.2), gridspec_kw={"width_ratios": [1.25, 1.0]})

    w = 0.2
    for i, (col, label, color) in enumerate(VARIANTS):
        bars = ax1.bar(x + (i - 1.5) * w, res[col], w, label=label, color=color)
        for b in bars:
            ax1.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.25, f"{b.get_height():.1f}",
                     ha="center", va="bottom", fontsize=8.5)
    ax1.set_xticks(x, ticks)
    ax1.set_ylim(0, 24)
    ax1.set_xlabel("Days between field well tests")
    ax1.set_ylabel("Oil-rate WAPE (%)")
    ax1.set_title("Oil-rate error (lower is better)")
    ax1.grid(axis="y", linestyle="--", alpha=0.5)
    ax1.set_axisbelow(True)
    ax1.legend(loc="upper left", fontsize=9, frameon=False)

    w2 = 0.26
    for j, (col, vi) in enumerate(REL):
        _, label, color = VARIANTS[vi]
        bars = ax2.bar(x + (j - 1) * w2, res[col], w2, label=label, color=color)
        for b in bars:
            h = b.get_height()
            ax2.text(b.get_x() + b.get_width() / 2, h + (0.6 if h >= 0 else -0.6), f"{h:+.1f}",
                     ha="center", va="bottom" if h >= 0 else "top", fontsize=8.5)
    ax2.axhline(0, color="#1f2933", linewidth=0.9)
    ax2.axhline(10, color="#b91c1c", linestyle="--", linewidth=1.2, label="10% target")
    ax2.set_xticks(x, ticks)
    ax2.set_ylim(-34, 30)
    ax2.set_xlabel("Days between field well tests")
    ax2.set_ylabel("Error reduction vs Simple Rule (%)")
    ax2.set_title("Relative to Simple Rule (positive is better)")
    ax2.grid(axis="y", linestyle="--", alpha=0.5)
    ax2.set_axisbelow(True)
    ax2.legend(loc="upper center", ncol=2, fontsize=9, frameon=False)

    fig.suptitle("Oil-rate error between well tests, five Volve wells (7,334 well-days, 2008–2016)",
                 fontweight="bold", fontsize=13)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(OUT, dpi=300)
    plt.close(fig)
    print(f"Saved {OUT}")


if __name__ == "__main__":
    main()

