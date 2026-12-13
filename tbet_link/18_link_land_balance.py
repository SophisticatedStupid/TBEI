"""Section 5.5: does long-term land balance co-locate with settlement and with the tectonic tax?

This is the test that links the three parts of TBET. H2 measures land balance (the numerator of TEI over ~10^5 yr)
at 302 last-interglacial coastal sites (WALIS). H1 measures settlement excess on the 10' grid, and H3 places every
recorded earthquake death and loss on the same grid. Here all three are read at the same places: the land cells
within R km of each WALIS site.

Tests (all are reported, whatever their sign or significance):
  L1  settlement excess beyond geography   ~ long-term rate   (H1 controls-only residual)
  L2  settlement excess beyond boundaries  ~ long-term rate   (residual of the full H1 model)
  L3  hazard: log population-weighted PGA  ~ long-term rate
  L4  fatality tax tau_m: deaths, offset log person-years (Poisson PML)  ~ long-term rate
  L5  economic tax tau:   loss,   offset log GDP-years    (Poisson PML)  ~ long-term rate
Headline statistic: Spearman rank correlation between the site rate and each outcome (robust to the skewed rates and
to the many zero-tax sites), and its within-setting version (slope of outcome rank on rate rank with boundary-setting
fixed effects). Linear slopes (OLS; Poisson PML with offset) are reported as a secondary specification.
Inference: 10-degree block bootstrap of sites (2,000 draws); two-sided bootstrap p; Holm correction across L1-L5.
Robustness: R = 25 and 100 km; sites poleward of 50 degrees dropped (glacial isostatic adjustment); plate-interior
sites dropped; each of the five best-sampled nations left out in turn; site rates replaced by indicator-level
lower 95% bounds (preservation bias toward uplifted indicators).

Inputs (all produced by the H1, H2 and H3 folders):
  ../tbet_h1/data/processed/tbet_table.parquet, ../tbet_h2/outputs/walis_mis5e_sites.csv,
  ../tbet_h2/outputs/walis_mis5e_indicators.csv, ../tbet_h3/data/processed/cell_tax.npz,
  ../tbet_h1/outputs/*.csv, ../tbet_h2/outputs/*.csv, ../tbet_h3/output/*.csv (balance sheet)
Outputs: outputs/t11_link_tests.csv, t11b_link_robustness.csv, t11c_link_by_class.csv, t12_balance_sheet.csv,
         link_sites.csv, log_18.txt   (figure: 18b_fig_link.py)
"""
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf
from sklearn.neighbors import BallTree

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "tbet_h1"))
from tbet_common import CONTROLS, FORMULA, add_bands, load_table  # noqa: E402

warnings.filterwarnings("ignore")
OUT = ROOT / "outputs"
OUT.mkdir(exist_ok=True)
H1O, H2O, H3O = ROOT.parent / "tbet_h1" / "outputs", ROOT.parent / "tbet_h2" / "outputs", ROOT.parent / "tbet_h3" / "output"
R_EARTH = 6371.0088
NB = int(sys.argv[1]) if len(sys.argv) > 1 else 2000
rng = np.random.default_rng(18)
LOG = []


def log(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True)
    LOG.append(s)


# ======================================================================= H1 residuals on the grid
df = add_bands(load_table("pop2020"))
m_geo = smf.ols(f"y ~ {CONTROLS}", df).fit()
m_full = smf.ols(FORMULA, df).fit()
df["res_geo"], df["res_full"] = m_geo.resid, m_full.resid
log(f"H1 grid cells: {len(df):,}; R2 controls-only {m_geo.rsquared:.3f}, full H1 model {m_full.rsquared:.3f}")

# ======================================================================= H3 tax on the same grid
z = np.load(ROOT.parent / "tbet_h3" / "data" / "processed" / "cell_tax.npz", allow_pickle=True)
TR = 1 / 6                                                     # 10' grid, origin (-180, 90)
tax = pd.DataFrame({"lat": 90 - (z["r"] + 0.5) * TR, "lon": -180 + (z["c"] + 0.5) * TR,
                    "deaths": z["deaths"], "damage": z["damage"], "py": z["py"], "gdp_y": z["gdp_y"],
                    "pga": z["pga"], "pop": z["pop2020"]})
log(f"H3 populated cells: {len(tax):,}; deaths placed {tax.deaths.sum():,.0f}")

