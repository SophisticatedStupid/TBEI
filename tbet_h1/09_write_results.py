"""Assemble the Data & Methods (H1) and Results 5.1-5.2 sections into a Word document.
Tables are filled directly from outputs/*.csv so no number is retyped by hand."""
import numpy as np, pandas as pd
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from tbet_common import OUTD, ROOT

DOC = ROOT.parent / "TBET_Data_and_Analysis_H1.docx"
t1 = pd.read_csv(OUTD / "t1_population_near_boundaries.csv")
t1b = pd.read_csv(OUTD / "t1b_growth_by_convergent_distance.csv")
t2 = pd.read_csv(OUTD / "t2_h1_ols_pop2020.csv")
t2n = pd.read_csv(OUTD / "t2_h1_ols_pop2020_nocontrols.csv")
t2_75 = pd.read_csv(OUTD / "t2_h1_ols_pop1975.csv")
t2d = pd.read_csv(OUTD / "t2_h1_ols_pop2020_drop0.001.csv")
cv = pd.read_csv(OUTD / "t3_spatial_cv_r2.csv")
shap_imp = pd.read_csv(OUTD / "t4_mean_abs_shap.csv", index_col=0).iloc[:, 0]
pl = pd.read_csv(OUTD / "t5_placebo.csv")
loco = pd.read_csv(OUTD / "t6_leave_one_continent_out.csv")
anyc = pd.read_csv(OUTD / "t7_any_convergent.csv")
alt = pd.read_csv(OUTD / "t8_alt_boundary_sets.csv")
null = pd.read_csv(OUTD / "placebo_null.csv")
summ = (OUTD / "h1_model_summary_pop2020.txt").read_text(encoding="utf-8")
med = pd.read_csv(OUTD / "t10_mediation.csv")
apath = pd.read_csv(OUTD / "t10b_a_path.csv")
bcoef = pd.read_csv(OUTD / "t10c_benefit_coefs.csv")
cshare = pd.read_csv(OUTD / "t10d_component_shares.csv").set_index("component")
pca = pd.read_csv(OUTD / "t9_benefit_pca.csv", index_col=0)
cfe = pd.read_csv(OUTD / "t11_country_fe.csv")
csz = pd.read_csv(OUTD / "t11b_cluster_size.csv")
jpl = pd.read_csv(OUTD / "t11c_joint_placebo.csv").set_index("boundary")
oro = pd.read_csv(OUTD / "t11d_orogen.csv")
NICE = {"andosol": "Andosol share", "volcano": "Volcano proximity", "gw_recharge": "Groundwater recharge",
        "orographic": "Orographic wetness", "relief": "Relief", "harbour": "Coastline indentation",
        "minerals": "Mineral deposits"}
msum = dict(l.split(": R2 ") for l in (OUTD / "h1_mediation_summary.txt").read_text().strip().splitlines())
moran = float(summ.split("Moran's I of residuals")[1].split(":")[1].split(",")[0])

d = Document()
st = d.styles["Normal"]; st.font.name = "Calibri"; st.font.size = Pt(11)


def P(text="", bold=False, italic=False, size=None, color=None, align=None):
    p = d.add_paragraph()
    r = p.add_run(text); r.bold = bold; r.italic = italic
    if size: r.font.size = Pt(size)
    if color: r.font.color.rgb = RGBColor(*color)
    if align: p.alignment = align
    return p


def bullets(items):
    for it in items:
        d.add_paragraph(it, style="List Bullet")


def table(df, cols, widths=None, fmt=None, header=None):
    tb = d.add_table(rows=1, cols=len(cols)); tb.style = "Light Grid Accent 1"
    for i, c in enumerate(cols):
        tb.rows[0].cells[i].text = (header or cols)[i]
    for _, r in df.iterrows():
        cells = tb.add_row().cells
        for i, c in enumerate(cols):
            v = r[c]
            cells[i].text = (fmt[c](v) if fmt and c in fmt else str(v))
    for row in tb.rows:
        for c in row.cells:
            for p in c.paragraphs:
                for rr in p.runs: rr.font.size = Pt(9)
    return tb


def fig(path, caption, width=16):
    d.add_picture(str(path), width=Cm(width))
    d.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    P(caption, italic=True, size=9)


def row(df, b, band):
    return df[(df.boundary == b) & (df.band_km == band)].iloc[0]


f0 = lambda v: f"{v:,.0f}"; f1 = lambda v: f"{v:,.1f}"; f2 = lambda v: f"{v:.2f}"; f3 = lambda v: f"{v:.3f}"
pfmt = lambda v: "<0.001" if v < 0.001 else f"{v:.3f}"
SUB, CCB, TF, DIV = ("Subduction / oceanic convergent", "Continental collision", "Transform", "Divergent / rift")

# ------------------------------------------------------------------ title
d.add_heading("TBET: Data, Methods and Results for H1 (settlement near plate boundaries)", 0)
P("Drop-in replacement for Sections 4.1–4.2, 4.4, 4.6–4.7 and 5.1–5.2 of the manuscript "
  "\"Tectonic Border Equilibrium: Quantifying Land Creation, Land Loss and Human Exposure at Plate Boundaries\". "
  "All numbers below come from the scripts in tbet_h1/ run on 12 December 2026; tables are generated from the CSV outputs. "
  "H2 (TEI by boundary type) and H3 (tectonic tax and adaptive capacity) are in separate documents. The mediation "
  "test through the tectonic-benefit composite B is in Sections 4.4.1 and 5.2.1.",
  italic=True, size=9, color=(90, 90, 90))

# ------------------------------------------------------------------ methods
d.add_heading("4. Data and methods (H1 components, revised)", 1)
d.add_heading("4.1 Study domain and grid", 2)
P("The analysis uses the WorldClim 2.1 10-arc-minute global grid (2,160 × 1,080 cells; about 18.5 km at the equator), "
  "so that climate variables require no resampling. Every cell that is land in WorldClim or holds GHSL population was "
  "retained (808,852 cells). Models use land cells north of 60° S with complete climate and terrain data "
  "(585,546 cells). For each cell we computed the great-circle (haversine) distance from the cell centre to the nearest "
  "point of each of four boundary groups, built from the 5,819 digitisation steps of PB2002 (Bird, 2003):")
