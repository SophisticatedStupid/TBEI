"""Tectonic benefit index B (manuscript Section 3.4) on the H1 10' grid.

Components (each standardised over the model sample, then combined by PCA):
  andosol    mean SoilGrids 2.0 WRB Andosol probability (%), from the VRT overviews
  volcano    proximity to Holocene volcanoes: -log(1 + distance km), Smithsonian GVP
  gw_recharge  WHYMAP groundwater recharge class (1 very low .. 5 very high; HYGEO2 units digit), BGR
  orographic log annual precipitation minus its mean within ~150 km (wetter than surroundings)
  relief     elevation range within a 5 x 5 cell window (~80 km), m
  harbour    coastline indentation: Natural Earth 1:10m coastline length within 25 km / 50 km
             (0 inland, 1 for a straight coast, larger for embayed coasts)
  minerals   log(1 + USGS major mineral deposits within 100 km)

Natural harbours from the World Port Index and spring density were not available as
open global downloads, so coastline indentation and groundwater recharge stand in.
Output: data/processed/benefit.parquet (keyed by table row), outputs/t9_benefit_pca.csv
"""
import zipfile
import numpy as np
import pandas as pd
import geopandas as gpd
import rasterio
from rasterio.features import rasterize
from rasterio.transform import Affine
from rasterio.warp import reproject, Resampling
from scipy.ndimage import uniform_filter, maximum_filter, minimum_filter
from sklearn.neighbors import BallTree
from sklearn.decomposition import PCA
from tbet_common import RAW, PROC, OUTD, R_EARTH

BEN = RAW / "benefit"
g = np.load(PROC / "grid.npz")
H, W, T = int(g["H"]), int(g["W"]), Affine(*g["transform"])
t = pd.read_parquet(PROC / "tbet_table.parquet", columns=["lat", "lon", "d_coast"])
rr = np.round((T.f - t.lat.values) / -T.e - 0.5).astype(int)
cc = np.round((t.lon.values - T.c) / T.a - 0.5).astype(int)
out = pd.DataFrame({"lat": t.lat.values, "lon": t.lon.values}, index=t.index)

# ---------------------------------------------------------------- Andosols (overview read)
# The VRT points at 250 m tiles on the ISRIC server; only its overview file (.ovr) is kept
# locally. Directory 3 of the .ovr is the 64x overview (0.1333 deg). It carries no
# geotransform, so it is rebuilt from the VRT header.
with rasterio.open(BEN / "Andosols.vrt") as src:
    vt, ovs = src.transform, src.overviews(1)
lvl = ovs.index(64) + 1                                       # GTIFF_DIR 1..4 = overviews 4,16,64,256
with rasterio.open(f"GTIFF_DIR:{lvl}:{BEN / 'Andosols.vrt.ovr'}") as o:
    a = o.read(1).astype("float32")
a[a == 255] = np.nan
ot = Affine(vt.a * 64, 0, vt.c, 0, vt.e * 64, vt.f)
dst = np.full((H, W), np.nan, dtype="float32")
reproject(a, dst, src_transform=ot, src_crs="EPSG:4326", src_nodata=np.nan,
          dst_transform=T, dst_crs="EPSG:4326", dst_nodata=np.nan, resampling=Resampling.average)
print(f"Andosol overview 64x ({a.shape}), finite share on grid {np.isfinite(dst).mean():.2f}, "
      f"max {np.nanmax(dst):.0f}%")
out["andosol"] = np.nan_to_num(dst[rr, cc], nan=0.0)

# ---------------------------------------------------------------- volcanoes, minerals
q = np.radians(t[["lat", "lon"]].values)
gvp = pd.read_csv(BEN / "gvp_holocene_volcanoes.csv").dropna(subset=["Latitude", "Longitude"])
dv, _ = BallTree(np.radians(gvp[["Latitude", "Longitude"]].values), metric="haversine").query(q, k=1)
out["volcano"] = -np.log1p(dv[:, 0] * R_EARTH)
dep = gpd.read_file(BEN / "deposits" / "ofr20051294" / "ofr20051294.shp").to_crs(4326)
dep = dep[dep.geometry.notna()]
dt = BallTree(np.radians(np.c_[dep.geometry.y, dep.geometry.x]), metric="haversine")
out["minerals"] = np.log1p(dt.query_radius(q, r=100 / R_EARTH, count_only=True))
print(f"volcanoes {len(gvp)}, mineral deposits {len(dep)}")

