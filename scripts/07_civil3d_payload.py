"""Build civil3d/payload.json: the geometry the Civil 3D drawing is made from (same layout and design tables).

Lots, park and right-of-way outlines as polylines; street alignments; the water network (PVC 75 mm) and the sanitary
sewer (PVC 200 mm, manholes) with the design inverts from sewer/reaches.csv. Coordinates in EPSG:9377 (m).
"""
import json, math
import numpy as np, pandas as pd, rasterio
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
L = json.loads((ROOT / "data/layout.json").read_text())
N = L["nodes"]
sr = pd.read_csv(ROOT / "sewer/reaches.csv", index_col=0)
mh = pd.read_csv(ROOT / "sewer/manholes.csv", index_col=0)
wp = pd.read_csv(ROOT / "water/pipes.csv", index_col=0)
inp_xy = {}
for line in (ROOT / "sewer/model.inp").read_text().split("[COORDINATES]")[1].splitlines():
    p = line.split()
    if len(p) == 3: inp_xy[p[0]] = (float(p[1]), float(p[2]))

AZ = math.radians(L["axes"]["u_downslope_az_deg"])
D = np.array([math.sin(AZ), math.cos(AZ)])            # downslope (u)
P = np.array([-D[1], D[0]])                            # along the contours (v)
O = np.array([N["N00"]["e"], N["N00"]["n"]])
U, V, HALF = L["axes"]["calles_u"], L["axes"]["carreras_v"], L["row_m"] / 2
xy = lambda u, v: [round(float(c), 2) for c in O + u * D + v * P]
r3 = lambda a: [round(float(c), 3) for c in a]

pts = lambda ps: [{"x": p[0], "y": p[1]} for p in ps]
ent = []
# lots fill each block exactly (2 x 10 lots of 9.8 x 20 m), so the lot lines are the rear line plus 9 side lines per
# block; the block outline itself is the right-of-way polyline below
for b in sorted({lot["block"] for lot in L["lots"]}):
    i, j = int(b[1]), int(b[2])
    u0, u1, v0, v1 = U[i] + HALF, U[i + 1] - HALF, V[j] + HALF, V[j + 1] - HALF
    segs = [((u0, (v0 + v1) / 2), (u1, (v0 + v1) / 2))] + [((u0 + k * 9.8, v0), (u0 + k * 9.8, v1)) for k in range(1, 10)]
    for a, c in segs:
        (x1, y1), (x2, y2) = xy(*a), xy(*c)
        ent.append({"kind": "line", "layer": "C-PROP-LOTS", "points": pts([(x1, y1), (x2, y2)])})
assert sum(e["kind"] == "line" for e in ent) == 14 * 10 and len(L["lots"]) == 280
ent.append({"kind": "polyline", "layer": "C-PROP-PARK", "closed": True, "points": pts(r3(p) for p in L["park"])})
# right-of-way: every block outline inset half a ROW from the street axes, plus the outer edge of the perimeter streets
for i in range(len(U) - 1):
    for j in range(len(V) - 1):
        u0, u1, v0, v1 = U[i] + HALF, U[i + 1] - HALF, V[j] + HALF, V[j + 1] - HALF
        ent.append({"kind": "polyline", "layer": "C-ROAD-ROW", "closed": True,
                    "points": pts([xy(u0, v0), xy(u1, v0), xy(u1, v1), xy(u0, v1)])})
u0, u1, v0, v1 = U[0] - HALF, U[-1] + HALF, V[0] - HALF, V[-1] + HALF
ent.append({"kind": "polyline", "layer": "C-ROAD-ROW", "closed": True, "points": pts([xy(u0, v0), xy(u1, v0), xy(u1, v1), xy(u0, v1)])})
for s in L["streets"]:
    (xa, ya), (xb, yb) = s["pts"]
    ang = math.degrees(math.atan2(yb - ya, xb - xa))
    ang = ang - 180 if ang > 90 else ang + 180 if ang < -90 else ang  # keep text upright
    # name 3 m off the axis so it does not sit on the pipes
    off = 3.0 * np.array([-math.sin(math.radians(ang)), math.cos(math.radians(ang))])
    ent.append({"kind": "mtext", "layer": "C-ANNO-STRT", "text": s["id"].upper(), "height": 3.0,
                "rotation": round(math.radians(ang), 5),  # the plugin takes radians
                "x": round((xa + xb) / 2 + off[0], 3), "y": round((ya + yb) / 2 + off[1], 3), "attachment": 5})

alignments = [{"name": s["id"], "points": [{"x": round(p[0], 3), "y": round(p[1], 3)} for p in s["pts"]]} for s in L["streets"]]
coll = ["N30", "N35", "OUT-1"]
alignments.append({"name": "SAN Collector", "points": [{"x": inp_xy[k][0], "y": inp_xy[k][1]} for k in coll]})