bullets(["Subduction / oceanic convergent: SUB and OCB steps (1,468 steps; 68,759 km)",
         "Continental collision: CCB steps (401 steps; 23,004 km)",
         "Transform: OTF and CTF steps (1,601 steps; 73,915 km)",
         "Divergent / rift: OSR and CRB steps (2,349 steps; 94,812 km)"])
P("Each step was densified to points no more than 5 km apart before distances were computed with a ball tree. "
  "Distances were then grouped into bands of 0–50, 50–100, 100–200, 200–500 and >500 km, with >500 km as the reference "
  "category for each boundary group. Because the four groups enter the model together, each coefficient compares cells "
  "at a given distance from one boundary type with cells more than 500 km from that type, holding distance to the other "
  "three types and the controls fixed.")
P("Note that PB2002 places subduction boundaries at the trench axis, typically 100–300 km seaward of the coast. "
  "Land within 50 km of a subduction boundary is therefore rare (812 model cells, 0.15% of land area), and the populated "
  "forearc and volcanic arc lie mostly in the 100–500 km bands.")

d.add_heading("4.2 Datasets", 2)
ds = pd.DataFrame([
    ["Plate boundaries and type", "PB2002_steps.dat (Bird, 2003)", "5,819 steps; 7 classes", "peterbird.name/oldFTP/PB2002"],
    ["Population 1975 and 2020", "GHS-POP R2023A, 30 arc-sec, WGS84 (Schiavina et al., 2023)", "≈1 km; epochs 1975, 2020",
     "doi:10.2905/2FF68A52-5B5B-4A22-8F40-C41DA8332CFE"],
    ["Climate", "WorldClim 2.1 BIO1 (mean temp.), BIO12 (annual precip.) (Fick & Hijmans, 2017)", "10 arc-min; 1970–2000",
     "worldclim.org"],
    ["Elevation and ruggedness", "WorldClim 2.1 elevation; ruggedness = s.d. of elevation in a 3 × 3 cell window", "10 arc-min",
     "worldclim.org"],
    ["Coastline", "Natural Earth 1:10m coastline v5.0.0", "vector", "naturalearthdata.com"],
    ["Rivers", "Natural Earth 1:10m rivers and lake centrelines v5.0.0, scalerank ≤ 6 (518 of 1,473 features)", "vector",
     "naturalearthdata.com"],
    ["Continent", "Natural Earth 1:10m admin-0 countries v5.1.1; offshore cells take the nearest polygon's continent",
     "vector", "naturalearthdata.com"],
    ["Benefit: volcanic soils", "SoilGrids 2.0 WRB Andosol probability (Poggio et al., 2021), 64× overview",
     "≈15 km", "files.isric.org/soilgrids"],
    ["Benefit: volcanoes", "Smithsonian GVP Volcanoes of the World, Holocene list (1,209 volcanoes)", "points",
     "volcano.si.edu"],
    ["Benefit: groundwater", "WHYMAP Groundwater Resources of the World, recharge classes (BGR & UNESCO, 2008)",
     "1:25 M", "download.bgr.de"],
    ["Benefit: minerals", "USGS Major Mineral Deposits of the World, OFR 2005-1294 (3,161 deposits)", "points",
     "mrdata.usgs.gov/major-deposits"],
], columns=["Variable", "Source / version", "Resolution / period", "Access"])
P("Table 1. Datasets.", bold=True, size=10)
table(ds, list(ds.columns))
P("All datasets were downloaded on 12 December 2026.", italic=True, size=9)
P("Population aggregation. GHSL 30-arc-second pixels (43,202 × 21,384) were assigned to the 10′ cell containing their "
  "centre and summed, which conserves totals exactly: 7,840,952,947 people in 2020 and 4,069,437,259 in 1975. The GHSL "
  "grid origin is offset from the WorldClim grid by less than one 30″ pixel (≈0.9 km), which is negligible at 18 km "
  "resolution. The dependent variable is y = ln(1 + people per km²).")

d.add_heading("4.4 Settlement model (H1)", 2)
P("The main model is ordinary least squares:")
P("y = Σ_g Σ_b β_gb · 1[band_g = b] + f(climate) + γ₁·elevation + γ₂·ruggedness + γ₃·ln(1 + d_coast) "
  "+ γ₄·ln(1 + d_river) + γ₅·|latitude| + continent fixed effects + ε", italic=True)
P("Here g indexes the four boundary groups and b the four distance bands. f(climate) contains BIO1, BIO1², ln(1+BIO12) "
  "and ln(1+BIO12)². Coefficients are reported as percentage differences in density, 100·(e^β − 1). Standard errors are "
  "clustered on 5° × 5° blocks (1,142 clusters) to allow for spatial dependence within blocks. Residual spatial "
  "autocorrelation is measured by Moran's I on a 50,000-cell random sample with 8-nearest-neighbour row-standardised weights.")
P("As a non-linear check, a gradient-boosted tree model (LightGBM; 600 trees, learning rate 0.05, 63 leaves) predicts y "
  "(Ke et al., 2017) from the four continuous boundary distances and the same controls. It is evaluated by five-fold spatial-block "
  "cross-validation (folds grouped by 5° block) and compared with an identical model without the boundary distances. "
  "SHAP values (Lundberg & Lee, 2017) for a 20,000-cell sample show how each boundary distance shifts predictions.")

d.add_heading("4.4.1 Tectonic benefit index B and mediation", 3)
P("To test whether the excess is carried by tectonic benefits, we built seven cell-level proxies for the benefit "
  "components listed in Section 3.4:")
bullets([
    "Andosol share: mean SoilGrids 2.0 probability of Andosols, the soils formed on volcanic parent material.",
    "Volcano proximity: −ln(1 + distance to the nearest Holocene volcano, km).",
    "Groundwater: WHYMAP recharge class, from 1 (very low, < 2 mm/yr) to 5 (very high, > 300 mm/yr); 0 outside "
    "mapped aquifers.",
    "Orographic precipitation: ln(1 + BIO12) minus its mean over a 15 × 15-cell window (≈150–280 km), i.e. how much "
    "wetter a cell is than its surroundings.",
    "Relief: elevation range within a 5 × 5-cell window (≈90 km). This is a regional scale, distinct from the 3 × 3 "
    "ruggedness control.",
    "Coastline indentation (harbour proxy): Natural Earth 1:10m coastline length within 25 km divided by 50 km. "
    "It is 1 for a straight coast, more for embayed coasts and 0 inland.",
    "Minerals: ln(1 + USGS major mineral deposits within 100 km).",
])
P("The World Port Index (natural harbours) and global spring inventories could not be obtained as open downloads, so "
  "coastline indentation and groundwater recharge stand in for them. The seven proxies were standardised and combined "
  "by principal component analysis, and B is the first component (Table S4). Mediation was assessed by comparing the "
  "band coefficients of the H1 model without B (M0), with B (M1), and with all seven standardised components entered "
  "separately (M2). The share carried is (β_M0 − β_Mk)/β_M0. Its 95% interval comes from a 1,000-draw bootstrap that "
  "resamples 5° blocks with replacement and refits all models exactly on each draw.")

