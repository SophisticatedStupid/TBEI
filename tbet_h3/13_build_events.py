"""Build the event table for H3.

Universe: every USGS ComCat earthquake with M >= 6.0, 1960-2023 (8,777 events of type "earthquake").
Outcomes come from the NOAA NCEI Significant Earthquake Database, matched by
time and distance. NCEI lists every event with >= 1 death or >= ~$1M damage,
so an M >= 6 event with no NCEI match is taken to have 0 deaths.

For each event we compute:
  - population within 0-25, 25-50, 50-100 and 100-200 km of the epicentre in the
    event year (GHSL 1975 and 2020 interpolated log-linearly cell by cell, and
    scaled by World Bank national population outside 1975-2020)
  - the "affected country" (most people within 100 km, else 200 km, else nearest land)
  - GDP per capita (constant 2015 USD) and WGI government effectiveness of that
    country in the year before the event
  - nearest PB2002 boundary type and distance
"""
import numpy as np
import pandas as pd
import geopandas as gpd
import rasterio.features
from rasterio.transform import Affine
from scipy.ndimage import distance_transform_edt
from sklearn.neighbors import BallTree
from h3_common import (RAW, PROC, H1, R_EARTH, NE_FIX, grid, boundary_points, wb_series,
                       gdppc_panel, cpi_us, ncei_events, haversine_km, PopModel, wgi_ge)

G = grid()
H, W = G["H"], G["W"]

# ---------------------------------------------------------------- country raster
ne = gpd.read_file(H1 / "data" / "raw" / "ne_10m_admin_0_countries.shp")
ne["iso3"] = ne.ISO_A3_EH.where(ne.ISO_A3_EH != "-99", ne.ADM0_A3).replace(NE_FIX)
codes = sorted(ne.iso3.unique())
code_id = {c: i + 1 for i, c in enumerate(codes)}
cid = rasterio.features.rasterize(((geom, code_id[c]) for geom, c in zip(ne.geometry, ne.iso3)),
                                  out_shape=(H, W), transform=Affine(*G["transform"][:6]),
                                  fill=0, dtype="int32", all_touched=False)
# populated or land cells whose centre falls in the sea: take the nearest country
_, (ii, jj) = distance_transform_edt(cid == 0, return_indices=True)
cid_filled = cid[ii, jj]
np.savez_compressed(PROC / "country_grid.npz", cid=cid_filled, codes=np.array(codes))
ID2ISO = np.array(["---"] + codes)

# ---------------------------------------------------------------- populated cells
PM = PopModel(G, cid_filled, ID2ISO)
cell_lat, cell_lon, cell_cid = PM.lat, PM.lon, PM.cid
print(f"populated cells: {len(cell_lat):,}")
tree = BallTree(np.radians(np.c_[cell_lat, cell_lon]), metric="haversine")


def pop_at(idx, year):
    return PM.pop_at(year, idx)


# ---------------------------------------------------------------- ComCat universe
cc = pd.read_csv(RAW / "comcat_m6_1960_2023.csv")
cc = cc[cc.type == "earthquake"].copy()
cc["t"] = pd.to_datetime(cc.time, utc=True).dt.tz_localize(None)
cc["year"] = cc.t.dt.year
cc = cc.reset_index(drop=True)
print(f"ComCat M>=6 1960-2023: {len(cc):,}")

BANDS = [(0, 25), (25, 50), (50, 100), (100, 200)]
rows = []
q_idx, q_dist = tree.query_radius(np.radians(cc[["latitude", "longitude"]].values),
                                  r=200 / R_EARTH, return_distance=True)
