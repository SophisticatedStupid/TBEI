# TBET manuscript: submission checklist

Manuscript: TBET_Manuscript_final.docx (built by merge_manuscript.py on 12 December 2026).

## Open items still marked in square brackets in the manuscript
- [Confirm.]
- [Zenodo DOI]

## Other items
- Code and outputs are in the private GitHub repository https://github.com/SophisticatedStupid/TBEI. Before submission, either make it public or give reviewers access; at publication archive a release on Zenodo (GitHub-Zenodo integration) and insert the DOI in Section 4.8 and the data availability statement.
- Confirm the funding statement and the generative-AI declaration wording with the target journal.
- The abstract is 249 words (Earth's Future limit 250; Communications Earth & Environment 150-200).
- Three case-study inputs rest on abstracts only (Wesson et al. 2015; Jackson & Bilham 1994; Noto emerged area, Goto et al. 2026): see the verification column of Table S1.
- References were checked against Crossref on 12 December 2026 (crossref_report.csv). Datasets, software and reports not indexed by Crossref (GHSL, Natural Earth, WHYMAP, GSI 2024, ComCat, NCEI, GEM hazard map) were checked against their landing pages or metadata where reachable. References added in review were checked by web search (publisher, RePEc or repository pages) on 13 December 2026.
- The Global Volcanism Program reference is set to v5.4.0 (7 Aug 2026), the version shown on volcano.si.edu in December 2026; confirm it matches the version you downloaded.
- Licence of preprint: add the preprint server and the DOI of Version 1.0.
- Reviewers must be able to run the code at review: deposit the processed tables (tbet_h1/data/processed/tbet_table.parquet and benefit.parquet, tbet_h3/data/processed/cell_tax.npz and h3_events.parquet) with the code on Zenodo now, reserve the DOI and insert it in Section 4.8 and the data availability statement.
- tbet_h2/lit/malatesta2025.pdf is a '403 Forbidden' page, not the paper. Keep a copy of the GFZpublic full text cited as read in Table S1.
- Length: 13,190 words from the Introduction to the Conclusions (tables excluded), 8 main figures and 12 main tables, about 46 AGU publication units (Earth's Future charges excess-length fees above 25). Candidates to move to the Supplement: the H1 robustness table, the mediation table and the H3 data table.
- H3 changed in review: with unreported losses imputed from NCEI damage classes, deaths and losses fall equally with income (Section 5.4.2). The abstract, highlights, Discussion and Conclusions say so; keep them consistent if the H3 analysis is rerun.
- The WHYMAP groundwater coding was corrected in review (tbet_h1/10_benefit_index.py); Table 3b, Tables S4-S5 and Section 5.2.1 use the corrected values.

## References removed because they are no longer cited
- Luijendijk, A., et al. (2018). The state of the world's beaches. Scientific Reports, 8, 6641.