# ======================================================================= WALIS sites
site = pd.read_csv(H2O / "walis_mis5e_sites.csv")
ind = pd.read_csv(H2O / "walis_mis5e_indicators.csv", low_memory=False)
lo_site = ind.groupby("cell").rate_lo.median()                 # conservative rate: indicator lower 95% bound
site["rate_lo"] = site.cell.map(lo_site)
SET = {"Subduction": "sub", "Continental collision": "ccb", "Transform": "tf", "Divergent / rift": "div",
       "Plate interior / passive (>300 km)": "int"}
site["set"] = site.setting.map(SET)
site["block10"] = (np.floor((site.lat + 90) / 10) * 36 + np.floor((site.lon + 180) / 10)).astype(int)
log(f"WALIS sites: {len(site)} in {site.block10.nunique()} 10-degree blocks")

grid_tree = BallTree(np.radians(df[["lat", "lon"]].values), metric="haversine")
tax_tree = BallTree(np.radians(tax[["lat", "lon"]].values), metric="haversine")
q = np.radians(site[["lat", "lon"]].values)


def neighbourhood(R):
    gi = grid_tree.query_radius(q, r=R / R_EARTH)
    ti = tax_tree.query_radius(q, r=R / R_EARTH)
    rows = []
    for a, b in zip(gi, ti):
        g, t = df.iloc[a], tax.iloc[b]
        v = np.isfinite(t.pga.values) & (t["pop"].values > 0)
        rows.append({"n_cells": len(a), "res_geo": g.res_geo.mean() if len(a) else np.nan,
                     "res_full": g.res_full.mean() if len(a) else np.nan,
                     "logdens": g.y.mean() if len(a) else np.nan,
                     "pga": np.average(t.pga.values[v], weights=t["pop"].values[v]) if v.any() else np.nan,
                     "deaths": t.deaths.sum(), "damage": t.damage.sum(), "py": t.py.sum(), "gdp_y": t.gdp_y.sum()})
    out = pd.concat([site.reset_index(drop=True), pd.DataFrame(rows)], axis=1)
    out = out[(out.n_cells > 0) & (out.py > 0) & (out.gdp_y > 0) & out.pga.notna()].copy()
    out["lpga"] = np.log(out.pga.clip(lower=0.005))      # as in the H3 country model
    out["tau_m"] = 1e5 * out.deaths / out.py
    out["tau"] = 100 * out.damage / out.gdp_y
    return out.reset_index(drop=True)


TESTS = [("L1", "Settlement excess beyond geography (H1 controls-only residual)", "res_geo", "ols", None, "res_geo"),
         ("L2", "Settlement excess beyond boundary proximity (full H1 residual)", "res_full", "ols", None, "res_full"),
         ("L3", "Seismic hazard (population-weighted PGA)", "lpga", "ols", None, "lpga"),
         ("L4", "Fatality tax τᵐ (deaths per person-year)", "deaths", "ppml", "py", "tau_m"),
         ("L5", "Economic tax τ (recorded loss per unit GDP)", "damage", "ppml", "gdp_y", "tau")]


def lin(d, y, kind, off, xvar, fe):
    rhs = f"{xvar}" + (" + C(set)" if fe else "")
    if kind == "ols":
        return smf.ols(f"{y} ~ {rhs}", d).fit().params[xvar]
    m = smf.glm(f"{y} ~ {rhs}", d, family=sm.families.Poisson(), offset=np.log(d[off])).fit()
    return m.params[xvar]


def rho(d, xvar, yr):
    return d[xvar].rank().corr(d[yr].rank())


def rho_within(d, xvar, yr):
    """slope of outcome rank on rate rank (both scaled to 0-1) with boundary-setting fixed effects"""
    t = pd.DataFrame({"rx": d[xvar].rank(pct=True).values, "ry": d[yr].rank(pct=True).values, "set": d.set.values})
    return smf.ols("ry ~ rx + C(set)", t).fit().params["rx"]


def boot(d, stat):
    blocks = d.block10.unique()
    idx = {b: np.nonzero(d.block10.values == b)[0] for b in blocks}
    vals = []
    for _ in range(NB):
        pick = rng.choice(blocks, len(blocks), replace=True)
        bd = d.iloc[np.concatenate([idx[b] for b in pick])]
        try:
            vals.append(stat(bd))
        except Exception:
            continue
    v = np.array(vals, dtype=float)
    return v[np.isfinite(v)]


