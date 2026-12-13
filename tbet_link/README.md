# tbet_link: linking land balance, settlement and the tectonic tax (H4)

This folder joins the three analyses. It reads land balance (H2), settlement (H1) and the earthquake toll (H3) at the
same places: the land cells within 50 km of each WALIS last-interglacial site. It also builds the boundary balance sheet
(manuscript Table 11).

## Run order

Run the `tbet_h1`, `tbet_h2` and `tbet_h3` pipelines first. This script reads only their processed outputs:

| Input | Made by |
|---|---|
| `../tbet_h1/data/processed/tbet_table.parquet` | `tbet_h1/02_build_table.py` |
| `../tbet_h2/outputs/walis_mis5e_sites.csv`, `walis_mis5e_indicators.csv` | `tbet_h2/10_walis_longterm.py` |
| `../tbet_h3/data/processed/cell_tax.npz` | `tbet_h3/14_tax_by_boundary.py` |
| `../tbet_h1/outputs/t1_*.csv`, `t2_h1_ols_pop2020.csv`, `t5_placebo.csv`; `../tbet_h2/outputs/t9_*.csv`; `../tbet_h3/output/t7_tax_by_boundary.csv` | balance sheet |

```
python 18_link_land_balance.py          # 2,000 bootstrap draws, about 20 minutes
python 18_link_land_balance.py 200      # quick check with 200 draws
python 18b_fig_link.py                  # figure (fig7_link.png)
```

Then rebuild the manuscript from the repository root with `python merge_manuscript.py`. The H4 text, the abstract
and the highlights take their numbers from the files below, so re-running this script updates them.

## Tests

For each site: long-term vertical rate since MIS 5e (mm/yr) against
L1 settlement excess beyond geography (H1 controls-only residual), L2 excess beyond boundary proximity (full H1
residual), L3 population-weighted PGA, L4 fatality tax (deaths / person-years), L5 economic tax (loss / GDP-years).

- Headline: Spearman rank correlation, and its within-boundary-type version (slope of outcome rank on rate rank with
  nearest-boundary-type fixed effects).
- Secondary: linear slopes (OLS; Poisson PML with offset).
- Inference: bootstrap over 10-degree blocks of sites (41 blocks, 2,000 draws); two-sided p; Holm across L1-L5.
- Robustness: R = 25 and 100 km; sites poleward of 50 degrees dropped; plate-interior sites dropped; each of the five
  best-sampled countries left out; conservative rate (median of indicator lower 95% bounds).

## Outputs (`outputs/`)

| File | Content |
|---|---|
| `t11_link_tests.csv` | main tests (all statistics) |
| `t11b_link_robustness.csv` | robustness checks |
| `t11c_link_by_class.csv` | sites grouped as net-destructive / near balance / net-creative |
| `t12_balance_sheet.csv` | boundary balance sheet |
| `link_sites.csv` | site-level values |
| `fig7_link.png` | H4 figure (`18b_fig_link.py`) |
| `log_18.txt` | run log |