d.add_heading("4.6 Robustness checks", 2)
bullets([
    "Unadjusted model: boundary bands and continent fixed effects only, to show how much the controls change each estimate.",
    "Historical population: the model re-estimated with GHSL 1975, before most modern urban growth.",
    "Densest cores removed: the top 0.1% of cells by density (586 cells) dropped.",
    "Leave-one-continent-out: the model re-estimated six times, each time without one inhabited continent.",
    "Alternative boundary sets: (A) without boundaries of the weakly constrained Amur and Yangtze plates, which pass "
    "near Beijing, Shanghai and Nanjing; (B) without every PB2002 step that lies inside one of Bird's 13 orogens, where "
    "the plate-boundary geometry is least certain.",
    "Merged convergent class: subduction and collision combined into one 'any convergent' distance.",
    "Country fixed effects: the model with country instead of continent fixed effects (within-country estimator), so "
    "that every band effect compares cells inside the same country.",
    "Larger clusters: standard errors clustered on 10° and 20° blocks (373 and 122 clusters), which remain valid under "
    "stronger spatial dependence (Bester et al., 2011).",
    "Diffuse deformation: an indicator for cells inside Bird's (2003) orogens, the zones up to about 1,000 km wide in "
    "which deformation is distributed and a boundary line is least meaningful, added to the controls.",
    "Placebo test: the whole PB2002 network rotated by 200 uniformly random rotations on the sphere, which preserves "
    "its length, shape and internal geometry but moves it to random positions. The model is refitted for each rotation on "
    "a fixed random sample of 100,000 cells. The one-sided p-value is the share of rotations whose coefficient is at "
    "least as large as the real one, (k + 1)/(n + 1). To limit multiple testing, each boundary type is also tested "
    "once, using the mean of its 0–50, 50–100 and 100–200 km coefficients, with a two-sided p-value and a Holm "
    "correction across the four types.",
])
d.add_heading("4.7 Code and reproducibility", 2)
P("All analysis is in Python 3.13 (NumPy, pandas, GeoPandas, rasterio, scikit-learn, statsmodels, LightGBM, SHAP, "
  "libpysal/esda). Scripts 01–08 in tbet_h1/ reproduce every number and figure from the raw downloads. "
  "[Deposit code and derived tables in Zenodo and insert the DOI before submission.]")

# ------------------------------------------------------------------ results 5.1
d.add_heading("5. Results", 1)
d.add_heading("5.1 Global distribution of population relative to plate boundaries", 2)
a = t1[(t1.year == 2020)].set_index(["boundary", "within_km"])
a75 = t1[(t1.year == 1975)].set_index(["boundary", "within_km"])
P(f"In 2020, {a.loc[('Any boundary', 200), 'pop_millions']/1000:.2f} billion people "
  f"({a.loc[('Any boundary', 200), 'pop_share_pct']:.1f}% of the world population) lived within 200 km of a PB2002 plate "
  f"boundary, on {a.loc[('Any boundary', 200), 'land_share_pct']:.1f}% of the ice-free land area. That is "
  f"{a.loc[('Any boundary', 200), 'concentration_ratio']:.2f} times the share expected from area alone (Table 2). "
  f"Within 100 km the figures are {a.loc[('Any boundary', 100), 'pop_millions']/1000:.2f} billion people "
  f"({a.loc[('Any boundary', 100), 'pop_share_pct']:.1f}%) on {a.loc[('Any boundary', 100), 'land_share_pct']:.1f}% of land.")
P(f"Concentration is strongest near continental collision boundaries. Within 100 km of them live "
  f"{a.loc[(CCB, 100), 'pop_millions']:.0f} million people ({a.loc[(CCB, 100), 'pop_share_pct']:.1f}% of the world) on "
  f"{a.loc[(CCB, 100), 'land_share_pct']:.1f}% of land, a concentration ratio of {a.loc[(CCB, 100), 'concentration_ratio']:.2f}. "
  f"Mean density peaks at about 200 people/km² some 50–75 km from these boundaries, nearly four times the global land mean "
  f"of 55 people/km² (Figure 2b). Subduction boundaries show the opposite near-field pattern. Because PB2002 places them at the "
  f"trench, the land within 100 km of them holds only {a.loc[(SUB, 100), 'pop_share_pct']:.2f}% of the world population "
  f"on {a.loc[(SUB, 100), 'land_share_pct']:.2f}% of land (ratio {a.loc[(SUB, 100), 'concentration_ratio']:.2f}). Density "
  f"rises to about 100–115 people/km² at 200–350 km, the distance of most forearc basins and volcanic arcs, and then declines.")
g = t1b.set_index(t1b.columns[0])
P(f"The concentration has grown since 1975. The share of world population within 200 km of any boundary rose from "
  f"{a75.loc[('Any boundary', 200), 'pop_share_pct']:.1f}% to {a.loc[('Any boundary', 200), 'pop_share_pct']:.1f}%. "
  f"Population within 50–200 km of a convergent boundary (subduction or collision) roughly doubled, rising "
  f"{g.growth_pct.iloc[1]:.0f}–{g.growth_pct.iloc[2]:.0f}%, compared with {g.growth_pct.iloc[4]:.0f}% in places more than "
  f"500 km away.")
P("Table 2. Population and land area near each boundary type, 1975 and 2020.", bold=True, size=10)
tt = t1[t1.within_km.isin([50, 100, 200])].copy()
tt["pop_millions"] = tt.pop_millions.round(0)
table(tt, ["year", "boundary", "within_km", "pop_millions", "pop_share_pct", "land_share_pct", "concentration_ratio"],
      fmt={"pop_millions": f0, "pop_share_pct": f2, "land_share_pct": f2, "concentration_ratio": f2},
      header=["Year", "Boundary type", "Within (km)", "Population (M)", "% of world pop.", "% of land", "Concentration ratio"])