def summarise(v, est):
    return {"est": est, "lo95": np.percentile(v, 2.5), "hi95": np.percentile(v, 97.5), "n_boot": len(v),
            "p_boot": min(1.0, 2 * min((v <= 0).mean(), (v >= 0).mean()) + 1 / (len(v) + 1))}


def run(d, label, xvar="rate", stats=("rho", "rho_within", "linear", "linear_FE")):
    rows = []
    for code, name, y, kind, off, yr in TESTS:
        for st in stats:
            if st == "rho":
                f = lambda bd: rho(bd, xvar, yr)
            elif st == "rho_within":
                f = lambda bd: rho_within(bd, xvar, yr)
            elif st == "linear":
                f = lambda bd: lin(bd, y, kind, off, xvar, False)
            else:
                f = lambda bd: lin(bd, y, kind, off, xvar, True)
            row = {"spec": label, "test": code, "outcome": name, "statistic": st, "n_sites": len(d)}
            row.update(summarise(boot(d, f), f(d)))
            rows.append(row)
    return rows


# ======================================================================= main specification, R = 50 km
main = neighbourhood(50)
log(f"sites with land, people and hazard within 50 km: {len(main)} of {len(site)}")
main["rate_sd"] = main.rate / main.rate.std()
res = pd.DataFrame(run(main, "Main (R = 50 km)"))
for fe in res.statistic.unique():                              # Holm across L1-L5 within each statistic
    s = res[res.statistic == fe].sort_values("p_boot")
    m = len(s)
    adj = np.maximum.accumulate([min(1, p * (m - i)) for i, p in enumerate(s.p_boot)])
    res.loc[s.index, "p_holm"] = adj
res.to_csv(OUT / "t11_link_tests.csv", index=False, float_format="%.4g")
log(res[["test", "statistic", "n_sites", "est", "lo95", "hi95", "p_boot", "p_holm"]].round(3).to_string())

# Spearman (descriptive, sign check)
from scipy.stats import spearmanr  # noqa: E402
for y in ["res_geo", "res_full", "lpga", "tau_m", "tau"]:
    r, p = spearmanr(main.rate, main[y])
    log(f"Spearman rate vs {y}: rho = {r:.3f} (naive p = {p:.3g})")

# ======================================================================= robustness (point estimates + bootstrap CI)
specs = []
for R in (25, 100):
    specs.append((f"R = {R} km", neighbourhood(R), "rate"))
specs.append(("Sites poleward of 50° dropped (GIA)", main[main.lat.abs() <= 50], "rate"))
specs.append(("Plate-interior sites dropped", main[main.set != "int"], "rate"))
specs.append(("Conservative rate (indicator lower 95% bound)", main.dropna(subset=["rate_lo"]), "rate_lo"))
top = main.nation.value_counts().index[:5]
for nat in top:
    specs.append((f"Without {nat}", main[main.nation != nat], "rate"))
rob = []
for label, d, xv in specs:
    rob += run(d, label, xvar=xv, stats=("rho", "rho_within"))
rob = pd.DataFrame(rob)
rob.to_csv(OUT / "t11b_link_robustness.csv", index=False, float_format="%.4g")
log(rob[["spec", "test", "statistic", "n_sites", "est", "lo95", "hi95", "p_boot"]].round(3).to_string())

# ======================================================================= land-balance classes (descriptive)
main["lb_class"] = pd.cut(main.rate, [-np.inf, -0.1, 0.1, np.inf],
                          labels=["Net-destructive (< −0.1 mm/yr)", "Near balance (±0.1 mm/yr)",
                                  "Net-creative (> +0.1 mm/yr)"])
cls = main.groupby("lb_class", observed=True).agg(
    n_sites=("rate", "size"), median_rate=("rate", "median"), res_geo=("res_geo", "mean"),
    res_full=("res_full", "mean"), pga=("pga", "median"),
    deaths=("deaths", "sum"), py=("py", "sum"), damage=("damage", "sum"), gdp_y=("gdp_y", "sum"))
cls["excess_pct"] = 100 * (np.exp(cls.res_geo) - 1)
cls["excess_full_pct"] = 100 * (np.exp(cls.res_full) - 1)
cls["tau_m"] = 1e5 * cls.deaths / cls.py
cls["tau_pct"] = 100 * cls.damage / cls.gdp_y
cls.to_csv(OUT / "t11c_link_by_class.csv", float_format="%.4g")
log(cls.round(3).to_string())
main.to_csv(OUT / "link_sites.csv", index=False, float_format="%.5g")

