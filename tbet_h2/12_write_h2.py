"""Assemble Methods 4.3 and Results 5.3 (H2) plus case-study numbers into a Word document."""
import numpy as np, pandas as pd
from pathlib import Path
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH

ROOT = Path(__file__).resolve().parent; OUT = ROOT / "outputs"
DOC = ROOT.parent / "TBET_Data_and_Analysis_H2.docx"
rates = pd.read_csv(OUT / "t9_longterm_rates_by_setting.csv").set_index("setting")
tests = (OUT / "t9b_tests.txt").read_text()
ind = pd.read_csv(OUT / "walis_mis5e_indicators.csv", low_memory=False)
site = pd.read_csv(OUT / "walis_mis5e_sites.csv")
cases = pd.read_csv(OUT / "t10_case_tei.csv")
pars = pd.read_csv(ROOT / "case_parameters.csv")
rho = float(tests.split("rho")[1].split("=")[1].split(",")[0]); rho_p = float(tests.split("p = ")[1].split(",")[0])

d = Document(); st = d.styles["Normal"]; st.font.name = "Calibri"; st.font.size = Pt(11)


def P(text="", bold=False, italic=False, size=None, color=None):
    p = d.add_paragraph(); r = p.add_run(text); r.bold = bold; r.italic = italic
    if size: r.font.size = Pt(size)
    if color: r.font.color.rgb = RGBColor(*color)
    return p


def bullets(items):
    for it in items: d.add_paragraph(it, style="List Bullet")


def table(df, cols, fmt=None, header=None, size=9):
    tb = d.add_table(rows=1, cols=len(cols)); tb.style = "Light Grid Accent 1"
    for i, c in enumerate(cols): tb.rows[0].cells[i].text = (header or cols)[i]
    for _, r in df.iterrows():
        cells = tb.add_row().cells
        for i, c in enumerate(cols): cells[i].text = fmt[c](r[c]) if fmt and c in fmt else str(r[c])
    for row in tb.rows:
        for c in row.cells:
            for p in c.paragraphs:
                for rr in p.runs: rr.font.size = Pt(size)


def fig(path, caption, width=16):
    d.add_picture(str(path), width=Cm(width)); d.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    P(caption, italic=True, size=9)


f2 = lambda v: f"{v:.2f}"; f0 = lambda v: f"{v:.0f}"
c = lambda site_, w: cases[(cases.site == site_) & (cases.window.str.startswith(w))].iloc[0]
R = lambda g, k: rates.loc[g, k]
SUB, CCB, TF, DIV, INT = "Subduction", "Continental collision", "Transform", "Divergent / rift", "Plate interior / passive (>300 km)"
chk = pd.read_csv(OUT / "t9c_walis_checks.csv")                       # from 10b_walis_checks.py
K = lambda spec, g, k: chk[(chk.spec == spec) & (chk.setting == g)].iloc[0][k]
subs = site[(site.setting == INT) & (site.rate < -0.1)]
ns_sea = subs.nation.isin(["Netherlands", "Germany", "Denmark", "Belgium"]).sum()
max_ccb = site[site.setting == CCB].rate.max()

d.add_heading("TBET: Data, Methods and Results for H2 (Tectonic Equilibrium Index by boundary type)", 0)
P("Drop-in text for Section 4.3, Section 5.3 and the numbers in Sections 6.1–6.4 of the manuscript. Long-term rates come "
  "from WALIS v1.0. Seismic-cycle inputs come from published geodetic and field studies listed in Table S2; each is marked "
  "by how it was checked; inputs were checked against the full papers on 12 December 2026 where these were reachable. "
  "Figure and table numbers continue from the H1 document (Figures 2–3, Tables 1–4).", italic=True, size=9, color=(90, 90, 90))

# ---------------------------------------------------------------- methods
d.add_heading("4.3 Computing TEI (revised)", 2)
P("H2 is tested at two time scales with two independent data sets.")
P("Long-term (~10⁵ yr) net vertical motion.", bold=True)
P(f"We used the World Atlas of Last Interglacial Shorelines, WALIS v1.0 (Rovere et al., 2023). We kept sea-level "
  f"indicators assigned to MIS 5e with a paleo relative sea level (RSL) and quality scores of 2 or more for both elevation "
  f"and age. Where an indicator has several ages we kept one RSL value, which leaves {len(ind):,} indicators. "
  f"The long-term rate of vertical land motion is")
