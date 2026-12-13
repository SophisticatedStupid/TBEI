# TBET – H1 settlement analysis

Reproduces Sections 4 (H1 parts) and 5.1–5.2 of the TBET manuscript.

## Data (put in `data/raw/`, unzip archives there)
- `PB2002_steps.dat.txt` — Bird (2003), http://peterbird.name/oldFTP/PB2002/
- `GHS_POP_E2020_GLOBE_R2023A_4326_30ss_V1_0.tif`, `..._E1975_...` — GHS-POP R2023A (JRC)
- `wc2.1_10m_bio_1.tif`, `wc2.1_10m_bio_12.tif`, `wc2.1_10m_elev.tif` — WorldClim 2.1, 10 arc-min
- `ne_10m_coastline`, `ne_10m_rivers_lake_centerlines`, `ne_10m_admin_0_countries` — Natural Earth 1:10m
- `benefit/` (for the B mediation test):
  - `Andosols.vrt` + `Andosols.vrt.ovr` — SoilGrids 2.0 WRB Andosol probability (files.isric.org/soilgrids/latest/data/wrb/); only the overview file is needed
  - `gvp_holocene_volcanoes.csv` — Smithsonian GVP Holocene volcanoes (WFS, GVP-VOTW:Smithsonian_VOTW_Holocene_Volcanoes)
  - `WHYMAP_GWR_v1.zip` — BGR WHYMAP Groundwater Resources of the World (download.bgr.de/bgr/grundwasser/whymap/shp/)
  - `usgs_major_deposits_csv.zip` → `deposits/` — USGS OFR 2005-1294 major mineral deposits

## Run order
```
python 01_population_grid.py      # GHSL -> 10' grid (2020 total 7.84 bn; 1975 total 4.07 bn)
python 02_build_table.py          # distances and controls (expect 5819 boundary steps)
python 03_exposure_stats.py       # Table 2, Figure 2a/2b
python 04_settlement_model.py     # Table 3, Figure 3  (also --pop pop1975, --drop-top 0.001, --no-controls)
python 05_spatial_cv_shap.py      # spatial CV R2, SHAP (Figure S2, S1)
python 06_placebo.py --n 200      # rotation placebo (~30 min)
python 07_robustness.py           # leave-one-continent-out, merged convergent class
python 08_alt_boundaries.py       # without Amur/Yangtze; without orogen steps
python 10_benefit_index.py        # seven benefit proxies + PCA -> data/processed/benefit.parquet, Table S4
python 11_mediation.py            # mediation with/without B, 1,000-draw block bootstrap: Table 3b, Figure S4 (~3 min)
python 11b_component_shares.py    # each proxy alone: Table S5
python 12_inference_checks.py     # country fixed effects, 10/20-degree clusters, one placebo test per boundary type,
                                  # Bird-orogen (diffuse deformation) test (~5 min; needs ../tbet_h3/data/processed/country_grid.npz)
python 13_figures.py              # final Figures 2, 3 and S4 in the common boundary colours (tbet_common.COLORS)
python 09_write_results.py        # writes ../TBET_Data_and_Analysis_H1.docx from outputs/*.csv
```
Requires: numpy, pandas, geopandas, rasterio, scipy, scikit-learn, statsmodels, lightgbm, shap, libpysal, esda, pyarrow, python-docx.

## Corrections made in review (13 December 2026)
- `10_benefit_index.py`: the WHYMAP recharge classes were scored in reverse (HYGEO2 11 = very low, 15 = very high per
  the BGR legend). Scores now increase with recharge; scripts 10, 11 and 11b were rerun.
- `09_write_results.py`: the leftover wording "in the draft" and the relief percentage (single-entry coefficient)
  were corrected; new checks from `12_inference_checks.py` are reported in Section 5.2.
