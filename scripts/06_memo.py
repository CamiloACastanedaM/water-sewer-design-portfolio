"""Write docs/design-memo.md from the model results, so every number in the memo comes from a run."""
import json
import pandas as pd
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
W = json.loads((ROOT / "water/summary.json").read_text())
S = json.loads((ROOT / "sewer/summary.json").read_text())
wn = pd.read_csv(ROOT / "water/nodes.csv", index_col=0)
wp = pd.read_csv(ROOT / "water/pipes.csv", index_col=0)
hy = pd.read_csv(ROOT / "water/hydrants.csv", index_col=0)
sr = pd.read_csv(ROOT / "sewer/reaches.csv", index_col=0)
mh = pd.read_csv(ROOT / "sewer/manholes.csv", index_col=0)
LAY = json.loads((ROOT / "data/layout.json").read_text())
ok = lambda b: "OK" if b else "FAIL"


def md(df):
    cols = [str(c) for c in df.columns]
    out = ["| " + " | ".join([df.index.name or ""] + cols) + " |", "|" + "---|" * (len(cols) + 1)]
    out += ["| " + " | ".join([str(i)] + [f"{v:.2f}" if isinstance(v, float) else str(v) for v in r]) + " |"
            for i, r in df.iterrows()]
    return "\n".join(out)


sew_tbl = sr[["length_m", "hab_acc", "Q_design_Ls", "size", "slope_pct", "depth_up_m", "depth_dn_m", "y_D", "V_ms",
              "tau_Pa", "Q_swmm_Ls", "y_D_swmm"]].rename(columns={
    "length_m": "L (m)", "hab_acc": "Pop.", "Q_design_Ls": "Q design (L/s)", "size": "Pipe", "slope_pct": "S (%)",
    "depth_up_m": "Depth up (m)", "depth_dn_m": "Depth down (m)", "y_D": "y/D", "V_ms": "V (m/s)", "tau_Pa": "τ (Pa)",
    "Q_swmm_Ls": "Q SWMM (L/s)", "y_D_swmm": "y/D SWMM"})
sew_tbl.index.name = "Reach"
node_tbl = wn[["ground_m", "QMH_Ls", "p_static_m", "p_peak_hour_m", "p_min_fire_m"]].rename(columns={
    "ground_m": "Ground (m)", "QMH_Ls": "QMH (L/s)", "p_static_m": "Static (m)", "p_peak_hour_m": "Peak hour (m)",
    "p_min_fire_m": "Worst fire case (m)"})
node_tbl.index.name = "Node"
hy_tbl = hy.rename(columns={"residual_pressure_m": "Residual at hydrant (m)", "network_min_pressure_m": "Network minimum (m)"})
hy_tbl.index.name = "Hydrant flowing 5 L/s"