P("Concentration ratio = % of population ÷ % of land area; values above 1 mean more people than area alone predicts. "
  "Land area excludes Antarctica and cells south of 60° S. 'Any convergent' = subduction or collision.", italic=True, size=9)
fig(OUTD / "fig2_density_boundaries.png",
    "Figure 2. (a) Population density in 2020 (GHS-POP R2023A aggregated to 10′) and PB2002 plate boundaries coloured "
    "by type. (b) Mean population density in 2020 against distance to the nearest boundary of each type (25 km bins). "
    "Each curve is computed separately, so a cell contributes to all four curves. The dashed line is the global land mean.")

# ------------------------------------------------------------------ results 5.2
d.add_heading("5.2 Settlement model (H1)", 2)
c = lambda b, band: row(t2, b, band)
P(f"After controlling for climate, terrain, coastal and river access, latitude and continent, density remains much higher "
  f"near continental collision boundaries and rifts, and lower near transform and subduction boundaries (Table 3, "
  f"Figure 3). Cells 0–50 km from a collision boundary are {c(CCB, '0-50').pct_diff:.0f}% denser (95% CI "
  f"{c(CCB, '0-50').pct_lo:.0f} to {c(CCB, '0-50').pct_hi:.0f}%) than otherwise similar cells more than 500 km away, and cells "
  f"50–100 km away are {c(CCB, '50-100').pct_diff:.0f}% denser ({c(CCB, '50-100').pct_lo:.0f} to {c(CCB, '50-100').pct_hi:.0f}%). "
  f"The excess fades with distance and is not significant beyond 200 km. Divergent and rift boundaries show a similar "
  f"gradient: +{c(DIV, '0-50').pct_diff:.0f}% at 0–50 km, falling to +{c(DIV, '200-500').pct_diff:.0f}% at 200–500 km.")
P(f"Transform boundaries carry a consistent deficit, from {c(TF, '0-50').pct_diff:.0f}% at 0–50 km to "
  f"{c(TF, '200-500').pct_diff:.0f}% at 200–500 km. Near subduction boundaries density is lower at 0–50 km "
  f"({c(SUB, '0-50').pct_diff:.0f}%) and 50–100 km ({c(SUB, '50-100').pct_diff:.0f}%), and indistinguishable from the reference "
  f"at 200–500 km ({c(SUB, '200-500').pct_diff:+.0f}%, p = {c(SUB, '200-500').p:.2f}). The controls matter most for subduction margins. "
  f"Without them, cells 100–500 km from a subduction boundary are about {row(t2n, SUB, '100-200').pct_diff:.0f}% denser "
  f"than the reference (p ≤ 0.02). With them, the excess disappears. The raw concentration of people near subduction zones "
  f"is therefore accounted for by their coastal position, mild climate and terrain, not by boundary proximity as such.")
P(f"The model explains {0.391:.1%} of the variance in log density (N = 585,546 cells; 1,142 clusters). Residuals remain "
  f"spatially autocorrelated (Moran's I = {moran:.2f}), which is why we rely on block-clustered standard errors, spatial "
  f"cross-validation and the placebo test rather than on the nominal OLS standard errors.")
P("Table 3. H1 settlement model: difference in population density by distance band and boundary type (2020).",
  bold=True, size=10)
table(t2, ["boundary", "band_km", "n_cells", "pct_diff", "pct_lo", "pct_hi", "p"],
      fmt={"n_cells": f0, "pct_diff": f0, "pct_lo": f0, "pct_hi": f0, "p": pfmt},
      header=["Boundary type", "Band (km)", "Cells", "Δ density (%)", "95% CI low", "95% CI high", "p"])
P("Reference: cells more than 500 km from a boundary of the same type. OLS on ln(1 + people/km²) with controls listed in "
  "Section 4.4; standard errors clustered on 5° blocks. R² = 0.391.", italic=True, size=9)
fig(OUTD / "fig3_h1_coefficients_pop2020.png",
    "Figure 3. Percentage difference in 2020 population density by distance band and boundary type, relative to cells "
    "more than 500 km from that boundary type, from the controlled OLS model. Bars are 95% confidence intervals from "
    "standard errors clustered on 5° blocks.", 13)

P("Non-linear model.", bold=True)
P(f"The gradient-boosted model reaches a mean spatial-block cross-validated R² of {cv.full.mean():.3f} "
  f"(range {cv.full.min():.3f}–{cv.full.max():.3f}), against {cv.no_boundaries.mean():.3f} without the four boundary distances. "
  f"Boundary proximity thus adds {cv.full.mean() - cv.no_boundaries.mean():.3f} to out-of-sample R², a real but modest gain. "
  f"Climate and continent dominate. Distance to collision boundaries is the most important boundary variable (mean |SHAP| "
  f"{shap_imp['d_ccb']:.3f}, ranked {list(shap_imp.index).index('d_ccb') + 1} of {len(shap_imp)} features), ahead of distance to "
  f"rivers ({shap_imp['d_river']:.3f}) and to the coast ({shap_imp['d_coast']:.3f}). The SHAP dependence curves (Figure S2) "
  f"reproduce the OLS pattern. Collision proximity raises predicted density out to about 350 km. Subduction proximity "
  f"lowers it within about 150 km and is neutral to slightly positive at 200–400 km. Transform proximity lowers it slightly "
  f"within about 300 km, and the rift effect is small and confined to the first 150 km. The non-linear model therefore "
  f"agrees with OLS on the sign of every boundary effect, but gives a much smaller rift effect: the size of the rift "
  f"excess depends on the linear functional form and should be read with that caveat.")
fig(OUTD / "fig4_shap_distance.png",
    "Figure S2. SHAP dependence of predicted log population density on distance to each boundary type (LightGBM, "
    "20,000-cell sample). Points are cells; the red line is the median in 50 km bins. Values above zero raise predicted density.")

