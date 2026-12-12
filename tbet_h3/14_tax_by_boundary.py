"""Where does the tectonic tax fall?

1. GEM v2023.1 PGA (10% in 50 yr, rock) averaged onto the H1 10' grid.
2. Every NCEI earthquake 1960-2023 with deaths or a dollar loss (any magnitude) is
   spread over the populated cells within 100 km of the epicentre (300 km if none),
   with weights pop(year) / (1 + (d/20 km)^2).
3. Cells are classed by nearest PB2002 boundary type and distance band (H1 classes).

Outputs:
  data/processed/cell_tax.npz           per-cell deaths, damage, person-years, GDP-years, PGA
  data/processed/country_tax.csv        country totals for 16_country_models.py
  output/t7_tax_by_boundary.csv         Table 7
"""
import numpy as np
import pandas as pd
import rasterio
from rasterio.warp import reproject, Resampling
from rasterio.transform import Affine
from sklearn.neighbors import BallTree
from h3_common import (RAW, PROC, OUTD, H1, R_EARTH, GROUP_LABEL, grid, country_grid, PopModel,
                       ncei_events, cpi_us, gdppc_panel)

G = grid()
cid, ID2ISO = country_grid()
PM = PopModel(G, cid, ID2ISO)
n = len(PM.lat)

# ------------------------------------------------------------------ hazard
with rasterio.open(RAW / "gem" / "v2023_1_pga_475_rock_3min.tif") as src:
    a = src.read(1)
    a[(a > 100) | (a < 0)] = np.nan
    pga = np.full((G["H"], G["W"]), np.nan, dtype="float64")
    reproject(a, pga, src_transform=src.transform, src_crs=src.crs, src_nodata=np.nan,
              dst_transform=Affine(*G["transform"][:6]), dst_crs=src.crs, dst_nodata=np.nan,
              resampling=Resampling.average)
np.save(PROC / "pga475_10min.npy", pga)
cell_pga = pga[PM.r, PM.c]
print(f"cells with PGA: {np.isfinite(cell_pga).mean():.1%}")

# ------------------------------------------------------------------ person-years, GDP-years
gdp = gdppc_panel().pivot(index="iso3", columns="year", values="gdppc")
YEARS = range(1960, 2024)
py = np.zeros(n)
gdp_y = np.zeros(n)
for y in YEARS:
    p = PM.pop_at(y)
    py += p
    g = gdp[y].reindex(ID2ISO).values if y in gdp else np.full(len(ID2ISO), np.nan)
    gdp_y += p * np.nan_to_num(g[PM.cid])
print(f"person-years 1960-2023: {py.sum():.3e}")

# ------------------------------------------------------------------ distribute event losses
nc = ncei_events()
nc = nc[(nc.year >= 1960) & (nc.year <= 2023)].dropna(subset=["latitude", "longitude"]).copy()
DEATH_MID = {1: 7, 2: 71, 3: 318, 4: 3162}
d = nc.deathsTotal.where(nc.deathsTotal.notna(), nc.deaths)
o = nc.deathsAmountOrderTotal.where(nc.deathsAmountOrderTotal.notna(), nc.deathsAmountOrder)
nc["deaths_total"] = d.where(d.notna(), o.map(DEATH_MID)).fillna(0)
dm = nc.damageMillionsDollarsTotal.where(nc.damageMillionsDollarsTotal.notna(), nc.damageMillionsDollars)
cpi = cpi_us()
nc["damage_musd2015"] = (dm * cpi[2015] / nc.year.map(cpi)).fillna(0)
nc = nc[(nc.deaths_total > 0) | (nc.damage_musd2015 > 0)].reset_index(drop=True)
print(f"NCEI events 1960-2023 with deaths or $ loss: {len(nc):,}; deaths {nc.deaths_total.sum():,.0f}; "
      f"loss US$2015 {nc.damage_musd2015.sum()/1e3:,.0f} bn")

tree = BallTree(np.radians(np.c_[PM.lat, PM.lon]), metric="haversine")
deaths_c = np.zeros(n)
dmg_c = np.zeros(n)
lost = {"deaths": 0.0, "damage": 0.0}
for _, e in nc.iterrows():
    q = np.radians([[e.latitude, e.longitude]])
    for rad in (100, 300):
        idx, dist = tree.query_radius(q, r=rad / R_EARTH, return_distance=True)
        idx, dist = idx[0], dist[0] * R_EARTH
        if len(idx):
            w = PM.pop_at(int(e.year), idx) / (1 + (dist / 20.0) ** 2)
            if w.sum() > 0:
                break
    else:
        lost["deaths"] += e.deaths_total
        lost["damage"] += e.damage_musd2015
        continue
    w = w / w.sum()
    np.add.at(deaths_c, idx, e.deaths_total * w)
    np.add.at(dmg_c, idx, e.damage_musd2015 * 1e6 * w)
