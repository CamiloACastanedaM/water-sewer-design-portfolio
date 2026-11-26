"""Pick a gently sloping, smooth site near Fusagasugá from the Copernicus GLO-30 DEM.

Reprojects to MAGNA-SIRGAS / Origen-Nacional (EPSG:9377) and scores 510 x 420 m windows
by mean slope (target 3-6 %, good for gravity sewers) and roughness (residual from a fitted plane).
"""
import sys, numpy as np, rasterio
from rasterio.warp import calculate_default_transform, reproject, Resampling
from rasterio.windows import from_bounds
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "data/dem/Copernicus_DSM_COG_10_N04_00_W075_00_DEM.tif"
DST_CRS = "EPSG:9377"
BOX = (-74.55, 4.20, -74.20, 4.50)  # lon/lat search box around Fusagasugá

with rasterio.open(SRC) as s:
    win = from_bounds(*BOX, s.transform)
    z = s.read(1, window=win)
    tr = s.window_transform(win)
    t2, w, h = calculate_default_transform(s.crs, DST_CRS, z.shape[1], z.shape[0], *BOX, resolution=30)
    zp = np.full((h, w), np.nan, dtype="float32")
    reproject(z, zp, src_transform=tr, src_crs=s.crs, dst_transform=t2, dst_crs=DST_CRS,
              resampling=Resampling.bilinear, dst_nodata=np.nan)

gy, gx = np.gradient(zp, 30.0)
slope = np.hypot(gx, gy) * 100
WY, WX = 14, 17  # 420 m x 510 m
yy, xx = np.mgrid[0:WY, 0:WX]
A = np.c_[xx.ravel(), yy.ravel(), np.ones(WY * WX)]
cands = []
for r in range(0, h - WY, 3):
    for c in range(0, w - WX, 3):
        blk = zp[r:r + WY, c:c + WX]
        if np.isnan(blk).any() or not (1000 < blk.mean() < 2000):
            continue
        coef, res, *_ = np.linalg.lstsq(A, blk.ravel(), rcond=None)
        s_mean = np.hypot(coef[0], coef[1]) / 30 * 100
        rough = np.sqrt(res[0] / blk.size) if res.size else 0
        if 3 <= s_mean <= 6:
            cands.append((rough, s_mean, r, c, float(blk.mean())))
cands.sort()
assert cands, "no candidate window"
for rough, s_mean, r, c, zm in cands[:8]:
    x0, y0 = t2 * (c, r)
    print(f"rough={rough:5.2f} m slope={s_mean:4.1f}% z={zm:6.0f} topleft E={x0:.0f} N={y0:.0f}")
np.save(ROOT / "data/dem/_search_grid.npy", zp)

# Chosen site: the z ~1530 m candidate (open pasture next to the Bogotá-Girardot road, checked on imagery).
# Clip it with a 60 m buffer at 5 m (cubic) -> data/dem/site_dem_9377_5m.tif, used by every later step.
from rasterio.transform import from_origin
E0, N0, W, H, B, RES = 4844502, 2038058, 510, 420, 60, 5
tr5 = from_origin(E0 - B, N0 + B, RES, RES)
z5 = np.full(((H + 2 * B) // RES, (W + 2 * B) // RES), np.nan, "float32")
with rasterio.open(SRC) as s:
    reproject(rasterio.band(s, 1), z5, dst_transform=tr5, dst_crs=DST_CRS, resampling=Resampling.cubic, dst_nodata=np.nan)
assert not np.isnan(z5).any()
with rasterio.open(ROOT / "data/dem/site_dem_9377_5m.tif", "w", driver="GTiff", height=z5.shape[0], width=z5.shape[1],
                   count=1, dtype="float32", crs=DST_CRS, transform=tr5, nodata=-9999) as d:
    d.write(z5, 1)
print("site DEM written", z5.shape, float(z5.min()), float(z5.max()))
