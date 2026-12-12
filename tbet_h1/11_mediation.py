"""Section 5.2: how much of the boundary-distance effect is carried by the tectonic benefit B?

M0  H1 model (bands x boundary type + controls), on cells where B is defined
M1  M0 + B (first principal component of the seven benefit proxies)
M2  M0 + all seven standardised benefit components
A   "a path": B regressed on the same bands and controls (is B higher near boundaries?)

Share carried by B = (beta_M0 - beta_Mk) / beta_M0 for each band coefficient.
Confidence intervals come from a 5-degree block bootstrap (1,000 draws), done with
block-wise cross-products so every draw refits all models exactly.
Outputs: outputs/t10_mediation.csv, t10b_a_path.csv, t10c_benefit_coefs.csv,
         fig5_mediation.png
"""
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
import patsy
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from tbet_common import PROC, OUTD, LAB, GROUPS, FORMULA, BANDS, CONTROLS, load_table, add_bands

rng = np.random.default_rng(11)
COMP = ["andosol", "volcano", "gw_recharge", "orographic", "relief", "harbour", "minerals"]
ben = pd.read_parquet(PROC / "benefit.parquet")
COMP = [c for c in COMP if f"z_{c}" in ben.columns]
ZC = [f"z_{c}" for c in COMP]

df = add_bands(load_table("pop2020"))
df = df.merge(ben[["lat", "lon", "B", "B2"] + ZC], on=["lat", "lon"], how="left")
df = df.dropna(subset=["B"]).reset_index(drop=True)
print(f"cells with B: {len(df):,}")

F0 = FORMULA
F1 = FORMULA + " + B"
F2 = FORMULA + " + " + " + ".join(ZC)
keys = [(g, lab, f"C(b_{g}, Treatment(reference='gt500'))[T.{lab}]") for g in GROUPS for lab in LAB[:-1]]

fits = {}
for name, f in [("M0", F0), ("M1", F1), ("M2", F2)]:
    fits[name] = smf.ols(f, df).fit(cov_type="cluster", cov_kwds={"groups": df["block"]})
    print(name, f"R2 = {fits[name].rsquared:.4f}, N = {int(fits[name].nobs):,}")

# ---------------------------------------------------------------- block bootstrap via cross-products
y0, X2 = patsy.dmatrices(F2, df, return_type="dataframe")
cols2 = list(X2.columns)
cols0 = [c for c in cols2 if c not in ZC]
X1 = X2[cols0].copy()
X1["B"] = df.loc[X2.index, "B"].values
cols1 = list(X1.columns)
blk = df.loc[X2.index, "block"].values
ub, inv = np.unique(blk, return_inverse=True)
nb = len(ub)


def blockwise(X):
    Xv, yv = X.values, y0.values[:, 0]
    p = Xv.shape[1]
    XtX = np.zeros((nb, p, p))
    Xty = np.zeros((nb, p))
    order = np.argsort(inv)
    bounds = np.searchsorted(inv[order], np.arange(nb + 1))
    for b in range(nb):
        ix = order[bounds[b]:bounds[b + 1]]
        Xb = Xv[ix]
        XtX[b] = Xb.T @ Xb
        Xty[b] = Xb.T @ yv[ix]
    return XtX, Xty


cp = {"M0": blockwise(X2[cols0]), "M1": blockwise(X1), "M2": blockwise(X2)}
colidx = {"M0": cols0, "M1": cols1, "M2": cols2}
kidx = {m: [colidx[m].index(k) for _, _, k in keys] for m in cp}
NB = 1000
boot = {m: np.full((NB, len(keys)), np.nan) for m in cp}
for r in range(NB):
    w = np.bincount(rng.integers(0, nb, nb), minlength=nb).astype(float)
    for m, (A, b) in cp.items():
        AA = np.tensordot(w, A, axes=1)
        bb = w @ b
        try:
            beta = np.linalg.solve(AA, bb)
        except np.linalg.LinAlgError:
            beta = np.linalg.lstsq(AA, bb, rcond=None)[0]
        boot[m][r] = beta[kidx[m]]

