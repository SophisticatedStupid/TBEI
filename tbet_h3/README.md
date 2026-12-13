# TBET H3: tectonic tax and adaptive capacity

Re-uses the H1 grid, population and boundary points in `../tbet_h1/data/processed`.

## Data (`data/raw`, downloaded 2026-12-12)
| File | Source |
|---|---|
| `comcat_m6_1960_2023.csv` | USGS ComCat FDSN query, M ≥ 6, 1960–2023 |
| `ncei_eq_p*.json` | NOAA NCEI Significant Earthquake Database API (hazel), 1950–2025 |
| `wb_gdppc_kd.zip`, `wb_pop.zip`, `wb_ge_est.zip` | World Bank bulk CSV: NY.GDP.PCAP.KD, SP.POP.TOTL, GE.EST |
| `owid_maddison_gdppc.csv` | Maddison Project 2023 GDP per capita via Our World in Data |
| `fred_cpiaucsl.csv` | US CPI (FRED CPIAUCSL) |
| `gem_pga475.zip` → `gem/` | GEM Global Seismic Hazard Map v2023.1, PGA 475-yr rock (Zenodo 8409647, CC BY-NC-SA 4.0) |

Note: the 2026 WGI bulk file is on a ±50 scale although its metadata describe ±2.5; `h3_common.wgi_ge()` standardises it to z-scores.

## Run order
```
python 13_build_events.py      # event table: exposure rings, country, GDP, WGI, NCEI match
python 14_tax_by_boundary.py   # GEM PGA on grid; deaths/losses spread to cells; Table 7; country totals
python 15_event_models.py      # NB / OLS event models, H3 contrast bootstrap, robustness
python 15b_loss_imputation.py  # H3 contrast with unreported losses imputed from NCEI damage classes (~10 min)
python 16_country_models.py    # country PPML hazard x income, WGI
python 16b_figures.py          # final Figure 5 (fig6_*.png) and Figure 6 (fig7_*.png)
python 17_write_h3.py          # -> ../TBET_Data_and_Analysis_H3.docx
```
Run time is about 5 minutes in total; 15 takes ~3.5 min because of the 300-draw country bootstrap.

## Outputs (`output/`)
- `t7_tax_by_boundary.csv`: Table 7
- `t8_event_models.csv`, `t8b_h3_contrast.csv`: Table 8
- `t8c_event_robustness.csv`: Table S3
- `t8d_loss_reporting.csv`: loss-reporting selection check
- `t8e_loss_imputation.csv`: H3 contrast with imputed losses (Table S3b)
- `t9_country_models.csv`, `t9b_country_contrast.csv`, `country_tax_table.csv`: Table 9
- `fig6_partial_dependence.png` (manuscript Figure 5), `fig7_country_tax.png` (manuscript Figure 6)
