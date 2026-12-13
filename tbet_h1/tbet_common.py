"""Shared settings for the TBET H1 (settlement) analysis."""
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
RAW, PROC, OUTD = ROOT / "data" / "raw", ROOT / "data" / "processed", ROOT / "outputs"
PROC.mkdir(parents=True, exist_ok=True)
OUTD.mkdir(parents=True, exist_ok=True)

R_EARTH = 6371.0088
BINS = [0, 50, 100, 200, 500, np.inf]
LAB = ["0_50", "50_100", "100_200", "200_500", "gt500"]   # gt500 = reference band

GROUPS = {
    "sub": "Subduction / oceanic convergent",   # SUB + OCB
    "ccb": "Continental collision",             # CCB
    "tf":  "Transform",                         # OTF + CTF
    "div": "Divergent / rift",                  # OSR + CRB
}

CONTROLS = ("bio1 + I(bio1**2) + np.log1p(bio12) + I(np.log1p(bio12)**2) + elev + rugged"
            " + np.log1p(d_coast) + np.log1p(d_river) + abs_lat + C(continent)")
BANDS = " + ".join(f"C(b_{g}, Treatment(reference='gt500'))" for g in GROUPS)
FORMULA = f"y ~ {BANDS} + {CONTROLS}"


def load_table(pop="pop2020"):
    df = pd.read_parquet(PROC / "tbet_table.parquet")
    df = df[df.lat > -60].dropna(subset=["bio1", "bio12", "elev", "rugged"]).copy()
    df["y"] = np.log1p(df[pop] / df.area_km2)          # log(1 + people per km2)
    return df.reset_index(drop=True)


def add_bands(df, dists=None):
    for g in GROUPS:
        v = df[f"d_{g}"] if dists is None else dists[g]
        df[f"b_{g}"] = pd.cut(v, BINS, labels=LAB, right=False).astype(str)
    return df

# One colour per boundary type, used in every figure of the paper (colour-blind-safe; rift is purple so that it
# is not confused with transform teal).
COLORS = {"sub": "#d1495b", "ccb": "#edae49", "tf": "#00798c", "div": "#7b3294"}
COLORS_BY_NAME = {GROUPS[k]: v for k, v in COLORS.items()}
