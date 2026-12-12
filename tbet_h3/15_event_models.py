"""Event-level test of H3.

Sample: ComCat M>=6, 1960-2023, depth <= 100 km, >= 1,000 people within 200 km,
GDP per capita available.

Fatality model: negative binomial (NB2) of deaths on log GDP per capita, holding
hazard (magnitude, magnitude^2, log depth) and exposure (log population in four
distance rings) fixed, with decade effects. Holding exposure fixed, the GDP
coefficient beta is the elasticity of the fatality RATE with respect to income.

Loss model: OLS of log real damage on the same right-hand side, for events with a
reported dollar loss. Exposed GDP = exposed population x GDP per capita, so the
elasticity of the LOSS RATIO with respect to income is gamma - 1.

H3 predicts beta < gamma - 1: deaths fall with income faster than the loss ratio.
The difference is bootstrapped by resampling countries.

Outputs: output/t8_event_models.csv, t8b_h3_contrast.csv, t8c_event_robustness.csv,
         fig6_partial_dependence.png, h3_event_summary.txt
"""
import warnings
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
import statsmodels.api as sm
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import geopandas as gpd
from h3_common import PROC, OUTD, H1, NE_FIX

warnings.filterwarnings("ignore")
rng = np.random.default_rng(42)

ev = pd.read_parquet(PROC / "h3_events.parquet")
ev["pop_0_200"] = ev.pop_0_100 + ev.pop_100_200
s = ev[(ev.depth <= 100) & (ev.pop_0_200 >= 1000) & ev.gdppc.notna() & (ev.year <= 2023)].copy()
s["lgdp"] = np.log(s.gdppc / 1000.0)                   # log of GDP pc in thousand 2015 USD
s["ldepth"] = np.log(s.depth.clip(lower=1))
s["mag_c"] = s.mag - 6.5
for b in ["0_25", "25_50", "50_100", "100_200"]:
    s[f"lp_{b}"] = np.log1p(s[f"pop_{b}"])
