"""Which benefit components carry the collision and rift effects? Each component is added
alone to the H1 model, and the share of each positive band coefficient it absorbs is reported
(point estimates; the joint model with bootstrap CIs is in 11_mediation.py)."""
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from tbet_common import PROC, OUTD, GROUPS, FORMULA, load_table, add_bands

ben = pd.read_parquet(PROC / "benefit.parquet")
ZC = [c for c in ben.columns if c.startswith("z_")]
df = add_bands(load_table("pop2020")).merge(ben[["lat", "lon", "B"] + ZC], on=["lat", "lon"], how="left")
df = df.dropna(subset=["B"]).reset_index(drop=True)
keys = {(g, lab): f"C(b_{g}, Treatment(reference='gt500'))[T.{lab}]"
        for g in ["ccb", "div"] for lab in ["0_50", "50_100", "100_200"]}
base = smf.ols(FORMULA, df).fit()
rows = []
for z in ZC:
    m = smf.ols(f"{FORMULA} + {z}", df).fit(cov_type="cluster", cov_kwds={"groups": df["block"]})
    r = {"component": z[2:], "coef_density": m.params[z], "p": m.pvalues[z]}
    for (g, lab), k in keys.items():
        r[f"share_{g}_{lab}"] = (base.params[k] - m.params[k]) / base.params[k]
    rows.append(r)
    print(r)
out = pd.DataFrame(rows)
out.to_csv(OUTD / "t10d_component_shares.csv", index=False, float_format="%.4g")
print(out.round(3).to_string())
