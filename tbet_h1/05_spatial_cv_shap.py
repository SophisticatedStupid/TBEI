"""Non-linear check: LightGBM with spatial-block cross-validation and SHAP dependence on distance."""
import numpy as np, pandas as pd, lightgbm as lgb, shap, matplotlib.pyplot as plt
from sklearn.model_selection import GroupKFold
from sklearn.metrics import r2_score
from tbet_common import OUTD, GROUPS, load_table

df = load_table("pop2020"); df["continent"] = df.continent.astype("category")
FEATS = ["d_sub", "d_ccb", "d_tf", "d_div", "bio1", "bio12", "elev", "rugged",
         "d_coast", "d_river", "abs_lat", "continent"]
X, y = df[FEATS], df.y
P = dict(n_estimators=600, learning_rate=0.05, num_leaves=63, min_child_samples=50,
         subsample=0.8, subsample_freq=1, colsample_bytree=0.8, verbose=-1, n_jobs=-1)

res = {}
for label, feats in {"full": FEATS, "no_boundaries": [f for f in FEATS if f not in ("d_sub", "d_ccb", "d_tf", "d_div")]}.items():
    sc = []
    for tr, te in GroupKFold(5).split(X, y, df.block):
        mdl = lgb.LGBMRegressor(**P).fit(X.iloc[tr][feats], y.iloc[tr])
        sc.append(r2_score(y.iloc[te], mdl.predict(X.iloc[te][feats])))
    res[label] = sc
    print(f"Spatial-block CV R2 [{label}]:", np.round(sc, 3), "mean =", round(np.mean(sc), 3))
pd.DataFrame(res).to_csv(OUTD / "t3_spatial_cv_r2.csv", index_label="fold")

mdl = lgb.LGBMRegressor(**P).fit(X, y)
Xs = X.sample(20000, random_state=0)
sv = shap.TreeExplainer(mdl).shap_values(Xs)
imp = pd.Series(np.abs(sv).mean(0), index=FEATS).sort_values(ascending=False)
imp.to_csv(OUTD / "t4_mean_abs_shap.csv", header=["mean_abs_shap"])
print(imp.round(3))

fig, axes = plt.subplots(1, 4, figsize=(16, 4), sharey=True)
for ax, (g, name) in zip(axes, GROUPS.items()):
    f = f"d_{g}"; msk = (Xs[f] < 1000).values
    xv, yv = Xs[f].values[msk], sv[msk, FEATS.index(f)]
    ax.scatter(xv, yv, s=2, alpha=0.25, c="#30638e", rasterized=True)
    e = np.arange(0, 1050, 50); b = np.digitize(xv, e)
    ax.plot(e[:-1] + 25, [np.median(yv[b == i]) if (b == i).sum() > 20 else np.nan for i in range(1, len(e))],
            c="#d1495b", lw=2)
    ax.axhline(0, c="k", lw=0.5); ax.set_title(name); ax.set_xlabel("Distance (km)")
axes[0].set_ylabel("SHAP value (log density)"); plt.tight_layout()
plt.savefig(OUTD / "fig4_shap_distance.png", dpi=300); plt.close()
plt.figure(); shap.summary_plot(sv, Xs, show=False)
plt.savefig(OUTD / "figS1_shap_summary.png", dpi=300, bbox_inches="tight")
