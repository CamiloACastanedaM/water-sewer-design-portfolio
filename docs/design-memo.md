# Design memo: water and sewer networks for a fictitious subdivision

**Status:** portfolio exercise. The subdivision, the existing main and the existing interceptor are fictitious;
only the terrain is real (Copernicus DEM GLO-30). This is not a design for construction.

## 1. Scope

A 280-lot single-family subdivision of 9.3 ha on a 4-5 % slope about 4 km west of Fusagasugá,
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
| Population | 280 lots x 4 inhabitants per lot = 1120 inhabitants (saturation; design period 25 years, Art. 40) |

## 3. Water distribution

### 3.1 Criteria

| Criterion | Value | RAS 0330 |
|---|---|---|
| Net supply (dotación neta), 1,000-2,000 m altitude | 130 L/inhab·day | Art. 43 |
| Maximum losses | 25 % → gross supply = 130 / (1 − 0.25) = 173.3 L/inhab·day | Art. 44 |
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
| Average daily demand, Qmd | 2.247 |
| Maximum daily demand, QMD = 1.3 Qmd | 2.921 |
| Maximum hourly demand, QMH = 1.6 QMD | 4.674 |

Each lot's demand is assigned to the nearer intersection on its street. The 24-hour pattern
(`water/pattern.csv`) has a mean of 1.0 and a peak of exactly 1.6 at 7:00, so the peak hour of the
extended-period run reproduces QMH.

### 3.3 Model

- Supply: connection to an existing main (fictitious) with a hydraulic grade line of 1570.0 m, chosen so
  the lowest node stays under 50 m static pressure.
- 38 looped pipes plus the 60 m supply pipe, PVC RDE 21, Hazen-Williams C = 150, minor losses neglected.
- Sizing: every pipe starts at the 75 mm minimum; the script upsizes the pipe with the highest head loss until every
  fire case meets 10 m. No upsizing was needed: the 75 mm minimum governs.
- Fire cases: steady run at the peak hour (QMH) plus 5 L/s at each hydrant in turn. This is more demanding than QMD
  plus fire.

### 3.4 Results

| Check | Result | Limit | Status |
|---|---|---|---|
| Maximum static pressure | 45.13 m | ≤ 50 m | OK |
| Minimum pressure at the peak hour | 28.08 m | ≥ 10 m | OK |
| Minimum pressure, worst fire case | 26.04 m | ≥ 10 m | OK |
| Pipe | 3 in (75 mm): 3,080 m | ≥ 75 mm | OK |

| Hydrant flowing 5 L/s | Residual at hydrant (m) | Network minimum (m) |
|---|---|---|
| N11 | 31.87 | 26.04 |
| N14 | 32.64 | 26.11 |
| N31 | 40.83 | 26.08 |
| N34 | 41.51 | 26.09 |

Node pressures:

| Node | Ground (m) | QMH (L/s) | Static (m) | Peak hour (m) | Worst fire case (m) |
|---|---|---|---|---|---|
| N00 | 1541.22 | 0.08 | 28.78 | 28.08 | 26.04 |
| N01 | 1539.61 | 0.17 | 30.39 | 29.71 | 27.71 |
| N02 | 1539.04 | 0.17 | 30.96 | 30.34 | 28.59 |
| N03 | 1539.11 | 0.17 | 30.89 | 30.19 | 28.16 |
| N04 | 1540.23 | 0.17 | 29.77 | 29.05 | 26.90 |
| N05 | 1539.15 | 0.08 | 30.85 | 30.12 | 27.95 |
| N10 | 1535.66 | 0.17 | 34.34 | 33.62 | 31.49 |
| N11 | 1535.25 | 0.33 | 34.75 | 34.03 | 31.87 |
| N12 | 1534.51 | 0.25 | 35.49 | 34.77 | 32.69 |
| N13 | 1535.45 | 0.25 | 34.55 | 33.82 | 31.70 |
| N14 | 1534.39 | 0.33 | 35.61 | 34.88 | 32.64 |
| N15 | 1535.00 | 0.17 | 35.00 | 34.27 | 32.06 |
| N20 | 1530.83 | 0.17 | 39.17 | 38.43 | 36.23 |
| N21 | 1531.13 | 0.33 | 38.87 | 38.13 | 35.93 |
| N22 | 1530.98 | 0.25 | 39.02 | 38.28 | 36.10 |
| N23 | 1530.30 | 0.25 | 39.70 | 38.96 | 36.77 |
| N24 | 1528.79 | 0.33 | 41.21 | 40.47 | 38.24 |
| N25 | 1529.89 | 0.17 | 40.11 | 39.37 | 37.14 |
| N30 | 1526.50 | 0.08 | 43.50 | 42.76 | 40.44 |
| N31 | 1526.06 | 0.17 | 43.94 | 43.20 | 40.83 |
| N32 | 1525.90 | 0.17 | 44.10 | 43.36 | 41.11 |
| N33 | 1525.40 | 0.17 | 44.60 | 43.86 | 41.61 |
| N34 | 1525.36 | 0.17 | 44.64 | 43.90 | 41.51 |
| N35 | 1524.87 | 0.08 | 45.13 | 44.39 | 42.04 |

Peak-hour velocities are low (maximum 0.92 m/s), which is normal where the minimum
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
  1.5 L/s. Wrong connections use the reach's share of the 9.3 ha site; infiltration uses the street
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
| Shear stress ≥ 1.0 Pa in every reach | OK (minimum 1.01 Pa) |
| Velocity ≤ 5 m/s | OK (maximum 1.75 m/s) |
| y/D ≤ 0.85 (hand calculation) | OK (maximum 0.37) |
| y/D ≤ 0.85 (SWMM) | OK (maximum 0.39) |
| Manholes ≤ 120 m apart | OK (longest reach 110 m) |
| Drop manholes needed | none |
| Deepest manhole | 1.55 m |
| Flow at the outfall | 7.53 L/s (hand), 9.22 L/s (SWMM) |
| SWMM flow-routing continuity error | -0.12 % |

