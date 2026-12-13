"""Figure 1: TBET conceptual diagram.

(a) Schematic subduction margin: land-creating processes (green) and land-destroying
    processes (red), with the settlement trade-off (benefits vs tectonic tax).
(b) Land level of a coastal point through repeated seismic cycles (Santa María-like values:
    +2.7 m coseismic, -1.45 m interseismic over 175 yr, ~10% permanent), with TEI_v
    evaluated over a decade, one cycle and many cycles.
Output: E:/TBEI/fig1_tbet_concept.png
"""
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, FancyArrowPatch

GREEN, RED, BLUE, GREY = "#1b7837", "#b2182b", "#2166ac", "0.35"
fig = plt.figure(figsize=(12, 9))
ax = fig.add_axes([0.04, 0.42, 0.92, 0.55])
bx = fig.add_axes([0.08, 0.06, 0.86, 0.29])

# ======================================================================= (a) cross-section
ax.set_xlim(0, 100)
ax.set_ylim(-42, 37)
ax.axis("off")
sea = Polygon([[0, 0], [38, 0], [38, -6], [24, -9], [0, -10]], color="#d6eaf8", zorder=0)
ax.add_patch(sea)
ax.plot([0, 38], [0, 0], color=BLUE, lw=1)
# oceanic plate (subducting slab)
slab_top = np.array([[0, -10], [24, -12], [40, -18], [60, -30], [72, -40]])
slab_bot = slab_top + [0, -6]
ax.add_patch(Polygon(np.vstack([slab_top, slab_bot[::-1]]), color="#7f8c8d", alpha=0.55, zorder=1))
ax.text(9, -15.5, "Oceanic plate", fontsize=9, color="white", weight="bold")
# overriding plate with forearc, coast, arc and mountain front
xs = np.array([24, 30, 38, 44, 50, 56, 60, 64, 70, 78, 86, 100])
ys = np.array([-9, -6, 0.0, 2.5, 3.5, 5, 13, 6, 8, 15, 19, 18])
over = Polygon(np.vstack([np.c_[xs, ys], [[100, -40], [72, -40], [60, -30], [40, -18], [24, -12]]]),
               color="#e8d8b8", zorder=1)
ax.add_patch(over)
ax.plot(xs, ys, color="0.25", lw=1.2, zorder=2)
ax.add_patch(Polygon([[57.5, 5.5], [60, 13], [62.5, 6.5]], color="#a04000", zorder=3))       # arc volcano
ax.annotate("", xy=(60, 13.3), xytext=(60, 16.5),
            arrowprops=dict(arrowstyle="<-", color="#a04000", lw=1.5))
ax.text(24, -10.6, "trench", fontsize=8, color=GREY, ha="center", va="top")
ax.plot([24], [-9], marker="v", color=GREY, ms=6)
ax.text(50, -24, "Overriding plate", fontsize=9, color="0.3", style="italic")
# locked zone and hinge line
ax.plot([24, 36], [-12.2, -16.8], color=RED, lw=4, alpha=0.6, solid_capstyle="round")
ax.text(26, -20.5, "locked megathrust\n(slips in great earthquakes)", fontsize=8, color=RED)
ax.axvline(40.5, ymin=0.46, ymax=0.64, color=GREY, ls=":", lw=1)
ax.text(41, 8.5, "hinge line", fontsize=8, color=GREY, rotation=90, va="bottom")

# processes
def tag(x, y, text, color, ha="left"):
    ax.text(x, y, text, fontsize=9, color=color, ha=ha, va="center",
            bbox=dict(boxstyle="round,pad=0.25", fc="white", ec=color, lw=0.8))


def arrow(x0, y0, x1, y1, color):
    ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle="-|>", mutation_scale=14, color=color, lw=1.6))


arrow(33, -3.5, 33, 2.5, GREEN)
tag(18, 6.5, "coseismic uplift\nseaward of the hinge", GREEN)
arrow(46, 6.5, 46, 1.5, RED)
tag(33, 22.0, "coseismic subsidence landward\nof the hinge; interseismic\nsubsidence of the coast", RED)
ax.plot([44, 46], [18.6, 7.2], color=RED, lw=0.6, ls="--")
tag(63, 24.5, "arc volcanism", GREEN)
ax.plot([62, 60.5], [23.3, 16.8], color=GREEN, lw=0.6, ls="--")
arrow(84, 10, 84, 16.5, GREEN)
tag(86.5, 9.5, "orogenic rock\nuplift", GREEN)
arrow(24.5, -13.8, 29, -11.6, GREEN)
tag(1, -25.5, "accretion of sediment\nat the margin", GREEN)
ax.plot([10, 25], [-23.5, -13.4], color=GREEN, lw=0.6, ls="--")
tag(1, 14.5, "tsunami erosion", RED)
ax.annotate("", xy=(37.5, 0.8), xytext=(14, 13.5), arrowprops=dict(arrowstyle="-|>", color=RED, lw=1.2,
                                                                     connectionstyle="arc3,rad=-0.25"))
