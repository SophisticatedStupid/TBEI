"""Section 5.2, inference checks requested in review.

1. Country fixed effects: the H1 model with country instead of continent fixed effects (within-country estimator,
   SEs clustered on 5-degree blocks), so each band effect compares cells inside the same country.
2. Larger clusters: the main model with SEs clustered on 10- and 20-degree blocks (Bester, Conley & Hansen 2011:
   large clusters give valid inference under spatial dependence).
3. One placebo test per boundary type instead of one per band: the mean of the 0-50, 50-100 and 100-200 km
   coefficients, against the same statistic for the 200 rotated networks; two-sided p, Holm across the four types.
4. Diffuse deformation: PB2002 orogens (Bird 2003) are zones up to ~1,000 km wide where deformation is distributed
   and the boundary line is least meaningful. Density inside versus outside them, with the H1 controls.

Inputs: data/processed/tbet_table.parquet, outputs/placebo_null.csv, outputs/t5_placebo.csv,
        data/raw/PB2002_orogens.dig.txt, ../tbet_h3/data/processed/country_grid.npz
Outputs: outputs/t11_country_fe.csv, t11b_cluster_size.csv, t11c_joint_placebo.csv, t11d_orogen.csv, log_12.txt
"""
import numpy as np
import pandas as pd
import patsy
import statsmodels.formula.api as smf
from scipy import stats
from shapely.geometry import Polygon
import geopandas as gpd
from tbet_common import ROOT, RAW, OUTD, LAB, GROUPS, FORMULA, CONTROLS, BANDS, load_table, add_bands

LOG = []


def log(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True)
    LOG.append(s)


def keys():
    return [(g, lab, f"C(b_{g}, Treatment(reference='gt500'))[T.{lab}]") for g in GROUPS for lab in LAB[:-1]]


df = add_bands(load_table("pop2020"))

# ---------------------------------------------------------------- country of each cell
z = np.load(ROOT.parent / "tbet_h3" / "data" / "processed" / "country_grid.npz")
cid, codes = z["cid"], np.array(["---"] + list(z["codes"]))
r = np.floor((90 - df.lat.values) * 6).astype(int)
c = np.floor((df.lon.values + 180) * 6).astype(int)
df["iso3"] = codes[cid[r, c]]
log(f"cells {len(df):,}; countries {df.iso3.nunique()}")

# ---------------------------------------------------------------- 1. country fixed effects (within estimator)
rhs = BANDS + " + " + CONTROLS.replace(" + C(continent)", "")
y, X = patsy.dmatrices(f"y ~ {rhs}", df, return_type="dataframe")
X = X.drop(columns="Intercept")
grp = df.loc[X.index, "iso3"].values
Xd = X - X.groupby(grp).transform("mean")
yd = y.iloc[:, 0] - y.iloc[:, 0].groupby(grp).transform("mean")
keep = Xd.columns[Xd.abs().max() > 1e-12]                      # drop columns with no within-country variation
Xd = Xd[keep]
XtX_inv = np.linalg.inv(Xd.values.T @ Xd.values)
beta = XtX_inv @ Xd.values.T @ yd.values
e = yd.values - Xd.values @ beta
blk = df.loc[X.index, "block"].values
ub, inv = np.unique(blk, return_inverse=True)
S = np.zeros((len(ub), Xd.shape[1]))
np.add.at(S, inv, Xd.values * e[:, None])
G, N, K = len(ub), len(e), Xd.shape[1] + df.iso3.nunique()
adj = G / (G - 1) * (N - 1) / (N - K)
V = adj * XtX_inv @ (S.T @ S) @ XtX_inv
se = pd.Series(np.sqrt(np.diag(V)), index=Xd.columns)
b = pd.Series(beta, index=Xd.columns)
r2w = 1 - (e @ e) / (yd.values @ yd.values)
rows = []
for g, lab, k in keys():
    if k not in b:
        continue
    lo, hi = b[k] - 1.96 * se[k], b[k] + 1.96 * se[k]
    rows.append({"boundary": GROUPS[g], "band_km": lab.replace("_", "-"), "coef": b[k], "se": se[k],
                 "pct_diff": 100 * (np.exp(b[k]) - 1), "pct_lo": 100 * (np.exp(lo) - 1), "pct_hi": 100 * (np.exp(hi) - 1),
                 "p": 2 * stats.norm.sf(abs(b[k] / se[k]))})
cfe = pd.DataFrame(rows)
cfe.to_csv(OUTD / "t11_country_fe.csv", index=False, float_format="%.4g")
log(f"country FE: within R2 {r2w:.3f}, clusters {G}")
log(cfe.round(3).to_string())