| Reach | L (m) | Pop. | Q design (L/s) | Pipe | S (%) | Depth up (m) | Depth down (m) | y/D | V (m/s) | τ (Pa) | Q SWMM (L/s) | y/D SWMM |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| S-K1-0 | 110.00 | 40.00 | 1.50 | 200 mm | 5.05 | 1.40 | 1.40 | 0.10 | 1.14 | 5.64 | 1.50 | 0.10 |
| S-K1-1 | 110.00 | 80.00 | 1.50 | 200 mm | 4.37 | 1.42 | 1.40 | 0.10 | 1.08 | 5.04 | 1.50 | 0.10 |
| S-K1-2 | 110.00 | 120.00 | 1.50 | 200 mm | 3.92 | 1.42 | 1.40 | 0.10 | 1.04 | 4.63 | 1.50 | 0.10 |
| S-K2-0 | 110.00 | 80.00 | 1.50 | 200 mm | 3.96 | 1.40 | 1.40 | 0.10 | 1.04 | 4.67 | 1.50 | 0.10 |
| S-K2-1 | 110.00 | 160.00 | 1.50 | 200 mm | 3.73 | 1.42 | 1.40 | 0.11 | 1.02 | 4.45 | 1.50 | 0.11 |
| S-K2-2 | 110.00 | 240.00 | 1.60 | 200 mm | 4.59 | 1.42 | 1.40 | 0.10 | 1.12 | 5.39 | 1.60 | 0.13 |
| S-K3-0 | 110.00 | 80.00 | 1.50 | 200 mm | 4.12 | 1.40 | 1.40 | 0.10 | 1.06 | 4.81 | 1.50 | 0.10 |
| S-K3-1 | 110.00 | 120.00 | 1.50 | 200 mm | 3.19 | 1.42 | 1.40 | 0.11 | 0.97 | 3.95 | 1.50 | 0.11 |
| S-K3-2 | 110.00 | 200.00 | 1.50 | 200 mm | 4.60 | 1.42 | 1.40 | 0.10 | 1.10 | 5.24 | 1.50 | 0.10 |
| S-K4-0 | 110.00 | 80.00 | 1.50 | 200 mm | 3.33 | 1.40 | 1.40 | 0.11 | 0.98 | 4.08 | 1.50 | 0.11 |
| S-K4-1 | 110.00 | 120.00 | 1.50 | 200 mm | 4.66 | 1.42 | 1.40 | 0.10 | 1.10 | 5.30 | 1.50 | 0.10 |
| S-K4-2 | 110.00 | 200.00 | 1.50 | 200 mm | 4.44 | 1.42 | 1.40 | 0.10 | 1.09 | 5.10 | 1.50 | 0.20 |
| S-K5-0 | 110.00 | 80.00 | 1.50 | 200 mm | 5.31 | 1.40 | 1.40 | 0.10 | 1.16 | 5.86 | 1.50 | 0.10 |
| S-K5-1 | 110.00 | 160.00 | 1.50 | 200 mm | 5.07 | 1.42 | 1.40 | 0.10 | 1.14 | 5.65 | 1.50 | 0.10 |
| S-K5-2 | 110.00 | 240.00 | 1.60 | 200 mm | 3.10 | 1.42 | 1.40 | 0.11 | 0.98 | 3.98 | 1.60 | 0.11 |
| S-K6-0 | 110.00 | 40.00 | 1.50 | 200 mm | 3.77 | 1.40 | 1.40 | 0.10 | 1.03 | 4.50 | 1.50 | 0.11 |
| S-K6-1 | 110.00 | 80.00 | 1.50 | 200 mm | 4.63 | 1.42 | 1.40 | 0.10 | 1.10 | 5.26 | 1.50 | 0.10 |
| S-K6-2 | 110.00 | 120.00 | 1.50 | 200 mm | 4.54 | 1.42 | 1.40 | 0.10 | 1.09 | 5.19 | 1.50 | 0.12 |
| S-C4-0 | 52.00 | 120.00 | 1.50 | 200 mm | 0.81 | 1.42 | 1.40 | 0.15 | 0.60 | 1.36 | 1.50 | 0.15 |
| S-C4-1 | 52.00 | 360.00 | 2.44 | 200 mm | 0.42 | 1.42 | 1.48 | 0.23 | 0.55 | 1.01 | 3.10 | 0.26 |
| S-C4-2 | 52.00 | 560.00 | 3.79 | 200 mm | 0.77 | 1.50 | 1.40 | 0.24 | 0.77 | 1.98 | 4.60 | 0.29 |
| S-C4-3 | 52.00 | 760.00 | 5.14 | 200 mm | 0.28 | 1.42 | 1.53 | 0.37 | 0.59 | 1.01 | 6.10 | 0.39 |
| S-C4-4 | 52.00 | 1000.00 | 6.75 | 200 mm | 0.66 | 1.55 | 1.40 | 0.34 | 0.86 | 2.24 | 7.72 | 0.37 |
| S-OUT | 40.00 | 1120.00 | 7.53 | 200 mm | 4.42 | 1.42 | 1.40 | 0.22 | 1.75 | 10.44 | 9.22 | 0.25 |

Manholes (invert and depth): `sewer/manholes.csv` (25 manholes including the outfall).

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