tag(66, 1.6, "landslides,\nliquefaction", RED)
tag(88, 2.0, "erosion of\nthe range", RED)
ax.plot([90, 85], [4.3, 15.5], color=RED, lw=0.6, ls="--")
# settlement
for xh in (47.5, 49.2, 51.0, 68.5, 70.2):
    yh = np.interp(xh, xs, ys)
    ax.add_patch(Polygon([[xh - 0.6, yh], [xh + 0.6, yh], [xh + 0.6, yh + 1.1], [xh, yh + 1.8],
                          [xh - 0.6, yh + 1.1]], color="#34495e", zorder=4))
ax.text(66, -14, "Settlement draws on tectonic benefits B\n(water, fertile soils, relief, harbours, minerals)\n"
        "and pays a tectonic tax τ (earthquake deaths and losses)", fontsize=8.5, color="#34495e",
        bbox=dict(boxstyle="round,pad=0.4", fc="#f4f6f7", ec="#34495e", lw=0.8))
ax.plot([69.5, 69.5], [-10.8, 6.9], color="#34495e", lw=0.6, ls="--")
ax.text(0, 36, "a", fontsize=14, weight="bold", va="top")
ax.text(3, 36, "Land-creating (green) and land-destroying (red) processes at a convergent plate boundary",
        fontsize=10.5, va="top")

# ======================================================================= (b) land level through cycles
T, co, inter = 175.0, 1.8, -1.45              # Isla Santa María-like cycle (TEI_v ~ +0.1)
lt = (co + inter) / T * 1000                   # long-term rate implied, mm/yr
t, z, steps = [], [], []
level = 0.0
for k in range(4):
    tt = np.linspace(k * T, (k + 1) * T, 60)
    zz = level + inter * (tt - k * T) / T
    t += list(tt)
    z += list(zz)
    steps.append(((k + 1) * T, zz[-1], zz[-1] + co))
    level = zz[-1] + co
    t.append((k + 1) * T)
    z.append(level)
t, z = np.array(t), np.array(z)
bx.plot(t, z, color="0.2", lw=1.6, label="land level relative to sea level")
bx.plot([0, 4 * T], [0, 4 * (co + inter)], color=GREEN, lw=1.2, ls="--",
        label="long-term trend (recorded by marine terraces)")
for x, z0, z1 in steps:
    bx.annotate("", xy=(x, z1), xytext=(x, z0), arrowprops=dict(arrowstyle="-|>", color=GREEN, lw=1.4))
bx.axvspan(T + 100, T + 110, ymin=0.0, ymax=0.55, color=RED, alpha=0.18, lw=0)
bx.text(T + 105, -2.0, "a decade between earthquakes:\nTEI$_v$ = −1", ha="center", va="top", fontsize=8.5, color=RED)
bx.annotate("", xy=(T, 2.35), xytext=(2 * T, 2.35), arrowprops=dict(arrowstyle="<->", color="0.15", lw=1.2))
bx.text(1.5 * T, 2.45, f"one seismic cycle: net +{co + inter:.2f} m against {co - inter:.1f} m of gross motion, TEI$_v$ ≈ +{(co + inter) / (co - inter):.1f}",
        ha="center", va="bottom", fontsize=8.5, color="0.15")
bx.annotate("", xy=(0, 3.25), xytext=(4 * T, 3.25), arrowprops=dict(arrowstyle="<->", color=GREEN, lw=1.2))
bx.text(2 * T, 3.35, "many cycles (10⁴–10⁵ yr): the permanent residual accumulates, so the coast is net-creative",
        ha="center", va="bottom", fontsize=8.5, color=GREEN)
bx.set_xlim(-10, 4 * T + 10)
bx.set_ylim(-2.9, 4.0)
bx.set_xlabel("Time (years)")
bx.set_ylabel("Land level (m)")
bx.spines[["top", "right"]].set_visible(False)
bx.legend(loc="lower right", frameon=False, fontsize=8.5)
bx.text(-0.06, 1.08, "b", transform=bx.transAxes, fontsize=14, weight="bold", va="top")
bx.text(-0.035, 1.08, "Vertical motion of a coastal point through repeated seismic cycles: interseismic subsidence, "
        "coseismic uplift (arrows), small permanent residual", transform=bx.transAxes, fontsize=10.5, va="top")
fig.savefig(__import__("pathlib").Path(__file__).resolve().parent / "fig1_tbet_concept.png", dpi=250, bbox_inches="tight")
print("saved")