# ======================================================================= boundary balance sheet (from H1-H3 outputs)
t1 = pd.read_csv(H1O / "t1_population_near_boundaries.csv")
t2 = pd.read_csv(H1O / "t2_h1_ols_pop2020.csv")
pl = pd.read_csv(H1O / "t5_placebo.csv")
t9 = pd.read_csv(H2O / "t9_longterm_rates_by_setting.csv")
t10 = pd.read_csv(H2O / "t10_case_tei.csv")
t7 = pd.read_csv(H3O / "t7_tax_by_boundary.csv")
log("t1 columns:", t1.columns.tolist())
NAME = {"sub": ("Subduction / oceanic convergent", "Subduction", "Subduction"),
        "ccb": ("Continental collision", "Continental collision", "Collision"),
        "tf": ("Transform", "Transform", "Transform"),
        "div": ("Divergent / rift", "Divergent / rift", "Divergent / rift")}
cyc = {"sub": "+0.11 (Santa María, observed); −1 (any interseismic decade)",
       "ccb": "+0.50 (High Himalaya; recurrence assumed)", "tf": "not computed", "div": "not computed"}
rows = []
for g, (n1, n2, n3) in NAME.items():
    r1 = t1[(t1.iloc[:, 0].astype(str) == "2020") & (t1.iloc[:, 1] == n1) & (t1.iloc[:, 2] == 200)]
    best = t2[t2.boundary == n1].sort_values("pct_diff", key=np.abs, ascending=False).iloc[0]
    plb = pl[(pl.boundary == n1) & (pl.band_km == best.band_km)].iloc[0]
    p_pl = plb.p_one_sided if best.coef > 0 else 1 - plb.p_one_sided + 1 / 201
    r9 = t9[t9.setting == n2].iloc[0]
    r7 = t7[(t7.setting == n3) & (t7.band.str.startswith("all"))].iloc[0]
    rows.append({"Boundary type": n1,
                 "People within 200 km, 2020 (M)": float(r1.iloc[0, 3]) if len(r1) else np.nan,
                 "Strongest H1 band effect, % (band; placebo p)": f"{best.pct_diff:+.0f} ({best.band_km} km; {p_pl:.3f})",
                 "Long-term rate since MIS 5e, mm/yr (sites)": f"{r9.median_rate_mm_yr:+.2f} ({int(r9.n_sites)})",
                 "Sites net-creative (> +0.1 mm/yr), %": round(r9["pct_sites_uplift_gt_0.1"]),
                 "Seismic-cycle TEI_v": cyc[g],
                 "Population-weighted PGA (g)": round(r7.pga_popweighted_g, 2),
                 "Deaths per 100,000 per yr": round(r7.death_rate_per100k_yr, 2),
                 "Recorded loss, % of GDP": round(r7.loss_pct_gdp, 3)})
r9 = t9[t9.setting.str.startswith("Plate interior")].iloc[0]
r7 = t7[t7.setting.str.startswith("Interior")].iloc[0]
rows.append({"Boundary type": "Plate interior (> 500 km; WALIS > 300 km)", "People within 200 km, 2020 (M)": np.nan,
             "Strongest H1 band effect, % (band; placebo p)": "reference",
             "Long-term rate since MIS 5e, mm/yr (sites)": f"{r9.median_rate_mm_yr:+.2f} ({int(r9.n_sites)})",
             "Sites net-creative (> +0.1 mm/yr), %": round(r9["pct_sites_uplift_gt_0.1"]),
             "Seismic-cycle TEI_v": "—", "Population-weighted PGA (g)": round(r7.pga_popweighted_g, 2),
             "Deaths per 100,000 per yr": round(r7.death_rate_per100k_yr, 3),
             "Recorded loss, % of GDP": round(r7.loss_pct_gdp, 3)})
bs = pd.DataFrame(rows)
bs.to_csv(OUT / "t12_balance_sheet.csv", index=False)
log(bs.to_string())
(OUT / "log_18.txt").write_text("\n".join(LOG) + "\n", encoding="utf-8")

(OUT / "log_18.txt").write_text("\n".join(LOG) + "\n", encoding="utf-8")
print("now run 18b_fig_link.py for the figure")
