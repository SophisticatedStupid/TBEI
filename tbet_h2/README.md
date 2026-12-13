# TBET – H2 (Tectonic Equilibrium Index by boundary type)

Depends on `../tbet_h1/data/processed/boundary_points.npz` (run tbet_h1 scripts 01–02 first).

Data: `data/raw/WALIS-v1.0-final.zip` from https://doi.org/10.5281/zenodo.7348242 (unzip `Output/Data/csv/Summary.csv` to `data/raw/walis/`).
Case-study inputs with sources and verification status: `case_parameters.csv`.

```
python 10_walis_longterm.py   # long-term rates since MIS 5e by boundary type (Table 5, Figure 4a, Figure S3)
python 10b_walis_checks.py    # tests against zero, GMSL 5 m / 10 m, without high-latitude or drill-core sites
python 11_case_tei.py         # seismic-cycle TEI_v Monte Carlo (Table 6, Figure 4b)
python 12_write_h2.py         # writes ../TBET_Data_and_Analysis_H2.docx
```

## Full-text checks (12 December 2026)
`lit/` holds the papers used to verify the case-study inputs (Shibazaki 2023, Wang & Fialko 2018, Grandin et al. 2012,
Elliott et al. 2016 accepted manuscript) plus text extracts. They are for local checking only: do not deposit `lit/`.
`lit/case_parameters_before_fulltext_check.csv` and `lit/t10_case_tei_before.csv` keep the values before the check.
Changes: High Himalaya 2015 coseismic subsidence -1.0..-0.5 m -> -0.7..-0.5 m and Kathmandu uplift 0.8..1.4 m -> 0.8..1.0 m
(Elliott et al. 2016); High Himalaya cycle TEI_v +0.41 -> +0.50. Malatesta et al. (2025) was read in the browser from the
GFZpublic copy; Jackson & Bilham (1994) only from its abstract.
