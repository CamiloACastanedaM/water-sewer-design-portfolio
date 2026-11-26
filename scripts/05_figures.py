"""Figures for the README and the design memo -> figures/*.png"""
import json, math
import numpy as np, pandas as pd, rasterio
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LightSource
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIG = ROOT / "figures"; FIG.mkdir(exist_ok=True)
L = json.loads((ROOT / "data/layout.json").read_text())
N = L["nodes"]
wn_nodes = pd.read_csv(ROOT / "water/nodes.csv", index_col=0)
wn_pipes = pd.read_csv(ROOT / "water/pipes.csv", index_col=0)
sw = pd.read_csv(ROOT / "sewer/reaches.csv", index_col=0)
mh = pd.read_csv(ROOT / "sewer/manholes.csv", index_col=0)
inp_xy = {}
for line in (ROOT / "sewer/model.inp").read_text().split("[COORDINATES]")[1].splitlines():
    p = line.split()
    if len(p) == 3: inp_xy[p[0]] = (float(p[1]), float(p[2]))
CREDIT = "Terrain: Copernicus DEM GLO-30 (© DLR e.V. / Airbus, provided under COPERNICUS by the EU and ESA). Layout fictitious."

with rasterio.open(ROOT / "data/dem/site_dem_9377_5m.tif") as d:
    Z = d.read(1); b = d.bounds
ext = (b.left, b.right, b.bottom, b.top)
X0, Y0 = b.left, b.bottom


def base(ax, title):
    hs = LightSource(azdeg=315, altdeg=45).hillshade(Z, dx=5, dy=5, vert_exag=3)
    ax.imshow(hs, cmap="gray", extent=ext, alpha=0.55)
    cs = ax.contour(np.linspace(b.left, b.right, Z.shape[1]), np.linspace(b.top, b.bottom, Z.shape[0]), Z,
                    levels=np.arange(1510, 1560, 1), colors="#8a6d3b", linewidths=0.3)
    ax.clabel(cs, levels=np.arange(1515, 1560, 5), fontsize=6, fmt="%d")
    for lot in L["lots"]:
        x, y = zip(*lot["poly"], lot["poly"][0]); ax.plot(x, y, color="#b9b9b9", lw=0.3)
    x, y = zip(*L["park"], L["park"][0]); ax.fill(x, y, color="#cfe8c4", zorder=1)
    for s in L["streets"]:
        (xa, ya), (xb, yb) = s["pts"]
        ang = math.degrees(math.atan2(yb - ya, xb - xa))
        ang = ang - 180 if abs(ang) > 90 else ang
        ax.text((xa + xb) / 2, (ya + yb) / 2, s["id"].upper(), fontsize=5.5, rotation=ang, ha="center", va="center",
                color="#555", rotation_mode="anchor", zorder=6)
    ax.set_aspect("equal"); ax.set_title(title, fontsize=11, loc="left")
    ax.set_xlabel("Easting (m), EPSG:9377", fontsize=7); ax.set_ylabel("Northing (m)", fontsize=7)
    ax.tick_params(labelsize=6); ax.ticklabel_format(useOffset=False, style="plain")
    ax.annotate("N", xy=(0.96, 0.95), xytext=(0.96, 0.86), xycoords="axes fraction", ha="center",
                arrowprops=dict(arrowstyle="-|>", color="k"), fontsize=9)
    ax.text(0.01, 0.01, CREDIT, transform=ax.transAxes, fontsize=5, color="#444")


# 1. Water network: peak-hour pressure
fig, ax = plt.subplots(figsize=(9, 8))
base(ax, "Water distribution: peak-hour pressure (EPANET 2.2)")
for pid, r in wn_pipes.iterrows():
    a, bnode = ("R-1", "N02") if pid == "P-SUP" else (None, None)
    if a is None:
        _, kind, i = pid.split("-")
        k = int(kind[1:]) - 1; i = int(i)
        a, bnode = (f"N{i}{k}", f"N{i + 1}{k}") if kind[0] == "K" else (f"N{k}{i}", f"N{k}{i + 1}")
    pa = inp_xy.get(a) or (N[a]["e"], N[a]["n"]) if a != "R-1" else None
    if a == "R-1":
        up = np.array([N["N02"]["e"], N["N02"]["n"]]); dv = up - np.array([N["N12"]["e"], N["N12"]["n"]])
        pa = tuple(up + 60 * dv / np.linalg.norm(dv))
        ax.plot(*pa, marker="s", color="navy", ms=8, zorder=7); ax.text(pa[0] + 8, pa[1], "Existing main\nHGL 1570.0 m", fontsize=6)
    pb = (N[bnode]["e"], N[bnode]["n"])
    ax.plot([pa[0], pb[0]], [pa[1], pb[1]], color="#1f5fbf", lw=1.6, zorder=4)
sc = ax.scatter([N[k]["e"] for k in wn_nodes.index], [N[k]["n"] for k in wn_nodes.index], c=wn_nodes.p_peak_hour_m,
                cmap="viridis", s=45, zorder=5, edgecolors="k", linewidths=0.4)
for h in ["N11", "N14", "N31", "N34"]:
    ax.plot(N[h]["e"] + 6, N[h]["n"] + 6, marker="^", color="red", ms=7, zorder=6)
