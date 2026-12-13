"""H2, long-term part: last-interglacial (MIS 5e) relative sea level from WALIS v1.0 converted to
long-term vertical land-motion rates and compared across PB2002 boundary types.

rate (mm/yr) = (paleo RSL - MIS 5e global mean sea level) / age
Monte Carlo over: paleo RSL ~ N(RSL, sigma); GMSL_5e ~ U(5, 10) m (IPCC AR6 'likely' range);
age ~ U(116, 129) ka. Rates are long-term net vertical motion: positive = net-creative (uplift).
"""
import numpy as np, pandas as pd, matplotlib.pyplot as plt
from pathlib import Path
from sklearn.neighbors import BallTree

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "outputs"; OUT.mkdir(exist_ok=True)
H1 = ROOT.parent / "tbet_h1"
R = 6371.0088
GROUPS = {"sub": "Subduction", "ccb": "Continental collision", "tf": "Transform", "div": "Divergent / rift"}
rng = np.random.default_rng(42)

d = pd.read_csv(ROOT / "data/raw/walis/Summary.csv", low_memory=False)
s = d[(d["Type of datapoint"] == "Sea Level Indicator") & (d["Marine Isotopic Stage"].str.strip() == "MIS 5e")
      & d["Paleo RSL (m)"].notna() & (d["Quality of RSL information"] >= 2) & (d["Quality of age information"] >= 2)]
s = s.groupby("WALIS_ID", as_index=False).first()          # one RSL value per indicator (several ages per indicator)
print("MIS 5e sea-level indicators kept:", len(s))

N = 5000
rsl = s["Paleo RSL (m)"].values[:, None]
sig = s["Paleo RSL uncertainty (m)"].fillna(s["Paleo RSL uncertainty (m)"].median()).clip(lower=0.5).values[:, None]
draw = rsl + sig * rng.standard_normal((len(s), N))
gmsl = rng.uniform(5, 10, N); age = rng.uniform(116, 129, N) * 1000
rate = (draw - gmsl) / age * 1000                            # mm/yr
s["rate_med"] = np.median(rate, 1)
s["rate_lo"], s["rate_hi"] = np.percentile(rate, [2.5, 97.5], 1)
s["p_uplift"] = (rate > 0).mean(1)

bp = np.load(H1 / "data/processed/boundary_points.npz")
q = np.radians(s[["Latitude", "Longitude"]].values)
for k in GROUPS:
    s[f"d_{k}"] = BallTree(np.radians(bp[k]), metric="haversine").query(q)[0][:, 0] * R
dcols = [f"d_{k}" for k in GROUPS]
s["d_min"] = s[dcols].min(1)
s["nearest"] = s[dcols].idxmin(1).str[2:].map(GROUPS)
s["setting"] = np.where(s.d_min <= 300, s.nearest, "Plate interior / passive (>300 km)")

# sites: aggregate indicators within the same 0.5-degree cell so dense local studies do not dominate
s["cell"] = (np.floor(s.Latitude * 2)).astype(int).astype(str) + "_" + (np.floor(s.Longitude * 2)).astype(int).astype(str)
site = s.groupby("cell").agg(lat=("Latitude", "mean"), lon=("Longitude", "mean"), n=("WALIS_ID", "size"),
                             rate=("rate_med", "median"), setting=("setting", lambda x: x.mode().iloc[0]),
                             d_min=("d_min", "median"), nation=("Nation", lambda x: x.dropna().mode().iloc[0] if x.notna().any() else "")).reset_index()
s.to_csv(OUT / "walis_mis5e_indicators.csv", index=False)
site.to_csv(OUT / "walis_mis5e_sites.csv", index=False)