rows = []
for j, (g, lab, k) in enumerate(keys):
    b0 = fits["M0"].params[k]
    rec = {"boundary": GROUPS[g], "band_km": lab.replace("_", "-"), "beta_M0": b0,
           "pct_M0": 100 * (np.exp(b0) - 1), "p_M0": fits["M0"].pvalues[k]}
    for m in ["M1", "M2"]:
        bm = fits[m].params[k]
        share = (b0 - bm) / b0
        sb = (boot["M0"][:, j] - boot[m][:, j]) / boot["M0"][:, j]
        dd = boot["M0"][:, j] - boot[m][:, j]
        rec.update({f"beta_{m}": bm, f"pct_{m}": 100 * (np.exp(bm) - 1), f"p_{m}": fits[m].pvalues[k],
                    f"share_{m}": share,
                    f"share_{m}_lo": np.nanpercentile(sb, 2.5), f"share_{m}_hi": np.nanpercentile(sb, 97.5),
                    f"diff_{m}_lo": np.nanpercentile(dd, 2.5), f"diff_{m}_hi": np.nanpercentile(dd, 97.5)})
    rows.append(rec)
med = pd.DataFrame(rows)
med.to_csv(OUTD / "t10_mediation.csv", index=False, float_format="%.4g")
pd.set_option("display.width", 250)
print(med[["boundary", "band_km", "pct_M0", "pct_M1", "share_M1", "share_M1_lo", "share_M1_hi",
           "pct_M2", "share_M2", "share_M2_lo", "share_M2_hi"]].round(3).to_string())

# ---------------------------------------------------------------- b and a paths
bc = []
for m, terms in [("M1", ["B"]), ("M2", ZC)]:
    for t_ in terms:
        bc.append({"model": m, "term": t_, "coef": fits[m].params[t_], "se": fits[m].bse[t_],
                   "p": fits[m].pvalues[t_]})
bc = pd.DataFrame(bc)
bc.to_csv(OUTD / "t10c_benefit_coefs.csv", index=False, float_format="%.4g")
print(bc.round(3).to_string())

a_rows = []
for dv in ["B"] + ZC:
    ma = smf.ols(f"{dv} ~ {BANDS} + {CONTROLS}", df).fit(cov_type="cluster", cov_kwds={"groups": df["block"]})
    for g, lab, k in keys:
        a_rows.append({"outcome": dv, "boundary": GROUPS[g], "band_km": lab.replace("_", "-"),
                       "coef_sd": ma.params[k], "lo95": ma.conf_int().loc[k, 0], "hi95": ma.conf_int().loc[k, 1],
                       "p": ma.pvalues[k]})
apath = pd.DataFrame(a_rows)
apath.to_csv(OUTD / "t10b_a_path.csv", index=False, float_format="%.4g")
print(apath[apath.outcome == "B"].round(3).to_string())

# ---------------------------------------------------------------- figure
fig, ax = plt.subplots(1, 4, figsize=(13, 3.6), sharey=True)
x = np.arange(4)
for i, (g, name) in enumerate(GROUPS.items()):
    d = med[med.boundary == name]
    for m, col, off, lab in [("M0", "0.35", -0.15, "H1 model"), ("M1", "#d95f02", 0, "+ B (PC1)"),
                             ("M2", "#1b9e77", 0.15, "+ 7 components")]:
        ax[i].plot(x + off, d[f"pct_{m}"], "o", color=col, label=lab, ms=5)
    ax[i].axhline(0, color="k", lw=0.6)
    ax[i].set_xticks(x, ["0–50", "50–100", "100–200", "200–500"], fontsize=8)
    ax[i].set_title(name, fontsize=10)
    ax[i].spines[["top", "right"]].set_visible(False)
ax[0].set_ylabel("Difference in population density (%)\nvs. > 500 km")
ax[0].legend(frameon=False, fontsize=8)
fig.supxlabel("Distance band (km)", fontsize=9)
fig.tight_layout()
fig.savefig(OUTD / "fig5_mediation.png", dpi=300, bbox_inches="tight")
with open(OUTD / "h1_mediation_summary.txt", "w") as f:
    for m in fits:
        f.write(f"{m}: R2 {fits[m].rsquared:.4f}, N {int(fits[m].nobs)}\n")
