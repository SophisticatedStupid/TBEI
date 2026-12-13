"""Merge the TBET manuscript draft (from the TBEI.docx chat export) with the H1, H2 and H3
analysis write-ups into one manuscript: TBET_Manuscript_final.docx (next to this script).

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
import pandas as pd

ROOT = Path(__file__).resolve().parent
DRAFT = Path(r"C:/Users/user/Downloads/TBEI.docx")
OUT = ROOT / "TBET_Manuscript_final.docx"
CHECKLIST = ROOT / "TBET_submission_checklist.md"
SRC = {k: Document(ROOT / f"TBET_Data_and_Analysis_{k}.docx") for k in ("H1", "H2", "H3")}
TITLE = "Tectonic Border Equilibrium: linking land balance, settlement and the earthquake toll at plate boundaries"

# ======================================================================= H4 link results (tbet_link/18)
# Every number quoted in the H4 text, abstract and highlights is read from these files at build time.
LINK = ROOT / "tbet_link" / "outputs"
LT = pd.read_csv(LINK / "t11_link_tests.csv").set_index(["test", "statistic"])
LR = pd.read_csv(LINK / "t11b_link_robustness.csv")
LC = pd.read_csv(LINK / "t11c_link_by_class.csv").set_index("lb_class")
BS = pd.read_csv(LINK / "t12_balance_sheet.csv")
N_LINK = int(LT.n_sites.iloc[0])
H1O, H3O = ROOT / "tbet_h1" / "outputs", ROOT / "tbet_h3" / "output"
MED = pd.read_csv(H1O / "t10_mediation.csv")
CFE = pd.read_csv(H1O / "t11_country_fe.csv")
T2M = pd.read_csv(H1O / "t2_h1_ols_pop2020.csv")
IMP = pd.read_csv(H3O / "t8e_loss_imputation.csv").set_index("sample")
IMED = IMP.loc["Imputed: class median"]
CS = pd.read_csv(H1O / "t10d_component_shares.csv").set_index("component")


def medshare(b, band):
    r = MED[(MED.boundary == b) & (MED.band_km == band)].iloc[0]
    return 100 * r.share_M2


CCB_S = [medshare("Continental collision", b) for b in ("0-50", "50-100", "100-200")]
H1_FE_HI = max(CFE[(CFE.boundary.isin(["Continental collision", "Divergent / rift"])) &
                   CFE.band_km.isin(["0-50", "50-100"])].pct_diff)
H1_MAIN_LO = min(T2M[(T2M.boundary.isin(["Continental collision", "Divergent / rift"])) &
                     T2M.band_km.isin(["0-50", "50-100"])].pct_diff)
H1_LO = min(CFE[(CFE.boundary.isin(["Continental collision", "Divergent / rift"])) &
                CFE.band_km.isin(["0-50", "50-100"])].pct_diff)
H1_HI = max(T2M[(T2M.boundary.isin(["Continental collision", "Divergent / rift"])) &
                T2M.band_km.isin(["0-50", "50-100"])].pct_diff)


def pf(p, n=2000):
    return "p < 0.001" if p < 0.001 else f"p = {p:.3f}" if p < 0.01 else f"p = {p:.2f}"


def rt(test, stat="rho", ci=True, p=False):
    r = LT.loc[(test, stat)]
    s_ = f"{r.est:+.2f}".replace("-", "−")
    if ci:
        s_ += f" (95% CI {r.lo95:+.2f} to {r.hi95:+.2f})".replace("-", "−")
    if p:
        s_ += f", Holm-adjusted {pf(r.p_holm)}"
    return s_


def rtc(test, stat="rho"):
    """'+0.59; 95% CI +0.33 to +0.76' for use inside parentheses"""
    r = LT.loc[(test, stat)]
    return f"{r.est:+.2f}; 95% CI {r.lo95:+.2f} to {r.hi95:+.2f}".replace("-", "−")


def cls(name, col):
    return LC.loc[next(i for i in LC.index if i.startswith(name)), col]


def rob_range(test, stat="rho"):
    v = LR[(LR.test == test) & (LR.statistic == stat)]
    return v.est.min(), v.est.max(), int((v.lo95 > 0).sum()), int((v.hi95 < 0).sum()), len(v)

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


PRE = {"H3": [(re.compile(r"Table 1 \(continued\)"), "Table 1b")],
       "H1": [(re.compile(r"\bTable 2\b(?![\dab])"), "Table S2")],
       "D": [(re.compile(r"Table 1 \(continued\)"), "Table 1b")]}


def tokenise(text, src):
    """Replace 'Table 3b' / 'Figure S2' / 'Figure 4a' by a source-tagged token."""
    for rx, rep in PRE.get(src, []):
        text = rx.sub(rep, text)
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


def df_table(df, caption, src, font=8, si=False, widths=None):
    """caption (above, italic 9 pt) + table from a DataFrame; returns the two elements (moved to SI if si)."""
    cap = para(caption, italic=True, size=9, src=src)
    tb = doc.add_table(rows=1, cols=len(df.columns))
    tb.style = "Light Grid Accent 1"
    for j, c in enumerate(df.columns):
        cell = tb.rows[0].cells[j]
        cell.text = ""
        r = cell.paragraphs[0].add_run(str(c))
        r.bold, r.font.size = True, Pt(font)
    for _, row in df.iterrows():
        cells = tb.add_row().cells
        for j, v in enumerate(row.values):
            cells[j].text = ""
            txt = "" if (isinstance(v, float) and v != v) else str(v)
            cells[j].paragraphs[0].add_run(txt).font.size = Pt(font)
    if widths:
        for row in tb.rows:
            for j, w in enumerate(widths):
                row.cells[j].width = Cm(w)
    if si:
        for el in (cap._p, tb._tbl):
            el.getparent().remove(el)
        SI.append([cap._p, tb._tbl])
    return cap, tb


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
            para(text.strip("$").strip(), align=WD_ALIGN_PARAGRAPH.CENTER)     # LaTeX; becomes an equation later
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
heading(TITLE, 0)
para("Khan Tahsin Abrar\nDepartment of Geography and Environment, Shahjalal University of Science and Technology\n"
     "ORCID: 0009-0009-4631-6768 · khan.tahsin.abrar.kta@gmail.com")

heading("Abstract", 1)
ABSTRACT = (
    "Plate boundaries make and unmake land, and a third of humanity lives within 200 km of one. We propose Tectonic "
    "Border Equilibrium Theory (TBET), a framework that reads three quantities at the same places: land balance, as a "
    "Tectonic Equilibrium Index (TEI) running from −1 (only loss in a window) to +1 (only gain); settlement "
    "relative to geography; and the \"tectonic tax\" of earthquake deaths and losses. Using PB2002 plate boundaries, "
    "302 last-interglacial shoreline sites, seismic-cycle geodesy at four sites, gridded population and every damaging "
    "earthquake since 1960, we test four hypotheses. With climate, terrain and coast held fixed, density is "
    + f"{H1_MAIN_LO:.0f}–{H1_HI:.0f}% higher near continental collision boundaries and rifts ({H1_LO:.0f}–{H1_FE_HI:.0f}% "
    "within countries), but the "
    "collision excess is mainly Asian and no boundary type stands out conclusively against randomly rotated networks "
    "(H1). Coasts near subduction, collision and rift boundaries have risen about 0.2 mm/yr since the last "
    "interglacial; the one fully observed subduction cycle is near balance (TEI = +0.11), while its interseismic "
    "decades give −1 (H2). People near boundaries die in earthquakes at 12–21 times the interior rate. Income "
    "lowers deaths and, once unreported losses are counted, losses at similar rates, contrary to the predicted shift "
    "of the tax from lives to money (H3). At " + str(N_LINK) + " coastal sites, coasts that gained land over 10⁵ "
    "years have the highest hazard, death rates and losses (rank correlations "
    + f"{min(LT.loc[(t, 'rho')].est for t in ('L3', 'L4', 'L5')):.2f}–{max(LT.loc[(t, 'rho')].est for t in ('L3', 'L4', 'L5')):.2f}"
    + ") but not more people than geography predicts (H4). Land creation and the tectonic tax share a cause; "
    "settlement does not follow new land.")
assert abs(IMED.difference) < 0.2 and IMED.d_lo < 0 < IMED.d_hi, "H3 wording assumes no contrast after imputation"
assert len(ABSTRACT.split()) <= 250, len(ABSTRACT.split())
para(ABSTRACT)
para(draft[didx("Keywords:")][0])
heading("Highlights", 2)
HL = ["TEI reads land balance, settlement and earthquake losses at the same places",
      "Coasts that gained land over 10⁵ yr carry the most seismic hazard and deaths",
      "Settlement does not follow land creation; it peaks at range fronts and rifts",
      "One observed subduction cycle is near balance (TEI ≈ +0.1); its decades give −1",
      "Income lowers earthquake deaths and losses alike once unreported losses count"]
assert all(len(h) <= 85 for h in HL), [len(h) for h in HL]
bullets(HL)

# ======================================================================= 1-3 from the draft
INTRO_FIX = {
    "@This paper proposes such a framework, Tectonic Border Equilibrium Theory (TBET).": (
        "This paper proposes such a framework, Tectonic Border Equilibrium Theory (TBET). We use 'theory' in the sense "
        "of a small set of linked, falsifiable propositions, not a single model. Its central claim is that plate "
        "boundaries are zones of dynamic equilibrium between land-creating and land-destroying processes, and that "
        "whether a segment looks net-creative, net-destructive or balanced depends on the time window. Human settlement "
        "there can be read as accepting a persistent \"tectonic tax\" (deaths and losses) in exchange for \"tectonic "
        "benefits\" such as water, fertile soils, relief and coastal resources. The framework is useful only if these "
        "quantities can be measured on the same places and shown to be related; TBET therefore commits to a test that "
        "links them (H4) and would be reduced to three separate descriptions if that test failed."),
    "@We formalise TBET as a dimensionless": (
        "We formalise land balance as a dimensionless Tectonic Equilibrium Index (TEI) and measure it at two time "
        "scales: its long-term numerator at 302 last-interglacial coastal sites, and the full index over seismic cycles "
        "at four sites."),
    "@We test three falsifiable hypotheses": (
        "We test, at global scale, whether people concentrate near boundaries beyond what geography predicts (H1) and "
        "whether adaptive capacity changes the earthquake toll they pay (H3)."),
    "@We illustrate the framework with case studies": (
        "We link the parts: at the same coastal places we test whether long-term land balance co-locates with seismic "
        "hazard, the observed tax and settlement (H4), and we summarise every quantity by boundary type in one balance "
        "sheet. Case studies of subduction, intraplate-reverse and collisional settings illustrate the time-scale "
        "dependence."),
}
emit_draft(drange("1. Introduction", "2. Background and"), replace=INTRO_FIX)
para("Scope. We do not map land creation and loss globally. Land balance is measured where it has been observed: as "
     "long-term vertical rates at coastal sites, as full seismic-cycle budgets at four sites, and as an areal budget for "
     "one event (Noto 2024). The global analyses concern people and losses, and H4 joins them to land balance only "
     "where land balance is known.")
emit_draft(drange("2. Background and", "TBET addresses"),
           replace={"Over many seismic cycles, a small fraction of deformation becomes permanent.":
                    "Over many seismic cycles, a small fraction of deformation becomes permanent, in some settings "
                    "through particular earthquakes, such as those straddling the Moho beneath the central Andean "
                    "coast (Melnick, 2016).",
                    "Modern risk models now quantify expected losses globally (Silva et al., 2020).":
                    "Modern risk models now quantify expected losses globally (Silva et al., 2020). Global analyses "
                    "also show that physiography, climate and coastal access explain much of where people live and "
                    "where economic activity concentrates (Small and Cohen, 2004; Henderson et al., 2018), so any "
                    "tectonic effect must be measured net of these. Event-level studies have linked earthquake "
                    "mortality to income, inequality, corruption and earthquake propensity (Anbarci et al., 2005; "
                    "Escaleras et al., 2007; Keefer et al., 2011)."})
para("a test of whether land balance, settlement and the cost of earthquakes coincide in the same places",
     style="List Bullet")
para("TBET addresses these four gaps.")
emit_draft(drange("3. Conceptual framework", "3.4 Tectonic tax"),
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
           replace={"distance to coast, river access and soil quality": "distance to coast, river access and terrain",
                    "(GDP per capita, building-code enforcement)": "(GDP per capita, government effectiveness)"})
para("H4 (link). Land balance co-locates with the tectonic tax and with settlement. Coasts that are net-creative over "
     "10⁵ years have (a) higher seismic hazard and a higher observed tax, because the deformation that builds land also "
     "produces the earthquakes; and (b), if new land is itself a benefit, more people than geography predicts.",
     style="List Bullet")
heading("3.6 How the hypotheses fit together", 2)
para("The four hypotheses are one argument read in four directions. H2 asks where, and over which time window, land "
     "is made or lost. H1 asks where people are. H3 asks what they pay and what changes the price. H4 asks whether "
     "these are the same places: whether the coasts that gain land are the coasts that pay the tax, and whether people "
     "are drawn to them. Each part can fail on its own terms. H2 fails if TEI does not change with the time window; H1 "
     "if density near boundaries is no higher than geography predicts; H3 if deaths and losses fall equally with "
     "income; H4a if land balance is unrelated to hazard and the tax; H4b if it is unrelated to settlement. The "
     "framework adds something beyond its parts only if H4a holds, and we report H4 whatever its outcome (Section 5.5).")
doc.add_picture(str(ROOT / "fig1_tbet_concept.png"), width=Cm(16.5))
doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
para("Figure 1. The TBET framework. (a) Land-creating (green) and land-destroying (red) processes at a convergent plate "
     "boundary, and the settlement trade-off between tectonic benefits B and the tectonic tax τ. (b) Vertical motion of a "
     "coastal point through repeated seismic cycles, using values like those observed at Isla Santa María (Wesson et al., "
     "2015): about 1.45 m of interseismic subsidence and 1.8 m of coseismic uplift per ~175-year cycle. The same coast gives "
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
heading("4.6 Linking land balance, settlement and the tax (H4)", 2)
para("H4 is tested where land balance has been measured globally: at the WALIS last-interglacial sites of Section 4.3. "
     "Each site carries its long-term vertical rate, the numerator of TEI over ~10⁵ years. Around each site we take "
     "the land cells of the H1 grid within 50 km and compute, for the same cells: (L1) settlement excess beyond "
     "geography, the mean residual of the H1 model with controls only (no boundary terms); (L2) settlement excess "
     "beyond boundary proximity, the mean residual of the full H1 model; (L3) seismic hazard, the population-weighted "
     "GEM PGA; and, from the cell-level allocation of Section 4.5, (L4) the fatality tax τᵐ and (L5) the economic tax τ "
     "for 1960–2023. Of the 302 sites, " + str(N_LINK) + " have land, people and a hazard value within 50 km.")
para("The headline statistic is the Spearman rank correlation between the site rate and each outcome. Ranks are "
     "robust to the skewed rates (a few sites rise faster than 1 mm/yr) and to the many sites with no recorded deaths. "
     "A within-setting version, the slope of outcome rank on rate rank with fixed effects for the nearest boundary type, "
     "asks whether land balance carries information beyond boundary type. Linear slopes (OLS for L1–L3, Poisson PML "
     "with a person-year or GDP-year offset for L4–L5) are reported in the Supplement. Sites cluster along a few coasts "
     "and their 50 km neighbourhoods overlap, so all intervals come from a bootstrap that resamples 10° blocks of sites "
     "(41 blocks, 2,000 draws); p-values are two-sided and Holm-adjusted across L1–L5. The tests were defined after "
     "H1–H3 had been estimated, and all are reported. Robustness checks vary the neighbourhood (25 and 100 km), drop "
     "sites poleward of 50° (glacial isostatic adjustment) and plate-interior sites, leave out in turn each of the five "
     "best-sampled countries, and replace each site rate by the median of its indicators' lower 95% bounds, which "
     "penalises the preservation bias toward uplifted indicators (Section 5.3.1).", src="L")
copy_range("H1", find("H1", "4.6 Robustness"), find("H1", "4.7 Code"), rename={"4.6 Robustness": "4.7 Robustness"})
heading("4.8 Code and reproducibility", 2)
para("All analysis is in Python 3.13 (NumPy, pandas, GeoPandas, rasterio, scikit-learn, statsmodels, LightGBM, SHAP, "
     "libpysal/esda, python-docx). Four folders reproduce every number, table and figure from the raw downloads: "
     "tbet_h1 (H1 and the benefit mediation, scripts 01–11), tbet_h2 (H2, scripts 10–12), tbet_h3 (H3, scripts "
     "13–17) and tbet_link (H4 and the balance sheet, script 18, which reads the processed outputs of the other three). Each has a README giving download sources and run order. The code, derived tables, figures and "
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
s_pop = find("H1", "Table 2. Population")
moved = {s_fig2 - 1, s_fig2, s_tab1, s_tab1 + 1, s_fig4 - 1, s_fig4, s_tab4, s_tab4 + 1, s_tab5, s_tab5 + 1,
         s_pop, s_pop + 1, s_pop + 2}
copy_range("H1", a, b, exclude=moved)
for grp in ([s_pop, s_pop + 1, s_pop + 2], [s_tab1, s_tab1 + 1], [s_tab4, s_tab4 + 1], [s_tab5, s_tab5 + 1], [s_fig2 - 1, s_fig2],
            [s_fig4 - 1, s_fig4]):
    stash("H1", grp)
a, b = find("H2", "5.3 Tectonic Equilibrium"), find("H2", "Numbers for Section 6")
copy_range("H2", a, b)
t2 = find("H2", "Table S2.")
stash("H2", [t2, t2 + 1])
a, b = find("H3", "5.4 Tectonic tax"), find("H3", "Summary for the abstract")
t3 = find("H3", "Table S3.")
t3b = find("H3", "Table S3b.")
copy_range("H3", a, b, exclude={t3 - 1, t3, t3b - 1, t3b})
stash("H3", [t3b - 1, t3b])
stash("H3", [t3 - 1, t3])

# ======================================================================= 5.5 H4: linking land balance, settlement, tax
heading("5.5 Linking land balance, settlement and the tax (H4)", 2)
B = BS.set_index("Boundary type")
sub_, ccb_, tf_, div_ = (B.loc[k] for k in ("Subduction / oceanic convergent", "Continental collision", "Transform",
                                            "Divergent / rift"))
int_ = B.iloc[-1]
first = lambda v: str(v).split(" (")[0]
para(f"Table 1 sets the results of H1–H3 side by side. Subduction margins have the highest population-weighted "
     f"hazard ({sub_['Population-weighted PGA (g)']:.2f} g) and the largest share of net-creative coasts "
     f"({sub_['Sites net-creative (> +0.1 mm/yr), %']}%), yet fewer people near them than geography predicts. "
     f"Collision boundaries combine a large settlement excess ({first(ccb_['Strongest H1 band effect, % (band; placebo p)'])}% "
     f"at {str(ccb_['Strongest H1 band effect, % (band; placebo p)']).split('(')[1].split(' km')[0].replace('-', '–')} km) with mostly net-creative coasts ({ccb_['Sites net-creative (> +0.1 mm/yr), %']}%) and a death rate of "
     f"{ccb_['Deaths per 100,000 per yr']:.2f} per 100,000 per year, and rifts look similar. Transform margins are the "
     f"closest to balance over 10⁵ years ({first(tf_['Long-term rate since MIS 5e, mm/yr (sites)'])} mm/yr) and carry a "
     f"settlement deficit, but the highest death rate ({tf_['Deaths per 100,000 per yr']:.2f}), most of it from Haiti "
     f"2010. Plate interiors are the only setting whose coasts have, on balance, lost height "
     f"({first(int_['Long-term rate since MIS 5e, mm/yr (sites)']).replace('-', '−')} mm/yr) and they pay a tax an order of magnitude "
     f"lower. By boundary type, the clear contrast is between active margins, which gain height and pay the tax, and "
     f"plate interiors, which do neither; among the boundary types the ordering is loose, since the margins closest to "
     f"balance, transforms, have the highest death rate. Five classes cannot show whether land balance and the tax "
     f"vary together, so H4 tests this place by place.", src="L")
bs_tab = BS.copy()
for c_, f_ in (("Population-weighted PGA (g)", "{:.2f}"), ("Deaths per 100,000 per yr", "{:.2f}"),
               ("Recorded loss, % of GDP", "{:.3f}")):
    bs_tab[c_] = bs_tab[c_].map(lambda v: f_.format(v))
bs_tab.loc[bs_tab.index[-1], "Deaths per 100,000 per yr"] = f"{BS.iloc[-1]['Deaths per 100,000 per yr']:.3f}"
for c_ in ("Strongest H1 band effect, % (band; placebo p)", "Long-term rate since MIS 5e, mm/yr (sites)"):
    bs_tab[c_] = bs_tab[c_].map(lambda v: str(v).replace("-", "−").replace("0−50", "0–50").replace("50−100", "50–100")
                                .replace("100−200", "100–200").replace("200−500", "200–500"))
bs_tab["People within 200 km, 2020 (M)"] = bs_tab["People within 200 km, 2020 (M)"].map(
    lambda v: "—" if v != v else f"{v:,.0f}")
bs_tab.columns = ["Boundary type", "People within 200 km, 2020 (M)", "Largest H1 band effect, % (band; placebo p)",
                  "Long-term rate since MIS 5e, mm/yr (sites)", "Net-creative sites (> +0.1 mm/yr), %",
                  "Seismic-cycle TEI_v (Section 5.3.2)", "Population-weighted PGA (g)", "Deaths per 100,000 per yr",
                  "Recorded loss, % of GDP"]
df_table(bs_tab, "Table 1. Boundary balance sheet: settlement (H1), land balance (H2) and the tectonic tax (H3) by "
         "boundary type. H1: the band with the largest absolute effect in the controlled model, with its one-sided "
         "rotation-placebo p in the direction of the effect. Long-term rates: median of WALIS sites within 300 km of "
         "the boundary type (interior: > 300 km). Tax: cells nearest each boundary type within 500 km, 1960–2023 "
         "(interior: > 500 km).", src="L", font=7.5)
L3, L4, L5 = (LT.loc[(t, "rho")] for t in ("L3", "L4", "L5"))
W3, W4, W5 = (LT.loc[(t, "rho_within")] for t in ("L3", "L4", "L5"))
para(f"Long-term land balance and the tectonic tax co-locate (Table 2; Figure 1). Across the {N_LINK} coastal sites, "
     f"the faster a coast has risen since the last interglacial, the stronger the shaking its population is exposed to "
     f"(ρ = {rtc('L3')}), the higher its earthquake death rate (ρ = {rtc('L4')}) and the larger its recorded "
     f"losses relative to output (ρ = {rtc('L5')}); all three remain significant after Holm adjustment. The association is not "
     f"only a contrast between active margins and plate interiors. Within boundary types the rank slopes are "
     f"{rt('L4', 'rho_within')} for the fatality tax and {rt('L5', 'rho_within')} for the economic tax, although for "
     f"hazard the within-type slope ({rtc('L3', 'rho_within')}) is not significant. Grouped by land balance, the "
     f"{int(cls('Net-creative', 'n_sites'))} net-creative sites (> +0.1 mm/yr) have a median PGA of "
     f"{cls('Net-creative', 'pga'):.2f} g, a death rate of {cls('Net-creative', 'tau_m'):.2f} per 100,000 per year and "
     f"losses of {cls('Net-creative', 'tau_pct'):.2f}% of GDP, against {cls('Near balance', 'pga'):.2f} g, "
     f"{cls('Near balance', 'tau_m'):.2f} and {cls('Near balance', 'tau_pct'):.2f}% at the "
     f"{int(cls('Near balance', 'n_sites'))} near-balance sites and {cls('Net-destructive', 'pga'):.3f} g, "
     f"{cls('Net-destructive', 'tau_m'):.2f} and {cls('Net-destructive', 'tau_pct'):.2f}% at the "
     f"{int(cls('Net-destructive', 'n_sites'))} net-destructive sites.", src="L")
rob = {t: rob_range(t) for t in ("L1", "L2", "L3", "L4", "L5")}
robw = {t: rob_range(t, "rho_within") for t in ("L1", "L2", "L3", "L4", "L5")}
nchk = rob["L4"][4]
def holds(k, n):
    return "in every one" if k == n else f"in all but {n - k}" if n - k == 1 else f"in {k} of the {n}"


pl_h = LR[(LR.spec == "Plate-interior sites dropped") & (LR.test == "L3") & (LR.statistic == "rho")].iloc[0]
para(f"The two tax correlations survive every robustness check, and the hazard correlation all but one (Table S1). "
     f"Across the {nchk} checks the between-site rank correlation ranges from {rob['L3'][0]:.2f} to {rob['L3'][1]:.2f} "
     f"for hazard, {rob['L4'][0]:.2f} to {rob['L4'][1]:.2f} for the fatality tax and {rob['L5'][0]:.2f} to "
     f"{rob['L5'][1]:.2f} for the economic tax. Its 95% interval excludes zero in every check for both taxes; for "
     f"hazard the exception is the sample without plate-interior sites, where the correlation falls to "
     f"{pl_h.est:.2f} (95% CI {pl_h.lo95:.2f} to {pl_h.hi95:.2f}). Within boundary types the slopes for the two taxes "
     f"stay positive in every check ({robw['L4'][0]:.2f} to {robw['L4'][1]:.2f} and {robw['L5'][0]:.2f} to "
     f"{robw['L5'][1]:.2f}), with intervals excluding zero in {robw['L4'][2]} and {robw['L5'][2]} of the {nchk} "
     f"(Table S2). They hold when each site rate is replaced by its conservative lower bound, so they are not an "
     f"artefact of the preservation bias toward uplifted indicators, and when Japan, the best-sampled country, is left "
     f"out. Linear slopes are positive for hazard but imprecise for the two taxes, whose site values are dominated by a "
     f"few large events (Table S3).".replace("-0.", "−0."), src="L")
# guard: the wording above must match the numbers
assert rob["L4"][2] == nchk and rob["L5"][2] == nchk, "tax robustness wording no longer matches the results"
assert rob["L3"][2] == nchk - 1, "hazard robustness wording no longer matches the results"
assert robw["L4"][0] > 0 and robw["L5"][0] > 0, "within-type tax wording no longer matches the results"
for t_ in ("L3", "L4", "L5"):
    assert LT.loc[(t_, "rho")].p_holm < 0.05, "H4a wording assumes significant tax and hazard correlations"
assert LT.loc[("L3", "rho_within")].lo95 < 0 < LT.loc[("L4", "rho_within")].lo95, "within-type wording changed"
W1, W2 = LT.loc[("L1", "rho_within")], LT.loc[("L2", "rho_within")]
para(f"Settlement does not follow land creation. Between sites, the rank correlation of the long-term rate with "
     f"settlement excess beyond geography is {rt('L1')}, and with excess beyond boundary proximity {rt('L2')}. Within "
     f"boundary types both are negative ({rtc('L1', 'rho_within')}; and {rtc('L2', 'rho_within')}), but neither survives "
     f"Holm adjustment (adjusted {pf(W1.p_holm)} and {pf(W2.p_holm)}), and across the robustness checks the "
     f"within-type correlation ranges from {robw['L1'][0]:.2f} to {robw['L1'][1]:.2f}, with an interval that includes "
     f"zero in {robw['L1'][4] - robw['L1'][3]} of {robw['L1'][4]} checks. If anything, the faster-rising coasts of a "
     f"given boundary type are less densely settled than geography predicts; they are certainly not more."
     .replace("-0.", "−0."), src="L")
assert all(LT.loc[(t_, st_)].p_holm >= 0.05 for t_ in ("L1", "L2") for st_ in ("rho", "rho_within")), \
    "H4b wording assumes no significant settlement association"
lt = []
NAMES = {"L1": "Settlement excess beyond geography", "L2": "Settlement excess beyond boundary proximity",
         "L3": "Seismic hazard (population-weighted PGA)", "L4": "Fatality tax τᵐ", "L5": "Economic tax τ"}
for t in ("L1", "L2", "L3", "L4", "L5"):
    a_, w_ = LT.loc[(t, "rho")], LT.loc[(t, "rho_within")]
    f2 = lambda r: f"{r.est:+.2f} ({r.lo95:+.2f} to {r.hi95:+.2f})".replace("-", "−")
    lt.append({"Test": t, "Outcome (same 50 km neighbourhood)": NAMES[t], "Rank correlation ρ (95% CI)": f2(a_),
               "Holm p": pf(a_.p_holm).replace("p = ", "").replace("p ", ""),
               "Within boundary type: rank slope (95% CI)": f2(w_),
               "Holm p ": pf(w_.p_holm).replace("p = ", "").replace("p ", "")})
df_table(pd.DataFrame(lt), f"Table 2. H4: does long-term land balance co-locate with settlement and the tectonic "
         f"tax? Spearman rank correlation between the MIS 5e vertical rate of {N_LINK} WALIS sites and each outcome, "
         f"and the within-type version (slope of outcome rank on rate rank with nearest-boundary-type fixed effects). "
         f"95% intervals from a 10° block bootstrap (2,000 draws); p-values two-sided and Holm-adjusted across "
         f"L1–L5.", src="L", font=8)
doc.add_picture(str(LINK / "fig7_link.png"), width=Cm(16.5))
doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
para("Figure 1. Long-term land balance against settlement and the tectonic tax at the same coastal places. (a) "
     "Population density relative to the H1 geography-only prediction (exponentiated mean residual; 1 = as predicted) "
     "and (b) population-weighted seismic hazard within 50 km of each WALIS site, against the site's vertical rate since MIS 5e; colours "
     "give the nearest boundary type. (c) Earthquake deaths per 100,000 people per year and (d) recorded losses as % "
     "of GDP, 1960–2023, for sites grouped by land balance. ρ: Spearman rank correlation with 10° block-bootstrap 95% "
     "intervals.", italic=True, size=9, src="L")
heading("5.5.1 What the link means for TBET", 3)
para("H4a is supported and H4b is not. The coasts where land is made are the coasts where the tax is paid, and the "
     "two are not coincident maps but products of the same deformation: permanent coastal uplift is the residue of "
     "the earthquake cycles that produce the shaking (Sections 2.2 and 5.3.2). People, however, are not drawn to new "
     "coastal land. The settlement excess of H1 lies at continental range fronts and rifts, where the measurable "
     "benefit is relief rather than emergent land (Section 5.2.1), and at the coasts the land-making process arrives "
     "with the tax but without a settlement premium. All H4 results are associations between places.", src="L")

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
                    "The H2 results bear this out (Section 5.3). The one fully observed subduction cycle, at Isla Santa "
                    "María, has TEI_v = +0.11 (+0.30 if the cycle is cut at the 1835 rather than the 2010 earthquake), "
                    "while decadal and centennial windows there and at Oshika give −1 to −0.4. Over 10⁵ years coasts "
                    "near subduction, collision and rift boundaries are net-creative at a few tenths of a millimetre "
                    "per year. Collision belts depart from this pattern: they appear net-creative even over one cycle, "
                    "although much of that uplift is elastic, and their long-term equilibrium is between uplift and "
                    "erosion rather than uplift and subsidence. Because a small permanent fraction forces a small cycle "
                    "index, the cycle values measure that fraction rather than test balance independently; the time-"
                    "window dependence and the long-term sign by boundary type are the testable content."})
heading("7.2 Land creation and the tectonic tax share a cause", 2)
para("H4 is what turns TBET from three descriptions into one framework. On coasts with a last-interglacial record, "
     "the places that have gained land over 10⁵ years are the places with the strongest shaking and the highest "
     "observed death and loss rates (Section 5.5). That is the expected physical link, since permanent uplift is the "
     "small residual of the same seismic cycles that generate the tax (Sections 2.2 and 5.3.2); we are not aware of an "
     "earlier test of it against observed deaths and losses. It has a practical use: last-interglacial shoreline elevations exist for many "
     "coasts without long instrumental records, and fast long-term uplift marks coasts likely to carry a high tax. The "
     "link is weaker within boundary types than between them, so it complements rather than replaces hazard models. "
     "The negative result for settlement matters as much. People near boundaries are not paying the tax in exchange "
     "for new land: on coasts, land creation brings the tax without a settlement premium, and the 2024 Noto uplift, "
     "which added about 4.4 km² of land and left more than 15 ports unusable, is the event-scale version of the same "
     "pattern (Section 6.3).")
heading("7.3 Why people accept the tectonic tax", 2)
para("H1 holds, with the cautions of Section 5.2.2, for continental collision boundaries and rifts but not for "
     "subduction or transform boundaries (Section 5.2). This is consistent with Jackson's (2006) observation that cities formed at mountain fronts for water "
     "and fertile land, and with Force's (2008) statistical association for ancient civilisations. TBET adds a "
     "quantitative trade-off, benefits B against cost τ. But the benefits we can measure globally explain only part of "
     "the settlement excess (Section 5.2.1). The seven benefit proxies together absorb "
     f"{min(CCB_S):.0f}–{max(CCB_S):.0f}% of the collision excess, mostly through range-front relief, which also partly "
     "defines a range front, and mineral deposits; volcanic soils and orographic rainfall absorb none, and groundwater, "
     "although it raises density, absorbs very little. The remaining excess may reflect "
     "benefits our proxies miss, such as alluvial fans, spring lines and trade corridors, or historical persistence "
     "unrelated to tectonics.")
p72 = [Paragraph(e, SRC["H3"]).text for e in els("H3")[find("H3", "Section 7.2 replacement"):] if e.tag == qn("w:p")][1]
p72 = p72.replace("Force's (2008) observation that long-lived civilisations lay away from boundaries may reflect a "
                  "pre-modern world in which the tax was paid in lives.",
                  "Force's pattern may reflect a pre-modern world in which the tax was paid in lives.")
assert "Force's pattern" in p72
para("Force's further finding, that the longest-lasting civilisations lay farthest from boundaries, suggests the tax "
     "can accumulate. Whether modern adaptive capacity changes that balance is the question H3 addresses. " + p72 +
     " Earlier studies found that income, inequality, corruption and earthquake propensity shape earthquake mortality "
     "(Kahn, 2005; Anbarci et al., 2005; Escaleras et al., 2007; Keefer et al., 2011) and that damage responds to income "
     "differently (Toya & Skidmore, 2007; Kellenberg & Mobarak, 2008). Our event-level comparison of deaths and losses at "
     "fixed hazard and exposure shows how much the answer depends on which losses are reported: with reported losses "
     "alone deaths fall faster, and with unreported losses imputed they do not.",
     src="H3")
emit_draft(drange("7.3 Implications", "7.4 Limitations"),
           replace={"7.3 Implications for planning": "7.4 Implications for planning",
                    "@Coastal planning in tectonic regions typically considers sea-level rise":
                    "Regional sea-level projections now include vertical land motion, but usually as a present-day "
                    "rate carried forward. On active coasts that rate can be the opposite of the long-term one, and "
                    "it ignores the sudden steps of the seismic cycle. TBET suggests three changes:"})
heading("7.5 Limitations", 2)
lim = [d[0] for d in drange("7.4 Limitations", "8. Conclusions")[1:] if d[1]]
lim = [l for l in lim if not l.startswith(("Global risk models", "["))]
lim = [("TEI_A is evaluated only for Noto 2024. A global areal index from satellite shoreline change, with tectonic "
        "and non-tectonic change separated, remains to be done.") if l.startswith("Separating tectonic") else l
       for l in lim]
bullets(lim)
bullets(["Against randomly rotated boundary networks, no boundary type's settlement effect is significant after "
         "correction for multiple tests, and the collision effect is mainly Asian (Section 5.2). The H1 results rest on "
         "consistency across specifications rather than on any single significant coefficient."])
bullets(["H4 is tested only at the " + str(N_LINK) + " coastal WALIS sites, which sample uplifting coasts better than "
         "subsiding ones and say nothing about land balance inland. It uses the long-term rate, the numerator of TEI, "
         "because full seismic-cycle budgets exist for four sites only.",
         "H4 is an association between places. Site neighbourhoods overlap and a site's tax can rest on one or two "
         "events; the block bootstrap and leave-one-country-out checks address dependence, not confounding by other "
         "properties of active coasts. Its tests were defined after H1–H3 had been estimated; all are reported."],
        src="L")
for src, start, stop in [("H1", "Additions to 7.4", "Data availability"),
                         ("H2", "Additions to 7.4", "Table S2."),
                         ("H3", "Limitations to add", "Data availability")]:
    E = els(src)
    for e in E[find(src, start) + 1:find(src, stop)]:
        if e.tag == qn("w:p"):
            para(Paragraph(e, SRC[src]).text, style="List Bullet", src=src)

# ======================================================================= 8 conclusions
emit_draft(drange("8. Conclusions", "Declarations"),
           replace={"@TBET reframes plate boundaries as zones of quantifiable dynamic equilibrium": (
               "TBET reframes plate boundaries as zones of dynamic equilibrium between land creation and destruction, "
               "rather than simply as hazard zones. The TEI measures this balance for any time window, and reading it "
               "together with settlement and loss at the same places is what joins the parts into one framework."),
                    "@[Summarise the main quantitative findings": (
               "Near continental collision boundaries and rifts, population density is roughly double what climate, "
               "terrain and coast predict, also within countries, although the collision excess is mainly Asian and "
               "not conclusive against randomly placed boundaries; range-front relief, groundwater and minerals rather "
               "than volcanic soils explain a minority of it. Coasts near subduction, collision and rift boundaries "
               "are net-creative over 10⁵ years, while the one fully observed subduction cycle is close to balance, so "
               "whether a boundary looks constructive or destructive depends on the time window. People near "
               "boundaries pay a tectonic tax in earthquake deaths an order of magnitude above plate interiors, and "
               "higher income lowers that tax in both lives and money. Where all three can be read at the same coastal places, the "
               "coasts that gained land over 10⁵ years are those with the strongest shaking and the highest death and "
               "loss rates, but not those with the most people: land creation and the tectonic tax share a cause, "
               "while settlement follows range fronts and rifts rather than new land.")})

# ======================================================================= declarations
heading("Declarations", 1)
para("CRediT author statement: Khan Tahsin Abrar: conceptualisation, methodology, formal analysis, data curation, "
     "writing (original draft, review and editing), visualisation.")
para("Funding: This research received no specific grant. [Confirm.]")
para("Competing interests: The author declares no competing interests.")
para("Data availability: All input data are public: PB2002 (Bird, 2003); GHS-POP R2023A (Schiavina et al., 2023); "
     "WorldClim 2.1 (Fick & Hijmans, 2017); Natural Earth (2024); SoilGrids 2.0 (Poggio et al., 2021); the Smithsonian "
     "Holocene volcano list (Global Volcanism Program, 2026); WHYMAP (BGR & UNESCO, 2008); USGS major mineral deposits (Schulz & Briskey, 2005); "
     "WALIS v1.0 (Rovere et al., 2023; Zenodo "
     "10.5281/zenodo.7348242); USGS ComCat (U.S. Geological Survey, 2017); the NOAA NCEI Significant Earthquake Database "
     "(NOAA National Centers for Environmental Information, n.d.); World Bank WDI and WGI "
     "(Kaufmann et al., 2011); the Maddison Project 2023 (Bolt & van Zanden, 2024); FRED CPIAUCSL; and the GEM Global Seismic Hazard Map v2023.1 (Zenodo "
     "10.5281/zenodo.8409647, CC BY-NC-SA 4.0). Sources and versions are given in Table 1, Table 1b and Section 4.3. "
     f"Code, derived tables and figures are in the GitHub repository {REPO_URL}; the processed cell- and event-level "
     "tables (about 120 MB) and the code are archived on Zenodo [Zenodo DOI].")
para("Declaration of generative AI use: During preparation of this work the author used Claude (Anthropic) to assist "
     "with structuring and drafting text and with writing and running the analysis code. The author reviewed and edited "
     "all content and takes full responsibility for the publication.")
para("Licence of preprint: CC BY 4.0 (Version 1.0, 10 July 2025, superseded by this manuscript).")

# ======================================================================= post-copy text fixes
FIX = {"follows the IPCC AR6 likely range": "follows the IPCC AR6 likely range (Fox-Kemper et al., 2021)",
       "so we leave it for a sensitivity check": "so it is not used here",
       "Here g indexes the four boundary groups and b the four distance bands.":
           "Here g indexes the four boundary groups and b the four distance bands, and x holds elevation, "
           "ruggedness, ln(1 + distance to coast), ln(1 + distance to river) and |latitude|.",
       "A- assumed": "A⁻ assumed",
       "(lgdp = log GDP per capita in thousand 2015 US$)": "(log GDP pc = log GDP per capita in thousand 2015 US$)",
       "Here f(M) is a quadratic in magnitude, and pop_k is": "Here f(M) is a quadratic in magnitude, μ_t are decade "
           "effects, and pop_k is",
       "(Section 7.4)": "(Section 7.5)",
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
refs += ["Melnick, D. (2016). Rise of the central Andean coast by earthquakes straddling the Moho. Nature Geoscience, "
         "9, 401–407. https://doi.org/10.1038/ngeo2683"]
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
    "Global Volcanism Program": "Global Volcanism Program (2026). Volcanoes of the World (v. 5.4.0; 7 Aug 2026). "
        "Distributed by Smithsonian Institution, compiled by Venzke, E. https://doi.org/10.5479/si.GVP.VOTW5-2026.5.4",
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
             "Plafker, G.": "10.1130/0016-7606(1970)81[1001:MOTCEO]2.0.CO;2",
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

# ======================================================================= H4 supplementary tables
def rob_table(stat):
    rows = []
    order = ["Main (R = 50 km)"] + list(dict.fromkeys(LR.spec))
    for sp in order:
        src_ = LT.reset_index() if sp.startswith("Main") else LR
        d = src_[(src_.statistic == stat) & ((src_.spec == sp) if "spec" in src_ else True)]
        if sp.startswith("Main"):
            d = LT.reset_index()
            d = d[d.statistic == stat]
        rec = {"Specification": sp, "Sites": int(d.n_sites.iloc[0])}
        for t in ("L1", "L2", "L3", "L4", "L5"):
            r = d[d.test == t].iloc[0]
            rec[t] = f"{r.est:+.2f} ({r.lo95:+.2f} to {r.hi95:+.2f})".replace("-", "−")
        rows.append(rec)
    return pd.DataFrame(rows)


df_table(rob_table("rho"), "Table S1. H4 robustness: Spearman rank correlation of the MIS 5e site rate with each "
         "outcome (95% interval from a 10° block bootstrap, 2,000 draws). L1 settlement excess beyond geography; L2 "
         "beyond boundary proximity; L3 hazard; L4 fatality tax; L5 economic tax. 'Without X': sites in country X left "
         "out. Conservative rate: median of the indicators' lower 95% bounds.", src="L", font=7, si=True)
df_table(rob_table("rho_within"), "Table S2. H4 robustness, within boundary types: slope of outcome rank on rate "
         "rank with nearest-boundary-type fixed effects (95% interval from a 10° block bootstrap).", src="L", font=7,
         si=True)
lin = []
for t in ("L1", "L2", "L3", "L4", "L5"):
    for st_, lab in (("linear", "no"), ("linear_FE", "yes")):
        r = LT.loc[(t, st_)]
        lin.append({"Test": t, "Model": "OLS" if t in ("L1", "L2", "L3") else "Poisson PML (offset)",
                    "Boundary-type FE": lab, "Slope per mm/yr": f"{r.est:+.2f}".replace("-", "−"),
                    "95% CI": f"{r.lo95:+.2f} to {r.hi95:+.2f}".replace("-", "−"),
                    "Holm p": pf(r.p_holm).replace("p = ", "").replace("p ", "")})
df_table(pd.DataFrame(lin), "Table S3. H4 with linear slopes. L1–L3: OLS of the outcome (log units) on the site rate; "
         "L4–L5: Poisson PML of deaths or losses with log person-years or log GDP-years as offset (slope = change in "
         "log rate per mm/yr). Intervals from a 10° block bootstrap; Holm adjustment within each model column.",
         src="L", font=8, si=True)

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
    caps = [e for e in g if e.tag == qn("w:p") and "".join(t.text or "" for t in e.iter(qn("w:t"))).startswith("⟦Table|S|")]
    rest = [e for e in g if e not in caps]
    for e in caps + rest:                      # each supplementary table: caption first, then the table
        add_el(e)
for t in body.iter(qn("w:t")):
    if t.text and "⟦" in t.text:
        detok(t)

# ======================================================================= author checklist
_all = [p.text for p in doc.paragraphs]
_i0 = next(i for i, x in enumerate(_all) if x.startswith("1. Introduction"))
_i1 = next(i for i, x in enumerate(_all) if x == "Declarations")
MAIN_WORDS = len(" ".join(_all[_i0:_i1]).split())
N_FIG = sum(1 for x in _all[:_i1] if re.match(r"^Figure \d+[ab]?\. ", x))
N_TAB = sum(1 for x in _all[:_i1] if re.match(r"^Table \d+[ab]?\. ", x))
assert N_FIG >= 7 and N_TAB >= 10, (N_FIG, N_TAB)
ABS_WORDS = len(" ".join(_all[_all.index("Abstract") + 1:next(i for i, x in enumerate(_all) if x.startswith("Keywords:"))]).split())
left = sorted(set(x for x in re.findall(r"\[[^\]]{3,200}\]", "\n".join(p.text for p in doc.paragraphs))
                  if "=" not in x and x not in ("[deaths]",) and not re.match(r"^\[\d+:", x)))
CK = ["# TBET manuscript: submission checklist", "",
      f"Manuscript: {OUT.name} (built by merge_manuscript.py on 12 December 2026).", "",
      "## Open items still marked in square brackets in the manuscript"] + [f"- {x}" for x in left] + [
      "", "## Other items",
      f"- Code and outputs are in the private GitHub repository {REPO_URL}. Before submission, either make it public or "
      "give reviewers access; at publication archive a release on Zenodo (GitHub-Zenodo integration) and insert the "
      "DOI in Section 4.8 and the data availability statement.",
      "- Confirm the funding statement and the generative-AI declaration wording with the target journal.",
      f"- The abstract is {ABS_WORDS} words (Earth's Future limit 250; Communications Earth & Environment 150-200).",
      "- Three case-study inputs rest on abstracts only (Wesson et al. 2015; Jackson & Bilham 1994; Noto emerged area, "
      "Goto et al. 2026): see the verification column of Table S1.",
      "- References were checked against Crossref on 12 December 2026 (crossref_report.csv). Datasets, software and "
      "reports not indexed by Crossref (GHSL, Natural Earth, WHYMAP, GSI 2024, ComCat, NCEI, GEM hazard map) were "
      "checked against their landing pages or metadata where reachable. References added in review were checked by "
      "web search (publisher, RePEc or repository pages) on 13 December 2026.",
      "- The Global Volcanism Program reference is set to v5.4.0 (7 Aug 2026), the version shown on volcano.si.edu in "
      "December 2026; confirm it matches the version you downloaded.",
      "- Licence of preprint: add the preprint server and the DOI of Version 1.0.",
      "- Reviewers must be able to run the code at review: deposit the processed tables (tbet_h1/data/processed/"
      "tbet_table.parquet and benefit.parquet, tbet_h3/data/processed/cell_tax.npz and h3_events.parquet) with the "
      "code on Zenodo now, reserve the DOI and insert it in Section 4.8 and the data availability statement.",
      "- tbet_h2/lit/malatesta2025.pdf is a '403 Forbidden' page, not the paper. Keep a copy of the GFZpublic full text "
      "cited as read in Table S1.",
      f"- Length: {MAIN_WORDS:,} words from the Introduction to the Conclusions (tables excluded), "
      f"{N_FIG} main figures and {N_TAB} main tables, about {MAIN_WORDS / 500 + N_FIG + N_TAB:.0f} AGU publication "
      "units (Earth's Future charges excess-length fees above 25). Candidates to move to the Supplement: the H1 "
      "robustness table, the mediation table and the H3 data table.",
      "- H3 changed in review: with unreported losses imputed from NCEI damage classes, deaths and losses fall equally "
      "with income (Section 5.4.2). The abstract, highlights, Discussion and Conclusions say so; keep them consistent "
      "if the H3 analysis is rerun.",
      "- The WHYMAP groundwater coding was corrected in review (tbet_h1/10_benefit_index.py); Table 3b, Tables S4-S5 "
      "and Section 5.2.1 use the corrected values."]
if uncited:
    CK += ["", "## References removed because they are no longer cited"] + [f"- {x}" for x in uncited]
CHECKLIST.write_text("\n".join(CK) + "\n", encoding="utf-8")

for t in body.iter(qn("w:t")):
    if t.text and "⟦" in t.text:
        detok(t)
# ======================================================================= presentation pass
# Runs after numbering. Every step checks what it changed, so a silent miss stops the build.
import subprocess
import tempfile
from lxml import etree

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
M_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"


def all_paragraphs():
    for p_ in body.iter(qn("w:p")):
        yield Paragraph(p_, doc)


# ---- 1. equations: plain-text or raw LaTeX equation paragraphs -> Word equations (OMML), numbered
EQ_LATEX = {
    "τᵐ_j = earthquake deaths_j": r"\tau^{m}_{j} = \frac{\text{earthquake deaths}_{j}}{\text{person-years}_{j}}\times 10^{5}, \qquad \tau_{j} = \frac{\text{recorded loss}_{j}}{\text{GDP}_{j}}",
    "u̇_LT = (RSL": r"\dot{u}_{LT} = \frac{\mathrm{RSL}_{5e} - \mathrm{GMSL}_{5e}}{t_{5e}}",
    "TEI_v = Σ Δz_i": r"\mathrm{TEI}_{v} = \frac{\sum_{i} \Delta z_{i}}{\sum_{i} \left|\Delta z_{i}\right|}",
    "y = Σ_g Σ_b": r"y = \sum_{g}\sum_{b} \beta_{gb}\,\mathbf{1}[\mathrm{band}_{g} = b] + f(\mathrm{climate}) + \mathbf{x}^{\prime}\boldsymbol{\gamma} + \mu_{\mathrm{continent}} + \varepsilon",
    "log E[deaths] =": r"\log E[\mathrm{deaths}] = \beta \log \mathrm{GDPpc} + f(M) + \delta \log \mathrm{depth} + \sum_{k} \theta_{k} \log(1 + \mathrm{pop}_{k}) + \mu_{t}",
}
eq_pars = []
for p_ in all_paragraphs():
    t = p_.text.strip()
    if t.startswith("\\") and ("=" in t or "\\approx" in t):
        if t.startswith("\\mathrm{TEI}_{A"):
            t = r"\mathrm{TEI}_{A} = \frac{A^{\text{+}} - A^{\text{−}}}{A^{\text{+}} + A^{\text{−}}}"
        eq_pars.append((p_, t))
    else:
        for k, v in EQ_LATEX.items():
            if t.startswith(k):
                eq_pars.append((p_, v))
assert len(eq_pars) == 8, f"expected 8 equations, found {len(eq_pars)}: {[e[1][:30] for e in eq_pars]}"
with tempfile.TemporaryDirectory() as td:
    md = Path(td) / "eq.md"
    md.write_text("\n\n".join(f"$${lx}$$" for _, lx in eq_pars), encoding="utf-8")
    subprocess.run(["pandoc", str(md), "-o", str(Path(td) / "eq.docx")], check=True)
    exml = etree.fromstring(zipfile.ZipFile(Path(td) / "eq.docx").read("word/document.xml"))
maths = exml.findall(f".//{{{M_NS}}}oMath")
assert len(maths) == len(eq_pars), (len(maths), len(eq_pars))
for n, ((p_, _), om) in enumerate(zip(eq_pars, maths), 1):
    for r_ in list(p_._p):
        if r_.tag != qn("w:pPr"):
            p_._p.remove(r_)
    p_._p.append(copy.deepcopy(om))
    num = p_.add_run(f"\t({n})")
    p_.alignment = WD_ALIGN_PARAGRAPH.CENTER

# ---- 2. subscripts: TEI_v, Δz_co, β_M0, u̇_LT, T_rec, τᵐ_j, pop_k ... written with an underscore
SUBRX = re.compile(r"(?<![A-Za-z_.])(TEI|Δz|β|μ|u̇|T|A⁺|A⁻|τᵐ|τ|θ|pop|t|B)_(\{[^}]+\}|[A-Za-z0-9]+(?:,[A-Za-z])?)")


def split_subscripts(r_):
    t = r_.text
    if not t or not SUBRX.search(t):
        return 0
    parts, last = [], 0
    for m in SUBRX.finditer(t):
        parts += [(t[last:m.start()] + m.group(1), False), (m.group(2).strip("{}"), True)]
        last = m.end()
    parts.append((t[last:], False))
    r_.text = parts[0][0]
    anchor = r_._r
    for txt, is_sub in parts[1:]:
        if not txt:
            continue
        new = copy.deepcopy(r_._r)
        for t_ in new.findall(qn("w:t")):
            new.remove(t_)
        rpr = new.find(qn("w:rPr"))
        if rpr is None:
            rpr = etree.SubElement(new, qn("w:rPr"))
            new.remove(rpr); new.insert(0, rpr)
        va = rpr.find(qn("w:vertAlign"))
        if is_sub:
            if va is None:
                va = etree.SubElement(rpr, qn("w:vertAlign"))
            va.set(qn("w:val"), "subscript")
        elif va is not None:
            rpr.remove(va)
        t_el = etree.SubElement(new, qn("w:t"))
        t_el.text = txt
        t_el.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
        anchor.addnext(new)
        anchor = new
    return 1


from docx.text.run import Run  # noqa: E402
n_sub = 0
for r_el in list(body.iter(qn("w:r"))):
    if r_el.find(qn("w:t")) is not None and r_el.getparent().tag != f"{{{M_NS}}}oMath":
        n_sub += split_subscripts(Run(r_el, None))
assert n_sub > 30, n_sub
assert not any(SUBRX.search(t.text or "") for t in body.iter(qn("w:t"))), "underscore notation left"


# ---- 3. true minus signs before numbers (not in DOIs, dates or ranges)
MINUS = re.compile(r"(?<![\w./:\-–(\[])-(?=\d)|(?<=[ (\[])-(?=\d)")
for t in body.iter(qn("w:t")):
    if t.text and "-" in t.text and "doi" not in t.text.lower() and "http" not in t.text:
        t.text = MINUS.sub("−", t.text)

# ---- 4. table and figure captions: one style, table captions above their tables
CAP = re.compile(r"^(Table S?\d+[ab]?|Figure S?\d+)\. ")
n_moved = 0
for p_ in list(all_paragraphs()):
    if p_._p.getparent() is not body or not CAP.match(p_.text):
        continue
    for r_ in p_.runs:
        r_.bold, r_.italic, r_.font.size = False, True, Pt(9)
    if p_.text.startswith("Table"):
        prev, nxt = p_._p.getprevious(), p_._p.getnext()
        if prev is not None and prev.tag == qn("w:tbl") and (nxt is None or nxt.tag != qn("w:tbl")):
            while prev.getprevious() is not None and prev.getprevious().tag == qn("w:tbl"):
                prev = prev.getprevious()
            prev.addprevious(p_._p)
            n_moved += 1
for p_ in all_paragraphs():
    if p_._p.getparent() is body and CAP.match(p_.text) and p_.text.startswith("Table"):
        nxt = p_._p.getnext()
        assert nxt is not None and nxt.tag == qn("w:tbl"), f"table caption not directly above a table: {p_.text[:60]}"
for tb in body.iter(qn("w:tbl")):
    prev = tb.getprevious()
    while prev is not None and prev.tag == qn("w:tbl"):
        prev = prev.getprevious()
    assert prev is not None and CAP.match(Paragraph(prev, doc).text or "") and \
        Paragraph(prev, doc).text.startswith("Table"), f"table without caption above: {Paragraph(prev, doc).text[:60]}"

# ---- 5. tables: readable names, Table of tax rows in band order
NAMES = {"lgdp": "log GDP pc", "lgdp:mag_c": "log GDP pc × magnitude", "gov_eff": "Gov. effectiveness (z)",
         "loss-ratio elasticity (gamma-1)": "Loss-ratio elasticity, γ − 1",
         "fatality elasticity, loss events (beta_L)": "Fatality elasticity, loss events (βL)",
         "fatality elasticity, all events (beta)": "Fatality elasticity, all events (β)",
         "beta_L - (gamma-1)": "βL − (γ − 1)", "beta - (gamma-1)": "β − (γ − 1)",
         "co_1835": "Coseismic, 1835", "inter_1835_2010": "Interseismic, 1835–2010", "co_2010": "Coseismic, 2010",
         "permanent_fraction": "Permanent fraction", "T_rec": "Recurrence interval", "inter_rate": "Interseismic rate",
         "inter_obs_years": "Interseismic years observed", "co_2011": "Coseismic, 2011",
         "post_10yr_obs": "Postseismic, first 10 yr", "post_100yr": "Postseismic, 100 yr", "lt_rate": "Long-term rate",
         "co_2015": "Coseismic, 2015", "post_2yr": "Postseismic, first 2 yr", "co_2024_max": "Coseismic, 2024 (max)",
         "emerged_area": "Emerged area", "shoreline_advance_max": "Shoreline advance (max)",
         "holocene_terraces": "Holocene terraces", "site": "Site", "parameter": "Parameter", "low": "Low",
         "high": "High", "unit": "Unit", "source": "Source", "verification": "Verification", "km2": "km²",
         "A4 NB deaths, + lgdp x magnitude": "A4 NB deaths, + income × magnitude"}
for tb in body.iter(qn("w:tbl")):
    for tc in tb.iter(qn("w:tc")):
        ts = list(tc.iter(qn("w:t")))
        full = "".join(t.text or "" for t in ts)
        if full in NAMES and ts:
            ts[0].text = NAMES[full]
            for t in ts[1:]:
                t.text = ""
BAND_ORDER = {"0-50": 0, "0−50": 0, "50-100": 1, "100-200": 2, "200-500": 3}
for tb in body.iter(qn("w:tbl")):
    rows = tb.findall(qn("w:tr"))
    head = "".join(t.text or "" for t in rows[0].iter(qn("w:t")))
    if not head.startswith("Nearest boundary"):
        continue
    def cells(r_):
        return ["".join(t.text or "" for t in tc.iter(qn("w:t"))) for tc in r_.findall(qn("w:tc"))]
    body_rows = rows[1:]
    lead = [r_ for r_ in body_rows if cells(r_)[1].startswith(("all", ">500"))]
    world = [r_ for r_ in body_rows if cells(r_)[0] == "World"]
    banded = [r_ for r_ in body_rows if r_ not in lead and r_ not in world]
    order_types = list(dict.fromkeys(cells(r_)[0] for r_ in lead))
    banded.sort(key=lambda r_: (order_types.index(cells(r_)[0]) if cells(r_)[0] in order_types else 9,
                                BAND_ORDER.get(cells(r_)[1], 9)))
    for r_ in body_rows:
        tb.remove(r_)
    for r_ in lead + banded + world:
        tb.append(r_)

# ---- 6. layout: 1.5 line spacing in body text, continuous line numbers, page numbers, metadata
from docx.shared import Pt as _Pt  # noqa: E402
from docx.oxml import OxmlElement  # noqa: E402
for p_ in all_paragraphs():
    if p_._p.getparent() is body:
        p_.paragraph_format.line_spacing = 1.5
sect = doc.sections[0]
ln = OxmlElement("w:lnNumType")
ln.set(qn("w:countBy"), "1"); ln.set(qn("w:restart"), "continuous"); ln.set(qn("w:distance"), "283")
sect._sectPr.append(ln)
fp = sect.footer.paragraphs[0]
fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
for kind, txt in (("begin", None), (None, " PAGE "), ("end", None)):
    r_ = fp.add_run()
    if kind:
        fc = OxmlElement("w:fldChar"); fc.set(qn("w:fldCharType"), kind); r_._r.append(fc)
    else:
        it = OxmlElement("w:instrText"); it.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
        it.text = txt; r_._r.append(it)
cp = doc.core_properties
cp.author, cp.title, cp.last_modified_by = "Khan Tahsin Abrar", TITLE, "Khan Tahsin Abrar"
LEFT = re.compile(r"(?<![A-Za-z])[A-Za-zα-ωΔ]{1,4}_[A-Za-z0-9]")
assert not any("lgdp" in (t.text or "") for t in body.iter(qn("w:t"))), "code name lgdp left"
left = [t.text for t in body.iter(qn("w:t")) if t.text and LEFT.search(t.text) and "tbet_" not in t.text
        and "doi" not in t.text.lower() and "http" not in t.text]
assert not left, f"underscore notation left: {left[:12]}"
print(f"presentation pass: {len(eq_pars)} equations, {n_sub} runs with subscripts, {n_moved} captions moved above tables")

doc.save(OUT)
print("saved", OUT)
print("table order:", {k: v for k, v in order.items()})
print("uncited refs:", len(uncited))
for r in uncited:
    print("  -", r[:90])
print("cited refs:", len(cited))
print("open items:", left)