land_r, land_c = np.nonzero(G["land"])
land_tree = BallTree(np.radians(np.c_[G["lat"][land_r], G["lon"][land_c]]), metric="haversine")
nl_d, nl_i = land_tree.query(np.radians(cc[["latitude", "longitude"]].values), k=1)
for k, ev in cc.iterrows():
    idx, d = q_idx[k], q_dist[k] * R_EARTH
    rec = {}
    if len(idx):
        p = pop_at(idx, ev.year)
        for lo, hi in BANDS:
            rec[f"pop_{lo}_{hi}"] = p[(d >= lo) & (d < hi)].sum()
        for rad in (100, 200):
            m = d < rad
            if p[m].sum() > 0:
                s = pd.Series(p[m]).groupby(cell_cid[idx][m]).sum()
                rec["cid"] = int(s.idxmax())
                rec["country_share"] = s.max() / s.sum()
                rec["country_rule"] = f"max pop within {rad} km"
                break
    else:
        for lo, hi in BANDS:
            rec[f"pop_{lo}_{hi}"] = 0.0
    if "cid" not in rec:
        rec["cid"] = int(cid_filled[land_r[nl_i[k, 0]], land_c[nl_i[k, 0]]])
        rec["country_share"] = np.nan
        rec["country_rule"] = "nearest land"
    rec["d_land_km"] = nl_d[k, 0] * R_EARTH
    rows.append(rec)
ev = pd.concat([cc, pd.DataFrame(rows)], axis=1)
ev["iso3"] = ID2ISO[ev.cid.values]

# ---------------------------------------------------------------- nearest boundary
pts = boundary_points()
for g, xy in pts.items():                      # xy = (lat, lon)
    bt = BallTree(np.radians(xy), metric="haversine")
    dd, _ = bt.query(np.radians(ev[["latitude", "longitude"]].values), k=1)
    ev[f"d_{g}"] = dd[:, 0] * R_EARTH
dcols = [f"d_{g}" for g in pts]
ev["d_nearest"] = ev[dcols].min(axis=1)
ev["nearest_type"] = ev[dcols].idxmin(axis=1).str[2:]
ev.loc[ev.d_nearest > 500, "nearest_type"] = "interior"

# ---------------------------------------------------------------- NCEI match
nc = ncei_events()
nc = nc[(nc.year >= 1959) & (nc.year <= 2024)].copy()
nc = nc.dropna(subset=["latitude", "longitude", "month", "day"])
hour_known = nc.hour.notna()
nc["t"] = pd.to_datetime(dict(year=nc.year, month=nc.month, day=nc.day,
                              hour=nc.hour.fillna(12), minute=nc.minute.fillna(0)), errors="coerce")
nc = nc.dropna(subset=["t"])
nc["tol_h"] = np.where(nc.hour.notna(), 3.0, 36.0)
print(f"NCEI events 1959-2024 with location/date: {len(nc):,}")

cand = []
ct = ev.t.values.astype("datetime64[s]").astype("int64") / 3600.0
for j, n in nc.iterrows():
    nt = np.datetime64(n.t, "s").astype("int64") / 3600.0
    dt = np.abs(ct - nt)
    ok = np.nonzero(dt <= n.tol_h)[0]
    if not len(ok):
        continue
    dk = haversine_km(n.latitude, n.longitude, ev.latitude.values[ok], ev.longitude.values[ok])
    good = ok[dk <= 250]
    if len(good):
        dtg = dt[good]
        b = good[np.argmin(dtg + dk[dk <= 250] / 100.0)]   # time first, distance breaks ties
        cand.append((b, j, dt[b], haversine_km(n.latitude, n.longitude, ev.latitude[b], ev.longitude[b])))
cand = pd.DataFrame(cand, columns=["ev", "nc", "dt_h", "dist_km"]).sort_values(["dt_h", "dist_km"])
cand = cand.drop_duplicates("ev").drop_duplicates("nc")          # one-to-one
print(f"matched ComCat-NCEI pairs: {len(cand):,}")

DEATH_MID = {1: 7, 2: 71, 3: 318, 4: 3162}     # geometric mid-points of NCEI classes
keep = ["id", "deaths", "deathsTotal", "deathsAmountOrder", "deathsAmountOrderTotal",
        "damageMillionsDollars", "damageMillionsDollarsTotal", "damageAmountOrder",
        "damageAmountOrderTotal", "tsunamiEventId", "locationName", "country", "eqMagnitude"]
