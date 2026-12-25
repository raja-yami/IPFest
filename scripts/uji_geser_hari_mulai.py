"""Uji ketahanan: apakah hasil ML bertahan kalau hari uji pertama digeser?

Taruh di folder scripts/, lalu jalankan dari akar repo:  python scripts/uji_geser_hari_mulai.py
Tidak mengubah run_baselines_and_gp.py. Hanya tanggal mulai yang digeser, aturan lain sama persis.
"""
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run_baselines_and_gp as base  # noqa: E402


class Mulai(list):
    """Daftar tanggal biasa, tetapi dates[0] digeser `geser` hari sebagai awal kalender uji."""
    geser = 0

    def __getitem__(self, i):
        x = super().__getitem__(i)
        return x + pd.Timedelta(days=self.geser) if i == 0 else x


MODE = {"biasa": "cara_biasa", "aturan": "aturan_sederhana", "ml_pilih": "gp_selection_only", "ml_koreksi": "gp_minimal"}


def satu(kerja):
    jarak, geser = kerja
    df, _ = base.load_and_clean_volve()
    tanggal, data = base.build_daily_lookup(df)
    tanggal = Mulai(tanggal)
    tanggal.geser = geser
    return {"jarak": jarak, "geser": geser, **{k: base.simulate(tanggal, data, jarak, m)["wape_pct"] for k, m in MODE.items()}}


if __name__ == "__main__":
    kerja = [(j, int(g)) for j in base.INTERVALS for g in sorted(set(np.linspace(0, j - 1, 6).astype(int)))]
    with ProcessPoolExecutor() as p:
        r = pd.DataFrame(p.map(satu, kerja))
    r["ml_pilih_vs_aturan_%"] = 100 * (r.aturan - r.ml_pilih) / r.aturan
    print(r.round(2).to_string(index=False))
    print("\nRata-rata semua hari mulai:")
    print(r.groupby("jarak").mean(numeric_only=True).drop(columns="geser").round(2).to_string())
    print(f"\nML memilih sumur lebih baik daripada Aturan Sederhana pada {(r.ml_pilih < r.aturan).sum()} dari {len(r)} percobaan.")
