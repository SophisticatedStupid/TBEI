"""Shared helpers for the TBET H3 (tectonic tax) analysis.

Re-uses the H1 10-arc-minute grid (population 1975/2020, land mask) and the
PB2002 boundary points built in ../tbet_h1.
"""
from pathlib import Path
import io
import json
import zipfile
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
RAW, PROC, OUTD = ROOT / "data" / "raw", ROOT / "data" / "processed", ROOT / "output"
H1 = ROOT.parent / "tbet_h1"
PROC.mkdir(parents=True, exist_ok=True)
OUTD.mkdir(parents=True, exist_ok=True)
R_EARTH = 6371.0088

# Natural Earth codes that differ from World Bank / Maddison codes
NE_FIX = {"SOL": "SOM", "KOS": "XKX", "CYN": "CYP", "KAS": "IND", "ESB": "CYP", "WSB": "CYP",
          "CNM": "CYP", "USG": "CUB", "SPI": "ARG", "BRT": "EGY", "PGA": "PHL", "BJN": "COL",
          "SER": "COL", "SCR": "PHL"}

GROUP_LABEL = {"sub": "Subduction", "ccb": "Collision", "tf": "Transform",
               "div": "Divergent / rift", "interior": "Interior (>500 km)"}


def grid():
    g = np.load(H1 / "data" / "processed" / "grid.npz")
    t = g["transform"]
    H, W = int(g["H"]), int(g["W"])
    lon = t[2] + (np.arange(W) + 0.5) * t[0]
    lat = t[5] + (np.arange(H) + 0.5) * t[4]
    return {"pop1975": g["pop1975"].astype("float64"), "pop2020": g["pop2020"].astype("float64"),
            "land": g["land"], "lon": lon, "lat": lat, "transform": t, "H": H, "W": W}


def boundary_points():
    z = np.load(H1 / "data" / "processed" / "boundary_points.npz")
    pts = {k: z[k] for k in z.files}
    z.close()
    return pts


def wb_series(zname):
    """World Bank bulk-download zip -> long DataFrame (iso3, year, value)."""
    with zipfile.ZipFile(RAW / zname) as z:
        name = [n for n in z.namelist() if n.startswith("API_")][0]
        df = pd.read_csv(io.BytesIO(z.read(name)), skiprows=4)
    yrs = [c for c in df.columns if c.isdigit()]
    long = df.melt(id_vars=["Country Code"], value_vars=yrs, var_name="year", value_name="value")
    long = long.rename(columns={"Country Code": "iso3"}).dropna()
    long["year"] = long.year.astype(int)
    return long


def wgi_ge():
    """WGI government effectiveness, standardised to z-scores over the whole
    country-year panel (the 2026 bulk file is on a +-50 scale although its
    metadata still describe the old +-2.5 scale)."""
    g = wb_series("wb_ge_est.zip")
    g["value"] = (g.value - g.value.mean()) / g.value.std()
    return g


def gdppc_panel():
    """Constant-2015-USD GDP per capita (World Bank), gaps filled by splicing
    the Maddison Project growth path onto the WB level (ratio at the nearest
    overlapping year). Countries without any WB value keep Maddison levels
    rescaled by the median WB/Maddison ratio."""
    wb = wb_series("wb_gdppc_kd.zip").rename(columns={"value": "wb"})
    md = pd.read_csv(RAW / "owid_maddison_gdppc.csv").rename(
        columns={"Code": "iso3", "Year": "year", "GDP per capita": "md"})
    md = md.dropna(subset=["iso3"])
    md = md[(md.year >= 1950) & ~md.iso3.str.startswith("OWID")][["iso3", "year", "md"]]
    full = pd.merge(wb, md, on=["iso3", "year"], how="outer")
    full = full[(full.year >= 1950) & (full.year <= 2024)]
    med_ratio = (full.wb / full.md).median()
    out = []
    for iso, d in full.groupby("iso3"):
        d = d.set_index("year").reindex(range(1950, 2025))
        r = (d.wb / d.md)
        if r.notna().any():
            r = r.interpolate(limit_direction="both")
        else:
            r[:] = med_ratio
        g = d.wb.copy()
        src = pd.Series(np.where(g.notna(), "WB", ""), index=g.index)
        fill = g.isna() & d.md.notna()
        g[fill] = (d.md * r)[fill]
        src[fill] = "Maddison-spliced"
        # carry the last value forward at most 4 years (Maddison ends 2022)
        g = g.ffill(limit=4)
        out.append(pd.DataFrame({"iso3": iso, "year": g.index, "gdppc": g.values, "gdppc_src": src.values}))
    return pd.concat(out).dropna(subset=["gdppc"])


def cpi_us():
    c = pd.read_csv(RAW / "fred_cpiaucsl.csv")
    c.columns = ["date", "cpi"]
    c["year"] = pd.to_datetime(c.date).dt.year
    return c.groupby("year").cpi.mean()


def ncei_events():
    items = []
    for f in sorted(RAW.glob("ncei_eq_p*.json")):
        items += json.load(open(f, encoding="utf-8"))["items"]
    df = pd.DataFrame(items).drop_duplicates("id")
    return df


class PopModel:
    """Population of every populated 10' cell in any year 1960-2024.

    GHSL 1975 and 2020 are interpolated log-linearly cell by cell (linearly if one
    epoch is zero); outside 1975-2020 each cell is scaled by its country's World
    Bank population relative to the nearest epoch."""

    def __init__(self, G, cid, id2iso):
        p75, p20 = G["pop1975"], G["pop2020"]
        self.r, self.c = np.nonzero((p75 > 0) | (p20 > 0))
        self.lat, self.lon = G["lat"][self.r], G["lon"][self.c]
        self.p75, self.p20 = p75[self.r, self.c], p20[self.r, self.c]
        self.cid = cid[self.r, self.c]
        self.id2iso = id2iso
        self.wbpop = wb_series("wb_pop.zip").pivot(index="iso3", columns="year", values="value")
        self._sf = {}

    def scale_factor(self, year):
        if year in self._sf:
            return self._sf[year]
        anchor = 1975 if year < 1975 else 2020
        y = min(max(year, 1960), int(self.wbpop.columns.max()))
        f = (self.wbpop[y] / self.wbpop[anchor]).to_dict()
        arr = np.ones(len(self.id2iso))
        for k, iso in enumerate(self.id2iso):
            v = f.get(iso, np.nan)
            if np.isfinite(v) and v > 0:
                arr[k] = v
        self._sf[year] = arr
        return arr

    def pop_at(self, year, idx=None):
        idx = slice(None) if idx is None else idx
        a, b = self.p75[idx], self.p20[idx]
        w = np.clip((year - 1975) / 45.0, 0, 1)
        both = (a > 0) & (b > 0)
        out = (1 - w) * a + w * b
        out[both] = np.exp((1 - w) * np.log(a[both]) + w * np.log(b[both]))
        if year < 1975 or year > 2020:
            out = out * self.scale_factor(year)[self.cid[idx]]
        return out


def country_grid():
    z = np.load(PROC / "country_grid.npz")
    return z["cid"], np.array(["---"] + list(z["codes"]))


def haversine_km(lat1, lon1, lat2, lon2):
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dl = np.radians(lon2 - lon1)
    a = np.sin((p2 - p1) / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2) ** 2
    return 2 * R_EARTH * np.arcsin(np.sqrt(np.clip(a, 0, 1)))