# ---------------------------------------------------------------- groundwater recharge (WHYMAP)
HAVE_GW = (BEN / "WHYMAP_GWR_v1.zip").exists() and zipfile.is_zipfile(BEN / "WHYMAP_GWR_v1.zip")
if HAVE_GW:
    gw_dir = BEN / "whymap"
    if not gw_dir.exists():
        zipfile.ZipFile(BEN / "WHYMAP_GWR_v1.zip").extractall(gw_dir)
    shp = sorted(gw_dir.rglob("*.shp"))
    print("WHYMAP shapefiles:", [s.name for s in shp])
    gw = gpd.read_file([s for s in shp if s.name == "whymap_GW_aquifers_v1_poly.shp"][0]).to_crs(4326)
    print("WHYMAP columns:", gw.columns.tolist())
    code = pd.to_numeric(gw["HYGEO2"], errors="coerce")
    print("WHYMAP HYGEO2 codes:", code.value_counts().sort_index().to_dict())
    # WHYMAP GWR legend (HYGEO2; BGR map service whymap_gwr, layer 11): tens = hydrogeology (1 major groundwater
    # basin, 2 complex structures, 3 local and shallow aquifers), units = recharge class, increasing with recharge:
    # 11 very low (< 2 mm/a), 12 low (2-20), 13 medium (20-100), 14 high (100-300), 15 very high (> 300);
    # 22 low-very low ... 25 very high; 33 medium-very low (< 100), 34 very high-high (> 100); 88 = ice.
    # Recharge score = units digit (1 very low ... 5 very high); 0 outside mapped aquifers.
    # (Corrected: an earlier version reversed this order, scoring 11 as very high.)
    rech = np.where((code >= 11) & (code <= 35), code % 10, np.nan)
    gwr = rasterize(((geom, v) for geom, v in zip(gw.geometry, rech) if np.isfinite(v) and geom is not None),
                    out_shape=(H, W), transform=T, fill=0, dtype="float32")
    out["gw_recharge"] = gwr[rr, cc]
else:
    print("WHYMAP not available yet: groundwater component left out")

# ---------------------------------------------------------------- orographic precipitation, relief
def read_wc(name):
    with rasterio.open(RAW / name) as s:
        v = s.read(1).astype("float64")
        v[v == s.nodata] = np.nan
        v[v < -1e30] = np.nan
    return v


p = np.log1p(read_wc("wc2.1_10m_bio_12.tif"))
elev = read_wc("wc2.1_10m_elev.tif")
w = np.isfinite(p).astype(float)
k = 15                                                     # 15 x 15 cells ~ 150-280 km
pm = uniform_filter(np.nan_to_num(p) * w, k, mode=("nearest", "wrap")) / \
    np.maximum(uniform_filter(w, k, mode=("nearest", "wrap")), 1e-9)
oro = p - pm
out["orographic"] = np.nan_to_num(oro[rr, cc])
e_hi = maximum_filter(np.where(np.isfinite(elev), elev, -1e9), 5, mode=("nearest", "wrap"))
e_lo = minimum_filter(np.where(np.isfinite(elev), elev, 1e9), 5, mode=("nearest", "wrap"))
relief = np.where(np.isfinite(elev), e_hi - e_lo, np.nan)
relief[(relief > 1e8) | (relief < 0)] = np.nan
out["relief"] = relief[rr, cc]

# ---------------------------------------------------------------- coastline indentation
coast = gpd.read_file(RAW / "ne_10m_coastline.shp")
pts = []
for geom in coast.geometry:
    for line in getattr(geom, "geoms", [geom]):
        xy = np.asarray(line.coords)
        for (x1, y1), (x2, y2) in zip(xy[:-1], xy[1:]):
            L = 111.2 * np.hypot((x2 - x1) * np.cos(np.radians((y1 + y2) / 2)), y2 - y1)
            n = max(1, int(np.ceil(L / 1.0)))
            f = (np.arange(n) + 0.5) / n
            pts.append(np.c_[y1 + f * (y2 - y1), x1 + f * (x2 - x1), np.full(n, L / n)])
pts = np.vstack(pts)
print(f"coastline points: {len(pts):,}, total length {pts[:, 2].sum():,.0f} km")
ct = BallTree(np.radians(pts[:, :2]), metric="haversine")
near = t.d_coast.values <= 25
idx = ct.query_radius(q[near], r=25 / R_EARTH)
out["harbour"] = 0.0
out.loc[near, "harbour"] = [pts[i, 2].sum() / 50.0 for i in idx]

# ---------------------------------------------------------------- PCA
COMP = ["andosol", "volcano", "gw_recharge", "orographic", "relief", "harbour", "minerals"]
if not HAVE_GW:
    COMP.remove("gw_recharge")
out[COMP] = out[COMP].astype("float64")
ok = out[COMP].notna().all(axis=1) & (t.lat > -60)
Z = (out.loc[ok, COMP] - out.loc[ok, COMP].mean()) / out.loc[ok, COMP].std()
pca = PCA().fit(Z.values)
sign = np.sign(pca.components_[0][COMP.index("andosol")]) or 1.0
out["B"] = np.nan
out.loc[ok, "B"] = sign * pca.transform(Z.values)[:, 0]
out.loc[ok, "B2"] = pca.transform(Z.values)[:, 1]
for c_ in COMP:
    out.loc[ok, f"z_{c_}"] = Z[c_]
load = pd.DataFrame(pca.components_[:3].T * np.array([sign, 1, 1]), index=COMP, columns=["PC1 (B)", "PC2", "PC3"])
load.loc["variance explained"] = pca.explained_variance_ratio_[:3]
load.to_csv(OUTD / "t9_benefit_pca.csv", float_format="%.3f")
print(load.round(3))
print(out[COMP + ["B"]].describe().T.round(3))
out.to_parquet(PROC / "benefit.parquet")
