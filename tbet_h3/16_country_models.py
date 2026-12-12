"""Country-level tectonic tax, 1960-2023: hazard x income interaction.

tau_m = earthquake deaths per 100,000 person-years   (deaths / person-years)
tau   = recorded earthquake loss as a share of GDP   (loss / GDP-years)

Both are fitted with Poisson pseudo-maximum likelihood (log link, offset = log
person-years or log GDP-years, robust SE), so the coefficients on log GDP per
capita are elasticities of each rate and can be compared directly:

  log E[count] = offset + a + b1 log(PGA/0.1 g) + b2 log(GDPpc/5,000) + b3 (both)

H3 expects b2(deaths) < b2(loss) and a negative hazard x income term that is
larger for deaths. Differences are bootstrapped over countries.

Outputs: output/t9_country_models.csv, t9b_country_contrast.csv, fig7_country_tax.png
"""
import warnings
import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from h3_common import PROC, OUTD, RAW, wgi_ge

warnings.filterwarnings("ignore")
rng = np.random.default_rng(7)

c = pd.read_csv(PROC / "country_tax.csv")
c = c[(c.pop2020 >= 5e5) & (c.gdp_y > 0) & c.pga_pw.notna()].copy()
c["gdppc_mean"] = c.gdp_y / c.py                       # person-weighted mean, 2015 US$
c["lgdp"] = np.log(c.gdppc_mean / 5000)
c["lpga"] = np.log(c.pga_pw.clip(lower=0.005) / 0.1)
c["death_rate"] = 1e5 * c.deaths / c.py
c["loss_pct_gdp"] = 100 * c.damage / c.gdp_y
ge = wgi_ge().groupby("iso3").value.mean()
c["gov_eff"] = c.iso3.map(ge)
c["deaths_r"] = c.deaths.round()
c["damage_m"] = c.damage / 1e6                          # US$ million, for numerical scale
print(f"countries: {len(c)}; with any deaths: {(c.deaths > 0.5).sum()}; with any $ loss: {(c.damage > 0).sum()}")

RHS = "lpga * lgdp"


def fit(y, offset, d, rhs=RHS):
    return smf.glm(f"{y} ~ {rhs}", d, family=sm.families.Poisson(),
                   offset=np.log(d[offset])).fit(cov_type="HC1")


samples = {"All countries (pop >= 0.5 M)": c,
           "Hazard PGA >= 0.1 g": c[c.pga_pw >= 0.1]}
rows = []
for sname, d in samples.items():
    d = d.assign(gdp_m=d.gdp_y / 1e6)
    for yname, y, off in [("tau_m deaths / person-yr", "deaths_r", "py"),
                          ("tau loss / GDP", "damage_m", "gdp_m")]:
        r = fit(y, off, d)
        for t in ["lpga", "lgdp", "lpga:lgdp"]:
            rows.append({"sample": sname, "outcome": yname, "term": t, "coef": r.params[t], "se": r.bse[t],
                         "lo95": r.conf_int().loc[t, 0], "hi95": r.conf_int().loc[t, 1],
                         "p": r.pvalues[t], "n": int(r.nobs)})
    dg = d[d.gov_eff.notna()]
    for yname, y, off in [("tau_m deaths / person-yr", "deaths_r", "py"), ("tau loss / GDP", "damage_m", "gdp_m")]:
        r = fit(y, off, dg, rhs=RHS + " + gov_eff")
        for t in ["lgdp", "lpga:lgdp", "gov_eff"]:
            rows.append({"sample": sname + ", + WGI", "outcome": yname, "term": t, "coef": r.params[t],
                         "se": r.bse[t], "lo95": r.conf_int().loc[t, 0], "hi95": r.conf_int().loc[t, 1],
                         "p": r.pvalues[t], "n": int(r.nobs)})
t9 = pd.DataFrame(rows)
t9.to_csv(OUTD / "t9_country_models.csv", index=False, float_format="%.4g")
pd.set_option("display.width", 220)
print(t9.round(3).to_string())

# ---------------------------------------------------------------- bootstrap contrasts
d0 = c.assign(gdp_m=c.gdp_y / 1e6).reset_index(drop=True)


