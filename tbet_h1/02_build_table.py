"""Build the cell-level analysis table: population, distances to each boundary type,
coast and rivers, climate, terrain and continent."""
import re
import numpy as np, pandas as pd, geopandas as gpd, rasterio
from rasterio.features import rasterize
from rasterio.transform import Affine
from scipy.ndimage import uniform_filter, distance_transform_edt
from sklearn.neighbors import BallTree
from tbet_common import RAW, PROC, R_EARTH

g = np.load(PROC / "grid.npz")
H, W, T = int(g["H"]), int(g["W"]), Affine(*g["transform"])
pop20, pop75, land = g["pop2020"], g["pop1975"], g["land"]
rows, cols = np.indices((H, W))
lon = T.c + (cols + 0.5) * T.a
lat = T.f + (rows + 0.5) * T.e
cell_km2 = (R_EARTH * np.radians(T.a)) * (R_EARTH * np.radians(-T.e)) * np.cos(np.radians(lat))
keep = land | (pop20 > 0)

# --- PB2002 boundary steps -> densified points (every ~5 km), grouped by class ---
# Line format: "  2 :AF-AN   -0.039 -54.677    0.443 -54.451  40.0 ... :OTF"  (lon1 lat1 lon2 lat2)
LINE = re.compile(r"^\s*\d+\s*:?\s*\S+\s+(-?\d+\.\d+)\s+(-?\d+\.\d+)\s+(-?\d+\.\d+)\s+(-?\d+\.\d+)")
CLASS = re.compile(r"(SUB|OCB|CCB|OTF|CTF|OSR|CRB)")
GROUP = {"SUB": "sub", "OCB": "sub", "CCB": "ccb", "OTF": "tf", "CTF": "tf", "OSR": "div", "CRB": "div"}


def hav_km(la1, lo1, la2, lo2):
    p1, p2 = np.radians(la1), np.radians(la2)
    a = np.sin((p2 - p1) / 2)**2 + np.cos(p1) * np.cos(p2) * np.sin(np.radians(lo2 - lo1) / 2)**2
    return 2 * R_EARTH * np.arcsin(np.sqrt(a))


pts, n_steps, counts, seg_km = {k: [] for k in set(GROUP.values())}, 0, {}, {}
with open(RAW / "PB2002_steps.dat.txt") as f:
    for line in f:
        m = LINE.match(line)
        if not m:
            continue
        c = CLASS.search(line[m.end():])
        if not c:
            continue
        lon1, lat1, lon2, lat2 = map(float, m.groups())
        if lon2 - lon1 > 180: lon2 -= 360
        elif lon1 - lon2 > 180: lon2 += 360
        L = hav_km(lat1, lon1, lat2, lon2)
        n = max(2, int(np.ceil(L / 5)) + 1)
        la = np.linspace(lat1, lat2, n)
        lo = (np.linspace(lon1, lon2, n) + 180) % 360 - 180
        cls = c.group(1)
        pts[GROUP[cls]].append(np.c_[la, lo])
        counts[cls] = counts.get(cls, 0) + 1
        seg_km[cls] = seg_km.get(cls, 0) + L
        n_steps += 1
print(f"{n_steps} boundary steps parsed (expect 5819)")
print("steps by class:", counts)
print("length by class (km):", {k: round(v) for k, v in seg_km.items()})
pts = {k: np.vstack(v) for k, v in pts.items()}
np.savez(PROC / "boundary_points.npz", **pts)

q = np.radians(np.c_[lat[keep], lon[keep]])


def nearest_km(latlon):
    d, _ = BallTree(np.radians(latlon), metric="haversine").query(q, k=1)
    return d[:, 0] * R_EARTH


def line_points(name, query=None):
    gdf = gpd.read_file(RAW / name)
    if query:
        gdf = gdf.query(query)
    xy = gdf.geometry.get_coordinates()
    return np.c_[xy.y.values, xy.x.values]


# --- Controls ---
def read_wc(name):
    with rasterio.open(RAW / name) as s:
        return s.read(1, masked=True).astype("float64").filled(np.nan)


bio1, bio12, elev = read_wc("wc2.1_10m_bio_1.tif"), read_wc("wc2.1_10m_bio_12.tif"), read_wc("wc2.1_10m_elev.tif")
w = (~np.isnan(elev)).astype(float); e0 = np.nan_to_num(elev)
nw = np.maximum(uniform_filter(w, 3, mode=("nearest", "wrap")), 1e-9)
m1 = uniform_filter(e0 * w, 3, mode=("nearest", "wrap")) / nw
m2 = uniform_filter(e0**2 * w, 3, mode=("nearest", "wrap")) / nw
rugged = np.sqrt(np.clip(m2 - m1**2, 0, None)); rugged[np.isnan(elev)] = np.nan

adm = gpd.read_file(RAW / "ne_10m_admin_0_countries.shp")
code = {c: i + 1 for i, c in enumerate(sorted(adm["CONTINENT"].unique()))}
cont = rasterize(((geom, code[c]) for geom, c in zip(adm.geometry, adm["CONTINENT"])),
                 out_shape=(H, W), transform=T, fill=0, dtype="int16")
# coastal cells whose centre falls just offshore of the polygons: take the nearest coded cell
_, (ri, ci) = distance_transform_edt(cont == 0, return_indices=True)
cont = cont[ri, ci]
inv = {v: k for k, v in code.items()}

df = pd.DataFrame({
    "lat": lat[keep], "lon": lon[keep], "area_km2": cell_km2[keep],
    "pop2020": pop20[keep], "pop1975": pop75[keep],
    "bio1": bio1[keep], "bio12": bio12[keep], "elev": elev[keep], "rugged": rugged[keep],
    "continent": pd.Series(cont[keep]).map(inv).values,
})
for k, p in pts.items():
    df[f"d_{k}"] = nearest_km(p)
    print(k, len(p), "boundary points")
df["d_coast"] = nearest_km(line_points("ne_10m_coastline.shp"))
df["d_river"] = nearest_km(line_points("ne_10m_rivers_lake_centerlines.shp", "scalerank <= 6"))
df["abs_lat"] = df.lat.abs()
df["block"] = (np.floor((df.lat + 90) / 5) * 72 + np.floor((df.lon + 180) / 5)).astype(int)  # 5-degree blocks
df.to_parquet(PROC / "tbet_table.parquet")
print(df.describe().T.round(2).to_string())
print(df.continent.value_counts())
