"""H3, loss-reporting selection (run after 15_event_models.py).

Dollar losses are reported more often for richer countries (Table S5, logit). NCEI also gives a damage class for
most listed events without a dollar figure (1: < ~US$1 M; 2: ~1-5 M; 3: ~5-24 M; 4: >= ~25 M, at the time). Here
those events are given an imputed loss from the real (2015 US$) losses of events of the same class that do have a
dollar figure: the class median (main), and the class 25th and 75th percentiles (bounds). The H3 contrast
beta_L - (gamma - 1) is then re-estimated on the larger sample, with the same country bootstrap as script 15.

Outputs: output/t8e_loss_imputation.csv, output/log_15b.txt
"""
import warnings

import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf
from h3_common import PROC, OUTD

warnings.filterwarnings("ignore")
rng = np.random.default_rng(42)
B = 300

ev = pd.read_parquet(PROC / "h3_events.parquet")
ev["pop_0_200"] = ev.pop_0_100 + ev.pop_100_200
s = ev[(ev.depth <= 100) & (ev.pop_0_200 >= 1000) & ev.gdppc.notna() & (ev.year <= 2023)].copy()
s["lgdp"] = np.log(s.gdppc / 1000.0)
s["ldepth"] = np.log(s.depth.clip(lower=1))
s["mag_c"] = s.mag - 6.5
for b in ["0_25", "25_50", "50_100", "100_200"]:
    s[f"lp_{b}"] = np.log1p(s[f"pop_{b}"])
s["decade"] = (s.year // 10 * 10).astype(str)
s["deaths"] = s.deaths_total.round().astype(int)
RHS = "lgdp + mag_c + I(mag_c**2) + ldepth + lp_0_25 + lp_25_50 + lp_50_100 + lp_100_200 + C(decade)"


def nb(formula, d):
    p0 = smf.glm(formula, d, family=sm.families.Poisson()).fit()
    m = smf.negativebinomial(formula, d)
    for meth in ("newton", "lbfgs"):
        r = m.fit(start_params=np.r_[p0.params.values, 1.0], method=meth, maxiter=500, disp=0)
        if r.mle_retvals.get("converged", False) and np.isfinite(r.params).all():
            return r
    raise RuntimeError("NB did not converge")


def contrast(L):
    g = smf.ols(f"ldmg ~ {RHS}", L).fit().params["lgdp"]
    bL = nb(f"deaths ~ {RHS}", L).params["lgdp"]
    return g - 1, bL, bL - (g - 1)


obs = s[s.damage_musd2015 > 0]
q = obs.groupby("damage_class").damage_musd2015.quantile([0.25, 0.5, 0.75]).unstack()
LOG = ["observed real loss by NCEI damage class (2015 US$ M):", q.round(2).to_string()]
miss = s.matched & s.damage_musd2015.isna() & s.damage_class.notna()
LOG.append(f"events with a dollar loss: {len(obs)}; NCEI-listed with a damage class but no dollar figure: {miss.sum()}")
rows = []
for label, col in [("Reported dollar losses only (as Table 9)", None), ("Imputed: class median", 0.5),
                   ("Imputed: class 25th percentile", 0.25), ("Imputed: class 75th percentile", 0.75)]:
    d = s.copy()
    if col is not None:
        d.loc[miss, "damage_musd2015"] = d.loc[miss, "damage_class"].map(q[col])
    L = d[d.damage_musd2015 > 0].copy()
    L["ldmg"] = np.log(L.damage_musd2015 * 1e6)
    est = contrast(L)
    isos = L.iso3.unique()
    boot = []
    for _ in range(B):
        pick = rng.choice(isos, len(isos), replace=True)
        bd = pd.concat([L[L.iso3 == i] for i in pick])
        if bd.decade.nunique() < L.decade.nunique():
            continue
        try:
            boot.append(contrast(bd))
        except Exception:
            continue
    boot = np.array(boot)
    rows.append({"sample": label, "events": len(L), "countries": L.iso3.nunique(),
                 "loss_ratio_elasticity": est[0], "lr_lo": np.percentile(boot[:, 0], 2.5),
                 "lr_hi": np.percentile(boot[:, 0], 97.5), "fatality_elasticity": est[1],
                 "fe_lo": np.percentile(boot[:, 1], 2.5), "fe_hi": np.percentile(boot[:, 1], 97.5),
                 "difference": est[2], "d_lo": np.percentile(boot[:, 2], 2.5), "d_hi": np.percentile(boot[:, 2], 97.5),
                 "p_one_sided": (boot[:, 2] >= 0).mean(), "n_boot": len(boot)})
    print(rows[-1], flush=True)
t = pd.DataFrame(rows)
t.to_csv(OUTD / "t8e_loss_imputation.csv", index=False, float_format="%.4g")
LOG.append(t.round(3).to_string())
print("\n".join(LOG))
(OUTD / "log_15b.txt").write_text("\n".join(LOG) + "\n", encoding="utf-8")
