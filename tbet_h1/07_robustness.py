"""Robustness: leave-one-continent-out refits and an alternative 'any convergent' specification."""
import numpy as np, pandas as pd, statsmodels.formula.api as smf
from tbet_common import OUTD, LAB, GROUPS, FORMULA, CONTROLS, BINS, load_table, add_bands

df = add_bands(load_table("pop2020"))
rows = []
for cont in ["(none)"] + sorted(c for c in df.continent.unique() if c not in ("Antarctica", "Seven seas (open ocean)")):
    d = df if cont == "(none)" else df[df.continent != cont]
    m = smf.ols(FORMULA, data=d).fit(cov_type="cluster", cov_kwds={"groups": d["block"]})
    for g, name in GROUPS.items():
        for lab in LAB[:2]:
            k = f"C(b_{g}, Treatment(reference='gt500'))[T.{lab}]"
            rows.append({"dropped": cont, "boundary": name, "band_km": lab.replace("_", "-"),
                         "pct_diff": 100 * (np.exp(m.params[k]) - 1), "p": m.pvalues[k], "N": int(m.nobs)})
    print("done", cont, flush=True)
loco = pd.DataFrame(rows); loco.to_csv(OUTD / "t6_leave_one_continent_out.csv", index=False)
print(loco.pivot_table(index=["boundary", "band_km"], columns="dropped", values="pct_diff").round(0).to_string())

# Alternative specification: merge subduction + collision into one convergent class
df["d_conv"] = df[["d_sub", "d_ccb"]].min(axis=1)
df["b_conv"] = pd.cut(df.d_conv, BINS, labels=LAB, right=False).astype(str)
f2 = ("y ~ C(b_conv, Treatment(reference='gt500')) + C(b_tf, Treatment(reference='gt500'))"
      " + C(b_div, Treatment(reference='gt500')) + " + CONTROLS)
m2 = smf.ols(f2, data=df).fit(cov_type="cluster", cov_kwds={"groups": df["block"]})
ci = m2.conf_int(); out = []
for lab in LAB[:-1]:
    k = f"C(b_conv, Treatment(reference='gt500'))[T.{lab}]"
    out.append({"boundary": "Any convergent", "band_km": lab.replace("_", "-"), "pct_diff": 100 * (np.exp(m2.params[k]) - 1),
                "pct_lo": 100 * (np.exp(ci.loc[k, 0]) - 1), "pct_hi": 100 * (np.exp(ci.loc[k, 1]) - 1), "p": m2.pvalues[k]})
out = pd.DataFrame(out); out.to_csv(OUTD / "t7_any_convergent.csv", index=False)
print(out.round(3).to_string())