LEVELS = [0.1, 0.2, 0.4]                                   # PGA (g) at which slopes are evaluated


def both(d):
    a = fit("deaths_r", "py", d).params
    b = fit("damage_m", "gdp_m", d).params
    out = [a["lpga:lgdp"], b["lpga:lgdp"]]
    for g in LEVELS:
        x = np.log(g / 0.1)
        out += [a["lgdp"] + x * a["lpga:lgdp"], b["lgdp"] + x * b["lpga:lgdp"]]
    return out


names = ["hazard x income", ] + [f"income elasticity at {g} g" for g in LEVELS]
est = both(d0)
bs = []
for _ in range(1000):
    d = d0.iloc[rng.integers(0, len(d0), len(d0))]
    try:
        bs.append(both(d))
    except Exception:
        pass
bs = np.array(bs)
out = []
for k, nm in enumerate(names):
    i, j = 2 * k, 2 * k + 1
    dif = bs[:, i] - bs[:, j]
    out.append({"quantity": nm,
                "deaths": est[i], "deaths_lo95": np.nanpercentile(bs[:, i], 2.5),
                "deaths_hi95": np.nanpercentile(bs[:, i], 97.5),
                "loss": est[j], "loss_lo95": np.nanpercentile(bs[:, j], 2.5),
                "loss_hi95": np.nanpercentile(bs[:, j], 97.5),
                "diff": est[i] - est[j], "diff_lo95": np.nanpercentile(dif, 2.5),
                "diff_hi95": np.nanpercentile(dif, 97.5), "p_one_sided_diff_ge0": np.nanmean(dif >= 0)})
out = pd.DataFrame(out)
out["n_boot"] = len(bs)
out.to_csv(OUTD / "t9b_country_contrast.csv", index=False, float_format="%.4g")
print(out.round(3).to_string())

# ---------------------------------------------------------------- Figure 7
h = c[c.pga_pw >= 0.1].copy()
fig, ax = plt.subplots(1, 2, figsize=(10.5, 4.4))
for a_, col, lab in [(ax[0], "death_rate", "Earthquake deaths per 100,000 per year"),
                     (ax[1], "loss_pct_gdp", "Recorded earthquake loss, % of GDP")]:
    v = h[col].clip(lower=1e-4)
    sc = a_.scatter(h.gdppc_mean, v, s=20 + 300 * (h.pga_pw - 0.1), c=h.pga_pw, cmap="YlOrRd",
                    vmin=0.1, vmax=0.6, edgecolor="0.3", lw=0.4)
    a_.set(xscale="log", yscale="log", xlabel="Mean GDP per capita 1960-2023 (2015 US$)", ylabel=lab)
    a_.grid(alpha=0.3, lw=0.5)
    for _, r in h.nlargest(6, col).iterrows():
        a_.annotate(r.iso3, (r.gdppc_mean, max(r[col], 1e-4)), fontsize=7, xytext=(3, 2),
                    textcoords="offset points")
    for iso in ["JPN", "CHL", "NZL", "USA", "ITA", "TWN"]:
        if iso in h.iso3.values:
            r = h[h.iso3 == iso].iloc[0]
            a_.annotate(iso, (r.gdppc_mean, max(r[col], 1e-4)), fontsize=7, xytext=(3, -8),
                        textcoords="offset points", color="0.25")
ax[0].set_title("a  Fatality component (\u03c4\u1d50)", loc="left")
ax[1].set_title("b  Economic component (\u03c4)", loc="left")
fig.subplots_adjust(wspace=0.32)
cb = fig.colorbar(sc, ax=ax, shrink=0.8, pad=0.02)
cb.set_label("Population-weighted PGA, 475-yr (g)")
fig.text(0.42, -0.03, f"Countries with population-weighted PGA >= 0.1 g (n = {len(h)}); values below "
         "1e-4 plotted at 1e-4 (no recorded deaths or $ loss).", ha="center", fontsize=8.5)
fig.savefig(OUTD / "fig7_country_tax.png", dpi=200, bbox_inches="tight")
c.to_csv(OUTD / "country_tax_table.csv", index=False, float_format="%.5g")
