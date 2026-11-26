"""Fictitious subdivision layout on the real terrain -> data/layout.json (single source for every model).

Local grid: u runs downslope (azimuth 296.2 deg), v runs along the contours.
Carreras (streets along u) carry the sewers downhill; calles (along v) close the water loops.
"""
import json, math
import numpy as np, rasterio
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEM = rasterio.open(ROOT / "data/dem/site_dem_9377_5m.tif")
Z = DEM.read(1)

AZ = math.radians(296.2)
D = np.array([math.sin(AZ), math.cos(AZ)])   # +u: downslope (E, N)
P = np.array([-D[1], D[0]])                  # +v: along the contour, 90 deg left of +u
C = np.array([4844757.0, 2037848.0])          # site centre (EPSG:9377)

CARRERAS_V = [52.0 * j for j in range(6)]    # 6 carreras, 52 m apart (40 m blocks + 12 m right of way)
CALLES_U = [110.0 * i for i in range(4)]     # 4 calles, 110 m apart
ROW = 12.0
LOT_W, LOTS_PER_SIDE = 9.8, 10
PARK_BLOCK = (1, 2)                          # (calle row i, carrera gap j) left as a park
HAB_PER_LOT = 4.0
U0, V0 = CALLES_U[-1] / 2, CARRERAS_V[-1] / 2


def xy(u, v):
    e, n = C + (u - U0) * D + (v - V0) * P
    return round(float(e), 3), round(float(n), 3)


def ground(e, n):
    """Bilinear sample of the 5 m DEM."""
    col, row = ~DEM.transform * (e, n)
    c0, r0 = int(col - 0.5), int(row - 0.5)
    fc, fr = col - 0.5 - c0, row - 0.5 - r0
    q = Z[r0:r0 + 2, c0:c0 + 2]
    return round(float(q[0, 0] * (1 - fc) * (1 - fr) + q[0, 1] * fc * (1 - fr)
                       + q[1, 0] * (1 - fc) * fr + q[1, 1] * fc * fr), 2)


def node(name, u, v):
    e, n = xy(u, v)
    return {"id": name, "u": u, "v": v, "e": e, "n": n, "z": ground(e, n)}


# Intersections: N<i><j> = calle i x carrera j
nodes = {f"N{i}{j}": node(f"N{i}{j}", u, v) for i, u in enumerate(CALLES_U) for j, v in enumerate(CARRERAS_V)}

# Lots: each block has two rows of 10 lots, each row fronting the nearer carrera
lots = []
for i in range(len(CALLES_U) - 1):
    for j in range(len(CARRERAS_V) - 1):
        if (i, j) == PARK_BLOCK:
            continue
        u_a = CALLES_U[i] + ROW / 2  # 10 lots x 9.8 m fill the 98 m block exactly
        for side, (v_lo, v_hi, front) in enumerate([(CARRERAS_V[j] + ROW / 2, CARRERAS_V[j] + 26, j),
                                                    (CARRERAS_V[j] + 26, CARRERAS_V[j + 1] - ROW / 2, j + 1)]):
            for k in range(LOTS_PER_SIDE):
                ua, ub = u_a + k * LOT_W, u_a + (k + 1) * LOT_W
                poly = [xy(ua, v_lo), xy(ub, v_lo), xy(ub, v_hi), xy(ua, v_hi)]
                lots.append({"id": f"L{i}{j}{'AB'[side]}{k + 1:02d}", "block": f"M{i}{j}", "poly": poly,
                             "front_carrera": front, "calle_gap": i, "u_mid": (ua + ub) / 2,
                             "hab": HAB_PER_LOT})

park = [xy(CALLES_U[PARK_BLOCK[0]] + ROW / 2, CARRERAS_V[PARK_BLOCK[1]] + ROW / 2),
        xy(CALLES_U[PARK_BLOCK[0] + 1] - ROW / 2, CARRERAS_V[PARK_BLOCK[1]] + ROW / 2),
        xy(CALLES_U[PARK_BLOCK[0] + 1] - ROW / 2, CARRERAS_V[PARK_BLOCK[1] + 1] - ROW / 2),
        xy(CALLES_U[PARK_BLOCK[0]] + ROW / 2, CARRERAS_V[PARK_BLOCK[1] + 1] - ROW / 2)]

streets = ([{"id": f"Carrera {j + 1}", "pts": [xy(CALLES_U[0], v), xy(CALLES_U[-1], v)]} for j, v in enumerate(CARRERAS_V)]
           + [{"id": f"Calle {i + 1}", "pts": [xy(u, CARRERAS_V[0]), xy(u, CARRERAS_V[-1])]} for i, u in enumerate(CALLES_U)])

site = [xy(-ROW / 2, -ROW / 2), xy(CALLES_U[-1] + ROW / 2, -ROW / 2),
        xy(CALLES_U[-1] + ROW / 2, CARRERAS_V[-1] + ROW / 2), xy(-ROW / 2, CARRERAS_V[-1] + ROW / 2)]

out = {"crs": "EPSG:9377 (MAGNA-SIRGAS / Origen-Nacional)", "row_m": ROW, "hab_per_lot": HAB_PER_LOT,
       "axes": {"u_downslope_az_deg": 296.2, "carreras_v": CARRERAS_V, "calles_u": CALLES_U, "origin_uv": [U0, V0]},
       "nodes": nodes, "lots": lots, "park": park, "streets": streets, "site": site}
(ROOT / "data/layout.json").write_text(json.dumps(out, indent=1))

zs = [n["z"] for n in nodes.values()]
print(f"lots={len(lots)} pop={len(lots) * HAB_PER_LOT:.0f} ground {min(zs):.1f}..{max(zs):.1f}")
for i in range(len(CALLES_U)):
    print(" ".join(f"{nodes[f'N{i}{j}']['z']:7.2f}" for j in range(len(CARRERAS_V))))
assert len(lots) == 280