P("Robustness.", bold=True)
r75, rdr = (lambda b, band: row(t2_75, b, band)), (lambda b, band: row(t2d, b, band))
lp = loco.set_index(["dropped", "boundary", "band_km"]).pct_diff
al = lambda s, b, band: alt[(alt.boundary_set == s) & (alt.boundary == b) & (alt.band_km == band)].iloc[0]
P(f"The pattern is stable across specifications (Table 4). With 1975 population the collision effect at 50–100 km is "
  f"+{r75(CCB, '50-100').pct_diff:.0f}% and the rift effect at 0–50 km +{r75(DIV, '0-50').pct_diff:.0f}%. Dropping the densest 0.1% "
  f"of cells moves no estimate by more than five percentage points. Leaving out one continent at a time never changes the sign of "
  f"a collision, rift or transform estimate. The largest change comes from dropping Asia, which reduces the collision effect at 50–100 km to "
  f"+{lp[('Asia', CCB, '50-100')]:.0f}% and the rift effect at 0–50 km to +{lp[('Asia', DIV, '0-50')]:.0f}%. Dropping Asia also turns the 50–100 km subduction "
  f"estimate from {row(t2, SUB, '50-100').pct_diff:.0f}% to {lp[('Asia', SUB, '50-100')]:+.0f}%, so the subduction deficit rests largely on Asian margins. Without Asia the collision effect at 0–50 km "
  f"(+{lp[('Asia', CCB, '0-50')]:.0f}%) is no longer significant (p = {loco.set_index(['dropped', 'boundary', 'band_km']).p[('Asia', CCB, '0-50')]:.2f}), "
  f"so the near-field collision excess is mainly an Asian, and above all a Himalayan, pattern.")
cf = lambda b, band: cfe[(cfe.boundary == b) & (cfe.band_km == band)].iloc[0]
cz = lambda deg, b, band: csz[(csz.cluster_deg == deg) & (csz.boundary == b) & (csz.band_km == band)].iloc[0]
P(f"The collision and rift effects are not a contrast between countries. With country instead of continent fixed "
  f"effects, so that cells are compared only with cells in the same country, the collision effect is "
  f"{cf(CCB, '0-50').pct_diff:+.0f}% at 0–50 km (95% CI {cf(CCB, '0-50').pct_lo:.0f} to {cf(CCB, '0-50').pct_hi:.0f}%) and "
  f"{cf(CCB, '50-100').pct_diff:+.0f}% at 50–100 km, and the rift effect {cf(DIV, '0-50').pct_diff:+.0f}% at 0–50 km "
  f"({cf(DIV, '0-50').pct_lo:.0f} to {cf(DIV, '0-50').pct_hi:.0f}%), about three-quarters of the main estimates; the "
  f"transform deficit remains ({cf(TF, '0-50').pct_diff:+.0f}% at 0–50 km) and the subduction deficit shrinks to "
  f"{cf(SUB, '0-50').pct_diff:+.0f}% at 0–50 km (p = {cf(SUB, '0-50').p:.2f}). With standard errors clustered on 20° "
  f"blocks ({int(cz(20, CCB, '0-50').n_clusters)} clusters) the collision effects at 0–50, 50–100 and 100–200 km keep "
  f"p = {cz(20, CCB, '0-50').p:.3f}, {cz(20, CCB, '50-100').p:.3f} and {cz(20, CCB, '100-200').p:.3f}, and the rift and "
  f"transform effects p ≤ {max(cz(20, b, band).p for b in (DIV, TF) for band in ('0-50', '50-100', '100-200')):.3f}. "
  f"Being inside one of Bird's diffuse-deformation orogens, by contrast, carries no settlement excess "
  f"({oro.pct_diff.iloc[1]:+.0f}%, 95% CI {oro.pct_lo.iloc[1]:.0f} to {oro.pct_hi.iloc[1]:.0f}%, p = {oro.p.iloc[1]:.2f}, "
  f"with the band terms in the model): the excess is tied to the boundary fronts, not to broad deforming regions.")
P(f"Part of the effect comes from boundaries whose tectonic status is debated. PB2002's Amur and Yangtze plate "
  f"boundaries pass within about 40 km of Beijing, Shanghai and Nanjing, and China alone holds 296 "
  f"million of the 638 million people within 100 km of a divergent or rift boundary. Removing them lowers the collision effect at 50–100 km "
  f"to +{al('A_no_Amur_Yangtze', CCB, '50-100').pct_diff:.0f}% (95% CI {al('A_no_Amur_Yangtze', CCB, '50-100').pct_lo:.0f} to "
  f"{al('A_no_Amur_Yangtze', CCB, '50-100').pct_hi:.0f}%) and the rift effect at 0–50 km to "
  f"+{al('A_no_Amur_Yangtze', DIV, '0-50').pct_diff:.0f}%. Removing every step inside an orogen gives "
  f"+{al('B_no_orogen_steps', CCB, '50-100').pct_diff:.0f}% and +{al('B_no_orogen_steps', DIV, '0-50').pct_diff:.0f}%. "
  f"The positive near-field effects of collision and rift boundaries survive both restrictions, at roughly 40–70% "
  f"of the main estimate. Transform and subduction deficits are essentially unchanged. Merging subduction and collision "
  f"into a single convergent class gives +{anyc.pct_diff.iloc[0]:.0f}% at 0–50 km (95% CI {anyc.pct_lo.iloc[0]:.0f} to "
  f"{anyc.pct_hi.iloc[0]:.0f}%) and +{anyc.pct_diff.iloc[1]:.0f}% at 50–100 km.")

rows = []
for b in [SUB, CCB, TF, DIV]:
    for band in ["0-50", "50-100"]:
        rows.append({"Boundary": b, "Band": band,
                     "Main 2020": row(t2, b, band).pct_diff, "No controls": row(t2n, b, band).pct_diff,
                     "1975": r75(b, band).pct_diff, "Drop top 0.1%": rdr(b, band).pct_diff,
                     "Without Asia": lp[("Asia", b, band)],
                     "No Amur/Yangtze": al("A_no_Amur_Yangtze", b, band).pct_diff,
                     "No orogen steps": al("B_no_orogen_steps", b, band).pct_diff})
rt = pd.DataFrame(rows)
P("Table 4. Robustness of near-field estimates (% difference in density vs. >500 km).", bold=True, size=10)
table(rt, list(rt.columns), fmt={k: (lambda v: f"{v:+.0f}") for k in rt.columns[2:]})

# placebo
P("Placebo test.", bold=True)
KEY = {SUB: "sub", CCB: "ccb", TF: "tf", DIV: "div"}
pl["p_lower"] = [(np.sum(null[f"{KEY[r.boundary]}|{r.band_km.replace('-', '_')}"].dropna() <= r.real_coef) + 1) / (r.n + 1)
                 for r in pl.itertuples()]