P("u̇_LT = (RSL₅ₑ − GMSL₅ₑ) / t₅ₑ", italic=True)
P("RSL₅ₑ is drawn from a normal distribution with the reported uncertainty (minimum 0.5 m). GMSL₅ₑ ~ U(5, 10) m follows "
  "the IPCC AR6 likely range for last-interglacial global mean sea level, and t₅ₑ ~ U(116, 129) ka; 5,000 draws per "
  "indicator. Positive rates are net-creative (land rising relative to sea level), negative rates net-destructive. To stop "
  f"densely studied localities dominating, indicators were combined into {len(site)} sites (0.5° cells, median rate). Each "
  "site takes the type of the nearest PB2002 boundary if it lies within 300 km, and is otherwise classed as plate interior "
  "or passive margin. Differences were tested with one-sided Mann–Whitney tests against plate-interior sites; medians have "
  "2,000-sample bootstrap intervals. At this scale only the net term (the numerator of TEI_v) is observable, so the long-term "
  "test is of sign and magnitude, not of the full index.")
P("Seismic-cycle TEI_v at case-study sites.", bold=True)
P("For each case-study site we assembled published coseismic, interseismic and postseismic vertical displacements "
  "(Table S2) and computed")
P("TEI_v = Σ Δz_i / Σ |Δz_i|", italic=True)
P("The sums run over the phases inside a chosen time window. TEI_v is −1 when the window holds only land loss, +1 when it "
  "holds only gain, and near 0 when gain and loss cancel. We computed it for windows from a decade to a full cycle. "
  "Every input was drawn uniformly between its published bounds (10,000 draws), and we report medians and 95% intervals. "
  "Where a fraction f of coseismic uplift is preserved over many cycles and the rest is recovered by interseismic "
  "subsidence, the cycle index reduces to TEI_v = f/(2 − f). This links the index directly to the 'permanent fraction' "
  "estimated in palaeoseismic studies. Areal TEI_A was computed only for the 2024 Noto event, where emerged area has been "
  "mapped. A global shoreline-change TEI_A is not yet computed.")

# ---------------------------------------------------------------- results long-term
d.add_heading("5.3 Tectonic Equilibrium Index by boundary type (H2)", 2)
d.add_heading("5.3.1 Long-term net vertical motion", 3)
P(f"Since the last interglacial, coasts near subduction, collision and rift boundaries have risen relative to sea level, "
  f"transform coasts only slightly, and intraplate coasts not at all (Table 5; Figure 4a). The median rate is +{R(SUB, 'median_rate_mm_yr'):.2f} mm/yr near subduction "
  f"zones ({R(SUB, 'n_sites'):.0f} sites; 95% CI {R(SUB, 'ci_lo'):.2f}–{R(SUB, 'ci_hi'):.2f}), "
  f"+{R(CCB, 'median_rate_mm_yr'):.2f} near collision boundaries ({R(CCB, 'n_sites'):.0f} sites) and "
  f"+{R(DIV, 'median_rate_mm_yr'):.2f} near divergent and rift boundaries ({R(DIV, 'n_sites'):.0f} sites), against "
  f"{R(INT, 'median_rate_mm_yr'):+.2f} mm/yr in plate interiors ({R(INT, 'n_sites'):.0f} sites). Of subduction-zone sites, "
  f"{R(SUB, 'pct_sites_uplift_gt_0.1'):.0f}% rise faster than 0.1 mm/yr, compared with {R(INT, 'pct_sites_uplift_gt_0.1'):.0f}% "
  f"of interior sites. Each boundary group exceeds the interior (Mann–Whitney p < 10⁻⁶), and the subduction, collision "
  f"and rift medians also exceed zero on their own (Wilcoxon p < 0.001). Because every rate shares one last-interglacial "
  f"global sea level, the 5–10 m GMSL range moves all medians together: with GMSL fixed at 5 m and at 10 m the "
  f"subduction median is +{K('GMSL fixed at 5 m', SUB, 'median'):.2f} and +{K('GMSL fixed at 10 m', SUB, 'median'):.2f} "
  f"mm/yr.")
