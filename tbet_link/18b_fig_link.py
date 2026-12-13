"""Figure for Section 5.5 (H4), drawn from the outputs of 18_link_land_balance.py."""
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

OUT = Path(__file__).resolve().parent / "outputs"
main = pd.read_csv(OUT / "link_sites.csv")
res = pd.read_csv(OUT / "t11_link_tests.csv").set_index(["test", "statistic"])
cls = pd.read_csv(OUT / "t11c_link_by_class.csv")
COL = {"sub": "#d1495b", "ccb": "#edae49", "tf": "#00798c", "div": "#7b3294", "int": "#9e9e9e"}
LAB = {"sub": "Subduction", "ccb": "Continental collision", "tf": "Transform", "div": "Divergent / rift",
       "int": "Plate interior / passive"}


def title(test, head):
    r = res.loc[(test, "rho")]
    return f"{head}: ρ = {r.est:+.2f} (95% CI {r.lo95:+.2f} to {r.hi95:+.2f})".replace("-", "−")


plt.rcParams.update({"font.size": 9, "axes.unicode_minus": True})
fig, ax = plt.subplots(2, 2, figsize=(10, 7.6))
for k in COL:
    d = main[main.set == k]
    ax[0, 0].scatter(d.rate, np.exp(d.res_geo), s=14, c=COL[k], edgecolors="k", linewidths=0.25, alpha=0.85,
                     label=LAB[k])
    ax[0, 1].scatter(d.rate, d.pga.clip(lower=0.005), s=14, c=COL[k], edgecolors="k", linewidths=0.25, alpha=0.85,
                     label=LAB[k])
a = ax[0, 0]
a.set_yscale("log"); a.axhline(1, c="k", lw=0.6); a.axvline(0, c="k", lw=0.6)
a.set_ylabel("Density relative to geography-only prediction (×)")
a.set_title("a  " + title("L1", "Settlement"), loc="left", fontsize=10)
a = ax[0, 1]
a.set_yscale("log"); a.set_ylim(0.004, 2); a.axvline(0, c="k", lw=0.6)
a.set_ylabel("Population-weighted PGA, 475-yr (g)\n(values below 0.005 g shown at 0.005 g)")
a.set_title("b  " + title("L3", "Hazard"), loc="left", fontsize=10)
a.legend(frameon=False, fontsize=7.5, loc="lower right")
for a in ax[0]:
    a.set_xlabel("Long-term vertical rate since MIS 5e (mm/yr)")
lab3 = ["Net-destructive\n(< −0.1)", "Near balance\n(±0.1)", "Net-creative\n(> +0.1)"]
for a, col, head, test, unit in [(ax[1, 0], "tau_m", "c  Fatality tax τᵐ", "L4", "Deaths per 100,000 per yr"),
                                 (ax[1, 1], "tau_pct", "d  Economic tax τ", "L5", "Recorded loss, % of GDP")]:
    v = cls[col].values
    a.bar(range(3), v, color=["#4575b4", "#bdbdbd", "#d73027"], edgecolor="k", lw=0.5)
    for i, (x, n) in enumerate(zip(v, cls.n_sites.values)):
        a.text(i, x + v.max() * 0.03, f"{x:.2g}\n({n} sites)", ha="center", va="bottom", fontsize=8)
    a.set_xticks(range(3), lab3, fontsize=8.5)
    a.set_ylim(0, v.max() * 1.35)
    a.set_ylabel(unit)
    a.set_xlabel("Long-term land balance of the site (mm/yr)")
    a.set_title(title(test, head), loc="left", fontsize=10)
for a in ax.flat:
    a.spines[["top", "right"]].set_visible(False)
fig.tight_layout()
fig.savefig(OUT / "fig7_link.png", dpi=300)
print("saved", OUT / "fig7_link.png")