m = nc.loc[cand.nc.values, [k for k in keep if k in nc.columns]].copy()
m.index = cand.ev.values
m = m.add_prefix("ncei_")
ev = ev.join(m)
ev["matched"] = ev.ncei_id.notna()


def pick(a, b):
    return ev[a].where(ev[a].notna(), ev[b]) if b in ev else ev[a]


ev["deaths_total"] = pick("ncei_deathsTotal", "ncei_deaths")
order = pick("ncei_deathsAmountOrderTotal", "ncei_deathsAmountOrder")
ev["deaths_imputed"] = ev.matched & ev.deaths_total.isna() & order.notna()
ev.loc[ev.deaths_imputed, "deaths_total"] = order[ev.deaths_imputed].map(DEATH_MID)
ev["deaths_total"] = ev.deaths_total.fillna(0.0)
ev["deaths_eq"] = ev.ncei_deaths.where(ev.ncei_deaths.notna(),
                                       np.where(ev.deaths_imputed, np.nan, 0.0))
ev.loc[ev.ncei_deaths.isna() & ev.ncei_deathsAmountOrder.notna(), "deaths_eq"] = \
    ev.ncei_deathsAmountOrder.map(DEATH_MID)
ev["deaths_eq"] = ev.deaths_eq.fillna(0.0)

cpi = cpi_us()
ev["damage_nominal_musd"] = pick("ncei_damageMillionsDollarsTotal", "ncei_damageMillionsDollars")
ev["damage_musd2015"] = ev.damage_nominal_musd * cpi[2015] / ev.year.map(cpi)
ev["damage_class"] = pick("ncei_damageAmountOrderTotal", "ncei_damageAmountOrder")
ev["tsunami"] = ev.ncei_tsunamiEventId.notna()

# ---------------------------------------------------------------- income, governance
gdp = gdppc_panel().set_index(["iso3", "year"])
key = list(zip(ev.iso3, ev.year - 1))
ev["gdppc"] = gdp.gdppc.reindex(key).values
ev["gdppc_src"] = gdp.gdppc_src.reindex(key).values
ge = wgi_ge().pivot(index="iso3", columns="year", values="value")
ge = ge.reindex(columns=range(1996, 2025)).T.interpolate(limit_direction="both").T
ev["gov_eff"] = [ge.at[i, min(max(y - 1, 1996), 2023)] if (i in ge.index and y >= 1997) else np.nan
                 for i, y in zip(ev.iso3, ev.year)]

ev["pop_0_50"] = ev.pop_0_25 + ev.pop_25_50
ev["pop_0_100"] = ev.pop_0_50 + ev.pop_50_100
ev.drop(columns=["t"]).to_parquet(PROC / "h3_events.parquet")

# ---------------------------------------------------------------- report
s = ev[(ev.depth <= 100) & (ev.pop_0_100 >= 1000)]
print(f"shallow (<=100 km) events with >=1,000 people within 100 km: {len(s):,}")
print(f"  with >=1 death: {(s.deaths_total > 0).sum():,}; total deaths {s.deaths_total.sum():,.0f}")
print(f"  with $ damage reported: {s.damage_musd2015.notna().sum():,}")
print(f"  GDPpc missing: {s.gdppc.isna().sum()} ; sources: {s.gdppc_src.value_counts().to_dict()}")
print(f"  deaths imputed from class: {s.deaths_imputed.sum()}")
un = nc[(nc.year >= 1960) & (nc.year <= 2023) & (nc.eqMagnitude >= 6.0)]
un = un[~un.index.isin(cand.nc)]
print(f"NCEI M>=6 1960-2023 events not matched to ComCat: {len(un)}; their deaths: "
      f"{un.deathsTotal.fillna(un.deaths).fillna(0).sum():,.0f}")
un[["year", "month", "day", "locationName", "eqMagnitude", "deathsTotal", "deaths"]].to_csv(
    PROC / "ncei_unmatched_m6.csv", index=False)