# water: PVC 75 mm (3 in RDE 21, OD 88.9 mm), 1.00 m cover to the crown under traffic (RAS Art. 60).
# Drawn 3 m off every street axis (sewer on the axis): one shift of the whole grid keeps the joints together.
W_COVER, W_OD, W_OFF = 1.00, 0.0889, 3.0
SHIFT = W_OFF * (D + P)
DEM = rasterio.open(ROOT / "data/dem/site_dem_9377_5m.tif"); Z = DEM.read(1)
def ground(e, n):
    """Bilinear sample of the 5 m DEM (same as 02_layout.ground)."""
    col, row = ~DEM.transform * (e, n)
    c0, r0 = int(col - 0.5), int(row - 0.5)
    fc, fr = col - 0.5 - c0, row - 0.5 - r0
    q = Z[r0:r0 + 2, c0:c0 + 2]
    return float(q[0, 0] * (1 - fc) * (1 - fr) + q[0, 1] * fc * (1 - fr) + q[1, 0] * (1 - fc) * fr + q[1, 1] * fc * fr)
def wpt(nid, pos=None):
    e, n = (np.array(pos, float) if pos is not None else np.array([N[nid]["e"], N[nid]["n"]])) + SHIFT
    return {"x": round(float(e), 3), "y": round(float(n), 3), "z": round(ground(e, n) - W_COVER - W_OD / 2, 3)}
water = []
for pid in wp.index:
    if pid == "P-SUP":
        up = np.array([N["N02"]["e"], N["N02"]["n"]]); dv = up - np.array([N["N12"]["e"], N["N12"]["n"]])
        r1 = up + 60 * dv / np.linalg.norm(dv)
        water.append({"pipeName": pid, "startPoint": wpt("N02", r1), "endPoint": wpt("N02")})
        continue
    _, kind, i = pid.split("-"); k = int(kind[1:]) - 1; i = int(i)
    a, b = (f"N{i}{k}", f"N{i + 1}{k}") if kind[0] == "K" else (f"N{k}{i}", f"N{k}{i + 1}")
    water.append({"pipeName": pid, "startPoint": wpt(a), "endPoint": wpt(b)})

# sewer: structures at every manhole, pipes with the design inverts (centreline = invert + D/2)
structures = [{"structureName": f"MH-{k}", "x": inp_xy[k][0], "y": inp_xy[k][1], "rimElevation": float(r.ground_m)}
              for k, r in mh.iterrows() if k != "OUT-1"]
structures.append({"structureName": "MH-OUT-1", "x": inp_xy["OUT-1"][0], "y": inp_xy["OUT-1"][1],
                   "rimElevation": float(mh.loc["OUT-1", "ground_m"])})
sewer = []
for rid, r in sr.iterrows():
    sname = lambda k: f"MH-{k}"
    c = r.D_int_m / 2
    sewer.append({"pipeName": rid, "startStructure": sname(r["from"]), "endStructure": sname(r["to"]),
                  "startPoint": {"x": inp_xy[r["from"]][0], "y": inp_xy[r["from"]][1], "z": round(r.inv_up_m + c, 3)},
                  "endPoint": {"x": inp_xy[r["to"]][0], "y": inp_xy[r["to"]][1], "z": round(r.inv_dn_m + c, 3)},
                  "design_inv_up": r.inv_up_m, "design_inv_dn": r.inv_dn_m})

# contours as plain polylines (1 m minor, 5 m major): the EG surface keeps its banding style for the screen, and the
# plan viewport freezes the surface layer so the sheet plots clean linework
from contourpy import contour_generator
from skimage.measure import approximate_polygon
ys, xs = (np.arange(DEM.height) + 0.5), (np.arange(DEM.width) + 0.5)
ex = DEM.transform.c + xs * DEM.transform.a
ny = DEM.transform.f + ys * DEM.transform.e
gen = contour_generator(ex, ny, np.where(Z == DEM.nodata, np.nan, Z))
contours = []
for lv in range(math.ceil(np.nanmin(Z[Z != DEM.nodata])), math.floor(Z.max()) + 1):
    for line in gen.lines(lv):
        line = approximate_polygon(line, tolerance=1.0)  # 1 mm on paper at 1:1000
        if len(line) < 3: continue
        contours.append({"kind": "polyline", "layer": "C-TOPO-MAJR" if lv % 5 == 0 else "C-TOPO-MINR",
                         "points": [{"x": round(float(x), 1), "y": round(float(y), 1)} for x, y in line]})
assert contours, "no contours extracted"

layers = {"C-PROP-LOTS": {"colorIndex": 8}, "C-PROP-PARK": {"colorIndex": 3}, "C-ROAD-ROW": {"colorIndex": 7},
          "C-ANNO-STRT": {"colorIndex": 7}, "C-TOPO-MINR": {"colorIndex": 9}, "C-TOPO-MAJR": {"colorIndex": 8}}
out = {"layers": layers, "entities": ent, "alignments": alignments, "water_pipes": water, "sewer_structures": structures,
       "sewer_pipes": sewer, "contours": contours}
(ROOT / "civil3d").mkdir(exist_ok=True)
(ROOT / "civil3d/payload.json").write_text(json.dumps(out, indent=1))
assert len(water) == 39 and len(structures) == len(mh) and len(sewer) == len(sr), "payload counts do not match the models"
print({k: len(v) for k, v in out.items()})
