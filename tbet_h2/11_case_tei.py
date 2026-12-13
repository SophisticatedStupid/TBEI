"""H2, seismic-cycle part: TEI_v for case-study sites, by time window, with Monte Carlo uncertainty.

TEI_v = sum(dz_i) / sum(|dz_i|) over the phases in the window (-1 net-destructive ... +1 net-creative).
Every input is drawn uniformly between the low and high values in case_parameters.csv.
"""
import numpy as np, pandas as pd, matplotlib.pyplot as plt
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "outputs"; OUT.mkdir(exist_ok=True)
P = pd.read_csv(ROOT / "case_parameters.csv")
rng = np.random.default_rng(7); N = 10_000


def u(case, site, par):
    r = P[(P.case == case) & (P.site == site) & (P.parameter == par)].iloc[0]
    return rng.uniform(r.low, r.high, N) if r.high > r.low else np.full(N, float(r.low))


def tei(*phases):
    num = sum(phases); den = sum(np.abs(p) for p in phases)
    return num / den, num, den


rows = []


def add(case, site, btype, window, years, t, net, gross, note):
    rows.append({"case": case, "site": site, "boundary_type": btype, "window": window, "window_years": years,
                 "tei_med": np.median(t), "tei_lo": np.percentile(t, 2.5), "tei_hi": np.percentile(t, 97.5),
                 "net_m_med": np.median(net), "gross_m_med": np.median(gross), "note": note})


# --- Isla Santa Maria (Maule segment, Nazca-South America subduction) --------------------------------
S = ("maule", "Isla Santa Maria")
co35, inter, co10, f = u(*S, "co_1835"), u(*S, "inter_1835_2010"), u(*S, "co_2010"), u(*S, "permanent_fraction")
one = np.ones(N)
add(*S, "Subduction", "Interseismic decade (any 10 yr, 1835-2010)", "10", -one, inter * 10 / 175, np.abs(inter) * 10 / 175,
    "interseismic subsidence only")
t, n, g = tei(inter, co10)
add(*S, "Subduction", "Observed cycle 1835-2010 (interseismic + 2010 event)", "175", t, n, g,
    "postseismic after 1835 is inside the interseismic term")
t, n, g = tei(co35, inter)
add(*S, "Subduction", "Observed cycle 1835 event + 1835-2010 interseismic", "175", t, n, g, "alternative cycle boundaries")
t = f / (2 - f)
add(*S, "Subduction", "Millennial (permanent fraction 10-20%)", "1e3-1e4", t, f * co10, (2 - f) * co10,
    "TEI = f/(2-f) when a fraction f of coseismic uplift is permanent")

# --- Oshika Peninsula (Japan Trench subduction) -------------------------------------------------------
O = ("tohoku", "Oshika Peninsula")
rate, co, p10, p100 = u(*O, "inter_rate"), u(*O, "co_2011"), u(*O, "post_10yr_obs"), u(*O, "post_100yr")
T, lt = u(*O, "T_rec"), u(*O, "lt_rate")
add(*O, "Subduction", "Pre-2011 decade (2000-2010)", "10", -one, rate * 10 / 1000, np.abs(rate) * 10 / 1000,
    "interseismic subsidence only")
t, n, g = tei(rate * 120 / 1000, co, p10)
add(*O, "Subduction", "Observed century 1891-2021 (120 yr interseismic + 2011 + 10 yr postseismic)", "130", t, n, g,
    "all phases observed")
t, n, g = tei(rate * T / 1000, co, p100)
add(*O, "Subduction", "Full cycle, constant interseismic subsidence (Ikeda et al. 2012 model)", "600-1000", t, n, g,
    "contradicts the geological record (net subsidence of several metres per cycle)")
net = lt * T / 1000
resid = net - co - p100                                  # interseismic term needed to match geology
t, n, g = tei(co, p100, resid)
add(*O, "Subduction", "Full-cycle scenario forced to match the terrace rate (not observed)", "600-1000", t, n, g,
    "interseismic treated as one net term; any uplift-then-subsidence history lowers TEI further")

# --- Himalaya, Gorkha rupture area (continental collision) -------------------------------------------
Hh = ("himalaya", "High Himalaya (Gorkha rupture)")
coh, rh, ph, Th = u(*Hh, "co_2015"), u(*Hh, "inter_rate"), u(*Hh, "post_2yr"), u(*Hh, "T_rec")
add(*Hh, "Continental collision", "Interseismic decade", "10", one, rh * 10 / 1000, rh * 10 / 1000, "uplift only")
t, n, g = tei(rh * Th / 1000, coh, ph)
add(*Hh, "Continental collision", "Full cycle (recurrence 100-500 yr assumed)", "100-500", t, n, g,
    "tectonic terms only; erosion not included")
Hk = ("himalaya", "Kathmandu basin")
cok, rk, Tk = u(*Hk, "co_2015"), u(*Hk, "inter_rate"), u(*Hk, "T_rec")
t, n, g = tei(rk * Tk / 1000, cok)
add(*Hk, "Continental collision", "Full cycle (recurrence 100-500 yr assumed)", "100-500", t, n, g,
    "both phases uplift; balance is with erosion and sediment loss")

# --- Noto 2024 (intraplate reverse faulting) ----------------------------------------------------------
add("noto", "Northern Noto coast", "Intraplate reverse (back-arc)", "2024 event, vertical (coastal sites)", "event",
    one, np.full(N, 5.2), np.full(N, 5.2), "coastal sites uplifted only (max 5.2 m)")
add("noto", "Northern Noto coast", "Intraplate reverse (back-arc)", "2024 event, areal (TEI_A; A- assumed ~0)", "event",
    one, np.full(N, 4.4), np.full(N, 4.4), "4.4 km2 emerged; no tectonic land loss documented on the uplifted coast")

res = pd.DataFrame(rows); res.to_csv(OUT / "t10_case_tei.csv", index=False)
pd.set_option("display.width", 250)
print(res[["site", "window", "tei_med", "tei_lo", "tei_hi", "net_m_med", "gross_m_med"]].round(3).to_string())

# Figure 5b: TEI by case and window
fig, ax = plt.subplots(figsize=(9.5, 5.6))
lab = [f"{r.site}: {r.window}".replace("TEI_A", "TEI$_A$").replace("A- assumed", "A$^-$ assumed") for r in res.itertuples()]
y = np.arange(len(res))[::-1]
col = res.boundary_type.map({"Subduction": "#d1495b", "Continental collision": "#edae49",
                             "Intraplate reverse (back-arc)": "#6c757d"})
ax.errorbar(res.tei_med, y, xerr=[res.tei_med - res.tei_lo, res.tei_hi - res.tei_med], fmt="none", ecolor="0.5", capsize=2)
ax.scatter(res.tei_med, y, c=col, s=40, zorder=3, edgecolors="k", linewidths=0.4)
ax.axvline(0, c="k", lw=0.7); ax.axvspan(-0.2, 0.2, color="0.92", zorder=0)
ax.set_yticks(y, [l if len(l) < 95 else l[:92] + "..." for l in lab], fontsize=7)
ax.set_xlim(-1.08, 1.08); ax.set_xlabel("TEI$_v$  (−1 net-destructive, 0 balanced, +1 net-creative)")
ax.spines[["top", "right"]].set_visible(False)
plt.tight_layout(); plt.savefig(OUT / "fig5b_case_tei_by_window.png", dpi=300, bbox_inches="tight"); plt.close()
