"""Water distribution design with EPANET 2.2 (through WNTR) -> water/model.inp + results.

Criteria (Resolución 0330 de 2017, RAS):
  dneta 130 L/hab.d (1000-2000 m, Art. 43), losses 25 % (Art. 44), k1 1.3 / k2 1.6 (Art. 47),
  dynamic pressure >= 10 m (Art. 61), static pressure <= 50 m (Art. 62), D >= 75 mm (Art. 63),
  fire: 5 L/s at one hydrant for population < 12,500 (Art. 70), hydrant spacing <= 300 m (Art. 71).
"""
import json, itertools
import numpy as np, pandas as pd, wntr
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "water"; OUT.mkdir(exist_ok=True)
L = json.loads((ROOT / "data/layout.json").read_text())
N = L["nodes"]

DNETA, LOSSES, K1, K2 = 130.0, 0.25, 1.3, 1.6
DBRUTA = DNETA / (1 - LOSSES)                       # L/hab.d
HGL = 1570.0                                        # existing main (fictitious), m
FIRE_LPS, P_MIN, P_STATIC_MAX = 5.0, 10.0, 50.0
HYDRANTS = ["N11", "N14", "N31", "N34"]
C_HW = 150                                          # PVC
# PVC pressure pipe RDE 21: nominal -> approximate internal diameter (m); check the supplier catalogue
SIZES = {"3 in (75 mm)": 0.0805, "4 in (100 mm)": 0.1035, "6 in (150 mm)": 0.1523, "8 in (200 mm)": 0.1983}

# Diurnal pattern: mean 1.0, peak exactly k2 = 1.6 (so the peak hour reproduces QMH)
raw = np.array([.45, .40, .38, .38, .45, .75, 1.30, 1.60, 1.45, 1.20, 1.10, 1.15,
                1.30, 1.25, 1.05, .95, .95, 1.10, 1.35, 1.40, 1.20, .95, .70, .55])
raw = raw / raw.mean()
PATTERN = 1 + (raw - 1) * (K2 - 1) / (raw.max() - 1)
PEAK_HOUR = int(PATTERN.argmax())

# Demand: each lot goes to the nearer intersection on its fronting carrera
cu = L["axes"]["calles_u"]
qmd_node = {k: 0.0 for k in N}
for lot in L["lots"]:
    i = lot["calle_gap"] + (lot["u_mid"] - cu[lot["calle_gap"]] > (cu[1] - cu[0]) / 2)
    qmd_node[f"N{i}{lot['front_carrera']}"] += lot["hab"] * DBRUTA * K1 / 86400  # L/s at QMD
POP = sum(l["hab"] for l in L["lots"])
QMD = sum(qmd_node.values()); QMH = QMD * K2

pipes = []
nc, nr = len(L["axes"]["carreras_v"]), len(cu)
for i, j in itertools.product(range(nr), range(nc)):
    if i + 1 < nr: pipes.append((f"P-K{j + 1}-{i}", f"N{i}{j}", f"N{i + 1}{j}"))   # carrera segment
    if j + 1 < nc: pipes.append((f"P-C{i + 1}-{j}", f"N{i}{j}", f"N{i}{j + 1}"))   # calle segment
SUPPLY = ("P-SUP", "R-1", "N02")


def build(diam):
    wn = wntr.network.WaterNetworkModel()
    wn.options.time.duration = 24 * 3600
    wn.options.time.hydraulic_timestep = wn.options.time.pattern_timestep = 3600
    wn.options.hydraulic.headloss = "H-W"
    wn.add_pattern("RES", PATTERN.tolist())
    for k, n in N.items():
        wn.add_junction(k, base_demand=qmd_node[k] / 1000, demand_pattern="RES", elevation=n["z"],
                        coordinates=(n["e"], n["n"]))
    up = np.array([N["N02"]["e"], N["N02"]["n"]])
    d = np.array([N["N02"]["e"] - N["N12"]["e"], N["N02"]["n"] - N["N12"]["n"]]); d /= np.linalg.norm(d)
    r = up + 60 * d
    wn.add_reservoir("R-1", base_head=HGL, coordinates=tuple(r))
    for pid, a, b in pipes + [SUPPLY]:
        pa, pb = wn.get_node(a).coordinates, wn.get_node(b).coordinates
        length = float(np.hypot(pa[0] - pb[0], pa[1] - pb[1]))
        wn.add_pipe(pid, a, b, length=round(length, 2), diameter=SIZES[diam[pid]], roughness=C_HW)
    return wn


def run(wn):
    return wntr.sim.EpanetSimulator(wn).run_sim(str(OUT / "_tmp"))


