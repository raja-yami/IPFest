"""Draw results/appendix1_pipeline.png: the five-step daily workflow (Appendix 1).

Content follows naskah/Draf_Abstrak_IPFEST_2027_v2.md. Run from the repo root:
    python scripts/make_appendix1_diagram.py
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

OUT = Path(__file__).resolve().parent.parent / "results" / "appendix1_pipeline.png"

BLUE, LIGHT, GREY = "#0f4c81", "#e8f0f8", "#f3f4f6"


def box(ax, x, y, w, h, title, body, fc, tsize=12.5, bsize=10.5):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.0,rounding_size=0.12",
                                fc=fc, ec="#1f2933", lw=1.4))
    ax.text(x + w / 2, y + h - 0.2, title, ha="center", va="top", fontsize=tsize, fontweight="bold")
    ax.text(x + w / 2, y + h - 0.62, body, ha="center", va="top", fontsize=bsize, linespacing=1.35)


def arrow(ax, p, q, style="-|>", ls="-"):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle=style, mutation_scale=14, lw=1.4,
                                 color="#1f2933", linestyle=ls, shrinkA=0, shrinkB=0))


def main() -> None:
    fig, ax = plt.subplots(figsize=(16, 8.4))
    ax.set_xlim(0, 20)
    ax.set_ylim(0, 10.5)
    ax.axis("off")

    # inputs
    box(ax, 0.3, 8.6, 8.2, 1.7, "Daily data, all wells",
        "choke opening, choke pressure drop,\nwellhead pressure and temperature", GREY)
    box(ax, 11.5, 8.6, 8.2, 1.7, "Past well tests",
        "measured oil rate and conditions\non each test day", GREY)

    # steps
    xs = [0.3, 4.3, 8.3, 12.3, 16.3]
    w, y, h = 3.4, 4.3, 3.2
    steps = [
        ("1. Physics rate",
         "Scale the last tested\nrate by choke opening\nand pressure drop:\n\n"
         "q̂ = q_test × (C_t / C_test)\n× √(ΔP_t / ΔP_test)"),
        ("2. ML uncertainty",
         "Gaussian Process (GP),\ntrained only on past\ntests, learns the physics\ngap and returns\nuncertainty σ"),
        ("3. Risk score",
         "Accumulate doubtful\nvolume since the last\ntest, with the GP-\ncorrected rate q̂_GP:\n\nR = Σ σ × q̂_GP"),
        ("4. Selection", "Test the well with\nthe highest risk\nscore R"),
        ("5. Update", "Reset that well's\nscore and retrain\nthe GP"),
    ]
    for x, (t, b) in zip(xs, steps):
        box(ax, x, y, w, h, t, b, LIGHT, bsize=10.5)
    for i in range(4):
        arrow(ax, (xs[i] + w, y + h / 2), (xs[i + 1], y + h / 2))

    # inputs -> steps
    arrow(ax, (2.0, 8.6), (2.0, y + h))                    # daily data -> step 1
    arrow(ax, (6.0, 8.6), (6.0, y + h))                    # daily data -> step 2
    ax.plot([15.6, 15.6, 2.9], [8.6, 8.15, 8.15], color="#1f2933", lw=1.4)  # past tests bus
    arrow(ax, (2.9, 8.15), (2.9, y + h))                   # -> step 1
    arrow(ax, (7.1, 8.15), (7.1, y + h))                   # -> step 2
    ax.plot([7.1], [8.15], marker="o", ms=4, color="#1f2933")
    ax.plot([2.9], [8.15], marker="o", ms=4, color="#1f2933")

    # output
    box(ax, 6.0, 0.9, 8.0, 1.5, "Daily ranked list for engineers",
        "estimated rate, uncertainty, and test priority of each well", GREY)
    arrow(ax, (10.0, y), (10.0, 2.4))

    # loop
    ax.plot([18.0, 18.0, 2.0], [y, 3.65, 3.65], color="#1f2933", lw=1.4, ls="--")
    arrow(ax, (2.0, 3.65), (2.0, y), ls="--")
    ax.text(17.8, 3.5, "repeat every day with the new test", ha="right", va="top", fontsize=10.5, style="italic")

    # note
    ax.text(10.0, 0.25,
            "Note: the GP rate correction is currently switched off. q̂_GP only feeds the risk score; "
            "the reported rate stays the physics rate.",
            ha="center", va="center", fontsize=10.5, color="#7a1f1f")

    fig.savefig(OUT, dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"Saved {OUT}")


if __name__ == "__main__":
    main()