P(f"Transform boundaries have the lowest rates of the four boundary types, with a median of "
  f"+{R(TF, 'median_rate_mm_yr'):.2f} mm/yr (95% CI {R(TF, 'ci_lo'):.2f}–{R(TF, 'ci_hi'):.2f}). Only "
  f"{R(TF, 'pct_sites_uplift_gt_0.1'):.0f}% of their sites exceed 0.1 mm/yr, as H2 predicts for strike-slip margins, "
  f"and at the upper GMSL bound their median ({K('GMSL fixed at 10 m', TF, 'median'):+.2f} mm/yr) is not distinguishable "
  f"from zero (Wilcoxon p = {K('GMSL fixed at 10 m', TF, 'p_wilcoxon_vs_0'):.2f}). "
  f"Near convergent boundaries, uplift declines with distance from the boundary (Spearman ρ = {rho:.2f}, p = {rho_p:.3f}, "
  f"n = 173 sites).")
P("These long-term rates are small. At +0.2 mm/yr a coast gains about 0.2 m per thousand years, far less than the metre-scale "
  "changes of a single great earthquake. Over 10⁵ years convergent and rift margins are net-creative, but only as a small "
  "residual of much larger gross motions.")
P("Two biases need stating. First, last-interglacial indicators near plate boundaries are almost all raised terraces and "
  "reefs, because drowned ones are rarely reached. No boundary-zone site in WALIS has a rate below −0.1 mm/yr, whereas "
  f"{R(INT, 'pct_sites_subsid_lt_-0.1'):.0f}% of interior sites do, {ns_sea} of these {len(subs)} on the subsiding "
  f"southern North Sea coast. "
  "The boundary medians are therefore upper bounds on net creation, and the comparison is partly between preservation "
  "settings. Second, glacial isostatic adjustment is not removed. It mainly affects high-latitude and peripheral-bulge "
  f"sites, which are concentrated in the interior class: dropping sites poleward of 50° moves the interior median to "
  f"{K('Sites poleward of 50° dropped', INT, 'median'):+.2f} mm/yr and leaves the boundary medians unchanged.", italic=False)
P("Table 5. Long-term vertical rates since MIS 5e by tectonic setting (WALIS v1.0).", bold=True, size=10)
tt = rates.reset_index()
table(tt, ["setting", "n_sites", "n_indicators", "median_rate_mm_yr", "ci_lo", "ci_hi", "p25", "p75",
           "pct_sites_uplift_gt_0.1", "pct_sites_subsid_lt_-0.1"],
      fmt={"n_sites": f0, "n_indicators": f0, "median_rate_mm_yr": f2, "ci_lo": f2, "ci_hi": f2, "p25": f2, "p75": f2,
           "pct_sites_uplift_gt_0.1": f0, "pct_sites_subsid_lt_-0.1": f0},
      header=["Setting", "Sites", "Indicators", "Median (mm/yr)", "95% CI low", "95% CI high", "25th pct", "75th pct",
              "% sites > +0.1", "% sites < −0.1"], size=8)
fig(OUT / "fig5a_longterm_rates_by_setting.png",
    "Figure 4a. Long-term vertical land-motion rates since the last interglacial (MIS 5e) by tectonic setting. Points are "
    "sites (indicators combined in 0.5° cells); violins show the distribution; bars mark medians. Rates assume last-interglacial "
    "global mean sea level of 5–10 m and an age of 116–129 ka.", 14)

# ---------------------------------------------------------------- results cycle
d.add_heading("5.3.2 Seismic-cycle TEI at case-study sites", 3)
sm1, sm2, smf = c("Isla Santa Maria", "Observed cycle 1835-2010 (inter"), c("Isla Santa Maria", "Observed cycle 1835 event"), c("Isla Santa Maria", "Millennial")
o1, o2, o3, o4 = (c("Oshika Peninsula", w) for w in ["Pre-2011", "Observed century", "Full cycle, constant", "Full-cycle scenario"])
hh, kt = c("High Himalaya (Gorkha rupture)", "Full cycle"), c("Kathmandu basin", "Full cycle")
P("Table 6 and Figure 4b give TEI_v for each site and window. Three results stand out.")
P(f"First, the index depends strongly on the time window. Any interseismic decade at Isla Santa María or the Oshika Peninsula "
  f"gives TEI_v = −1, because the coast only subsides. At Oshika, the observed century from 1891 to 2021 still gives "
  f"{o2.tei_med:.2f} ({o2.tei_lo:.2f} to {o2.tei_hi:.2f}). That window covers 120 years of subsidence at ~5 mm/yr, the 2011 "
  f"coseismic drop and the first decade of postseismic recovery, a net loss of about {abs(o2.net_m_med):.1f} m.")
