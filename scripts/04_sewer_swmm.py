"""Sanitary sewer design (hand method) checked with EPA SWMM 5.2 (dynamic wave) -> sewer/*.

Criteria (Resolución 0330 de 2017, RAS):
  return coefficient 0.85 (Art. 134-1), peaking factor 1.4-3.8 (Art. 134-4, Harmon used),
  wrong connections 0.2 L/s.ha (Art. 134-5), infiltration 0.1 L/s.ha of street (Art. 134-6),
  min design flow 1.5 L/s per reach (Art. 134-7), D int >= 170 mm (Art. 140), shear >= 1.0 Pa (Art. 141),
  V <= 5 m/s (Art. 142), y/D <= 0.85 (Art. 143), cover >= 1.20 m under traffic (Art. 139),
  manholes <= 120 m apart (Art. 154), drop manhole when the invert step > 0.75 m (Art. 155),
  2 cm crown drop through a manhole (Art. 137).
"""
import json, math, re, itertools
import numpy as np, pandas as pd
from pathlib import Path
from pyswmm import Simulation

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "sewer"; OUT.mkdir(exist_ok=True)
L = json.loads((ROOT / "data/layout.json").read_text())
N = L["nodes"]

DNETA, CR = 130.0, 0.85
CE, INF = 0.2, 0.1                     # L/s.ha
Q_MIN, TAU_MIN, V_MAX, YD_MAX = 1.5, 1.0, 5.0, 0.85
COVER, DROP_LIMIT, CROWN_DROP = 1.20, 0.75, 0.02
N_MANNING = 0.010                      # PVC
# PVC sewer pipe: nominal -> approximate internal / external diameter (m); check the supplier catalogue
PIPES = [("200 mm", 0.182, 0.200), ("250 mm", 0.227, 0.250), ("315 mm", 0.284, 0.315)]
RHO_G = 9810.0

cu, cv = L["axes"]["calles_u"], L["axes"]["carreras_v"]
nr, nc = len(cu), len(cv)
site_ha = (cu[-1] + L["row_m"]) * (cv[-1] + L["row_m"]) / 1e4
POP = sum(l["hab"] for l in L["lots"])

# Reaches: carreras run downhill (i -> i+1); the collector runs along Calle 4 (j -> j+1); then the outfall
reaches = [(f"S-K{j + 1}-{i}", f"N{i}{j}", f"N{i + 1}{j}") for j in range(nc) for i in range(nr - 1)]
reaches += [(f"S-C4-{j}", f"N{nr - 1}{j}", f"N{nr - 1}{j + 1}") for j in range(nc - 1)]
reaches.append(("S-OUT", f"N{nr - 1}{nc - 1}", "OUT-1"))
last = N[f"N{nr - 1}{nc - 1}"]
uv = L["axes"]; ang = math.radians(uv["u_downslope_az_deg"])
oe, on = last["e"] + 40 * math.sin(ang), last["n"] + 40 * math.cos(ang)
import rasterio
dem = rasterio.open(ROOT / "data/dem/site_dem_9377_5m.tif")
oz = float(next(dem.sample([(oe, on)]))[0])
nodes = {k: dict(v) for k, v in N.items()}
nodes["OUT-1"] = {"id": "OUT-1", "e": round(oe, 3), "n": round(on, 3), "z": round(oz, 2)}

# Own population and street area of each reach
own_hab = {r[0]: 0.0 for r in reaches}
for lot in L["lots"]:
    own_hab[f"S-K{lot['front_carrera'] + 1}-{lot['calle_gap']}"] += lot["hab"]


def length(a, b):
    return math.hypot(nodes[a]["e"] - nodes[b]["e"], nodes[a]["n"] - nodes[b]["n"])


def partial(q, d, s):
    """Circular pipe, partial flow by Manning: returns y/D, V, shear (Pa)."""
    lo, hi = 1e-4, 2 * math.pi * 0.94
    for _ in range(80):
        th = (lo + hi) / 2
        a = d * d / 8 * (th - math.sin(th)); r = a / (d * th / 2)
        (lo, hi) = (th, hi) if a * r ** (2 / 3) * s ** 0.5 / N_MANNING < q else (lo, th)
    a = d * d / 8 * (th - math.sin(th)); r = a / (d * th / 2)
    return (1 - math.cos(th / 2)) / 2, q / a, RHO_G * r * s