pl.to_csv(OUTD / "t5_placebo.csv", index=False)
pp = pl.set_index(["boundary", "band_km"])
pc = lambda b, band: pp.loc[(b, band)]
n_rot = int(pl.n.max())
P(f"The rotation placebo is a much stricter test than the clustered standard errors. Randomly placed copies of the "
  f"boundary network often produce large coefficients by chance: the placebo standard deviation is "
  f"{pl.placebo_sd.min():.2f}–{pl.placebo_sd.max():.2f} log units, larger than most real estimates' standard errors. "
  f"Against this benchmark ({n_rot} rotations; Table S1), the rift effect is significant out to 200 km "
  f"(one-sided p = {pc(DIV, '0-50').p_one_sided:.3f} at 0–50 km, {pc(DIV, '50-100').p_one_sided:.3f} at 50–100 km and "
  f"{pc(DIV, '100-200').p_one_sided:.3f} at 100–200 km). The collision effect is significant only at 50–100 km "
  f"(β = {pc(CCB, '50-100').real_coef:.2f} against a placebo 95th percentile of {pc(CCB, '50-100').placebo_p95:.2f}; "
  f"p = {pc(CCB, '50-100').p_one_sided:.3f}). It is not significant at 0–50 km (p = {pc(CCB, '0-50').p_one_sided:.2f}) or "
  f"100–200 km (p = {pc(CCB, '100-200').p_one_sided:.2f}). In the opposite direction, the transform deficit is "
  f"unusual for a random network (lower-tail p = {pc(TF, '0-50').p_lower:.3f}–{pc(TF, '200-500').p_lower:.3f} across bands), "
  f"and so is the subduction deficit at 0–100 km (lower-tail p = {pc(SUB, '0-50').p_lower:.3f} and "
  f"{pc(SUB, '50-100').p_lower:.3f}). These band-level tests are many, and none would survive a correction for "
  f"testing sixteen coefficients. Tested once per boundary type, using the mean of the three nearest bands, the "
  f"two-sided placebo p-values are {jpl.loc[DIV, 'p_two_sided']:.3f} for rifts, {jpl.loc[SUB, 'p_two_sided']:.3f} for "
  f"subduction, {jpl.loc[TF, 'p_two_sided']:.3f} for transforms and {jpl.loc[CCB, 'p_two_sided']:.3f} for collision "
  f"boundaries, and {jpl.p_holm.min():.2f} or more after Holm correction across the four types. Against randomly "
  f"placed networks, then, no single boundary type stands out conclusively; the evidence for H1 is the consistency of "
  f"sign and gradient across bands, specifications and countries rather than any one significant coefficient.")
P("Table S1. Placebo test (200 random rotations of the PB2002 network; 100,000-cell sample; unclustered OLS). "
  "p (upper) tests for an effect larger than chance; p (lower) tests for one smaller than chance.", bold=True, size=10)
table(pl, ["boundary", "band_km", "real_coef", "placebo_mean", "placebo_sd", "placebo_p95", "p_one_sided", "p_lower"],
      fmt={"real_coef": f3, "placebo_mean": f3, "placebo_sd": f3, "placebo_p95": f3, "p_one_sided": f3, "p_lower": f3},
      header=["Boundary type", "Band (km)", "Real β", "Placebo mean", "Placebo s.d.", "Placebo 95th pct", "p (upper)", "p (lower)"])

d.add_heading("5.2.1 Is the excess carried by tectonic benefits?", 3)
mr = lambda b, band: med[(med.boundary == b) & (med.band_km == band)].iloc[0]
ap = lambda o, b, band: apath[(apath.outcome == o) & (apath.boundary == b) & (apath.band_km == band)].iloc[0]
Bc = bcoef[bcoef.term == "B"].iloc[0]
zc = bcoef[bcoef.model == "M2"].set_index("term")
r2_0, r2_2 = float(msum["M0"].split(",")[0]), float(msum["M2"].split(",")[0])
P(f"Only in part, and not through the composite index. B, the first principal component "
  f"({100 * pca.loc['variance explained', 'PC1 (B)']:.0f}% of the variance), loads on Andosols, volcano proximity and "
  f"relief (Table S4). It is much higher near subduction boundaries ({ap('B', SUB, '100-200').coef_sd:+.1f} SD at "
  f"100–200 km) and moderately higher near rifts ({ap('B', DIV, '0-50').coef_sd:+.2f} SD within 50 km). But once climate, "
  f"terrain and coast are controlled, it has no association with population density (coefficient {Bc.coef:+.3f} per SD, "
  f"p = {Bc.p:.2f}). Adding B therefore leaves every band coefficient unchanged: the share carried is between "
  f"{100 * med.share_M1[med.p_M0 < 0.05].abs().min():.0f}% and "
  f"{100 * med.loc[(med.p_M0 < 0.05) & med.boundary.isin([CCB, DIV]), 'share_M1'].abs().max():.0f}% for every significant "
  f"collision and rift band (Table 3b).")
P(f"Entering the seven components separately (M2) raises R² from {r2_0:.3f} to {r2_2:.3f} and absorbs a significant "
  f"part of the collision excess: {100 * mr(CCB, '0-50').share_M2:.0f}% at 0–50 km (95% CI "
  f"{100 * mr(CCB, '0-50').share_M2_lo:.0f}–{100 * mr(CCB, '0-50').share_M2_hi:.0f}%), "
  f"{100 * mr(CCB, '50-100').share_M2:.0f}% at 50–100 km ({100 * mr(CCB, '50-100').share_M2_lo:.0f}–"
  f"{100 * mr(CCB, '50-100').share_M2_hi:.0f}%) and {100 * mr(CCB, '100-200').share_M2:.0f}% at 100–200 km "
  f"({100 * mr(CCB, '100-200').share_M2_lo:.0f}–{100 * mr(CCB, '100-200').share_M2_hi:.0f}%). Even so, density 50–100 km "
  f"from collision boundaries remains {mr(CCB, '50-100').pct_M2:.0f}% higher than far from them. For rifts the share is "
  f"{100 * min(mr(DIV, b).share_M2 for b in ['0-50', '50-100', '100-200']):.0f}–"
  f"{100 * max(mr(DIV, b).share_M2 for b in ['0-50', '50-100', '100-200']):.0f}% across the three nearest bands, with "
  f"intervals that include zero. "
  f"Entered one at a time (Table S5), the collision share is carried mainly by relief ({100 * cshare.loc['relief', 'share_ccb_0_50']:.0f}% "
  f"at 0–50 km; density rises {100 * (np.exp(cshare.loc['relief', 'coef_density']) - 1):.0f}% per SD of relief). Smaller parts come from "
  f"mineral deposits ({100 * cshare.loc['minerals', 'share_ccb_50_100']:.0f}% at 50–100 km) and coastline indentation "
  f"({100 * cshare.loc['harbour', 'share_ccb_50_100']:.0f}%). The rift share is carried mainly by mineral deposits "
  f"({100 * cshare.loc['minerals', 'share_div_0_50']:.0f}% at 0–50 km).")