P(f"Second, over the one fully observed subduction cycle the coast is close to balance and slightly net-creative. At "
  f"Isla Santa María, where Wesson et al. (2015) reconstructed the 1835–2010 cycle from nautical charts and GPS, the "
  f"interseismic subsidence of ~1.4–1.5 m and the 2010 uplift of ~1.8 m give TEI_v = {sm1.tei_med:+.2f} "
  f"({sm1.tei_lo:+.2f} to {sm1.tei_hi:+.2f}). Where the cycle is cut matters: starting it with the 1835 uplift instead of "
  f"ending it with the 2010 uplift gives {sm2.tei_med:+.2f} ({sm2.tei_lo:+.2f} to {sm2.tei_hi:+.2f}). If 10–20% of "
  f"coseismic uplift is permanent, as Wesson et al. (2015) estimate, TEI_v = f/(2 − f) = {smf.tei_med:+.2f} "
  f"({smf.tei_lo:+.2f} to {smf.tei_hi:+.2f}), consistent with the observed cycle though not independent of it. At Oshika "
  f"no full cycle has been observed, and the century of geodetic subsidence cannot represent one. If it did, each "
  f"~800-year cycle would lose ~{abs(o3.net_m_med):.0f} m (TEI_v = {o3.tei_med:.2f}), which contradicts the 20–62 m of "
  f"terrace uplift since the last interglacial (Nishimura, 2014). A scenario in which the cycle is forced to match the "
  f"terrace rate (0.1–0.5 mm/yr) gives TEI_v = {o4.tei_med:+.2f} ({o4.tei_lo:+.2f} to {o4.tei_hi:+.2f}); this value "
  f"follows from the imposed long-term rate and is not an observation.")
P(f"Third, collision zones are net-creative even within a single cycle. In the High Himalaya, interseismic uplift of "
  f"5–7 mm/yr outweighs the ~0.6 m coseismic subsidence of 2015 (Elliott et al., 2016) whenever great earthquakes recur less "
  f"often than about once a century, giving "
  f"TEI_v = {hh.tei_med:+.2f} ({hh.tei_lo:+.2f} to {hh.tei_hi:+.2f}) for recurrences of 100–500 years. Around Kathmandu both phases "
  f"raise the land (TEI_v = +1). A net of {kt.net_m_med:.1f} m per 100–500-year cycle would imply "
  f"{1000 * kt.net_m_med / 500:.0f}–{1000 * kt.net_m_med / 100:.0f} mm/yr of permanent uplift, far above the fastest "
  f"long-term rate at any collision-zone coast in WALIS ({max_ccb:.1f} mm/yr). Most of this uplift must therefore be "
  f"elastic or measured relative to a subsiding reference, and the Kathmandu value shows the limit of a phase-sum index "
  f"rather than real net creation. Here the tectonic gain is balanced not by subsidence but by erosion, the steady state described "
  f"by Lavé and Avouac (2001) and Willett and Brandon (2002). A tectonic-only TEI therefore overstates net creation in collision "
  f"belts. The 2024 Noto event is the extreme case, with TEI_v = TEI_A = +1 along the uplifted coast: about 4.4 km² of new land "
  f"and no documented tectonic land loss.")
P(f"What the cycle values test needs stating. If most deformation is elastic, a small permanent fraction f forces a small "
  f"index over one cycle, TEI_v = f/(2 − f). The cycle values therefore measure f rather than independently confirm "
  f"balance. The testable content of H2 is the sign of long-term change by boundary type (Section 5.3.1) and how strongly "
  f"the sign depends on the window, which the case sites document.")
P("Table 6. TEI_v by site and time window (median and 95% interval of 10,000 Monte Carlo draws).", bold=True, size=10)
ct = cases.copy()
table(ct, ["site", "boundary_type", "window", "tei_med", "tei_lo", "tei_hi", "net_m_med", "gross_m_med"],
      fmt={"tei_med": lambda v: f"{v:+.2f}", "tei_lo": lambda v: f"{v:+.2f}", "tei_hi": lambda v: f"{v:+.2f}",
           "net_m_med": lambda v: f"{v:+.2f}", "gross_m_med": f2},
      header=["Site", "Boundary", "Window", "TEI_v", "2.5%", "97.5%", "Net (m)", "Gross (m)"], size=8)
