"""Merge the TBET manuscript draft (from the TBEI.docx chat export) with the H1, H2 and H3
analysis write-ups into one manuscript: E:/TBEI/TBET_Manuscript_merged.docx.

- Sections 1-3 and 6-8 come from the draft, with its placeholders filled from the results.
- Sections 4-5 are copied element by element (paragraphs, tables, images) from the
  three TBET_Data_and_Analysis_H*.docx files.
- Every table and figure reference is renumbered in order of first mention; supplementary
  tables and figures are moved to a Supplementary Information section.
"""
import copy
import html
import json
import io
import re
import unicodedata
import zipfile
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from docx.text.paragraph import Paragraph

ROOT = Path(__file__).resolve().parent
DRAFT = Path(r"C:/Users/user/Downloads/TBEI.docx")
OUT = ROOT / "TBET_Manuscript_final.docx"
CHECKLIST = ROOT / "TBET_submission_checklist.md"
SRC = {k: Document(ROOT / f"TBET_Data_and_Analysis_{k}.docx") for k in ("H1", "H2", "H3")}

# ======================================================================= draft paragraphs
# The manuscript draft lives in the chat export TBEI.docx. Its manuscript part (title to last reference) is cached
# in draft_manuscript.json so the build also works where the export is not available (e.g. the GitHub repository).
DRAFT_JSON = ROOT / "draft_manuscript.json"
if DRAFT.exists():
    x = zipfile.ZipFile(DRAFT).read("word/document.xml").decode("utf8")
    items = re.findall(r"(<w:tbl>.*?</w:tbl>|<w:p[ >].*?</w:p>)", x[x.index("<w:body>"):], flags=re.S)
    draft = []
    for it in items:
        if it.startswith("<w:tbl"):
            draft.append(("", False, True))
            continue
        t = html.unescape("".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", it)))
        draft.append((t, "<w:numPr>" in it, False))
    s0 = next(i for i, d in enumerate(draft) if d[0].startswith("Tectonic Border Equilibrium: Quantifying"))
    s1 = next(i for i, d in enumerate(draft) if d[0].startswith("Willett, S. D."))
    draft = draft[s0:s1 + 1]
    DRAFT_JSON.write_text(json.dumps(draft, ensure_ascii=False, indent=0), encoding="utf-8")
else:
    draft = [tuple(d) for d in json.loads(DRAFT_JSON.read_text(encoding="utf-8"))]
REPO_URL = "https://github.com/SophisticatedStupid/TBEI"


def didx(prefix, start=0):
    return next(i for i, d in enumerate(draft) if i >= start and d[0].startswith(prefix))


def drange(a, b):
    """draft paragraphs from the one starting with a (inclusive) to the one starting with b (exclusive)."""
    i = didx(a)
    return draft[i:didx(b, i + 1)]


LATEX = [(r"$\dot{u}_{LT}$", "u̇_LT"), (r"$T_{rec}$", "T_rec"), (r"$\tau^{m}_j$", "τᵐ_j")]
EQ = {
    "TEI_{v,i}": "TEI_v,i = (Δz_co + Δz_inter + Δz_post) / (|Δz_co| + |Δz_inter| + |Δz_post|)",
    "Delta z_{net}": "Δz_net ≈ u̇_LT · T_rec",
    "TEI}_{A,i}": "TEI_A,i = (A⁺_i − A⁻_i) / (A⁺_i + A⁻_i)",
}

# ======================================================================= output document
doc = Document()
st = doc.styles["Normal"]
st.font.name = "Calibri"
st.font.size = Pt(11)
body = doc.element.body
SECT = body.find(qn("w:sectPr"))
REF = re.compile(r"\b(Tables?|Figures?) (S?)(\d+)([ab]?)\b")


def tokenise(text, src):
    """Replace 'Table 3b' / 'Figure S2' / 'Figure 4a' by a source-tagged token."""
    def f(m):
        kind, s, num, suf = m.group(1), m.group(2), m.group(3), m.group(4)
        if kind.endswith("s"):
            return m.group(0)
        if src in ("H2", "H3", "D") and kind == "Table" and not s and num == "1":
            key_src = "H1"                                  # Table 1 is the H1 dataset table
        else:
            key_src = src
        if kind == "Table":
            key, panel = f"{num}{suf}", ""
        else:
            key, panel = num, suf
        return f"⟦{kind}|{s}|{key_src}:{key}|{panel}⟧"
    return REF.sub(f, text)


def tok_element(el, src):
    for t in el.iter(qn("w:t")):
        if t.text:
            t.text = tokenise(t.text, src)


def add_el(el):
    SECT.addprevious(el)
    return el


def para(text="", style=None, bold=False, italic=False, size=None, src="D", align=None, color=None):
    p = doc.add_paragraph(style=style)
    if text:
        r = p.add_run(tokenise(text, src))
        r.bold, r.italic = bold, italic
        if size:
            r.font.size = Pt(size)
        if color:
            r.font.color.rgb = RGBColor(*color)
    if align is not None:
        p.alignment = align
    return p


def heading(text, level):
    return doc.add_heading(text, level)


def bullets(lines, src="D"):
    for ln in lines:
        para(ln, style="List Bullet", src=src)


def clean(t):
    for a, b in LATEX:
        t = t.replace(a, b)
    return t


def emit_draft(rows, replace=None, skip=()):
    """write draft paragraphs; numbered lines become headings, LIST lines bullets."""
    replace = replace or {}
    for text, is_list, is_tbl in rows:
        if is_tbl or not text.strip():
            continue
        if any(text.startswith(sk) for sk in skip):
            continue
        for k, v in replace.items():
            if k.lstrip("@") in text:
                text = v if k.startswith("@") else text.replace(k, v)
        if text.startswith("$$"):
            eq = next((v for k, v in EQ.items() if k in text), text.strip("$"))
            para(eq, italic=True, align=WD_ALIGN_PARAGRAPH.CENTER)
            continue
        text = clean(text)
        m = re.match(r"^(\d+(?:\.\d+)*)\.?\s+[A-Z]", text)
        if m and not is_list and len(text) < 100:
            heading(text, min(m.group(1).count(".") + 1, 3))
        elif is_list:
            para(text, style="List Bullet")
        else:
            para(text)


# ---------------------------------------------------------------- copying from the H docs
def els(src):
    return list(SRC[src].element.body.iterchildren())


def find(src, prefix, start=0):
    E = els(src)
    for i in range(start, len(E)):
        if E[i].tag == qn("w:p") and Paragraph(E[i], SRC[src]).text.startswith(prefix):
            return i
    raise KeyError(f"{src}: {prefix}")


def copy_range(src, i0, i1, exclude=(), rename=None):
    """copy body elements [i0, i1) of a source doc, fixing image relationships."""
    E = els(src)
    sp = SRC[src].part
    out = []
    for i in range(i0, i1):
        if i in exclude or E[i].tag == qn("w:sectPr"):
            continue
        el = copy.deepcopy(E[i])
        for blip in el.iter(qn("a:blip")):
            rid = blip.get(qn("r:embed"))
            blob = sp.related_parts[rid].blob
            new_rid, _ = doc.part.get_or_add_image(io.BytesIO(blob))
            blip.set(qn("r:embed"), new_rid)
        tok_element(el, src)
        if rename and el.tag == qn("w:p"):
            p = Paragraph(el, doc)
            for a, b in rename.items():
                if p.text.startswith(a):
                    for t in el.iter(qn("w:t")):
                        t.text = t.text.replace(a, b)
        out.append(add_el(el))
    return out


SI = []                                   # (token key, [elements]) moved to the supplement


def stash(src, idxs):
    E = els(src)
    group = []
    for i in idxs:
        el = copy.deepcopy(E[i])
        for blip in el.iter(qn("a:blip")):
            rid = blip.get(qn("r:embed"))
            new_rid, _ = doc.part.get_or_add_image(io.BytesIO(SRC[src].part.related_parts[rid].blob))
            blip.set(qn("r:embed"), new_rid)
        tok_element(el, src)
        group.append(el)
    SI.append(group)


# ======================================================================= title, abstract
heading(draft[0][0], 0)
para("Khan Tahsin Abrar\nDepartment of Geography and Environment, Shahjalal University of Science and Technology\n"
     "ORCID: 0009-0009-4631-6768 · khan.tahsin.abrar.kta@gmail.com")

heading("Abstract", 1)
ABSTRACT = (
    "Plate boundaries create land through uplift, arc volcanism and accretion, and destroy it through subsidence, "
    "tsunami erosion and ground failure, yet many people live there. We propose Tectonic Border Equilibrium Theory "
    "(TBET), formalised as a dimensionless Tectonic Equilibrium Index (TEI) that measures whether land change over a "
    "given time window is net-creative, net-destructive or balanced. Using PB2002 plate boundaries, last-interglacial "
    "shorelines, seismic-cycle geodesy, gridded population and every M ≥ 6 earthquake since 1960, we test whether people "
    "concentrate near boundaries (H1), whether land balance differs by boundary type (H2), and whether adaptive capacity "
    "moderates the \"tectonic tax\" of earthquake deaths and losses (H3). One-third of the world's population lives "
    "within 200 km of a plate boundary, on 15% of the land. With climate, terrain and coast held fixed, density is "
    "up to 120–130% higher near continental collision boundaries and rifts, but not near subduction or transform boundaries; "
    "measurable tectonic benefits, chiefly range-front relief, explain 13–22% of the collision excess. Coasts near every "
    "boundary type have risen about 0.2 mm/yr since the last interglacial, yet over single subduction-zone cycles they "
    "are near equilibrium (TEI ≈ +0.1) although decadal windows give −1. Since 1960, people near boundaries have died in "
    "earthquakes at 12–21 times the rate in plate interiors, and each doubling of income cuts deaths by a third but the "
    "loss ratio by only a fifth. TBET reframes plate boundaries as zones of time-scale-dependent balance and supports "
    "including long-term land-level change in resilience planning.")
assert len(ABSTRACT.split()) <= 250, len(ABSTRACT.split())
para(ABSTRACT)
para(draft[didx("Keywords:")][0])
heading("Highlights", 2)
HL = ["A dimensionless index quantifies net land creation vs. loss at plate boundaries",
      "Single earthquakes create and destroy land; long-term change is a small residual",
      "Density is ~120% higher near collision belts; measured benefits explain <25%",
      "Earthquake deaths fall with income faster than losses: the tax shifts to money",
      "The framework links seismic-cycle geodesy to long-term coastal planning"]
assert all(len(h) <= 85 for h in HL), [len(h) for h in HL]
bullets(HL)

# ======================================================================= 1-3 from the draft
emit_draft(drange("1. Introduction", "3.4 Tectonic tax"),
           replace={"[Replace with computed values.]": "At Isla Santa María the observed 1835–2010 cycle gives "
                    "TEI_v = +0.11 (Section 5.3.2).",
                    "@A⁺ and A⁻ are derived from satellite shoreline change.":
                    "A⁺ and A⁻ can be derived from satellite shoreline change, attributing changes to tectonics only "
                    "within event-affected windows or where vertical motion is independently documented. In this "
                    "paper TEI_A is evaluated only for the 2024 Noto earthquake, from mapped uplift and SAR shoreline "
                    "change (Section 6.3); a global areal index is left for future work."})
# 3.4 from H3, renamed, then the draft's B paragraph
i0, i1 = find("H3", "3.4 Tectonic tax"), find("H3", "4.5 Loss and adaptation")
copy_range("H3", i0, i1, rename={"3.4 Tectonic tax (revised definition)": "3.4 Tectonic tax and tectonic benefit"})
para("The tectonic benefit B_j is a composite of proxies plausibly produced by tectonic activity:")
bullets(["volcanic and young fertile soils (Andosol fraction)", "spring and groundwater availability",
         "orographic precipitation", "topographic relief", "natural harbours", "mineral resources"])
para("Each is standardised and combined by principal component analysis. The proxies used for each component are "
     "described in Section 4.4.1.")
emit_draft(drange("3.5 Hypotheses", "Figure 1 ["),
           replace={"distance to coast, river access and soil quality": "distance to coast, river access and terrain"})
doc.add_picture(str(ROOT / "fig1_tbet_concept.png"), width=Cm(16.5))
doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
para("Figure 1. The TBET framework. (a) Land-creating (green) and land-destroying (red) processes at a convergent plate "
     "boundary, and the settlement trade-off between tectonic benefits B and the tectonic tax τ. (b) Vertical motion of a "
     "coastal point through repeated seismic cycles, using values like those observed at Isla Santa María (Wesson et al., "
     "2015): about 1.5 m of interseismic subsidence and 1.8 m of coseismic uplift per ~175-year cycle. The same coast gives "
     "TEI_v = −1 over a decade between earthquakes, about +0.1 over one cycle, and is net-creative over many cycles.",
     italic=True, size=9)

# ======================================================================= 4 methods
heading("4. Data and methods", 1)
copy_range("H1", find("H1", "4.1 Study domain"), find("H1", "4.4 Settlement model"))      # 4.1, 4.2 + Table 1
para("Long-term vertical rates come from WALIS v1.0 (Rovere et al., 2023) and seismic-cycle inputs from the published "
     "studies listed in Table S2; both are described in Section 4.3. The data used for the tectonic-tax analysis (H3) "
     "are listed below.", src="H2")
h3d = find("H3", "Table 1 (continued)")
copy_range("H3", h3d - 1, h3d + 1)                                                        # H3 data table + caption
copy_range("H2", find("H2", "4.3 Computing TEI"), find("H2", "5.3 Tectonic Equilibrium"),
           rename={"4.3 Computing TEI (revised)": "4.3 Computing TEI"})
copy_range("H1", find("H1", "4.4 Settlement model"), find("H1", "4.6 Robustness"))        # 4.4, 4.4.1
copy_range("H3", find("H3", "4.5 Loss and adaptation"), find("H3", "5.4 Tectonic tax"),
           exclude=set(range(h3d - 2, h3d + 1)),
           rename={"4.5 Loss and adaptation model (H3), revised": "4.5 Loss and adaptation model (H3)"})
copy_range("H1", find("H1", "4.6 Robustness"), find("H1", "4.7 Code"))
heading("4.7 Code and reproducibility", 2)
para("All analysis is in Python 3.13 (NumPy, pandas, GeoPandas, rasterio, scikit-learn, statsmodels, LightGBM, SHAP, "
     "libpysal/esda, python-docx). Three folders reproduce every number, table and figure from the raw downloads: "
     "tbet_h1 (H1 and the benefit mediation, scripts 01–11), tbet_h2 (H2, scripts 10–12) and tbet_h3 (H3, scripts "
     "13–17). Each has a README giving download sources and run order. The code, derived tables, figures and "
     f"manuscript build scripts are kept in the GitHub repository {REPO_URL} (private during review; access on request) "
     "and will be archived on Zenodo at publication [Zenodo DOI].")

# ======================================================================= 5 results
heading("5. Results", 1)
a, b = find("H1", "5.1 Global distribution"), find("H1", "Abstract sentence")
E1 = els("H1")
s_fig2 = find("H1", "Figure S2.")
s_tab1 = find("H1", "Table S1.")
s_fig4 = find("H1", "Figure S4.")
s_tab4 = find("H1", "Table S4.")
s_tab5 = find("H1", "Table S5.")
moved = {s_fig2 - 1, s_fig2, s_tab1, s_tab1 + 1, s_fig4 - 1, s_fig4, s_tab4, s_tab4 + 1, s_tab5, s_tab5 + 1}
copy_range("H1", a, b, exclude=moved)
for grp in ([s_tab1, s_tab1 + 1], [s_tab4, s_tab4 + 1], [s_tab5, s_tab5 + 1], [s_fig2 - 1, s_fig2],
            [s_fig4 - 1, s_fig4]):
    stash("H1", grp)
a, b = find("H2", "5.3 Tectonic Equilibrium"), find("H2", "Numbers for Section 6")
copy_range("H2", a, b)
t2 = find("H2", "Table S2.")
stash("H2", [t2, t2 + 1])
a, b = find("H3", "5.4 Tectonic tax"), find("H3", "Summary for the abstract")
t3 = find("H3", "Table S3.")
copy_range("H3", a, b, exclude={t3 - 1, t3})
stash("H3", [t3 - 1, t3])

# ======================================================================= 6 case studies (draft + H2 numbers)
H2txt = {Paragraph(e, SRC["H2"]).text[:4]: Paragraph(e, SRC["H2"]).text
         for e in els("H2")[find("H2", "Numbers for Section 6"):find("H2", "Additions to 7.4")] if e.tag == qn("w:p")}
chile = H2txt["6.1 "].split("with: ", 1)[1]
japan = H2txt["6.2 "].split("add: ", 1)[1]
noto = H2txt["6.3 "].split("Add that ", 1)[1]
himal = H2txt["6.4 "].split("add: ", 1)[1]
emit_draft(drange("6. Case studies", "7. Discussion"),
           replace={"@[Insert computed TEI_v": chile,
                    "Planning based on either alone would be misleading.":
                        "Planning based on either alone would be misleading. " + japan,
                    "More than 15 fishing ports were left raised and unusable.":
                        "More than 15 fishing ports were left raised and unusable. " + noto[0].upper() + noto[1:],
                    " [Optional extension: a delta-scale TEI_A analysis.]": "",
                    "contribute episodically to this uplift.":
                        "contribute episodically to this uplift. In our analysis " + himal})

# ======================================================================= 7 discussion
heading("7. Discussion", 1)
emit_draft(drange("7.1 Equilibrium", "7.2 Why people"),
           replace={"[Link to the H2 results.]":
                    "The H2 results bear this out (Section 5.3). Over a single subduction-zone cycle the two "
                    "best-documented coasts, Isla Santa María and Oshika, have TEI_v ≈ +0.1, while decadal and "
                    "centennial windows at the same sites give −1 to −0.4. Over 10⁵ years coasts near every boundary "
                    "type are net-creative at a few tenths of a millimetre per year. Collision belts depart from this "
                    "pattern: they are net-creative even over one cycle, and their equilibrium is between uplift and "
                    "erosion rather than uplift and subsidence."})
heading("7.2 Why people accept the tectonic tax", 2)
para("H1 holds for continental collision boundaries and rifts but not for subduction or transform boundaries "
     "(Section 5.2). This is consistent with Jackson's (2006) observation that cities formed at mountain fronts for water "
     "and fertile land, and with Force's (2008) statistical association for ancient civilisations. TBET adds a "
     "quantitative trade-off, benefits B against cost τ. But the benefits we can measure globally explain only part of "
     "the settlement excess (Section 5.2.1). Range-front relief and mineral deposits absorb 13–22% of the collision "
     "excess, while volcanic soils, groundwater and orographic rainfall absorb none. The remaining excess may reflect "
     "benefits our proxies miss, such as alluvial fans, spring lines and trade corridors, or historical persistence "
     "unrelated to tectonics.")
p72 = [Paragraph(e, SRC["H3"]).text for e in els("H3")[find("H3", "Section 7.2 replacement"):] if e.tag == qn("w:p")][1]
p72 = p72.replace("Force's (2008) observation that long-lived civilisations lay away from boundaries may reflect a "
                  "pre-modern world in which the tax was paid in lives.",
                  "Force's pattern may reflect a pre-modern world in which the tax was paid in lives.")
assert "Force's pattern" in p72
para("Force's further finding, that the longest-lasting civilisations lay farthest from boundaries, suggests the tax "
     "can accumulate. Whether modern adaptive capacity changes that balance is the question H3 addresses. " + p72 +
     " The steeper fall of deaths than of losses with income agrees with cross-country studies of disaster mortality "
     "(Kahn, 2005; Toya & Skidmore, 2007) and damage (Kellenberg & Mobarak, 2008). Here it is measured at fixed hazard "
     "and exposure, event by event, and set against the tectonic setting.",
     src="H3")
emit_draft(drange("7.3 Implications", "7.4 Limitations"))
heading("7.4 Limitations", 2)
lim = [d[0] for d in drange("7.4 Limitations", "8. Conclusions")[1:] if d[1]]
lim = [l for l in lim if not l.startswith(("Global risk models", "["))]
lim = [("TEI_A is evaluated only for Noto 2024. A global areal index from satellite shoreline change, with tectonic "
        "and non-tectonic change separated, remains to be done.") if l.startswith("Separating tectonic") else l
       for l in lim]
bullets(lim)
for src, start, stop in [("H1", "Additions to 7.4", "Data availability"),
                         ("H2", "Additions to 7.4", "Table S2."),
                         ("H3", "Limitations to add", "Data availability")]:
    E = els(src)
    for e in E[find(src, start) + 1:find(src, stop)]:
        if e.tag == qn("w:p"):
            para(Paragraph(e, SRC[src]).text, style="List Bullet", src=src)

# ======================================================================= 8 conclusions
emit_draft(drange("8. Conclusions", "Declarations"),
           replace={"@[Summarise the main quantitative findings": (
               "Near continental collision boundaries and rifts, population density is roughly double what climate, "
               "terrain and coast predict, and range-front relief rather than volcanic soils or water explains a "
               "minority of that excess. Coasts at all boundary types are net-creative over 10⁵ years but close to "
               "equilibrium over single subduction-zone cycles, so whether a boundary looks constructive or "
               "destructive depends on the time window. People near boundaries pay a tectonic tax in earthquake "
               "deaths an order of magnitude above plate interiors, and higher income and better governance lower "
               "that tax in lives faster than in money.")})

# ======================================================================= declarations
heading("Declarations", 1)
para("CRediT author statement: Khan Tahsin Abrar: conceptualisation, methodology, formal analysis, data curation, "
     "writing (original draft, review and editing), visualisation.")
para("Funding: This research received no specific grant. [Confirm.]")
para("Competing interests: The author declares no competing interests.")
para("Data availability: All input data are public: PB2002 (Bird, 2003); GHS-POP R2023A (Schiavina et al., 2023); "
     "WorldClim 2.1 (Fick & Hijmans, 2017); Natural Earth; SoilGrids 2.0 (Poggio et al., 2021); the Smithsonian "
     "Holocene volcano list; WHYMAP (BGR & UNESCO, 2008); USGS major mineral deposits (Schulz & Briskey, 2005); "
     "WALIS v1.0 (Rovere et al., 2023; Zenodo "
     "10.5281/zenodo.7348242); USGS ComCat; the NOAA NCEI Significant Earthquake Database; World Bank WDI and WGI "
     "(Kaufmann et al., 2011); the Maddison Project 2023 (Bolt & van Zanden, 2024); FRED CPIAUCSL; and the GEM Global Seismic Hazard Map v2023.1 (Zenodo "
     "10.5281/zenodo.8409647, CC BY-NC-SA 4.0). Sources and versions are given in Table 1, Table 1 (continued) and "
     f"Section 4.3. Code and derived data are in the GitHub repository {REPO_URL} (private during review; access on "
     "request) and will be archived on Zenodo at publication [Zenodo DOI].")
para("Declaration of generative AI use: During preparation of this work the author used Claude (Anthropic) to assist "
     "with structuring and drafting text and with writing and running the analysis code. The author reviewed and edited "
     "all content and takes full responsibility for the publication.")
para("Licence of preprint: CC BY 4.0 (Version 1.0, 10 July 2025, superseded by this manuscript).")

# ======================================================================= post-copy text fixes
FIX = {"follows the IPCC AR6 likely range": "follows the IPCC AR6 likely range (Fox-Kemper et al., 2021)",
       "pre-2011 decade, -0.42": "pre-2011 decade, −0.42",
       "collision and rift band (⟦Table||H1:3b|⟧).": "collision and rift band (⟦Table||H1:3b|⟧; ⟦Figure|S|H1:4|⟧)."}
for t in body.iter(qn("w:t")):
    for a_, b_ in FIX.items():
        if t.text and a_ in t.text and b_ not in t.text:
            t.text = t.text.replace(a_, b_)

# ======================================================================= references
refs = [d[0] for d in draft[didx("References") + 1:]]
for src, start in [("H1", "References to add"), ("H2", "References to add"), ("H3", "References to add")]:
    E = els(src)
    refs += [Paragraph(e, SRC[src]).text for e in E[find(src, start) + 1:] if e.tag == qn("w:p")]
refs = [r.strip() for r in refs if r.strip() and not r.startswith(("Verify volume", "Bibliographic details"))
        and "[Title:" not in r]


def rkey(r):
    m = re.match(r"^(.+?)\((\d{4}|n\.d\.)", r)
    head = (m.group(1) if m else r[:40]).split(",")[0].split("&")[0].strip().lower()
    year = m.group(2) if m else ""
    head = unicodedata.normalize("NFKD", head).encode("ascii", "ignore").decode()
    return head, year, r[:60].lower()


seen, uniq = set(), []
for r in sorted(refs, key=lambda r: rkey(r)):
    k = rkey(r)
    kk = (k[0], k[1], re.sub(r"\W", "", r.lower())[:45])
    if any(kk[0] == s[0] and kk[1] == s[1] and (kk[2][:25] == s[2][:25]) for s in seen):
        continue
    seen.add(kk)
    uniq.append(r)

# drop references not cited anywhere in the body text
body_text = "\n".join(p.text for p in doc.paragraphs) + "\n".join(
    t.text or "" for g in SI for e in g for t in e.iter(qn("w:t")))
for tb in doc.tables:
    for row in tb.rows:
        for cell in row.cells:
            body_text += "\n" + cell.text
cited, uncited = [], []
for r in uniq:
    surname = re.split(r"[,(]", r)[0].strip()
    surname = surname.split(" ")[-1] if surname.startswith(("U.S.", "NOAA", "Global", "Natural", "Geospatial",
                                                             "BGR")) else surname
    m = re.search(r"\((\d{4})", r)
    yr = m.group(1) if m else ""
    first = re.split(r"[,(&]", r)[0].strip()
    probe = {"U.S. Geological Survey": "ComCat", "NOAA National Centers for Environmental Information": "NCEI",
             "Global Volcanism Program": "Holocene volcano", "Natural Earth": "Natural Earth",
             "Geospatial Information Authority of Japan": "GSI", "BGR": "WHYMAP"}
    key = next((v for k, v in probe.items() if r.startswith(k)), None)
    ok = (key in body_text) if key else (first in body_text and (yr in body_text))
    if r.startswith("[Authors to confirm] (2023)"):
        ok = "Prog. Earth Planet. Sci." in body_text
    (cited if ok else uncited).append(r)
# ---------------------------------------------------------------- Crossref corrections (crossref_check.py)
CORR = {
    "Bolt, J., & van Zanden": "Bolt, J., & van Zanden, J. L. (2024). Maddison-style estimates of the evolution of the "
        "world economy: a new 2023 update. Journal of Economic Surveys, 39(2), 631–671. https://doi.org/10.1111/joes.12618",
    "Fox-Kemper, B.": "Fox-Kemper, B., et al. (2021). Ocean, cryosphere and sea level change. In Climate Change 2021: "
        "The Physical Science Basis. Contribution of Working Group I to the Sixth Assessment Report of the "
        "Intergovernmental Panel on Climate Change (pp. 1211–1362). Cambridge University Press. "
        "https://doi.org/10.1017/9781009157896.011",
    "Global Volcanism Program": "Global Volcanism Program (2024). Volcanoes of the World (v. 5.x). Smithsonian "
        "Institution. [insert the version number and DOI shown on volcano.si.edu; the site was unavailable on "
        "12 December 2026]",
    "Ke, G.": "Ke, G., Meng, Q., Finley, T., Wang, T., Chen, W., Ma, W., Ye, Q., & Liu, T.-Y. (2017). LightGBM: a highly "
        "efficient gradient boosting decision tree. Advances in Neural Information Processing Systems, 30, 3146–3154.",
    "Lundberg, S. M.": "Lundberg, S. M., & Lee, S.-I. (2017). A unified approach to interpreting model predictions. "
        "Advances in Neural Information Processing Systems, 30, 4765–4774.",
    "Malatesta, L. C.": "Malatesta, L. C., et al. (2025). Landscape signature of seismogenic faults in the off and "
        "onshore domains of the Noto Peninsula in Japan's back-arc. Geophysical Research Letters, 52(24), e2025GL116602. "
        "https://doi.org/10.1029/2025GL116602",
    "Schulz, K. J.": "Schulz, K. J., & Briskey, J. A. (2005). Major mineral deposits of the world. U.S. Geological "
        "Survey Open-File Report 2005-1294. Reston, Virginia: U.S. Geological Survey.",
    "Rovere, A.": "Rovere, A., et al. (2023). The World Atlas of Last Interglacial Shorelines (version 1.0). Earth "
        "System Science Data, 15, 1–23. https://doi.org/10.5194/essd-15-1-2023. Database: "
        "https://doi.org/10.5281/zenodo.7348242",
    "NOAA National Centers": "NOAA National Centers for Environmental Information (n.d.). NCEI/WDS Global Significant "
        "Earthquake Database. https://doi.org/10.7289/V5TD9V7K. Accessed 12 December 2026.",
}
DOI_EXTRA = {"Kellenberg, D. K.": "10.1016/j.jue.2007.05.003", "Vargas, G.": "10.5027/andgeoV38n1-a12",
             "Bird, P.": "10.1029/2001GC000252"}
import csv as _csv
_rep = list(_csv.DictReader(open(ROOT / "crossref_report.csv", encoding="utf-8")))
fixed = []
for r in cited:
    for k, v in CORR.items():
        if r.startswith(k):
            r = v
    r = re.sub(r"\bdoi:\s*(10\.)", r"https://doi.org/\1", r)
    if "doi.org" not in r.lower():
        doi = next((v for k, v in DOI_EXTRA.items() if r.startswith(k)), None)
        if not doi:
            row = next((x for x in _rep if x["reference"][:60] == r[:60]), None)
            if row and row["status"] == "OK" and row.get("cr_doi"):
                doi = row["cr_doi"]
        if doi:
            r = r.rstrip(". ") + ". https://doi.org/" + doi
    fixed.append(r)
cited = fixed
heading("References", 1)
for r in cited:
    para(r, style="List Bullet")

# ======================================================================= renumber tables and figures
SEQ = {}


def number_tokens(elements_iter):
    order = {("Table", ""): [], ("Table", "S"): [], ("Figure", ""): [], ("Figure", "S"): []}
    for t in elements_iter:
        for m in re.finditer(r"⟦(Table|Figure)\|(S?)\|([^|]+)\|([ab]?)⟧", t.text or ""):
            k = (m.group(1), m.group(2))
            if m.group(3) not in order[k]:
                order[k].append(m.group(3))
    return order


main_ts = list(body.iter(qn("w:t")))
si_ts = [t for g in SI for e in g for t in e.iter(qn("w:t"))]
order = number_tokens(main_ts + si_ts)
# Table 1 (continued) must stay Table 1; the concept figure (draft) is Figure 1
for k, lst in order.items():
    for n, key in enumerate(lst, 1):
        SEQ[(k[0], k[1], key)] = n


def detok(t):
    def f(m):
        n = SEQ[(m.group(1), m.group(2), m.group(3))]
        return f"{m.group(1)} {m.group(2)}{n}{m.group(4)}"
    t.text = re.sub(r"⟦(Table|Figure)\|(S?)\|([^|]+)\|([ab]?)⟧", f, t.text)


# supplementary section, ordered by new number (tables first, then figures)
heading("Supplementary Information", 1)


def si_rank(g):
    txt = "".join(t.text or "" for e in g for t in e.iter(qn("w:t")))
    m = re.search(r"⟦(Table|Figure)\|S\|([^|]+)\|", txt)
    return (0 if m.group(1) == "Table" else 1, SEQ[(m.group(1), "S", m.group(2))])


for g in sorted(SI, key=si_rank):
    for e in g:
        add_el(e)
for t in body.iter(qn("w:t")):
    if t.text and "⟦" in t.text:
        detok(t)

# ======================================================================= author checklist
_all = [p.text for p in doc.paragraphs]
ABS_WORDS = len(" ".join(_all[_all.index("Abstract") + 1:next(i for i, x in enumerate(_all) if x.startswith("Keywords:"))]).split())
left = sorted(set(x for x in re.findall(r"\[[^\]]{3,200}\]", "\n".join(p.text for p in doc.paragraphs))
                  if "=" not in x and x not in ("[deaths]",) and not re.match(r"^\[\d+:", x)))
CK = ["# TBET manuscript: submission checklist", "",
      f"Manuscript: {OUT.name} (built by merge_manuscript.py on 12 December 2026).", "",
      "## Open items still marked in square brackets in the manuscript"] + [f"- {x}" for x in left] + [
      "", "## Other items",
      f"- Code and outputs are in the private GitHub repository {REPO_URL}. Before submission, either make it public or "
      "give reviewers access; at publication archive a release on Zenodo (GitHub-Zenodo integration) and insert the "
      "DOI in Section 4.7 and the data availability statement.",
      "- Confirm the funding statement and the generative-AI declaration wording with the target journal.",
      f"- The abstract is {ABS_WORDS} words (Earth's Future limit 250; Communications Earth & Environment 150-200).",
      "- Three case-study inputs rest on abstracts only (Wesson et al. 2015; Jackson & Bilham 1994; Noto emerged area, "
      "Goto et al. 2026): see the verification column of Table S1.",
      "- References were checked against Crossref on 12 December 2026 (crossref_report.csv). Datasets, software and "
      "reports not indexed by Crossref (GHSL, Natural Earth, WHYMAP, GSI 2024, ComCat, NCEI, GEM hazard map) were "
      "checked against their landing pages or metadata where reachable."]
if uncited:
    CK += ["", "## References removed because they are no longer cited"] + [f"- {x}" for x in uncited]
CHECKLIST.write_text("\n".join(CK) + "\n", encoding="utf-8")

for t in body.iter(qn("w:t")):
    if t.text and "⟦" in t.text:
        detok(t)
doc.save(OUT)
print("saved", OUT)
print("table order:", {k: v for k, v in order.items()})
print("uncited refs:", len(uncited))
for r in uncited:
    print("  -", r[:90])
print("cited refs:", len(cited))
print("open items:", left)
