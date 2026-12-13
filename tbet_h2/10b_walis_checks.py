"""H2, long-term part: checks requested in review (run after 10_walis_longterm.py).

1. Each setting's site rates are tested against zero (one-sample Wilcoxon signed-rank), not only against the
   intraplate class, whose median is pulled below zero by subsiding basins and glacial isostatic adjustment.
2. Common-mode uncertainty: every rate shares the same last-interglacial GMSL, so the medians are recomputed with
   GMSL fixed at 5 m and at 10 m (age 122.5 ka). The shift is the same for every site.
3. Samples without sites poleward of 50 degrees (strongest glacial isostatic adjustment) and without indicators
   measured in drill cores (the subsiding-basin boreholes of the North Sea and similar settings).

Outputs: outputs/t9c_walis_checks.csv, outputs/log_10b.txt
"""
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import wilcoxon

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "outputs"
rng = np.random.default_rng(10)
ORDER = ["Subduction", "Continental collision", "Transform", "Divergent / rift", "Plate interior / passive (>300 km)"]
ind = pd.read_csv(OUT / "walis_mis5e_indicators.csv", low_memory=False)
ind["core"] = ind["Elevation measurement technique"].fillna("").str.contains("drill core", case=False)


def sites(d, rate="rate_med"):
    return d.groupby("cell").agg(rate=(rate, "median"), setting=("setting", lambda x: x.mode().iloc[0]),
                                 lat=("Latitude", "mean")).reset_index()


ind["rate_g5"] = (ind["Paleo RSL (m)"] - 5.0) / 122.5          # mm/yr (m per ka)
ind["rate_g10"] = (ind["Paleo RSL (m)"] - 10.0) / 122.5
specs = {"Main (as Table 6)": (ind, "rate_med"),
         "GMSL fixed at 5 m": (ind, "rate_g5"),
         "GMSL fixed at 10 m": (ind, "rate_g10"),
         "Sites poleward of 50° dropped": (ind[ind.Latitude.abs() <= 50], "rate_med"),
         "Drill-core indicators dropped": (ind[~ind.core], "rate_med")}
rows, LOG = [], []
for name, (d, col) in specs.items():
    s = sites(d, col)
    for g in ORDER:
        v = s.loc[s.setting == g, "rate"].values
        if len(v) < 3:
            continue
        bs = np.array([np.median(rng.choice(v, len(v))) for _ in range(2000)])
        rows.append({"spec": name, "setting": g, "n_sites": len(v), "median": np.median(v),
                     "ci_lo": np.percentile(bs, 2.5), "ci_hi": np.percentile(bs, 97.5),
                     "pct_gt_0.1": 100 * np.mean(v > 0.1), "pct_lt_-0.1": 100 * np.mean(v < -0.1),
                     "p_wilcoxon_vs_0": wilcoxon(v).pvalue})
t = pd.DataFrame(rows)
t.to_csv(OUT / "t9c_walis_checks.csv", index=False, float_format="%.4g")
LOG.append(f"drill-core indicators: {int(ind.core.sum())} ({ind.loc[ind.core, 'Nation'].value_counts().to_dict()})")
LOG.append(t.round(3).to_string())
print("\n".join(LOG))
(OUT / "log_10b.txt").write_text("\n".join(LOG) + "\n", encoding="utf-8")