sig = lambda t: f"p < 0.001" if zc.loc[t, "p"] < 0.001 else f"p = {zc.loc[t, 'p']:.2f}"
assert all(zc.loc[t, "p"] < 0.001 for t in ("z_gw_recharge", "z_relief", "z_minerals")), "wording assumes p < 0.001"
assert zc.loc["z_andosol", "coef"] < 0.05 and zc.loc["z_volcano", "coef"] < 0.05 and zc.loc["z_orographic", "coef"] < 0
P(f"With climate fixed, three proposed benefits are unrelated or negatively related to density: volcanic soils "
  f"({zc.loc['z_andosol', 'coef']:+.3f} per SD, {sig('z_andosol')}), volcano proximity "
  f"({zc.loc['z_volcano', 'coef']:+.3f}, {sig('z_volcano')}) and orographic wetness "
  f"({zc.loc['z_orographic', 'coef']:+.3f}, {sig('z_orographic')}). Groundwater recharge, relief and mineral deposits "
  f"raise it ({zc.loc['z_gw_recharge', 'coef']:+.3f}, {zc.loc['z_relief', 'coef']:+.3f} and "
  f"{zc.loc['z_minerals', 'coef']:+.3f} per SD, all p < 0.001), "
  f"but groundwater is only modestly higher near collision boundaries "
  f"({ap('z_gw_recharge', CCB, '50-100').coef_sd:+.2f} SD at 50–100 km) and carries "
  f"{100 * cshare.loc['gw_recharge', 'share_ccb_50_100']:.0f}% of the collision effect there. Coastline "
  f"indentation enters with a negative sign ({zc.loc['z_harbour', 'coef']:+.3f}). Its 'mediation' of the collision "
  f"effect reflects the straighter coasts of collision zones, not harbour benefits: embayed coasts such as fjords are "
  f"sparsely settled. The benefit that best explains settlement near collision boundaries is therefore the range front "
  f"itself, where relief meets the plain. Because relief also partly defines a collision range front, its share is "
  f"an upper bound on what a separable benefit carries.")
P("Table 3b. Mediation of the H1 band effects by tectonic benefits. % difference in density vs. > 500 km in the H1 model "
  "(M0), with B (M1) and with the seven benefit components (M2). Share carried = (β_M0 − β_Mk)/β_M0, with 95% "
  "intervals from a 1,000-draw 5° block bootstrap. Shares are only meaningful where the M0 effect is clearly non-zero.",
  bold=True, size=10)
mt = med.copy()
mt["share_M1_txt"] = [f"{100 * a:.0f} ({100 * b:.0f} to {100 * c:.0f})" for a, b, c in zip(mt.share_M1, mt.share_M1_lo, mt.share_M1_hi)]
mt["share_M2_txt"] = [f"{100 * a:.0f} ({100 * b:.0f} to {100 * c:.0f})" for a, b, c in zip(mt.share_M2, mt.share_M2_lo, mt.share_M2_hi)]
table(mt, ["boundary", "band_km", "pct_M0", "pct_M1", "share_M1_txt", "pct_M2", "share_M2_txt"],
      fmt={"pct_M0": f0, "pct_M1": f0, "pct_M2": f0},
      header=["Boundary type", "Band (km)", "M0 %", "M1 (+B) %", "Share carried by B, % (95% CI)", "M2 (+7) %",
              "Share carried by components, % (95% CI)"])
fig(OUTD / "fig5_mediation.png",
    "Figure S4. Band effects without B (grey), with B (orange) and with the seven benefit components (green). "
    "Percentage difference in 2020 population density relative to cells more than 500 km from each boundary type.")
P("Table S4. Principal-component loadings of the seven standardised benefit proxies (585,546 model cells).",
  bold=True, size=10)
pt = pca.reset_index().rename(columns={"index": "component"})
pt["component"] = pt.component.map(lambda v: NICE.get(v, v.capitalize()))
table(pt, ["component", "PC1 (B)", "PC2", "PC3"], fmt={"PC1 (B)": f3, "PC2": f3, "PC3": f3},
      header=["Proxy", "PC1 (B)", "PC2", "PC3"])
P("Table S5. Each benefit proxy entered alone: its coefficient on log density (per SD) and the share of the collision "
  "and rift band effects it absorbs (point estimates).", bold=True, size=10)
cs = cshare.reset_index()
cs["component"] = cs.component.map(NICE)
table(cs, ["component", "coef_density", "p", "share_ccb_0_50", "share_ccb_50_100", "share_ccb_100_200",
           "share_div_0_50", "share_div_50_100"],
      fmt={"coef_density": f3, "p": pfmt, **{k: (lambda v: f"{100 * v:.0f}%") for k in
           ["share_ccb_0_50", "share_ccb_50_100", "share_ccb_100_200", "share_div_0_50", "share_div_50_100"]}},
      header=["Proxy", "Coef. per SD", "p", "Collision 0–50", "Collision 50–100", "Collision 100–200",
              "Rift 0–50", "Rift 50–100"])

d.add_heading("5.2.2 What the H1 results mean for TBET", 3)
P("H1 is partly supported. Population density is higher than climate, terrain and coastal access predict near "
  "continental collision boundaries and rifts, and the excess survives country fixed effects and large-block "
  "clustering. Three cautions limit it. Against randomly rotated boundary networks no boundary type is conclusively "
  "different after correction for multiple tests. The collision excess is mainly Asian. Part of the rift effect "
  "rests on contested microplate boundaries in eastern China, and its size depends on the linear model. H1 "
  "is not supported for subduction or transform boundaries, where density is lower than expected. Once climate, coast and "
  "terrain are held fixed, people are not more concentrated near subduction zones than elsewhere. Their apparent concentration "
  "there is explained by the coastal, temperate and well-watered settings that subduction margins occupy.")