print(f"not placed (no people within 300 km): {lost}")

# ------------------------------------------------------------------ boundary classes (H1 table)
t = pd.read_parquet(H1 / "data" / "processed" / "tbet_table.parquet",
                    columns=["lat", "lon", "d_sub", "d_ccb", "d_tf", "d_div"])
res = G["transform"][0]
rr = np.round((G["transform"][5] - t.lat.values) / res - 0.5).astype(int)
cc = np.round((t.lon.values - G["transform"][2]) / res - 0.5).astype(int)
key = pd.Series(np.arange(len(t)), index=rr * G["W"] + cc)
pos = key.reindex(PM.r * G["W"] + PM.c).values
dcols = ["d_sub", "d_ccb", "d_tf", "d_div"]
D = t[dcols].values
ok = np.isfinite(pos)
dmin = np.full(n, np.nan)
typ = np.full(n, "", dtype=object)
dmin[ok] = D[pos[ok].astype(int)].min(1)
typ[ok] = np.array([c[2:] for c in dcols])[D[pos[ok].astype(int)].argmin(1)]
band = pd.cut(dmin, [0, 50, 100, 200, 500, np.inf], right=False,
              labels=["0-50", "50-100", "100-200", "200-500", ">500"]).astype(str)
typ = np.where(band == ">500", "interior", typ)
print(f"populated cells not in H1 table (lat<-60 / no climate): {(~ok).sum():,}")

np.savez_compressed(PROC / "cell_tax.npz", r=PM.r, c=PM.c, cid=PM.cid, deaths=deaths_c, damage=dmg_c,
                    py=py, gdp_y=gdp_y, pga=cell_pga, pop2020=PM.p20, typ=typ.astype(str),
                    band=band.astype(str), dmin=dmin)

# ------------------------------------------------------------------ Table 7
cells = pd.DataFrame({"type": typ, "band": band, "pop2020": PM.p20, "py": py, "gdp_y": gdp_y,
                      "deaths": deaths_c, "damage": dmg_c, "pga": cell_pga})
cells = cells[cells.type != ""]


def summ(g):
    w = g.pop2020
    v = np.isfinite(g.pga)
    return pd.Series({
        "pop2020_m": w.sum() / 1e6,
        "pop_share_pct": 100 * w.sum() / cells.pop2020.sum(),
        "pga_popweighted_g": np.average(g.pga[v], weights=w[v]) if w[v].sum() > 0 else np.nan,
        "pop_pga_ge_0.2g_pct": 100 * w[v & (g.pga >= 0.2)].sum() / w[v].sum(),
        "deaths_1960_2023": g.deaths.sum(),
        "death_rate_per100k_yr": 1e5 * g.deaths.sum() / g.py.sum(),
        "loss_usd2015_bn": g.damage.sum() / 1e9,
        "loss_pct_gdp": 100 * g.damage.sum() / g.gdp_y.sum(),
    })


order_t = ["sub", "ccb", "tf", "div", "interior"]
by_type = cells.groupby("type").apply(summ).reindex(order_t)
by_type.insert(0, "band", "all <500 km")
by_type.loc["interior", "band"] = ">500 km"
conv = cells[cells.type.isin(["sub", "ccb"])]
by_band = cells[cells.type != "interior"].groupby(["type", "band"]).apply(summ)
by_band = by_band.reset_index().set_index("type")
allrow = summ(cells).to_frame("all").T
allrow.insert(0, "band", "all")
t7 = pd.concat([by_type, by_band, allrow])
t7.insert(0, "setting", [GROUP_LABEL.get(i, i) if i != "all" else "World" for i in t7.index])
bo = {"0-50": 0, "50-100": 1, "100-200": 2, "200-500": 3}
t7.to_csv(OUTD / "t7_tax_by_boundary.csv", index=False, float_format="%.4g")
pd.set_option("display.width", 220)
print(t7.round(3).to_string())

# ------------------------------------------------------------------ country totals
cty = pd.DataFrame({"iso3": ID2ISO[PM.cid], "pop2020": PM.p20, "py": py, "gdp_y": gdp_y,
                    "deaths": deaths_c, "damage": dmg_c, "pga": cell_pga})
cty["pga_w"] = np.nan_to_num(cty.pga) * cty.pop2020
cty["pop_pga"] = np.where(np.isfinite(cty.pga), cty.pop2020, 0)
cty["pop_hi"] = np.where(cty.pga >= 0.2, cty.pop2020, 0)
agg = cty.groupby("iso3")[["pop2020", "py", "gdp_y", "deaths", "damage", "pga_w", "pop_pga", "pop_hi"]].sum()
agg["pga_pw"] = agg.pga_w / agg.pop_pga
agg["share_hi"] = agg.pop_hi / agg.pop2020
agg.drop(columns=["pga_w", "pop_pga", "pop_hi"]).to_csv(PROC / "country_tax.csv")