s["decade"] = (s.year // 10 * 10).astype(str)
s["deaths"] = s.deaths_total.round().astype(int)
s["any_death"] = (s.deaths > 0).astype(int)
ne = gpd.read_file(H1 / "data" / "raw" / "ne_10m_admin_0_countries.shp", ignore_geometry=True)
ne["iso3"] = ne.ISO_A3_EH.where(ne.ISO_A3_EH != "-99", ne.ADM0_A3).replace(NE_FIX)
s["continent"] = s.iso3.map(ne.drop_duplicates("iso3").set_index("iso3").CONTINENT).fillna("Other")
s["cl"] = pd.factorize(s.iso3)[0]
print(f"event sample: {len(s):,} events in {s.iso3.nunique()} countries; "
      f"{s.any_death.sum()} fatal; {s.deaths.sum():,} deaths")

HAZ = "mag_c + I(mag_c**2) + ldepth"
EXPO = "lp_0_25 + lp_25_50 + lp_50_100 + lp_100_200"
RHS = f"lgdp + {HAZ} + {EXPO} + C(decade)"


def nb(formula, d, cluster=True):
    """NB2 by maximum likelihood, started from the Poisson PML solution (the
    default start diverges with these heavy-tailed counts)."""
    p0 = smf.glm(formula, d, family=sm.families.Poisson()).fit()
    m = smf.negativebinomial(formula, d)
    kw = dict(cov_type="cluster", cov_kwds={"groups": d.cl.values}) if cluster else {}
    for meth in ("newton", "lbfgs"):
        r = m.fit(start_params=np.r_[p0.params.values, 1.0], method=meth, maxiter=500, disp=0, **kw)
        if r.mle_retvals.get("converged", False) and np.isfinite(r.params).all():
            return r
    raise RuntimeError("NB did not converge")


def ols(formula, d):
    return smf.ols(formula, d).fit(cov_type="cluster", cov_kwds={"groups": d.cl.values})


def row(name, r, term="lgdp", n=None, note=""):
    b, se = r.params[term], r.bse[term]
    return {"model": name, "term": term, "coef": b, "se": se, "lo95": b - 1.96 * se,
            "hi95": b + 1.96 * se, "p": r.pvalues[term], "n": int(r.nobs) if n is None else n, "note": note}


rows = []
# ---------------------------------------------------------------- main fatality models
m_nb = nb(f"deaths ~ {RHS}", s)
rows.append(row("A1 NB deaths (all events)", m_nb, note=f"alpha={m_nb.params['alpha']:.2f}"))
m_lg = smf.logit(f"any_death ~ {RHS}", s).fit(disp=0, cov_type="cluster", cov_kwds={"groups": s.cl.values})
rows.append(row("A2 Logit any death", m_lg))
m_pp = smf.glm(f"deaths ~ {RHS}", s, family=sm.families.Poisson()).fit(
    cov_type="cluster", cov_kwds={"groups": s.cl.values})
rows.append(row("A3 Poisson PML deaths", m_pp))
# moderation: does income weaken the effect of magnitude?
m_int = nb(f"deaths ~ {RHS} + lgdp:mag_c", s)
rows.append(row("A4 NB deaths, + lgdp x magnitude", m_int, term="lgdp:mag_c"))
rows.append(row("A4 NB deaths, + lgdp x magnitude", m_int, term="lgdp"))

# ---------------------------------------------------------------- loss subsample
L = s[s.damage_musd2015 > 0].copy()
L["ldmg"] = np.log(L.damage_musd2015 * 1e6)
L["cl"] = pd.factorize(L.iso3)[0]
m_loss = ols(f"ldmg ~ {RHS}", L)
m_nbL = nb(f"deaths ~ {RHS}", L)
rows.append(row("B1 OLS log loss (events with $ loss)", m_loss, note="loss-ratio elasticity = coef - 1"))
rows.append(row("B2 NB deaths (same events)", m_nbL))
t8 = pd.DataFrame(rows)
t8.to_csv(OUTD / "t8_event_models.csv", index=False, float_format="%.4g")
print(t8.round(3).to_string())

# ---------------------------------------------------------------- H3 contrast, country bootstrap
def contrast(d_loss, d_all):
    gl = ols(f"ldmg ~ {RHS}", d_loss).params["lgdp"]
    bL = nb(f"deaths ~ {RHS}", d_loss, cluster=False).params["lgdp"]
    bA = nb(f"deaths ~ {RHS}", d_all, cluster=False).params["lgdp"]
    return gl - 1, bL, bA


est = contrast(L, s)
isos = s.iso3.unique()
boot = []
B = 300
for k in range(B):
    pick = rng.choice(isos, size=len(isos), replace=True)
    cnt = pd.Series(pick).value_counts()
    d_all = pd.concat([s[s.iso3 == i].assign(cl=j) for j, (i, c) in enumerate(cnt.items()) for _ in range(c)])
    d_loss = d_all[d_all.damage_musd2015 > 0].copy()
    d_loss["ldmg"] = np.log(d_loss.damage_musd2015 * 1e6)
    if d_loss.decade.nunique() < s.decade.nunique() or len(d_loss) < 100:
        continue
    try:
        boot.append(contrast(d_loss, d_all))
    except Exception:
        pass
boot = np.array(boot)
names = ["loss-ratio elasticity (gamma-1)", "fatality elasticity, loss events (beta_L)",
         "fatality elasticity, all events (beta)"]
ct = []
for j, nm in enumerate(names):
    ct.append({"quantity": nm, "estimate": est[j], "boot_lo95": np.percentile(boot[:, j], 2.5),
               "boot_hi95": np.percentile(boot[:, j], 97.5)})
for j, nm in [(1, "beta_L - (gamma-1)"), (2, "beta - (gamma-1)")]:
    dif = boot[:, j] - boot[:, 0]
    ct.append({"quantity": nm, "estimate": est[j] - est[0], "boot_lo95": np.percentile(dif, 2.5),
               "boot_hi95": np.percentile(dif, 97.5), "p_one_sided": (dif >= 0).mean()})
ct = pd.DataFrame(ct)
ct["n_boot"] = len(boot)
ct.to_csv(OUTD / "t8b_h3_contrast.csv", index=False, float_format="%.4g")
print(ct.round(3).to_string())

# ---------------------------------------------------------------- robustness of beta
rob = []
top = s.nlargest(10, "deaths").index
for name, d, f in [
    ("Main (A1)", s, f"deaths ~ {RHS}"),
    ("Drop 10 deadliest events", s.drop(top), f"deaths ~ {RHS}"),
    ("Drop tsunami events", s[~s.tsunami], f"deaths ~ {RHS}"),
    ("Shaking deaths only (no tsunami/secondary)", s.assign(deaths=s.deaths_eq.round().astype(int)), f"deaths ~ {RHS}"),
    ("1990-2023 only", s[s.year >= 1990], f"deaths ~ {RHS}"),
    ("Continent fixed effects", s, f"deaths ~ {RHS} + C(continent)"),
    ("Exposure within 0-100 km only", s, f"deaths ~ lgdp + {HAZ} + lp_0_25 + lp_25_50 + lp_50_100 + C(decade)"),
    ("Drop Maddison-spliced GDP", s[s.gdppc_src == "WB"], f"deaths ~ {RHS}"),
]:
    d = d.copy()
    d["cl"] = pd.factorize(d.iso3)[0]
    try:
        r = nb(f, d)
        rob.append(row(name, r))
    except Exception as e:
        rob.append({"model": name, "note": f"failed: {e}"})
G = s[s.gov_eff.notna()].copy()
G["cl"] = pd.factorize(G.iso3)[0]
rg = nb(f"deaths ~ {RHS} + gov_eff", G)
rob.append(row("1997-2023, + government effectiveness (WGI)", rg))
rob.append(row("1997-2023, + government effectiveness (WGI)", rg, term="gov_eff"))
rg0 = nb(f"deaths ~ {RHS}", G)
rob.append(row("1997-2023, without WGI (same events)", rg0))
GL = G[G.damage_musd2015 > 0].copy()
GL["ldmg"] = np.log(GL.damage_musd2015 * 1e6)
GL["cl"] = pd.factorize(GL.iso3)[0]
rgl = ols(f"ldmg ~ {RHS} + gov_eff", GL)
rob.append(row("Loss, 1997-2023, + WGI", rgl, note="loss-ratio elasticity = coef - 1"))
rob.append(row("Loss, 1997-2023, + WGI", rgl, term="gov_eff"))
rob = pd.DataFrame(rob)
rob.to_csv(OUTD / "t8c_event_robustness.csv", index=False, float_format="%.4g")
print(rob.round(3).to_string())

# ---------------------------------------------------------------- loss-reporting selection
Mt = s[s.matched].copy()
Mt["loss_reported"] = Mt.damage_musd2015.notna().astype(int)
Mt["cl"] = pd.factorize(Mt.iso3)[0]
m_sel = smf.logit(f"loss_reported ~ {RHS}", Mt).fit(disp=0, cov_type="cluster", cov_kwds={"groups": Mt.cl.values})
sel = pd.DataFrame([row("S1 Logit: $ loss reported | event in NCEI", m_sel)])
sel.to_csv(OUTD / "t8d_loss_reporting.csv", index=False, float_format="%.4g")
print(sel.round(3).to_string())
print(f"NCEI-listed events in sample: {len(Mt)}, $ loss reported for {Mt.loss_reported.sum()}")

# ---------------------------------------------------------------- Figure 6
fig, ax = plt.subplots(1, 2, figsize=(10.5, 4.3))
x = np.linspace(np.log(0.3), np.log(60), 100)            # log(GDPpc / 1000)
curves = [("Fatality rate, all events (A1)", m_nb.params["lgdp"], m_nb.bse["lgdp"], "#b2182b", "-"),
          ("Fatality rate, events with US\\$ loss (B2)", m_nbL.params["lgdp"], m_nbL.bse["lgdp"], "#b2182b", "--"),
          ("Loss ratio, events with US\\$ loss (B1)", m_loss.params["lgdp"] - 1, m_loss.bse["lgdp"], "#2166ac", "-")]
for lab, b_, se_, col, ls in curves:
    ax[0].plot(np.exp(x) * 1000, np.exp(b_ * x), color=col, ls=ls, lw=2, label=f"{lab}: {b_:.2f}")
    ax[0].fill_between(np.exp(x) * 1000, np.exp((b_ - 1.96 * se_) * x), np.exp((b_ + 1.96 * se_) * x),
                       color=col, alpha=0.10 if ls == "-" else 0.0)
ax[0].axhline(1, color="0.5", lw=0.6)
ax[0].set(xscale="log", yscale="log", xlabel="GDP per capita (2015 US\\$)",
          ylabel="Relative to a country at US\\$1,000")
ax[0].set_title("a  Modelled elasticities (hazard and exposure fixed)", loc="left", fontsize=10.5)
ax[0].legend(fontsize=7.5, loc="lower left", frameon=False)
# panel b: raw ratios by GDP quintile, strong shallow events
q = s[(s.mag >= 6.5)].copy()
q["gq"] = pd.qcut(q.gdppc, 5)
g = q.groupby("gq", observed=True).agg(gdp=("gdppc", "median"), deaths=("deaths", "sum"),
                                       expo=("pop_0_50", "sum"), n=("id", "size"))
ql = q[q.damage_musd2015 > 0]
gl = ql.groupby("gq", observed=True).apply(
    lambda d: pd.Series({"loss": d.damage_musd2015.sum() * 1e6,
                         "egdp": (d.pop_0_50 * d.gdppc).sum()}))
ax2 = ax[1]
ax2.plot(g.gdp, 1e5 * g.deaths / g.expo, "o-", color="#b2182b", label="Deaths per 100,000 people within 50 km")
ax2.plot(g.gdp, 100 * gl.loss / gl.egdp, "s-", color="#2166ac",
         label="Loss, % of one year's GDP within 50 km (events with a US\\$ loss)")
ax2.set(xscale="log", yscale="log", xlabel="GDP per capita, quintile median (2015 US\\$)")
ax2.set_title("b  Raw ratios, M >= 6.5 events by income quintile", loc="left", fontsize=10.5)
ax2.legend(fontsize=7.5, frameon=False, loc="lower left")
for a_ in ax:
    a_.grid(alpha=0.3, which="both", lw=0.5)
fig.tight_layout()
fig.savefig(OUTD / "fig6_partial_dependence.png", dpi=200, bbox_inches="tight")
ax2.set_ylabel("Ratio (see legend)")
fig.tight_layout()
fig.savefig(OUTD / "fig6_partial_dependence.png", dpi=200, bbox_inches="tight")
pd.concat([g, gl], axis=1).to_csv(OUTD / "fig6b_quintiles.csv")

grid_df = pd.DataFrame([{"mag_c": 0.5, "ldepth": np.log(15), "decade": "2000",
                         **s[EXPO.replace(" ", "").split("+")].median().to_dict(), "lgdp": v}
                        for v in (np.log(1.0), np.log(30.0))])
with open(OUTD / "h3_event_summary.txt", "w") as f:
    f.write(f"sample {len(s)} events, {s.iso3.nunique()} countries, fatal {s.any_death.sum()}, "
            f"deaths {s.deaths.sum()}\nloss subsample {len(L)} events, {L.iso3.nunique()} countries\n\n")
    f.write(m_nb.summary().as_text() + "\n\n" + m_loss.summary().as_text())
pr = m_nb.predict(grid_df)
print("ratio of predicted death rate $1k vs $30k:", float(pr.iloc[0] / pr.iloc[1]))