def harmon(p):
    return min(3.8, max(1.4, 1 + 14 / (4 + math.sqrt(p / 1000))))


up = {r[0]: [q[0] for q in reaches if q[2] == r[1]] for r in reaches}
rows, inv_out, crown_out = {}, {}, {}
for rid, a, b in reaches:              # list order is already upstream -> downstream
    hab = own_hab[rid] + sum(rows[u]["hab_acc"] for u in up[rid])
    ln = length(a, b)
    street_ha = ln * L["row_m"] / 1e4
    inf = INF * street_ha + sum(rows[u]["inf_acc"] for u in up[rid])
    ce = CE * site_ha * (hab / POP)
    qmd = CR * DNETA * hab / 86400
    f = harmon(max(hab, 1))
    qd = max(Q_MIN, f * qmd + inf + ce)
    for name, di, de in PIPES:
        s_tau = next(s / 10000 for s in range(20, 2000) if partial(qd / 1000, di, s / 10000)[2] >= TAU_MIN)
        inv_up_max = nodes[a]["z"] - COVER - de
        if up[rid]:
            inv_up_max = min(inv_up_max, min(crown_out[u] for u in up[rid]) - CROWN_DROP - di)
        inv_dn_min_cover = nodes[b]["z"] - COVER - de
        s = max(s_tau, (inv_up_max - inv_dn_min_cover) / ln)
        y, v, tau = partial(qd / 1000, di, s)
        if y <= YD_MAX and v <= V_MAX:
            break
    else:
        raise SystemExit(f"{rid}: no pipe size fits")
    inv_dn = inv_up_max - s * ln
    step = (min(crown_out[u] for u in up[rid]) - di - inv_up_max) if up[rid] else 0.0
    rows[rid] = {"from": a, "to": b, "length_m": ln, "hab_acc": hab, "inf_acc": inf, "Qmd_Ls": qmd, "F_harmon": f,
                 "Q_design_Ls": qd, "size": name, "D_int_m": di, "slope_pct": s * 100,
                 "inv_up_m": inv_up_max, "inv_dn_m": inv_dn, "depth_up_m": nodes[a]["z"] - inv_up_max,
                 "depth_dn_m": nodes[b]["z"] - inv_dn, "y_D": y, "V_ms": v, "tau_Pa": tau,
                 "drop_in_MH_m": step, "drop_manhole": step > DROP_LIMIT}
    inv_out[rid], crown_out[rid] = inv_dn, inv_dn + di

T = pd.DataFrame(rows).T
for c in T.columns:
    if c not in ("from", "to", "size", "drop_manhole"):
        T[c] = T[c].astype(float).round(3)

# Manhole inverts = lowest pipe invert at the node
mh = {}
for rid, r in rows.items():
    mh[r["from"]] = min(mh.get(r["from"], 1e9), r["inv_up_m"])
    mh[r["to"]] = min(mh.get(r["to"], 1e9), r["inv_dn_m"])

# ---- SWMM 5.2 model: steady design flows, dynamic wave ----
inc = {}
for rid, r in rows.items():
    inc[r["from"]] = inc.get(r["from"], 0) + max(0.0, r["Q_design_Ls"] - sum(rows[u]["Q_design_Ls"] for u in up[rid]))
inp = ["[TITLE]", "Fictitious subdivision near Fusagasuga - sanitary sewer (design flows, steady)", "",
       "[OPTIONS]", "FLOW_UNITS LPS", "INFILTRATION HORTON", "FLOW_ROUTING DYNWAVE", "START_DATE 01/01/2026",
       "START_TIME 00:00:00", "END_DATE 01/01/2026", "END_TIME 06:00:00", "REPORT_STEP 00:05:00",
       "ROUTING_STEP 0:00:02", "ALLOW_PONDING NO", "LINK_OFFSETS ELEVATION", "", "[JUNCTIONS]",
       ";Name InvElev MaxDepth"]
