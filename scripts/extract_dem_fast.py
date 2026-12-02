import sys
import os
import osgeo.gdal as gdal

gdal.UseExceptions()

# List of tiles covering Lampung
tiles = [
    "Copernicus_DSM_COG_10_S04_00_E104_00_DEM",
    "Copernicus_DSM_COG_10_S04_00_E105_00_DEM",
    "Copernicus_DSM_COG_10_S05_00_E103_00_DEM",
    "Copernicus_DSM_COG_10_S05_00_E104_00_DEM",
    "Copernicus_DSM_COG_10_S05_00_E105_00_DEM",
    "Copernicus_DSM_COG_10_S05_00_E106_00_DEM",
    "Copernicus_DSM_COG_10_S06_00_E103_00_DEM",
    "Copernicus_DSM_COG_10_S06_00_E104_00_DEM",
    "Copernicus_DSM_COG_10_S06_00_E105_00_DEM",
    "Copernicus_DSM_COG_10_S07_00_E104_00_DEM",
    "Copernicus_DSM_COG_10_S07_00_E105_00_DEM"
]

vsi_urls = []
print("Memverifikasi tile Copernicus DEM yang aktif...")
sys.stdout.flush()

for t in tiles:
    url = f"/vsicurl/https://copernicus-dem-30m.s3.amazonaws.com/{t}/{t}.tif"
    try:
        ds = gdal.Open(url)
        if ds:
            vsi_urls.append(url)
            print(f" -> {t}: TERSEDIA")
            ds = None
    except Exception:
        print(f" -> {t}: lewati (laut lepas/tidak ada)")
    sys.stdout.flush()

print(f"\nTotal tile valid: {len(vsi_urls)}")

# Build VRT
vrt_file = "C:/Users/SIAK/GIS_Kopi_Lampung/data_raw/dem/lampung_dem.vrt"
gdal.BuildVRT(vrt_file, vsi_urls)
print(f"VRT berhasil dibuat: {vrt_file}")

# Warp to single DEM GeoTIFF covering Lampung (bounds: 103.5, -6.2, 106.0, -3.7)
# Use 90m resolution (~0.000833 deg) or 30m with LZW compression for fast download and compact size
out_dem = "C:/Users/SIAK/GIS_Kopi_Lampung/data_raw/dem/dem_lampung.tif"
print("Mengekstrak dan menyimpan DEM Lampung (kompresi LZW)...")
sys.stdout.flush()

warp_opts = gdal.WarpOptions(
    dstSRS="EPSG:4326",
    outputBounds=[103.5, -6.2, 106.0, -3.7],
    xRes=0.000833333333333, # ~90 meter (sangat cepat & optimal untuk skala provinsi)
    yRes=0.000833333333333,
    resampleAlg="bilinear",
    dstNodata=-9999,
    creationOptions=["COMPRESS=LZW", "TILED=YES"]
)

gdal.Warp(out_dem, vrt_file, options=warp_opts)
print(f"Selesai! DEM Lampung tersimpan di {out_dem}")

ds_check = gdal.Open(out_dem)
arr = ds_check.GetRasterBand(1).ReadAsArray()
val = arr[arr > -100]
print(f"Statistik Elevasi Lampung: Min = {val.min():.1f} mdpl, Max = {val.max():.1f} mdpl, Mean = {val.mean():.1f} mdpl")
sys.stdout.flush()
