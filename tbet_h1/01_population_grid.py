"""Sum GHSL 30-arc-second population onto the WorldClim 10-arc-minute grid.

GHSL 30ss pixels nest exactly inside the 10' cells (20 x 20), so we aggregate by exact
block sums rather than resampling. This conserves population totals.
"""
import numpy as np
import rasterio
from rasterio.windows import Window
from tbet_common import RAW, PROC

with rasterio.open(RAW / "wc2.1_10m_bio_1.tif") as ref:
    T, H, W = ref.transform, ref.height, ref.width
    land = ~np.ma.getmaskarray(ref.read(1, masked=True))


def edges_to_index(n_src, src_origin, src_res, ref_origin, ref_res, n_ref):
    """Map each source pixel (by its centre) to a destination index."""
    centre = src_origin + (np.arange(n_src) + 0.5) * src_res
    idx = np.floor((centre - ref_origin) / ref_res).astype(int)
    return np.clip(idx, 0, n_ref - 1)


def pop_to_grid(path, chunk=1200):
    dst = np.zeros((H, W), dtype="float64")
    with rasterio.open(path) as src:
        st = src.transform
        print(path.name, src.width, "x", src.height, "| pixel", st.a, "| origin", st.c, st.f,
              "| nodata", src.nodata)
        col_idx = edges_to_index(src.width, st.c, st.a, T.c, T.a, W)
        row_idx = edges_to_index(src.height, st.f, st.e, T.f, T.e, H)
        # column boundaries where the destination column changes
        cstart = np.r_[0, np.flatnonzero(np.diff(col_idx)) + 1]
        ccols = col_idx[cstart]
        for r0 in range(0, src.height, chunk):
            n = min(chunk, src.height - r0)
            a = src.read(1, window=Window(0, r0, src.width, n)).astype("float64")
            a[(a < 0) | ~np.isfinite(a)] = 0.0
            if src.nodata is not None:
                a[a == src.nodata] = 0.0
            colsum = np.add.reduceat(a, cstart, axis=1)          # n x len(cstart)
            rows = row_idx[r0:r0 + n]
            for rr in np.unique(rows):
                dst[rr, ccols] += colsum[rows == rr].sum(axis=0)
    print(f"  total population: {dst.sum():,.0f}")
    return dst.astype("float32")


pop20 = pop_to_grid(RAW / "GHS_POP_E2020_GLOBE_R2023A_4326_30ss_V1_0.tif")
p75 = RAW / "GHS_POP_E1975_GLOBE_R2023A_4326_30ss_V1_0.tif"
if p75.exists():
    pop75 = pop_to_grid(p75)
else:
    print("WARNING: 1975 raster missing; pop1975 set to NaN (rerun when available)")
    pop75 = np.full((H, W), np.nan, dtype="float32")
np.savez_compressed(PROC / "grid.npz", pop2020=pop20, pop1975=pop75, land=land,
                    transform=np.array(T)[:6], H=H, W=W)
