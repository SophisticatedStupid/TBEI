"""Section 5.2: H1 settlement model. OLS of log population density on distance bands to each
boundary type plus controls; SEs clustered on 5-degree blocks; Moran's I of residuals."""
import argparse
import numpy as np, pandas as pd, statsmodels.formula.api as smf, matplotlib.pyplot as plt
from libpysal.weights import KNN
from esda.moran import Moran
from tbet_common import OUTD, LAB, GROUPS, FORMULA, CONTROLS, load_table, add_bands

ap = argparse.ArgumentParser()
ap.add_argument("--pop", default="pop2020")                     # robustness: --pop pop1975
ap.add_argument("--drop-top", type=float, default=0.0)          # robustness: --drop-top 0.001
ap.add_argument("--no-controls", action="store_true")           # unadjusted comparison
a = ap.parse_args()

df = add_bands(load_table(a.pop))
if a.drop_top > 0:
    df = df[df.y < df.y.quantile(1 - a.drop_top)]
formula = FORMULA if not a.no_controls else FORMULA.split(" + bio1")[0] + " + C(continent)"
m = smf.ols(formula, data=df).fit(cov_type="cluster", cov_kwds={"groups": df["block"]})

out, ci = [], m.conf_int()
for g, name in GROUPS.items():
    for lab in LAB[:-1]:
        k = f"C(b_{g}, Treatment(reference='gt500'))[T.{lab}]"
        b, lo, hi = m.params[k], *ci.loc[k]
        out.append({"boundary": name, "band_km": lab.replace("_", "-"), "n_cells": int((df[f"b_{g}"] == lab).sum()),
                    "coef": b, "se": m.bse[k], "pct_diff": 100 * (np.exp(b) - 1), "pct_lo": 100 * (np.exp(lo) - 1),
                    "pct_hi": 100 * (np.exp(hi) - 1), "p": m.pvalues[k]})
res = pd.DataFrame(out)
tag = f"{a.pop}" + (f"_drop{a.drop_top}" if a.drop_top else "") + ("_nocontrols" if a.no_controls else "")
res.to_csv(OUTD / f"t2_h1_ols_{tag}.csv", index=False)
print(res.round(3).to_string())
print(f"R2 = {m.rsquared:.3f}, adj R2 = {m.rsquared_adj:.3f}, N = {int(m.nobs)}, clusters = {df.block.nunique()}")

s = df.assign(resid=m.resid).sample(50000, random_state=1)
wk = KNN.from_array(np.c_[s.lon, s.lat], k=8); wk.transform = "r"
mi = Moran(s.resid.values, wk, permutations=99)
print(f"Moran's I of residuals (50k sample, k=8): {mi.I:.3f} (p_sim = {mi.p_sim:.3f})")
with open(OUTD / f"h1_model_summary_{tag}.txt", "w", encoding="utf-8") as f:
    f.write(m.summary().as_text())
    f.write(f"\n\nMoran's I of residuals (50k sample, KNN k=8, row-standardised): {mi.I:.4f}, p_sim={mi.p_sim:.3f}\n")

fig, ax = plt.subplots(figsize=(6.5, 4.2)); x = np.arange(4)
for i, (name, grp) in enumerate(res.groupby("boundary", sort=False)):
    ax.errorbar(x + (i - 1.5) * 0.1, grp.pct_diff, yerr=[grp.pct_diff - grp.pct_lo, grp.pct_hi - grp.pct_diff],
                fmt="o-", capsize=3, label=name)
ax.axhline(0, c="k", lw=0.6); ax.set_xticks(x, ["0–50", "50–100", "100–200", "200–500"])
ax.set_xlabel("Distance band (km); reference > 500 km")
ax.set_ylabel("Difference in population density (%)")
ax.legend(frameon=False, fontsize=8); ax.spines[["top", "right"]].set_visible(False)
plt.tight_layout(); plt.savefig(OUTD / f"fig3_h1_coefficients_{tag}.png", dpi=300)