def fire_run(diam, hyd):
    """Steady run at the peak hour with the fire flow added at one hydrant."""
    wn = build(diam)
    wn.options.time.duration = 0
    for k in N:
        wn.get_node(k).demand_timeseries_list[0].base_value = qmd_node[k] / 1000 * PATTERN[PEAK_HOUR]
        wn.get_node(k).demand_timeseries_list[0].pattern_name = None
    wn.get_node(hyd).add_demand(FIRE_LPS / 1000, None, "fire")
    return run(wn)


# Size: start at the 75 mm minimum, upsize the pipe with the largest head loss per km until every fire case passes
diam = {p[0]: "3 in (75 mm)" for p in pipes + [SUPPLY]}
order = list(SIZES)
for _ in range(60):
    worst = None
    for h in HYDRANTS:
        r = fire_run(diam, h)
        pmin = r.node["pressure"].loc[0, list(N)].min()
        if pmin < P_MIN and (worst is None or pmin < worst[1]):
            worst = (h, pmin, r)
    if worst is None:
        break
    hl = worst[2].link["headloss"].loc[0]  # m/km
    cand = [p for p in hl.sort_values(ascending=False).index if order.index(diam[p]) < len(order) - 1]
    diam[cand[0]] = order[order.index(diam[cand[0]]) + 1]
else:
    raise SystemExit("sizing did not converge")

# Final runs
wn = build(diam)
wntr.network.write_inpfile(wn, str(OUT / "model.inp"), units="LPS")
eps = run(wn)
p = eps.node["pressure"][list(N)]
v = eps.link["velocity"]
static = {k: HGL - n["z"] for k, n in N.items()}
fire = {h: fire_run(diam, h) for h in HYDRANTS}

nodes_tbl = pd.DataFrame({
    "ground_m": {k: n["z"] for k, n in N.items()},
    "QMD_Ls": qmd_node, "QMH_Ls": {k: q * K2 for k, q in qmd_node.items()},
    "p_static_m": static,
    "p_peak_hour_m": p.iloc[PEAK_HOUR],
    "p_min_fire_m": pd.concat([fire[h].node["pressure"].loc[0, list(N)] for h in HYDRANTS], axis=1).min(axis=1),
}).round(2)
links_tbl = pd.DataFrame({
    "size": diam,
    "length_m": {pid: wn.get_link(pid).length for pid in diam},
    "Q_peak_Ls": eps.link["flowrate"].iloc[PEAK_HOUR] * 1000,
    "V_peak_ms": v.iloc[PEAK_HOUR],
    "V_fire_max_ms": pd.concat([fire[h].link["velocity"].loc[0] for h in HYDRANTS], axis=1).abs().max(axis=1),
}).round(3)
nodes_tbl.to_csv(OUT / "nodes.csv"); links_tbl.to_csv(OUT / "pipes.csv")
pd.DataFrame({"hour": range(24), "multiplier": PATTERN.round(3)}).to_csv(OUT / "pattern.csv", index=False)
hyd_tbl = pd.DataFrame({h: {"residual_pressure_m": fire[h].node["pressure"].loc[0, h],
                            "network_min_pressure_m": fire[h].node["pressure"].loc[0, list(N)].min()} for h in HYDRANTS}).T.round(2)
hyd_tbl.to_csv(OUT / "hydrants.csv")

summary = {"population": POP, "dbruta_L_hab_d": round(DBRUTA, 1), "Qmd_Ls": round(QMD / K1, 3), "QMD_Ls": round(QMD, 3),
           "QMH_Ls": round(QMH, 3), "peak_hour": PEAK_HOUR, "HGL_m": HGL,
           "p_static_max_m": round(max(static.values()), 2), "p_dynamic_min_peak_m": round(float(p.iloc[PEAK_HOUR].min()), 2),
           "p_min_fire_m": round(float(nodes_tbl.p_min_fire_m.min()), 2),
           "pipe_length_by_size_m": links_tbl.groupby("size").length_m.sum().round(1).to_dict(),
           "checks": {"static<=50": max(static.values()) <= P_STATIC_MAX,
                      "peak>=10": bool(p.iloc[PEAK_HOUR].min() >= P_MIN),
                      "fire>=10": bool(nodes_tbl.p_min_fire_m.min() >= P_MIN)}}
(OUT / "summary.json").write_text(json.dumps(summary, indent=1))
print(json.dumps(summary, indent=1))
print(hyd_tbl)
assert all(summary["checks"].values()), "a RAS check failed"
for f in OUT.glob("_tmp*"): f.unlink()