fig(OUT / "fig5b_case_tei_by_window.png",
    "Figure 4b. Vertical Tectonic Equilibrium Index (TEI_v) for case-study sites over different time windows. Points are "
    "medians and bars 95% intervals. The grey band marks |TEI_v| < 0.2 (near equilibrium). Red: subduction; orange: "
    "continental collision; grey: intraplate reverse faulting (Noto).", 16)

d.add_heading("5.3.3 What the H2 results mean for TBET", 3)
P("H2 is supported in its time-scale form, within narrow evidence. The one fully observed subduction cycle is close to "
  "balance (TEI_v = +0.11, or +0.30 with the alternative cycle cut), while decadal and centennial windows at the same and "
  "a second subduction site range from −1 to −0.4. Over 10⁵ years, coasts near subduction, collision and rift boundaries "
  "are net-creative at a few tenths of a millimetre per year. Transform margins are the closest to zero, and intraplate "
  "coasts show no net creation. Collision belts depart from the prediction: "
  "they appear net-creative in tectonic terms even over one cycle, although much of that uplift is elastic, and their "
  "long-term equilibrium is between uplift and erosion. The "
  "evidence for transform boundaries is long-term only. No transform site with full-cycle vertical data was analysed.")

# ---------------------------------------------------------------- case-study insertions
d.add_heading("Numbers for Section 6 (case studies)", 2)
bullets([
    f"6.1 Central Chile — replace '[Insert computed TEI_v ...]' with: At Isla Santa María the island rose 2.4–3 m in 1835, "
    f"subsided ~1.4 m over the next 175 years and rose ~1.8 m in 2010 (Wesson et al., 2015). The 1835–2010 cycle gives "
    f"TEI_v = {sm1.tei_med:+.2f} ({sm1.tei_lo:+.2f} to {sm1.tei_hi:+.2f}), or {sm2.tei_med:+.2f} if the cycle is taken to start "
    f"with the 1835 uplift, consistent with the {smf.tei_med:+.2f} implied by the 10–20% of uplift that is permanent.",
    f"6.2 Northeast Japan — add: TEI_v at Oshika is −1 for the pre-2011 decade, {o2.tei_med:.2f} for 1891–2021, and at most "
    f"{o4.tei_med:+.2f} in a full-cycle scenario forced to match the marine-terrace rate. About 0.69 m of the up to 1.2 m of "
    f"coseismic subsidence on the peninsula was recovered in the first ten years (Shibazaki, 2023).",
    "6.3 Noto 2024 — keep TEI_A ≈ +1. Add that Holocene terraces up to ~7 m record earlier events of this kind and a crude "
    "recurrence of ~2.2 kyr (Malatesta et al., 2025).",
    f"6.4 Himalaya — add: the tectonic cycle index is {hh.tei_med:+.2f} in the High Himalaya and +1 at Kathmandu; equilibrium is "
    f"reached only when erosion is counted.",
])

d.add_heading("Additions to 7.4 Limitations", 2)
bullets([
    "Last-interglacial shoreline data are biased toward uplifting coasts near plate boundaries, because submerged indicators "
    "are rarely sampled. Long-term net creation at boundaries is therefore an upper bound.",
    "Glacial isostatic adjustment and last-interglacial ice-sheet uncertainty are represented only through the 5–10 m GMSL "
    "range, not site by site.",
    "Seismic-cycle TEI is computed for four sites. Recurrence intervals for the Himalayan case are assumed (100–500 yr), and "
    "three inputs rest on abstracts only: the Santa María displacements (Wesson et al., 2015), the Lesser Himalaya uplift "
    "rate (Jackson & Bilham, 1994) and the emerged area at Noto (Goto et al., 2026) (Table S2).",
    "Only one subduction cycle (Isla Santa María) has been observed in full, and its TEI_v depends on where the cycle is "
    "cut (+0.11 or +0.30). The full-cycle value at Oshika is a scenario constrained by the terrace rate, not an "
    "observation.",
    "TEI_v treats each phase as one number per site. Within-phase reversals, such as early interseismic uplift followed by "
    "late subsidence (Nishimura, 2014), would add gross motion and push TEI toward 0. Our values are therefore upper bounds "
    "on |TEI|.",
])

