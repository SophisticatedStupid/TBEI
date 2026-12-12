"""Placebo test: rotate the whole boundary network randomly on the sphere and refit the model.
p = share of rotated networks giving a band coefficient at least as large as the real one."""
import argparse
import numpy as np, pandas as pd, statsmodels.formula.api as smf
from scipy.spatial.transform import Rotation
from sklearn.neighbors import BallTree
from tbet_common import PROC, OUTD, R_EARTH, GROUPS, LAB, FORMULA, load_table, add_bands

ap = argparse.ArgumentParser(); ap.add_argument("--n", type=int, default=200); a = ap.parse_args()
df = load_table("pop2020").sample(100_000, random_state=42).reset_index(drop=True)
_npz = np.load(PROC / "boundary_points.npz"); pts = {k: _npz[k] for k in _npz.files}; _npz.close()
q = np.radians(df[["lat", "lon"]].values)
TARGETS = {(g, lab): f"C(b_{g}, Treatment(reference='gt500'))[T.{lab}]" for g in GROUPS for lab in LAB[:-1]}


def to_xyz(ll):
    la, lo = np.radians(ll[:, 0]), np.radians(ll[:, 1])
    return np.c_[np.cos(la) * np.cos(lo), np.cos(la) * np.sin(lo), np.sin(la)]


def to_ll(xyz):
    return np.c_[np.degrees(np.arcsin(np.clip(xyz[:, 2], -1, 1))), np.degrees(np.arctan2(xyz[:, 1], xyz[:, 0]))]


def dist(ll):
    return BallTree(np.radians(ll), metric="haversine").query(q)[0][:, 0] * R_EARTH


def coefs(dists):
    tmp = add_bands(df.copy(), dists)
    p = smf.ols(FORMULA, tmp).fit().params
    return {f"{g}|{lab}": p.get(t, np.nan) for (g, lab), t in TARGETS.items()}


real = coefs({g: dist(pts[g]) for g in GROUPS})
null = []
for k in range(a.n):
    rot = Rotation.random(random_state=k)
    null.append(coefs({g: dist(to_ll(rot.apply(to_xyz(pts[g])))) for g in GROUPS}))
    if k % 20 == 0: print(k, flush=True)
null = pd.DataFrame(null); null.to_csv(OUTD / "placebo_null.csv", index=False)
rows = []
for key in real:
    g, lab = key.split("|")
    v = null[key].dropna().values
    p = (np.sum(v >= real[key]) + 1) / (len(v) + 1)
    rows.append({"boundary": GROUPS[g], "band_km": lab.replace("_", "-"), "real_coef": real[key],
                 "placebo_mean": v.mean(), "placebo_sd": v.std(), "placebo_p95": np.quantile(v, 0.95),
                 "n": len(v), "p_one_sided": p})
out = pd.DataFrame(rows); out.to_csv(OUTD / "t5_placebo.csv", index=False)
print(out.round(4).to_string())
