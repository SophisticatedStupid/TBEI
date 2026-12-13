"""Final H3 figures (run after 15, 15b and 16; reads their outputs only).

Figure 5 (fig6_partial_dependence.png): (a) modelled income elasticities of the fatality rate and the loss ratio at
fixed hazard and exposure, including the loss ratio with imputed losses (15b); (b) raw ratios by income quintile.
Figure 6 (fig7_country_tax.png): country tectonic tax for high-hazard countries, with non-overlapping labels.
"""
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from h3_common import OUTD

plt.rcParams.update({"font.size": 9, "axes.unicode_minus": True})
t8 = pd.read_csv(OUTD / "t8_event_models.csv")
imp = pd.read_csv(OUTD / "t8e_loss_imputation.csv").set_index("sample")
q = pd.read_csv(OUTD / "fig6b_quintiles.csv")
A1 = t8[t8.model.str.startswith("A1")].iloc[0]
B1 = t8[t8.model.str.startswith("B1")].iloc[0]
B2 = t8[t8.model.str.startswith("B2")].iloc[0]
im = imp.loc["Imputed: class median"]

fig, ax = plt.subplots(1, 2, figsize=(11, 4.4))
x = np.linspace(np.log(0.3), np.log(60), 100)
curves = [(f"Fatality rate, all events: {A1.coef:.2f}", A1.coef, A1.se, "#b2182b", "-", True),
          (f"Fatality rate, events with a reported loss: {B2.coef:.2f}", B2.coef, None, "#b2182b", "--", False),
          (f"Loss ratio, reported losses only: {B1.coef - 1:.2f}", B1.coef - 1, B1.se, "#2166ac", "--", True),
          (f"Loss ratio, with imputed losses ({int(im.events)} events): {im.loss_ratio_elasticity:.2f}",
           im.loss_ratio_elasticity, None, "#2166ac", "-", False)]
for lab, b_, se_, col, ls, shade in curves:
    lab = lab.replace(": -", ": −")
    ax[0].plot(np.exp(x) * 1000, np.exp(b_ * x), color=col, ls=ls, lw=2, label=lab)
    if shade:
        ax[0].fill_between(np.exp(x) * 1000, np.exp((b_ - 1.96 * se_) * x), np.exp((b_ + 1.96 * se_) * x),
                           color=col, alpha=0.10)
ax[0].axhline(1, color="0.5", lw=0.6)
ax[0].set(xscale="log", yscale="log", xlabel="GDP per capita (2015 US$)",
          ylabel="Relative to a country at US$ 1,000 per head")
ax[0].set_title("a  Income elasticities at fixed hazard and exposure", loc="left", fontsize=10)
ax[0].legend(fontsize=7.5, loc="lower left", frameon=False)
ax[1].plot(q.gdp, 1e5 * q.deaths / q.expo, "o-", color="#b2182b", label="Deaths per 100,000 people within 50 km")
ax[1].plot(q.gdp, 100 * q.loss / q.egdp, "s-", color="#2166ac",
           label="Reported loss, % of one year's GDP within 50 km")
ax[1].set(xscale="log", yscale="log", xlabel="GDP per capita, quintile median (2015 US$)",
          ylabel="Deaths per 100,000 (circles); loss, % of GDP (squares)")
ax[1].set_title("b  Raw ratios for M ≥ 6.5 events by income quintile", loc="left", fontsize=10)
ax[1].legend(fontsize=7.5, frameon=False, loc="lower left")
from matplotlib.ticker import NullFormatter, FixedLocator, FuncFormatter  # noqa: E402
ax[1].xaxis.set_minor_formatter(NullFormatter())
ax[1].xaxis.set_major_locator(FixedLocator([1000, 2000, 5000, 10000, 30000]))
ax[1].xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}"))
for a_ in ax:
    a_.grid(alpha=0.3, which="both", lw=0.5)
    a_.spines[["top", "right"]].set_visible(False)
fig.tight_layout()
fig.savefig(OUTD / "fig6_partial_dependence.png", dpi=300)
plt.close(fig)

# ---------------------------------------------------------------- Figure 6
c = pd.read_csv(OUTD / "country_tax_table.csv")
h = c[c.pga_pw >= 0.1].copy()
fig, ax = plt.subplots(1, 2, figsize=(11, 4.6))
LAB = {"death_rate": ["HTI", "ARM", "NIC", "PER", "IRN", "GTM", "CHL", "JPN", "TWN", "ITA", "NZL"],
       "loss_pct_gdp": ["ARM", "NIC", "HTI", "MNE", "ALB", "CHL", "NZL", "JPN", "TWN", "ITA"]}
for a_, col, lab in [(ax[0], "death_rate", "Earthquake deaths per 100,000 per year"),
                     (ax[1], "loss_pct_gdp", "Recorded earthquake loss, % of GDP")]:
    v = h[col].clip(lower=1e-4)
    sc = a_.scatter(h.gdppc_mean, v, s=20 + 300 * (h.pga_pw - 0.1), c=h.pga_pw, cmap="YlOrRd",
                    vmin=0.1, vmax=0.6, edgecolor="0.3", lw=0.4)
    a_.set(xscale="log", yscale="log", xlabel="Mean GDP per capita, 1960–2023 (2015 US$)", ylabel=lab)
    a_.grid(alpha=0.3, lw=0.5)
    a_.spines[["top", "right"]].set_visible(False)
    placed = []
    for iso in LAB[col]:
        if iso not in h.iso3.values:
            continue
        r = h[h.iso3 == iso].iloc[0]
        xy = (np.log10(r.gdppc_mean), np.log10(max(r[col], 1e-4)))
        dy = {"ITA": -12, "NZL": 6, "TWN": 4}.get(iso, 6)
        for _ in range(8):                       # nudge the label until it clears earlier ones
            if all(abs(xy[0] - px) > 0.18 or abs(xy[1] + dy / 40 - py) > 0.22 for px, py in placed):
                break
            dy -= 9
        placed.append((xy[0], xy[1] + dy / 40))
        a_.annotate(iso, (r.gdppc_mean, max(r[col], 1e-4)), fontsize=7.5, xytext=(5, dy), textcoords="offset points",
                    arrowprops=dict(arrowstyle="-", lw=0.4, color="0.4"))
ax[0].set_title("a  Fatality component (τᵐ)", loc="left", fontsize=10)
ax[1].set_title("b  Economic component (τ)", loc="left", fontsize=10)
fig.subplots_adjust(wspace=0.32, bottom=0.2)
cb = fig.colorbar(sc, ax=ax, shrink=0.8, pad=0.02)
cb.set_label("Population-weighted PGA, 475-yr (g)")
fig.text(0.42, 0.02, f"Countries with population-weighted PGA ≥ 0.1 g (n = {len(h)}); countries with no recorded "
         "deaths or dollar loss are plotted at 10⁻⁴.", ha="center", fontsize=8.5)
fig.savefig(OUTD / "fig7_country_tax.png", dpi=300, bbox_inches="tight")
print("figures written")