for k, z in mh.items():
    if k != "OUT-1":
        inp.append(f"{k} {z:.3f} {nodes[k]['z'] - z:.3f}")
inp += ["", "[OUTFALLS]", f"OUT-1 {mh['OUT-1']:.3f} FREE", "", "[CONDUITS]", ";Name From To Length Roughness InOffset OutOffset"]
for rid, r in rows.items():
    inp.append(f"{rid} {r['from']} {r['to']} {r['length_m']:.2f} {N_MANNING} {r['inv_up_m']:.3f} {r['inv_dn_m']:.3f}")
inp += ["", "[XSECTIONS]", ";Link Shape Geom1"] + [f"{rid} CIRCULAR {r['D_int_m']} 0 0 0 1" for rid, r in rows.items()]
inp += ["", "[DWF]", ";Node Constituent Baseline"] + [f"{k} FLOW {q:.4f}" for k, q in inc.items() if q > 0]
inp += ["", "[COORDINATES]"] + [f"{k} {n['e']:.3f} {n['n']:.3f}" for k, n in nodes.items() if k in mh]
(OUT / "model.inp").write_text("\n".join(inp) + "\n")

with Simulation(str(OUT / "model.inp")) as sim:
    for _ in sim:
        pass
rpt = (OUT / "model.rpt").read_text()
flow_tbl = rpt.split("Link Flow Summary")[1]
swmm = {}
for line in flow_tbl.splitlines():
    m = re.match(r"(?i)\s+(S-\S+)\s+conduit\s+([\d.]+)\s+\d+\s+[\d:]+\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)", line)
    if m:
        swmm[m[1]] = {"Q_swmm_Ls": float(m[2]), "V_swmm_ms": float(m[3]), "y_D_swmm": float(m[5])}
S = pd.DataFrame(swmm).T
T = T.join(S)
cont = re.search(r"Flow Routing Continuity.*?Continuity Error \(%\) \.+\s+(-?[\d.]+)", rpt, re.S)
T.to_csv(OUT / "reaches.csv")
pd.DataFrame({"invert_m": mh, "ground_m": {k: nodes[k]["z"] for k in mh}}).assign(
    depth_m=lambda d: (d.ground_m - d.invert_m).round(2)).round(3).to_csv(OUT / "manholes.csv")

summary = {"population": POP, "site_ha": round(site_ha, 2), "Q_outfall_design_Ls": float(T.loc["S-OUT", "Q_design_Ls"]),
           "Q_outfall_swmm_Ls": float(T.loc["S-OUT", "Q_swmm_Ls"]), "routing_continuity_error_pct": float(cont[1]),
           "sizes": T["size"].value_counts().to_dict(), "drop_manholes": T.index[T.drop_manhole.astype(bool)].tolist(),
           "max_manhole_depth_m": float((pd.Series({k: nodes[k]["z"] - z for k, z in mh.items()})).max().round(2)),
           "max_reach_length_m": float(T.length_m.max()),
           "checks": {"tau>=1": bool((T.tau_Pa >= TAU_MIN - 1e-6).all()), "V<=5": bool((T.V_ms <= V_MAX).all()),
                      "y/D<=0.85": bool((T.y_D <= YD_MAX).all()), "swmm y/D<=0.85": bool((T.y_D_swmm <= YD_MAX).all()),
                      "manholes<=120m": bool((T.length_m <= 120).all())}}
(OUT / "summary.json").write_text(json.dumps(summary, indent=1))
pd.set_option("display.width", 250)
print(T[["hab_acc", "Q_design_Ls", "size", "slope_pct", "depth_up_m", "depth_dn_m", "y_D", "V_ms", "tau_Pa",
         "Q_swmm_Ls", "V_swmm_ms", "y_D_swmm", "drop_in_MH_m"]].to_string())
print(json.dumps(summary, indent=1))
assert all(summary["checks"].values()), "a RAS check failed"