plt.colorbar(sc, ax=ax, shrink=0.6, label="Pressure at peak hour (m)")
ax.plot([], [], "r^", label="Fire hydrant (75 mm)"); ax.plot([], [], color="#1f5fbf", label="PVC 75 mm (3 in) RDE 21")
ax.legend(fontsize=7, loc="upper left")
fig.tight_layout(); fig.savefig(FIG / "water-network-pressure.png", dpi=180); plt.close(fig)

# 2. Sewer network plan
fig, ax = plt.subplots(figsize=(9, 8))
base(ax, "Sanitary sewer: layout, flow direction and design flow (SWMM 5.2 check)")
for rid, r in sw.iterrows():
    pa, pb = inp_xy[r["from"]], inp_xy[r["to"]]
    ax.annotate("", xy=pb, xytext=pa, arrowprops=dict(arrowstyle="-|>", color="#8b2f2f", lw=1.6), zorder=4)
    mx, my = (pa[0] + pb[0]) / 2, (pa[1] + pb[1]) / 2
    ax.text(mx, my, f"{r.Q_design_Ls:.1f} L/s\n{r.slope_pct:.1f}%", fontsize=5, color="#8b2f2f", zorder=6,
            bbox=dict(fc="white", ec="none", alpha=0.7, pad=0.5))
ax.scatter([inp_xy[k][0] for k in mh.index], [inp_xy[k][1] for k in mh.index], s=30, facecolor="white",
           edgecolor="k", zorder=5)
ax.text(inp_xy["OUT-1"][0] - 6, inp_xy["OUT-1"][1] - 14, "Existing interceptor\n(connection, fictitious)",
        fontsize=6, ha="right", va="top", bbox=dict(fc="white", ec="none", alpha=0.7, pad=0.5))
ax.plot([], [], color="#8b2f2f", label="PVC 200 mm, n = 0.010"); ax.scatter([], [], facecolor="white", edgecolor="k", label="Manhole")
ax.legend(fontsize=7, loc="upper left")
fig.tight_layout(); fig.savefig(FIG / "sewer-network-plan.png", dpi=180); plt.close(fig)

# 3. Collector profile (Calle 4 + outfall)
coll = sw.loc[[i for i in sw.index if i.startswith("S-C4") or i == "S-OUT"]]
st, g, inv, crown, names = [0.0], [], [], [], []
x = 0.0
for rid, r in coll.iterrows():
    names.append(r["from"]); g.append(mh.loc[r["from"], "ground_m"]); inv.append(r.inv_up_m); crown.append(r.inv_up_m + r.D_int_m)
    x += r.length_m; st.append(x)
names.append(coll.iloc[-1]["to"]); g.append(mh.loc[names[-1], "ground_m"])
inv.append(coll.iloc[-1].inv_dn_m); crown.append(coll.iloc[-1].inv_dn_m + coll.iloc[-1].D_int_m)
fig, ax = plt.subplots(figsize=(11, 4.5))
ax.plot(st, g, color="#6b4f2a", lw=1.5, label="Ground (Copernicus DEM)")
ax.plot(st, inv, color="#8b2f2f", lw=1.2, label="Invert"); ax.plot(st, crown, color="#8b2f2f", lw=0.8, ls="--", label="Crown")
ax.plot(st, [z - 1.2 for z in g], color="grey", lw=0.6, ls=":", label="Minimum cover 1.20 m")
for s, n, gz, iz in zip(st, names, g, inv):
    ax.plot([s, s], [iz, gz], color="k", lw=3, alpha=0.5); ax.text(s, gz + 0.25, n, fontsize=7, ha="center")
for (rid, r), s0, s1 in zip(coll.iterrows(), st[:-1], st[1:]):
    ax.text((s0 + s1) / 2, min(inv) - 0.9, f"{rid}\nL {r.length_m:.0f} m  S {r.slope_pct:.2f}%\nQ {r.Q_design_Ls:.1f} L/s  y/D {r.y_D:.2f}\n"
            f"τ {r.tau_Pa:.2f} Pa  V {r.V_ms:.2f} m/s", fontsize=5.5, ha="center", va="top")
ax.set_ylim(min(inv) - 3.2, max(g) + 1); ax.set_xlabel("Distance along the collector (m)"); ax.set_ylabel("Elevation (m)")
ax.set_title("Main collector profile: Calle 4 to the outfall (vertical exaggeration ~20x)", loc="left", fontsize=11)
ax.legend(fontsize=7, loc="upper right"); ax.grid(alpha=0.3)
fig.tight_layout(); fig.savefig(FIG / "collector-profile.png", dpi=180); plt.close(fig)

# 4. Demand pattern
pat = pd.read_csv(ROOT / "water/pattern.csv")
fig, ax = plt.subplots(figsize=(7, 3))
ax.step(pat.hour, pat.multiplier, where="post", color="#1f5fbf"); ax.axhline(1.6, color="red", ls="--", lw=0.8)
ax.text(0.2, 1.62, "k2 = 1.6 (peak hour = QMH)", fontsize=7, color="red")
ax.set_xlabel("Hour"); ax.set_ylabel("Multiplier of QMD"); ax.set_xticks(range(0, 25, 3)); ax.grid(alpha=0.3)
ax.set_title("Residential demand pattern used in the 24 h extended-period run", loc="left", fontsize=10)
fig.tight_layout(); fig.savefig(FIG / "demand-pattern.png", dpi=180); plt.close(fig)
print(sorted(p.name for p in FIG.glob("*.png")))