text = f"""# Design memo: water and sewer networks for a fictitious subdivision

**Status:** portfolio exercise. The subdivision, the existing main and the existing interceptor are fictitious;
only the terrain is real (Copernicus DEM GLO-30). This is not a design for construction.

## 1. Scope

A 280-lot single-family subdivision of {S['site_ha']} ha on a 4-5 % slope about 4 km west of Fusagasugá,
Cundinamarca, Colombia (ground 1,525-1,541 m). The memo covers:

- the drinking-water distribution network, modeled in **EPANET 2.2** (24-hour extended period and fire-flow cases);
- the separate sanitary sewer, designed by hand calculation (Manning, partial flow) and checked in **EPA SWMM 5.2**
  (dynamic wave).

Design criteria follow **Resolución 0330 de 2017** of the Colombian Ministry of Housing (RAS), as amended by
Resoluciones 0799 and 0908 de 2021. Article numbers are given next to each criterion.

## 2. Site and data

| Item | Value |
|---|---|
| Coordinate system | MAGNA-SIRGAS / Origen-Nacional (EPSG:9377) |
| Terrain | Copernicus DEM GLO-30, resampled to 5 m (cubic). The site is open pasture, so the surface model is close to bare ground. |
| Layout | 6 carreras (along the slope, 52 m apart) and 4 calles (along the contours, 110 m apart); 12 m right of way; 14 blocks of 20 lots (9.8 x 20 m) and one park block |
| Population | 280 lots x {LAY['hab_per_lot']:.0f} inhabitants per lot = {W['population']:.0f} inhabitants (saturation; design period 25 years, Art. 40) |

## 3. Water distribution

### 3.1 Criteria

| Criterion | Value | RAS 0330 |
|---|---|---|
| Net supply (dotación neta), 1,000-2,000 m altitude | 130 L/inhab·day | Art. 43 |
| Maximum losses | 25 % → gross supply = 130 / (1 − 0.25) = {W['dbruta_L_hab_d']} L/inhab·day | Art. 44 |
| Peaking factors (population ≤ 12,500) | k1 = 1.3, k2 = 1.6 | Art. 47 |
| Minimum dynamic pressure | 10 m | Art. 61 |
| Maximum static pressure | 50 m | Art. 62 |
| Minimum diameter (urban) | 75 mm | Art. 63 |
| Minimum cover under traffic | 1.00 m | Art. 60 |
| Fire flow (population < 12,500) | 5 L/s at one hydrant | Art. 70 |
| Hydrant spacing (residential) | ≤ 300 m; 75 mm hydrants on pipes ≤ 150 mm | Art. 71-72 |

### 3.2 Demands

| Flow | Value (L/s) |
|---|---|
| Average daily demand, Qmd | {W['Qmd_Ls']} |
| Maximum daily demand, QMD = 1.3 Qmd | {W['QMD_Ls']} |
| Maximum hourly demand, QMH = 1.6 QMD | {W['QMH_Ls']} |

Each lot's demand is assigned to the nearer intersection on its street. The 24-hour pattern
(`water/pattern.csv`) has a mean of 1.0 and a peak of exactly 1.6 at {W['peak_hour']}:00, so the peak hour of the
extended-period run reproduces QMH.

### 3.3 Model

- Supply: connection to an existing main (fictitious) with a hydraulic grade line of {W['HGL_m']} m, chosen so
  the lowest node stays under 50 m static pressure.
- 38 looped pipes plus the 60 m supply pipe, PVC RDE 21, Hazen-Williams C = 150, minor losses neglected.
- Sizing: every pipe starts at the 75 mm minimum; the script upsizes the pipe with the highest head loss until every
  fire case meets 10 m. No upsizing was needed: the 75 mm minimum governs.
- Fire cases: steady run at the peak hour (QMH) plus 5 L/s at each hydrant in turn. This is more demanding than QMD
  plus fire.

### 3.4 Results

| Check | Result | Limit | Status |
|---|---|---|---|
| Maximum static pressure | {W['p_static_max_m']} m | ≤ 50 m | {ok(W['checks']['static<=50'])} |
| Minimum pressure at the peak hour | {W['p_dynamic_min_peak_m']} m | ≥ 10 m | {ok(W['checks']['peak>=10'])} |
| Minimum pressure, worst fire case | {W['p_min_fire_m']} m | ≥ 10 m | {ok(W['checks']['fire>=10'])} |
| Pipe | {', '.join(f'{k}: {v:,.0f} m' for k, v in W['pipe_length_by_size_m'].items())} | ≥ 75 mm | OK |

{md(hy_tbl)}

Node pressures:

{md(node_tbl)}

Peak-hour velocities are low (maximum {wp.V_peak_ms.abs().max():.2f} m/s), which is normal where the minimum
diameter governs. Water age should be managed by flushing through the hydrants (Art. 92A asks for 1.8 m/s during
flushing).

## 4. Sanitary sewer

### 4.1 Criteria

| Criterion | Value | RAS 0330 |
|---|---|---|
| Return coefficient | 0.85 of the net supply | Art. 134-1 |
| Peaking factor | Harmon, limited to 1.4-3.8 | Art. 134-4 |
| Wrong connections | 0.2 L/s·ha | Art. 134-5 |
| Infiltration | 0.1 L/s·ha of street area | Art. 134-6 |
| Minimum design flow per reach | 1.5 L/s | Art. 134-7 |
| Minimum internal diameter | 170 mm | Art. 140 |
| Minimum shear stress at the design flow | 1.0 Pa | Art. 141 |
| Maximum velocity | 5.0 m/s | Art. 142 |
| Maximum y/D | 0.85 | Art. 143 |
| Minimum cover under traffic | 1.20 m | Art. 139 |
| Maximum distance between manholes | 120 m | Art. 154 |
| Drop manhole | invert step > 0.75 m | Art. 155 |
| Crown drop through a manhole | 2 cm | Art. 137 |

### 4.2 Method

- Carreras collect the lots that face them and run downhill to the collector on Calle 4, which discharges to an
  existing interceptor (fictitious) 40 m downstream.
- Design flow = Harmon × domestic flow + infiltration + wrong connections, accumulated downstream, never less than
  1.5 L/s. Wrong connections use the reach's share of the {S['site_ha']} ha site; infiltration uses the street
  area along each reach.
- Pipe: PVC sewer pipe 200 mm nominal (internal diameter about 182 mm, to be checked against the supplier
  catalogue), Manning n = 0.010.
- Profile: each reach starts at minimum cover (or 2 cm below the lowest incoming crown) and follows the ground; where
  the ground is flatter than the slope needed for 1.0 Pa, the pipe takes that slope and goes deeper.
- SWMM check: the same network with the design flows entered as steady inflows, dynamic-wave routing. The SWMM flows
  are equal to or higher than the hand values because each reach's inflow is the increment of its design flow, with
  the 1.5 L/s minimum carried downstream; it is a conservative check.

### 4.3 Results

| Check | Status |
|---|---|
| Shear stress ≥ 1.0 Pa in every reach | {ok(S['checks']['tau>=1'])} (minimum {sr.tau_Pa.min():.2f} Pa) |
| Velocity ≤ 5 m/s | {ok(S['checks']['V<=5'])} (maximum {sr.V_ms.max():.2f} m/s) |
| y/D ≤ 0.85 (hand calculation) | {ok(S['checks']['y/D<=0.85'])} (maximum {sr.y_D.max():.2f}) |
| y/D ≤ 0.85 (SWMM) | {ok(S['checks']['swmm y/D<=0.85'])} (maximum {sr.y_D_swmm.max():.2f}) |
| Manholes ≤ 120 m apart | {ok(S['checks']['manholes<=120m'])} (longest reach {S['max_reach_length_m']:.0f} m) |
| Drop manholes needed | {', '.join(S['drop_manholes']) or 'none'} |
| Deepest manhole | {S['max_manhole_depth_m']} m |
| Flow at the outfall | {S['Q_outfall_design_Ls']:.2f} L/s (hand), {S['Q_outfall_swmm_Ls']:.2f} L/s (SWMM) |
| SWMM flow-routing continuity error | {S['routing_continuity_error_pct']} % |

{md(sew_tbl)}

Manholes (invert and depth): `sewer/manholes.csv` ({len(mh)} manholes including the outfall).

## 5. Limitations and next steps

- The terrain is a 30 m surface model resampled to 5 m; a real design needs a topographic survey.
- Existing main pressure, interceptor invert and population density are assumptions that the utility would confirm.
- Water quality (water age) and an extended fire-flow duration were not modeled.
- Next: Civil 3D drawing (surface, alignments, pressure and gravity networks, plan and profile sheets) built from the
  same `data/layout.json` and result tables.

## 6. References

- Ministerio de Vivienda, Ciudad y Territorio. Resolución 0330 de 2017, Reglamento Técnico del Sector de Agua Potable
  y Saneamiento Básico (RAS), consolidated text with Resoluciones 0799 and 0908 de 2021.
- U.S. EPA. EPANET 2.2 and Storm Water Management Model (SWMM) 5.2.
- Klise et al. WNTR, Water Network Tool for Resilience (Sandia National Laboratories / U.S. EPA).
- Copernicus DEM GLO-30. © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018, provided under
  COPERNICUS by the European Union and ESA; all rights reserved.
"""
(ROOT / "docs").mkdir(exist_ok=True)
(ROOT / "docs/design-memo.md").write_text(text, encoding="utf-8")
print("docs/design-memo.md", len(text.splitlines()), "lines")
