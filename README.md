# TBET: Tectonic Border Equilibrium Theory

Code, outputs and manuscript for *Tectonic Border Equilibrium: Quantifying Land Creation, Land Loss and Human
Exposure at Plate Boundaries* (Khan Tahsin Abrar, Department of Geography and Environment, Shahjalal University of
Science and Technology).

The paper tests three hypotheses:

| | Question | Folder |
|---|---|---|
| H1 | Is population density higher near plate boundaries than climate, terrain and coast predict, and is the excess carried by tectonic benefits? | `tbet_h1/` |
| H2 | Does the Tectonic Equilibrium Index (TEI) differ by boundary type and time scale? | `tbet_h2/` |
| H3 | Is the "tectonic tax" (earthquake deaths and losses) moderated by adaptive capacity? | `tbet_h3/` |

## Contents

| Path | What it is |
|---|---|
| `TBET_Manuscript_final.docx` | The manuscript, built by `merge_manuscript.py` |
| `TBET_submission_checklist.md` | Items still to complete before submission |
| `TBET_Data_and_Analysis_H1/H2/H3.docx` | Methods and results write-ups for each hypothesis (inputs to the build) |
| `tbet_h1/`, `tbet_h2/`, `tbet_h3/` | Analysis scripts, outputs (tables, figures) and a README with data sources and run order |
| `merge_manuscript.py` | Builds the manuscript from `draft_manuscript.json` (the author's draft text) and the three write-ups |
| `figure1_concept.py`, `fig1_tbet_concept.png` | Figure 1 (conceptual diagram) |
| `crossref_check.py`, `crossref_report.csv` | Reference check against Crossref |

## Reproducing the results

Python 3.13 with numpy, pandas, geopandas, rasterio, scipy, scikit-learn, statsmodels, lightgbm, shap, libpysal,
esda, pyarrow, pypdf and python-docx.

1. Download the raw data listed in each folder's README into its `data/raw/` folder. The data are not in this
   repository: they total about 2.5 GB and are all openly available.
2. Run the scripts in each folder in the order given in its README (`tbet_h1` first; `tbet_h2` and `tbet_h3` reuse its
   grid and boundary files).
3. Rebuild the manuscript:

   ```
   python merge_manuscript.py
   ```

Publisher PDFs used to verify the case-study inputs (`tbet_h2/lit/`) are not included; the verification status of
every input is recorded in `tbet_h2/case_parameters.csv`.

## Status

The repository is private while the paper is in preparation. A release will be archived on Zenodo at publication.