order = ["Subduction", "Continental collision", "Transform", "Divergent / rift", "Plate interior / passive (>300 km)"]
rows = []
for g in order:
    v = site.loc[site.setting == g, "rate"].values
    if len(v) == 0: continue
    bs = np.array([np.median(rng.choice(v, len(v))) for _ in range(2000)])
    rows.append({"setting": g, "n_sites": len(v), "n_indicators": int(site.loc[site.setting == g, "n"].sum()),
                 "median_rate_mm_yr": np.median(v), "ci_lo": np.percentile(bs, 2.5), "ci_hi": np.percentile(bs, 97.5),
                 "p25": np.percentile(v, 25), "p75": np.percentile(v, 75),
                 "pct_sites_uplift_gt_0.1": 100 * np.mean(v > 0.1), "pct_sites_subsid_lt_-0.1": 100 * np.mean(v < -0.1)})
tab = pd.DataFrame(rows); tab.to_csv(OUT / "t9_longterm_rates_by_setting.csv", index=False)
print(tab.round(3).to_string())

# distance dependence for convergent margins
conv = site[site.setting.isin(["Subduction", "Continental collision"])]
from scipy.stats import spearmanr, mannwhitneyu
rho, p = spearmanr(conv.d_min, conv.rate)
intr = site.loc[site.setting == order[-1], "rate"]
mw = {g: mannwhitneyu(site.loc[site.setting == g, "rate"], intr, alternative="greater").pvalue
      for g in order[:-1] if (site.setting == g).sum() > 2}
with open(OUT / "t9b_tests.txt", "w") as f:
    f.write(f"Spearman rho (convergent sites, rate vs distance to boundary) = {rho:.3f}, p = {p:.4f}, n = {len(conv)}\n")
    for g, pv in mw.items():
        f.write(f"Mann-Whitney one-sided (rate {g} > interior): p = {pv:.4g}\n")
print(open(OUT / "t9b_tests.txt").read())

# Figure: rates by setting
fig, ax = plt.subplots(figsize=(7.5, 4.2))
data = [site.loc[site.setting == g, "rate"].clip(-1.5, 4).values for g in order]
parts = ax.violinplot(data, showmedians=True, showextrema=False)
for b in parts["bodies"]: b.set_alpha(0.35)
for i, v in enumerate(data):
    ax.scatter(np.full(len(v), i + 1) + rng.uniform(-0.08, 0.08, len(v)), v, s=6, c="k", alpha=0.4)
ax.axhline(0, c="k", lw=0.7)
ax.set_xticks(range(1, len(order) + 1), [o.replace(" (>300 km)", "\n(>300 km)").replace(" / ", " /\n") for o in order], fontsize=8)
ax.set_ylabel("Long-term vertical rate since MIS 5e (mm/yr)\n> 0 net-creative, < 0 net-destructive")
ax.spines[["top", "right"]].set_visible(False)
plt.tight_layout(); plt.savefig(OUT / "fig5a_longterm_rates_by_setting.png", dpi=300); plt.close()

# Map
fig, ax = plt.subplots(figsize=(10, 4.8))
cols = {"sub": "#d1495b", "ccb": "#edae49", "tf": "#00798c", "div": "#7b3294"}   # as tbet_h1/tbet_common.COLORS
for k in GROUPS:
    ax.scatter(bp[k][:, 1], bp[k][:, 0], s=0.2, c=cols[k], rasterized=True, linewidths=0)
sc = ax.scatter(site.lon, site.lat, c=site.rate.clip(-1, 2), cmap="RdBu_r", vmin=-1, vmax=2, s=18, edgecolors="k", linewidths=0.3)
ax.set_xlim(-180, 180); ax.set_ylim(-60, 80); ax.set_xticks([]); ax.set_yticks([])
cb = plt.colorbar(sc, ax=ax, shrink=0.7, pad=0.01); cb.set_label("Vertical rate since MIS 5e (mm/yr)")
plt.tight_layout(); plt.savefig(OUT / "figS3_map_mis5e_rates.png", dpi=300, bbox_inches="tight"); plt.close()
