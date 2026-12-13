"""Section 5.1: share of population and land near each boundary type (Table 1, Figure 2)."""
import numpy as np, pandas as pd, matplotlib.pyplot as plt
from matplotlib.colors import LogNorm
from tbet_common import PROC, OUTD, GROUPS

df = pd.read_parquet(PROC / "tbet_table.parquet")
df["d_conv"] = df[["d_sub", "d_ccb"]].min(axis=1)
df["d_any"] = df[["d_sub", "d_ccb", "d_tf", "d_div"]].min(axis=1)
landmask = df.bio1.notna() & (df.lat > -60)
names = GROUPS | {"conv": "Any convergent", "any": "Any boundary"}

rows = []
for year in ["pop1975", "pop2020"]:
    tot_pop, tot_area = df[year].sum(), df.loc[landmask, "area_km2"].sum()
    for g in names:
        for thr in [50, 100, 200]:
            near = df[f"d_{g}"] < thr
            pop_sh = 100 * df.loc[near, year].sum() / tot_pop
            area_sh = 100 * df.loc[near & landmask, "area_km2"].sum() / tot_area
            rows.append({"year": year[-4:], "boundary": names[g], "within_km": thr,
                         "pop_millions": df.loc[near, year].sum() / 1e6,
                         "pop_share_pct": pop_sh, "land_share_pct": area_sh,
                         "concentration_ratio": pop_sh / area_sh})
tab = pd.DataFrame(rows)
tab.to_csv(OUTD / "t1_population_near_boundaries.csv", index=False)
print(tab.round(2).to_string())
print(f"World population 1975: {df.pop1975.sum()/1e9:.3f} bn; 2020: {df.pop2020.sum()/1e9:.3f} bn")

# growth 1975-2020 by distance to any convergent boundary
gb = pd.cut(df.d_conv, [0, 50, 100, 200, 500, np.inf], right=False)
growth = df.groupby(gb, observed=False)[["pop1975", "pop2020"]].sum()
growth["growth_pct"] = 100 * (growth.pop2020 / growth.pop1975 - 1)
growth.to_csv(OUTD / "t1b_growth_by_convergent_distance.csv")
print(growth.round(1))

# Figure 2b: mean density vs distance (25 km bins, 0-1000 km), 2020
edges = np.arange(0, 1025, 25); mid = edges[:-1] + 12.5
fig, ax = plt.subplots(figsize=(6.5, 4.2))
sub = df[landmask]
world = sub.pop2020.sum() / sub.area_km2.sum()
curves = {}
for g, name in GROUPS.items():
    b = pd.cut(sub[f"d_{g}"], edges)
    dens = sub.groupby(b, observed=False)["pop2020"].sum() / sub.groupby(b, observed=False)["area_km2"].sum()
    curves[name] = dens.values
    ax.plot(mid, dens.values, label=name, lw=1.8,
            color={"sub": "#d1495b", "ccb": "#edae49", "tf": "#00798c", "div": "#7b3294"}[g])
ax.axhline(world, c="0.4", lw=0.8, ls="--", label=f"Global land mean ({world:.0f})")
ax.set_xlabel("Distance to nearest boundary of type (km)")
ax.set_ylabel("Population density, 2020 (people/km²)")
ax.legend(frameon=False, fontsize=8); ax.spines[["top", "right"]].set_visible(False)
plt.tight_layout(); plt.savefig(OUTD / "fig2b_density_vs_distance.png", dpi=300); plt.close()
pd.DataFrame(curves, index=mid).rename_axis("distance_km_mid").to_csv(OUTD / "fig2b_density_vs_distance.csv")

# Figure 2a: global map of density with boundary types
g = np.load(PROC / "grid.npz")
H, W = int(g["H"]), int(g["W"])
area = np.cos(np.radians(90 - (np.arange(H) + 0.5) * 180 / H))[:, None] * (6371.0088 * np.radians(1 / 6))**2
dens = np.where(g["land"] | (g["pop2020"] > 0), g["pop2020"] / area, np.nan)
pts = np.load(PROC / "boundary_points.npz")
fig, ax = plt.subplots(figsize=(11, 5.2))
ax.set_facecolor("#dfe8ef")
ax.imshow(np.where(g["land"] | (g["pop2020"] > 0), 1.0, np.nan), extent=[-180, 180, -90, 90],
          cmap="Greys", vmin=0, vmax=8, interpolation="nearest")
im = ax.imshow(np.where(dens >= 1, dens, np.nan), extent=[-180, 180, -90, 90], cmap="Greys",
               norm=LogNorm(1, 5000), interpolation="nearest")
cols = {"sub": "#d1495b", "ccb": "#edae49", "tf": "#00798c", "div": "#7b3294"}   # as tbet_h1/tbet_common.COLORS
for k, name in GROUPS.items():
    p = pts[k]
    ax.scatter(p[:, 1], p[:, 0], s=0.35, c=cols[k], label=name, rasterized=True, linewidths=0)
ax.set_xlim(-180, 180); ax.set_ylim(-58, 84)
ax.set_xticks([]); ax.set_yticks([])
cb = plt.colorbar(im, ax=ax, shrink=0.7, pad=0.01); cb.set_label("People per km² (2020)")
ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.01), ncol=4, fontsize=8, markerscale=14, frameon=False)
plt.savefig(OUTD / "fig2a_map_density_boundaries.png", dpi=300, bbox_inches="tight"); plt.close()
print("figures written")
