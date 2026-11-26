# Water & sewer design portfolio: fictitious subdivision, real terrain

End-to-end design of the drinking-water and sanitary-sewer networks for a 280-lot subdivision (1,120 inhabitants)
on real terrain near Fusagasugá, Colombia. The water network is modeled in **EPANET 2.2**; the sewer is designed by
hand calculation and checked in **EPA SWMM 5.2**. All criteria come from Colombia's **RAS, Resolución 0330 de 2017**.

> Portfolio exercise. The subdivision, the existing main and the interceptor are fictitious; only the terrain is real
> (Copernicus DEM GLO-30). Not a design for construction.

![Water network, peak-hour pressure](figures/water-network-pressure.png)

## Results at a glance

| Network | Key result | RAS 0330 limit |
|---|---|---|
| Water | Static pressure max 45.1 m | ≤ 50 m (Art. 62) |
| Water | Peak-hour pressure min 28.1 m | ≥ 10 m (Art. 61) |
| Water | Worst fire case (5 L/s at one hydrant + QMH) min 26.0 m | ≥ 10 m (Art. 61, 70) |
| Water | All pipes PVC 75 mm: the minimum diameter governs | ≥ 75 mm (Art. 63) |
| Sewer | Shear stress min 1.01 Pa in the flat collector | ≥ 1.0 Pa (Art. 141) |
| Sewer | y/D max 0.37 (hand) / 0.39 (SWMM) | ≤ 0.85 (Art. 143) |
| Sewer | Velocity max 1.75 m/s | ≤ 5 m/s (Art. 142) |
| Sewer | All pipes PVC 200 mm, deepest manhole 1.55 m, no drop manholes | ≥ 170 mm internal (Art. 140) |

Full calculation, criteria with article numbers and every table: [docs/design-memo.md](docs/design-memo.md).

![Sewer layout](figures/sewer-network-plan.png)
![Collector profile](figures/collector-profile.png)

## What the scripts do

| Step | Script | Output |
|---|---|---|
| 1 | `scripts/01_pick_site.py`: scores 510 x 420 m windows of the DEM by slope (3-6 %) and roughness | candidate sites |
| 2 | `scripts/02_layout.py`: lots, streets and nodes on a grid aligned with the slope; elevations from the DEM | `data/layout.json` |
| 3 | `scripts/03_water_epanet.py`: demands, 24 h pattern, EPANET runs, automatic sizing for the fire cases | `water/model.inp`, CSV tables |
| 4 | `scripts/04_sewer_swmm.py`: design flows, partial-flow hydraulics, invert profile, SWMM dynamic-wave check | `sewer/model.inp`, CSV tables |
| 5 | `scripts/05_figures.py` | `figures/*.png` |
| 6 | `scripts/06_memo.py`: writes the memo from the results | `docs/design-memo.md` |
| 7 | `scripts/07_civil3d_payload.py`: lots, right-of-way, alignments, both networks with design inverts, and 1 m / 5 m contours, as one JSON for the Civil 3D drawing | `civil3d/payload.json` |

Every script stops with an error if a RAS check fails. Open `water/model.inp` in EPANET 2.2 and `sewer/model.inp`
in SWMM 5.2 to inspect the models.

## Run it

```bash
pip install -r requirements.txt
# DEM tile (about 43 MB), public Copernicus bucket:
curl -o data/dem/Copernicus_DSM_COG_10_N04_00_W075_00_DEM.tif https://copernicus-dem-30m.s3.amazonaws.com/Copernicus_DSM_COG_10_N04_00_W075_00_DEM/Copernicus_DSM_COG_10_N04_00_W075_00_DEM.tif
python scripts/01_pick_site.py
python scripts/02_layout.py
python scripts/03_water_epanet.py
python scripts/04_sewer_swmm.py
python scripts/05_figures.py
python scripts/06_memo.py
```

The clipped 5 m site DEM (`data/dem/site_dem_9377_5m.tif`) is included, so steps 2-6 run without the download;
`01_pick_site.py` and the clip need the tile.

## Civil 3D drawing

`civil3d/water-sewer-subdivision.dwg` (Civil 3D 2027, metric) is built from `civil3d/payload.json`, so it matches
the models exactly:

- TIN surface `EG - Copernicus GLO-30 5m` from the clipped DEM, plus 1 m / 5 m contours as polylines
- 280 lots, the park and the right-of-way; 10 street alignments plus the `SAN Collector` alignment
- Sanitary network `SAN - PVC 200 mm`: 25 concentric manholes (1,500 mm), 24 pipes at the SWMM design inverts
- Water network `WATER - PVC 75 mm`: 39 pipes, 3 m off the street axis, 1.00 m cover
- Ground profiles and profile views (horizontal 1:1000, vertical 1:100) for Carrera 1 and the collector, with the
  sewer pipes and manholes projected on them

Sheets C-101 (general plan) and C-102 (sewer profiles), A1: [civil3d/water-sewer-sheets.pdf](civil3d/water-sewer-sheets.pdf).

![C-101 general plan](civil3d/sheet-c101.png)
![C-102 sewer profiles](civil3d/sheet-c102.png)

Limitations:

- The water mains are drawn as a gravity pipe network with the 75 mm PVC part from the sanitary parts list: the
  installed pressure-pipe catalog has no 75 mm PVC size. Geometry and cover are right; the part type is not.
- The surface keeps an elevation-banding style; the plan viewport freezes the surface layer at plot time, so C-101
  shows the contour polylines instead.
- No coordinate system is assigned inside the DWG; the coordinates are EPSG:9377 (MAGNA-SIRGAS / Origen-Nacional).
- Drawn with a Civil 3D education licence, so the DWG is flagged as an educational file.

## Credits

Terrain: Copernicus DEM GLO-30, © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018, provided under
COPERNICUS by the European Union and ESA; all rights reserved. Models run with EPANET 2.2 (through WNTR) and
SWMM 5.2 (through PySWMM). Code: MIT License.

Camilo A. Castañeda · Environmental Engineer · [LinkedIn](https://www.linkedin.com/in/camiloacastaneda/)
