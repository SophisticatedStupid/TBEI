"""Robustness to the boundary model: refit H1 after removing (A) boundaries of the weakly
constrained Amur and Yangtze plates and (B) every step inside a PB2002 orogen ('*' steps,
where Bird flags the plate-boundary geometry as least reliable)."""
import re
import numpy as np, pandas as pd, statsmodels.formula.api as smf
from sklearn.neighbors import BallTree
from tbet_common import RAW, OUTD, R_EARTH, LAB, GROUPS, FORMULA, load_table, add_bands

GROUP = {"SUB": "sub", "OCB": "sub", "CCB": "ccb", "OTF": "tf", "CTF": "tf", "OSR": "div", "CRB": "div"}
steps = []
for line in open(RAW / "PB2002_steps.dat.txt"):
    p = line.split()
    lon1, lat1, lon2, lat2 = map(float, p[2:6])
    cls = p[-1].lstrip(":")
    steps.append({"pair": p[1].lstrip(":"), "lon1": lon1, "lat1": lat1, "lon2": lon2, "lat2": lat2,
                  "cls": cls.rstrip("*"), "orogen": cls.endswith("*")})
steps = pd.DataFrame(steps)


def densify(s):
    out = {k: [] for k in GROUPS}
    for r in s.itertuples():
        lo2 = r.lon2 + (-360 if r.lon2 - r.lon1 > 180 else 360 if r.lon1 - r.lon2 > 180 else 0)
        n = 30
        la = np.linspace(r.lat1, r.lat2, n); lo = (np.linspace(r.lon1, lo2, n) + 180) % 360 - 180
        out[GROUP[r.cls]].append(np.c_[la, lo])
    return {k: np.vstack(v) for k, v in out.items()}


df = load_table("pop2020")
q = np.radians(df[["lat", "lon"]].values)
sets = {
    "A_no_Amur_Yangtze": steps[~steps.pair.str.contains(r"\bAM\b|\bYA\b|AM-|-AM|YA-|-YA", regex=True)],
    "B_no_orogen_steps": steps[~steps.orogen],
}
rows = []
for name, s in sets.items():
    pts = densify(s)
    print(name, "steps kept:", len(s), "of", len(steps), {k: len(v) for k, v in pts.items()}, flush=True)
    d = add_bands(df.copy(), {g: BallTree(np.radians(pts[g]), metric="haversine").query(q)[0][:, 0] * R_EARTH
                              for g in GROUPS})
    m = smf.ols(FORMULA, data=d).fit(cov_type="cluster", cov_kwds={"groups": d["block"]})
    ci = m.conf_int()
    for g, gname in GROUPS.items():
        for lab in LAB[:-1]:
            k = f"C(b_{g}, Treatment(reference='gt500'))[T.{lab}]"
            rows.append({"boundary_set": name, "boundary": gname, "band_km": lab.replace("_", "-"),
                         "n_cells": int((d[f"b_{g}"] == lab).sum()), "pct_diff": 100 * (np.exp(m.params[k]) - 1),
                         "pct_lo": 100 * (np.exp(ci.loc[k, 0]) - 1), "pct_hi": 100 * (np.exp(ci.loc[k, 1]) - 1),
                         "p": m.pvalues[k]})
out = pd.DataFrame(rows); out.to_csv(OUTD / "t8_alt_boundary_sets.csv", index=False)
print(out.round(3).to_string())