# ---------------------------------------------------------------- 2. larger clusters
rows = []
for deg in (5, 10, 20):
    df[f"blk{deg}"] = (np.floor((df.lat + 90) / deg) * (360 // deg) + np.floor((df.lon + 180) / deg)).astype(int)
    m = smf.ols(FORMULA, df).fit(cov_type="cluster", cov_kwds={"groups": df[f"blk{deg}"]})
    for g, lab, k in keys():
        lo, hi = m.conf_int().loc[k]
        rows.append({"cluster_deg": deg, "n_clusters": df[f"blk{deg}"].nunique(), "boundary": GROUPS[g],
                     "band_km": lab.replace("_", "-"), "pct_diff": 100 * (np.exp(m.params[k]) - 1),
                     "pct_lo": 100 * (np.exp(lo) - 1), "pct_hi": 100 * (np.exp(hi) - 1), "p": m.pvalues[k]})
    log(f"clusters {deg} deg: {df[f'blk{deg}'].nunique()}")
cl = pd.DataFrame(rows)
cl.to_csv(OUTD / "t11b_cluster_size.csv", index=False, float_format="%.4g")
log(cl.pivot_table(index=["boundary", "band_km"], columns="cluster_deg", values="p", sort=False).round(3).to_string())

# ---------------------------------------------------------------- 3. one placebo test per boundary type
null = pd.read_csv(OUTD / "placebo_null.csv")
real = pd.read_csv(OUTD / "t5_placebo.csv")
gkey = {v: k for k, v in GROUPS.items()}
rows = []
for g, name in GROUPS.items():
    cols = [f"{g}|{lab}" for lab in LAB[:3]]
    nv = null[cols].mean(axis=1).dropna().values
    rv = real[(real.boundary == name) & real.band_km.isin(["0-50", "50-100", "100-200"])].real_coef.mean()
    p_up = (np.sum(nv >= rv) + 1) / (len(nv) + 1)
    p_lo = (np.sum(nv <= rv) + 1) / (len(nv) + 1)
    rows.append({"boundary": name, "real_mean_coef_0_200": rv, "pct_diff": 100 * (np.exp(rv) - 1),
                 "placebo_mean": nv.mean(), "placebo_sd": nv.std(), "n": len(nv),
                 "p_two_sided": min(1.0, 2 * min(p_up, p_lo))})
jp = pd.DataFrame(rows).sort_values("p_two_sided")
m_ = len(jp)
jp["p_holm"] = np.maximum.accumulate([min(1, p * (m_ - i)) for i, p in enumerate(jp.p_two_sided)])
jp = jp.sort_index()
jp.to_csv(OUTD / "t11c_joint_placebo.csv", index=False, float_format="%.4g")
log(jp.round(3).to_string())

# ---------------------------------------------------------------- 4. diffuse deformation: Bird's orogens
polys, names, cur, name = [], [], [], None
for line in open(RAW / "PB2002_orogens.dig.txt"):
    if line.startswith("***"):
        if len(cur) > 3:
            polys.append(Polygon(cur)); names.append(name)
        cur = []
    elif line.strip().startswith(("+", "-")):
        lon, lat = map(float, line.strip().split(","))
        cur.append((lon, lat))
    else:
        name = line[:27].strip()
og = gpd.GeoDataFrame({"orogen": names}, geometry=polys, crs=4326)
og["geometry"] = og.geometry.buffer(0)
pts = gpd.GeoDataFrame(df[["lat", "lon"]], geometry=gpd.points_from_xy(df.lon, df.lat), crs=4326)
hit = gpd.sjoin(pts, og, predicate="within", how="left")
hit = hit[~hit.index.duplicated()]
df["in_orogen"] = hit.orogen.notna().astype(int).values
df["orogen"] = hit.orogen.fillna("none").values
log(f"orogens: {len(og)}; model cells inside: {df.in_orogen.sum():,} ({100 * df.in_orogen.mean():.1f}%); "
    f"population inside: {df.loc[df.in_orogen == 1, 'pop2020'].sum() / 1e6:,.0f} M")
rows = []
for label, f in [("controls + continent FE", f"y ~ in_orogen + {CONTROLS}"),
                 ("controls + continent FE + boundary bands", f"y ~ in_orogen + {FORMULA.split('~')[1]}")]:
    m = smf.ols(f, df).fit(cov_type="cluster", cov_kwds={"groups": df["blk10"]})
    lo, hi = m.conf_int().loc["in_orogen"]
    rows.append({"model": label, "pct_diff": 100 * (np.exp(m.params["in_orogen"]) - 1),
                 "pct_lo": 100 * (np.exp(lo) - 1), "pct_hi": 100 * (np.exp(hi) - 1), "p": m.pvalues["in_orogen"],
                 "clusters": "10-degree blocks"})
by = df[df.in_orogen == 1].groupby("orogen").pop2020.sum().sort_values(ascending=False) / 1e6
og_t = pd.DataFrame(rows)
og_t.to_csv(OUTD / "t11d_orogen.csv", index=False, float_format="%.4g")
log(og_t.round(3).to_string())
log("population by orogen (M):", by.round(0).to_dict())
(OUTD / "log_12.txt").write_text("\n".join(LOG) + "\n", encoding="utf-8")