P("Table S2. Case-study inputs, sources and verification status.", bold=True, size=10)
table(pars, ["site", "parameter", "low", "high", "unit", "source", "verification"], size=7)

d.add_heading("References to add", 2)
for r in [
    "Rovere, A., et al. (2023). The World Atlas of Last Interglacial Shorelines (version 1.0). Earth System Science Data, 15, "
    "1–23. https://doi.org/10.5194/essd-15-1-2023 [database: doi:10.5281/zenodo.7348242].",
    "Wesson, R. L., Melnick, D., Cisternas, M., Moreno, M., & Ely, L. L. (2015). Vertical deformation through a complete "
    "seismic cycle at Isla Santa María, Chile. Nature Geoscience, 8(7), 547–551. https://doi.org/10.1038/ngeo2468",
    "Nishimura, T. (2014). Pre-, co-, and post-seismic deformation of the 2011 Tohoku-oki earthquake and its implication to "
    "a paradox in short-term and long-term deformation. Journal of Disaster Research, 9(3), 294–302.",
    "Ikeda, Y., Okada, S., & Tajikara, M. (2012). Long-term strain buildup in the northeast Japan arc-trench system and its "
    "implications for gigantic strain-release events. Journal of the Geological Society of Japan, 118(5), 294–312. "
    "https://doi.org/10.5575/geosoc.2012.0018",
    "Ota, Y., & Omura, A. (1991). Late Quaternary shorelines in the Japanese islands. The Quaternary Research (Daiyonki-Kenkyu), "
    "30, 175–186.",
    "Minoura, K., & Nakaya, S. (1991). Traces of tsunami preserved in inter-tidal lacustrine and marsh deposits: some examples "
    "from northeast Japan. Journal of Geology, 99, 265–287.",
    "Shibazaki, B. (2023). Progress in modeling the Tohoku-oki megathrust earthquake cycle and associated crustal "
    "deformation processes. Progress in Earth and Planetary Science, 10, 43. https://doi.org/10.1186/s40645-023-00575-x",
    "Elliott, J. R., Jolivet, R., González, P. J., Avouac, J.-P., Hollingsworth, J., Searle, M. P., & Stevens, V. L. (2016). Himalayan megathrust geometry and relation to topography revealed by the Gorkha "
    "earthquake. Nature Geoscience, 9, 174–180. https://doi.org/10.1038/ngeo2623",
    "Grandin, R., Doin, M.-P., Bollinger, L., Pinel-Puysségur, B., Ducret, G., Jolivet, R., & Sapkota, S. N. (2012). Long-term growth of the Himalaya inferred from interseismic InSAR measurement. Geology, 40, "
    "1059–1062. https://doi.org/10.1130/G33154.1",
    "Jackson, M., & Bilham, R. (1994). Constraints on Himalayan deformation inferred from vertical velocity fields in Nepal "
    "and Tibet. Journal of Geophysical Research, 99(B7), 13897–13912. https://doi.org/10.1029/94JB00714",
    "Wang, K., & Fialko, Y. (2018). Observations and modeling of coseismic and postseismic deformation due to the 2015 Mw 7.8 "
    "Gorkha (Nepal) earthquake. Journal of Geophysical Research: Solid Earth, 123, 761–779. "
    "https://doi.org/10.1002/2017JB014620",
    "Malatesta, L. C., et al. (2025). Landscape signature of seismogenic faults in the off and onshore domains of the Noto "
    "Peninsula in Japan's back-arc. Geophysical Research Letters, 52, e2025GL116602. https://doi.org/10.1029/2025GL116602",
    "Goto, H., Yamanaka, T., Makita, T., Iwasa, Y., Ogura, T., & Kagohara, K. (2026). Coast uplifted by nearby "
    "shore-parallel active submarine faults during the 2024 Mw 7.5 Noto Peninsula earthquake. Geomorphology, 493, 110069. "
    "https://doi.org/10.1016/j.geomorph.2025.110069",
    "Fox-Kemper, B., et al. (2021). Ocean, cryosphere and sea level change. In Climate Change 2021: The Physical Science Basis "
    "(IPCC AR6 WGI), Chapter 9. Cambridge University Press.",
]:
    d.add_paragraph(r, style="List Bullet")
P("Bibliographic details checked against Crossref on 12 December 2026.", size=9, color=(90, 90, 90))
d.save(DOC); print("written", DOC)