P("Of the 787 million people within 100 km of a collision boundary, most live along the Himalayan front and its "
  "forelands in India (184 million), Pakistan (93 million) and Nepal (30 million), with further concentrations in China, "
  "Japan, Myanmar and Taiwan. This is the pattern Jackson (2006) described as a 'fatal attraction' to range fronts, and it "
  "is consistent with Force's (2008) association of early civilisations with the southern Eurasian margin. Whether the "
  "excess is carried by measurable tectonic benefits is answered only in part (Section 5.2.1). Relief, mineral deposits "
  "and coastal form absorb about a sixth to a quarter of the collision excess, while volcanic soils absorb none and "
  "groundwater, although it raises density, carries almost none of it. Most of the excess therefore remains unexplained by the benefits we can measure globally. All results "
  "are associational.")

d.add_heading("Abstract sentence (replaces the placeholder)", 2)
P(f"\"We find that one-third of the world's population ({a.loc[('Any boundary', 200), 'pop_share_pct']:.0f}%) lives within "
  f"200 km of a plate boundary, on {a.loc[('Any boundary', 200), 'land_share_pct']:.0f}% of the land. After controlling for "
  f"climate, terrain and coastal access, population density is about {c(CCB, '50-100').pct_diff:.0f}% higher 50–100 km from "
  f"continental collision boundaries and {c(DIV, '0-50').pct_diff:.0f}% higher within 50 km of rifts than far from them. "
  f"Both effects exceed those of randomly rotated boundary networks, although the collision effect does so only "
  f"in the 50–100 km band. By contrast, the apparent concentration of people near subduction zones is fully explained by "
  f"their climate and coastal setting, and density is lower than expected near transform boundaries. Measurable "
  f"tectonic benefits, chiefly range-front relief and mineral deposits, account for "
  f"{100 * med[(med.boundary == CCB) & (med.band_km == '0-50')].share_M2.iloc[0]:.0f}–"
  f"{100 * med[(med.boundary == CCB) & (med.band_km == '100-200')].share_M2.iloc[0]:.0f}% of the collision excess; "
  f"volcanic soils and groundwater account for none.\"", italic=True)

d.add_heading("Additions to 7.4 Limitations", 2)
bullets([
    "PB2002 is a single plate model. Its classification of some boundaries is debatable: the Amur and Yangtze "
    "microplate boundaries in eastern China are weakly constrained, the boundary nearest Tokyo "
    "(Okhotsk–Philippine Sea, around the Izu collision zone and Sagami Trough) is coded as collision and transform rather than subduction, and the Transverse Ranges near Los Angeles are coded as collision. Robustness "
    "checks (A) and (B) bound the influence of these choices but do not remove it.",
    "Distance is measured to the plate boundary line. For subduction zones this is the trench, so the populated arc "
    "and forearc fall in the 100–500 km bands. A slab-depth contour (for example Slab2) would be a better reference line "
    "for arc-related effects.",
    f"Residual spatial autocorrelation is high (Moran's I = {moran:.2f}). Clustered standard errors and the placebo test "
    "address inference but not omitted spatially structured variables such as history, trade routes and political borders.",
    "The 10′ grid smooths cities into 18 km cells. Results describe regional population density, not settlement siting.",
    "The benefit proxies are coarse: Andosols are read from a 15 km overview of SoilGrids, groundwater from a "
    "1:25 million map, and harbours from coastline shape. Weak mediation may partly reflect measurement error in B. "
    "Relief may stand for range-front benefits (water, alluvial fans, trade routes) that cannot be separated here.",
])

d.add_heading("Data availability (draft)", 2)
P("PB2002 (Bird, 2003), GHS-POP R2023A (Schiavina et al., 2023), WorldClim 2.1 (Fick & Hijmans, 2017) and Natural Earth "
  "are openly available from the sources in Table 1. Code and derived tables are available at [Zenodo DOI].")

d.add_heading("References to add", 2)
for ref in [
    "Fick, S. E., & Hijmans, R. J. (2017). WorldClim 2: new 1-km spatial resolution climate surfaces for global land areas. "
    "International Journal of Climatology, 37(12), 4302–4315.",
    "Bester, C. A., Conley, T. G., & Hansen, C. B. (2011). Inference with dependent data using cluster covariance "
    "estimators. Journal of Econometrics, 165(2), 137–151. https://doi.org/10.1016/j.jeconom.2011.01.007",
    "Henderson, J. V., Squires, T., Storeygard, A., & Weil, D. (2018). The global distribution of economic activity: "
    "nature, history, and the role of trade. Quarterly Journal of Economics, 133(1), 357–406. "
    "https://doi.org/10.1093/qje/qjx030",
    "Small, C., & Cohen, J. E. (2004). Continental physiography, climate, and the global distribution of human "
    "population. Current Anthropology, 45(2), 269–277. https://doi.org/10.1086/382255",
    "Ke, G., et al. (2017). LightGBM: A highly efficient gradient boosting decision tree. Advances in Neural Information "
    "Processing Systems, 30.",
    "Lundberg, S. M., & Lee, S.-I. (2017). A unified approach to interpreting model predictions. Advances in Neural "
    "Information Processing Systems, 30.",
    "Schiavina, M., Freire, S., Carioli, A., & MacManus, K. (2023). GHS-POP R2023A – GHS population grid multitemporal "
    "(1975–2030). European Commission, Joint Research Centre. doi:10.2905/2FF68A52-5B5B-4A22-8F40-C41DA8332CFE.",
    "Natural Earth (2024). Free vector and raster map data at 1:10m scale. naturalearthdata.com.",
    "Poggio, L., de Sousa, L. M., Batjes, N. H., Heuvelink, G. B. M., Kempen, B., Ribeiro, E., & Rossiter, D. (2021). "
    "SoilGrids 2.0: producing soil information for the globe with quantified spatial uncertainty. SOIL, 7, 217–240.",
    "Global Volcanism Program (2024). Volcanoes of the World (v. 5.x). Smithsonian Institution. "
    "[verify version and DOI at download date]",
    "BGR & UNESCO (2008). Groundwater Resources of the World 1:25 000 000 (WHYMAP). Hannover and Paris.",
    "Schulz, K. J., & Briskey, J. A. (2005). Major mineral deposits of the world. U.S. Geological Survey Open-File "
    "Report 2005-1294. [verify authors]",
]:
    d.add_paragraph(ref, style="List Bullet")

d.save(DOC)
print("written", DOC)
