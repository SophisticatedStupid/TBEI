"""Final H1 figures in the common boundary-type colours (run after 03, 04 and 11).

Figure 2: (a) population density and PB2002 boundaries; (b) mean density against distance to each boundary type.
Figure 3: H1 band effects with 95% confidence intervals.
Figure S2: band effects without B, with B and with the seven benefit components; the H1 model has its 95% CI.
Reads data/processed/grid.npz, boundary_points.npz and outputs/fig2b_density_vs_distance.csv, t2_h1_ols_pop2020.csv,
t10_mediation.csv. Writes outputs/fig2_density_boundaries.png, fig3_h1_coefficients_pop2020.png, fig5_mediation.png.
"""
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LogNorm
from tbet_common import PROC, OUTD, GROUPS, COLORS, COLORS_BY_NAME

plt.rcParams.update({"font.size": 9, "axes.unicode_minus": True})
BANDS = ["0–50", "50–100", "100–200", "200–500"]

# ---------------------------------------------------------------- Figure 2 (a map, b profiles)
g = np.load(PROC / "grid.npz")
H, W = int(g["H"]), int(g["W"])
area = np.cos(np.radians(90 - (np.arange(H) + 0.5) * 180 / H))[:, None] * (6371.0088 * np.radians(1 / 6)) ** 2
occ = g["land"] | (g["pop2020"] > 0)
dens = np.where(occ, g["pop2020"] / area, np.nan)
pts = np.load(PROC / "boundary_points.npz")
fig = plt.figure(figsize=(10, 8.4))
ax = fig.add_axes([0.03, 0.43, 0.86, 0.55])
cax = fig.add_axes([0.905, 0.52, 0.015, 0.38])
ax.set_facecolor("#dfe8ef")
ax.imshow(np.where(occ, 1.0, np.nan), extent=[-180, 180, -90, 90], cmap="Greys", vmin=0, vmax=8,
          interpolation="nearest")
im = ax.imshow(np.where(dens >= 1, dens, np.nan), extent=[-180, 180, -90, 90], cmap="Greys",
               norm=LogNorm(1, 5000), interpolation="nearest")
for k, name in GROUPS.items():
    p = pts[k]
    ax.scatter(p[:, 1], p[:, 0], s=0.5, c=COLORS[k], label=name, rasterized=True, linewidths=0)
ax.set_xlim(-180, 180); ax.set_ylim(-58, 84); ax.set_xticks([]); ax.set_yticks([])
ax.set_title("a", loc="left", fontweight="bold")
cb = fig.colorbar(im, cax=cax); cb.set_label("People per km² (2020)")
ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.005), ncol=4, fontsize=8.5, markerscale=14, frameon=False)
prof = pd.read_csv(OUTD / "fig2b_density_vs_distance.csv", index_col=0)
bx = fig.add_axes([0.09, 0.06, 0.62, 0.30])
for name in prof.columns:
    bx.plot(prof.index, prof[name], lw=1.8, color=COLORS_BY_NAME[name], label=name)
bx.axhline(55.5, c="0.4", lw=0.8, ls="--", label="Global land mean (55)")
bx.set_xlabel("Distance to nearest boundary of that type (km)")
bx.set_ylabel("Mean density, 2020 (people/km²)")
bx.set_title("b", loc="left", fontweight="bold")
bx.legend(frameon=False, fontsize=8, loc="upper left", bbox_to_anchor=(1.01, 1.0))
bx.spines[["top", "right"]].set_visible(False)
fig.savefig(OUTD / "fig2_density_boundaries.png", dpi=300)
plt.close(fig)

# ---------------------------------------------------------------- Figure 3
t2 = pd.read_csv(OUTD / "t2_h1_ols_pop2020.csv")
fig, ax = plt.subplots(figsize=(6.5, 4.2))
x = np.arange(4)
for i, (name, grp) in enumerate(t2.groupby("boundary", sort=False)):
    ax.errorbar(x + (i - 1.5) * 0.1, grp.pct_diff, yerr=[grp.pct_diff - grp.pct_lo, grp.pct_hi - grp.pct_diff],
                fmt="o-", capsize=3, label=name, color=COLORS_BY_NAME[name])
ax.axhline(0, c="k", lw=0.6)
ax.set_xticks(x, BANDS)
ax.set_xlabel("Distance band (km); reference > 500 km")
ax.set_ylabel("Difference in population density (%)")
ax.legend(frameon=False, fontsize=8)
ax.spines[["top", "right"]].set_visible(False)
fig.tight_layout()
fig.savefig(OUTD / "fig3_h1_coefficients_pop2020.png", dpi=300)
plt.close(fig)

# ---------------------------------------------------------------- Figure S2 (mediation)
med = pd.read_csv(OUTD / "t10_mediation.csv")
fig, ax = plt.subplots(1, 4, figsize=(13, 3.8), sharey=True)
for i, (g, name) in enumerate(GROUPS.items()):
    d = med[med.boundary == name].reset_index(drop=True)
    c = t2[t2.boundary == name].reset_index(drop=True)
    ax[i].errorbar(x - 0.15, d.pct_M0, yerr=[c.pct_diff - c.pct_lo, c.pct_hi - c.pct_diff], fmt="o", color="0.35",
                   capsize=2.5, ms=5, label="H1 model (95% CI)")
    ax[i].plot(x, d.pct_M1, "s", color="#d95f02", ms=5, label="+ B (first principal component)")
    ax[i].plot(x + 0.15, d.pct_M2, "D", color="#1b9e77", ms=5, label="+ seven benefit components")
    ax[i].axhline(0, color="k", lw=0.6)
    ax[i].set_xticks(x, BANDS, fontsize=8)
    ax[i].set_title(name, fontsize=10, color=COLORS[g])
    ax[i].spines[["top", "right"]].set_visible(False)
ax[0].set_ylabel("Difference in population density (%)\nvs. > 500 km")
ax[0].legend(frameon=False, fontsize=7.5, loc="lower left")
fig.supxlabel("Distance band (km)", fontsize=9)
fig.tight_layout()
fig.savefig(OUTD / "fig5_mediation.png", dpi=300)
print("figures written")
