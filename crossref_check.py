"""Check every reference in the merged manuscript against Crossref.

For each reference: query Crossref (query.bibliographic, top 5), pick the record whose title best matches the
reference's title, and compare year, volume, issue, first/last page and DOI. Writes crossref_report.csv.
"""
import difflib
import json
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path

import docx

ROOT = Path(__file__).resolve().parent
SRC = ROOT / (sys.argv[1] if len(sys.argv) > 1 else "TBET_Manuscript_merged.docx")
UA = "tbet-reference-check/1.0 (python-urllib)"


def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"[^a-z0-9 ]+", " ", s).split()


def sim(a, b):
    a, b = " ".join(norm(a)), " ".join(norm(b))
    return difflib.SequenceMatcher(None, a, b).ratio() if a and b else 0.0


def parse(ref):
    m = re.search(r"\((\d{4}|n\.d\.)\)\.\s*(.+)", ref)
    year = m.group(1) if m else ""
    rest = m.group(2) if m else ref
    title = re.split(r"\.\s+(?=[A-Z])", rest, maxsplit=1)[0]
    vol = re.search(r",\s*(\d+)\s*(?:\((\w+)\))?\s*,\s*([A-Za-z]?\d+)(?:\s*[–-]\s*([A-Za-z]?\d+))?", rest)
    doi = re.search(r"10\.\d{4,9}/[^\s\]]+", ref)
    return {"year": year, "title": title.strip(), "vol": vol.group(1) if vol else "",
            "issue": (vol.group(2) or "") if vol else "", "p1": vol.group(3) if vol else "",
            "p2": (vol.group(4) or "") if vol else "", "doi": doi.group(0).rstrip(".").lower() if doi else ""}


def crossref(query):
    url = "https://api.crossref.org/works?" + urllib.parse.urlencode({"query.bibliographic": query, "rows": 5})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=60) as r:
                return json.load(r)["message"]["items"]
        except Exception:
            time.sleep(3)
    return []


d = docx.Document(SRC)
paras = [p.text for p in d.paragraphs]
i0 = paras.index("References")
refs = []
for t in paras[i0 + 1:]:
    if t in ("Supplementary Information",) or not t.strip():
        break
    refs.append(t)
print(f"{len(refs)} references")

rows = []
for ref in refs:
    p = parse(ref)
    items = crossref(ref[:300])
    best, score = None, 0.0
    for it in items:
        s = sim(p["title"], (it.get("title") or [""])[0])
        if s > score:
            best, score = it, s
    rec = {"reference": ref, "ref_year": p["year"], "ref_vol": p["vol"], "ref_pages": f"{p['p1']}-{p['p2']}".strip("-"),
           "ref_doi": p["doi"], "match": round(score, 2)}
    if best is not None:
        pg = best.get("page") or best.get("article-number") or ""
        yr = (best.get("issued", {}).get("date-parts") or [[None]])[0][0]
        auth = best.get("author", [])
        rec.update({
            "cr_title": (best.get("title") or [""])[0],
            "cr_first_author": (auth[0].get("family", "") + ", " + auth[0].get("given", "")) if auth else "",
            "cr_n_authors": len(auth),
            "cr_journal": (best.get("container-title") or [""])[0],
            "cr_year": yr, "cr_vol": best.get("volume", ""), "cr_issue": best.get("issue", ""),
            "cr_pages": pg, "cr_doi": best.get("DOI", "").lower(), "cr_type": best.get("type", "")})
        flags = []
        if score >= 0.85:
            if p["year"] and yr and str(yr) != p["year"]:
                flags.append(f"year {p['year']}->{yr}")
            if p["vol"] and rec["cr_vol"] and p["vol"] != str(rec["cr_vol"]):
                flags.append(f"volume {p['vol']}->{rec['cr_vol']}")
            if p["p1"] and pg and p["p1"] != str(pg).split("-")[0]:
                flags.append(f"pages {rec['ref_pages']}->{pg}")
            if p["p2"] and pg and "-" in str(pg) and p["p2"] != str(pg).split("-")[1]:
                flags.append(f"last page {p['p2']}->{str(pg).split('-')[1]}")
            if p["doi"] and rec["cr_doi"] and p["doi"] != rec["cr_doi"]:
                flags.append(f"doi {p['doi']}->{rec['cr_doi']}")
            rec["status"] = "OK" if not flags else "CHECK: " + "; ".join(flags)
        else:
            rec["status"] = "NO MATCH (dataset/report or title differs)"
    else:
        rec["status"] = "NO RESULT"
    rows.append(rec)
    print(f"[{rec['status'][:60]:60}] {score:.2f} {ref[:70]}")
    time.sleep(0.5)

import csv
with open(ROOT / "crossref_report.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=sorted({k for r in rows for k in r}, key=lambda k: list(rows[0]).index(k)
                                            if k in rows[0] else 99))
    w.writeheader()
    w.writerows(rows)
print("written crossref_report.csv")
