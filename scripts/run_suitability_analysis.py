import sys
import os
import json
import numpy as np
import osgeo.gdal as gdal
import osgeo.ogr as ogr
import osgeo.osr as osr

gdal.UseExceptions()
ogr.UseExceptions()

base_dir = "C:/Users/SIAK/GIS_Kopi_Lampung"
raw_dir = f"{base_dir}/data_raw"
proc_dir = f"{base_dir}/data_processed"
os.makedirs(proc_dir, exist_ok=True)

admin_prov = f"{raw_dir}/admin/lampung_provinsi.geojson"
admin_kab = f"{raw_dir}/admin/lampung_kabupaten.geojson"
raw_dem = f"{raw_dir}/dem/dem_lampung.tif"
raw_soil = f"{raw_dir}/soil/soil_texture_usda_lampung.tif"
raw_chirps = f"{raw_dir}/chirps/chirps_annual_mean_lampung.tif"

print("=== FASE 1: REPROJECT & HARMONISASI GRID KE UTM 48S (EPSG:32748) ===")
sys.stdout.flush()

# Define grid specs in UTM 48S
# Extent determined by transforming bounds of Lampung
# Pixel size = 100 meters
pixel_size = 100.0

# 1. Warp & Mask DEM to UTM 48S
aligned_dem = f"{proc_dir}/dem_utm48s_100m.tif"
print("1. Menyelaraskan DEM ke UTM 48S (100m) & Masking Batas Lampung...")
warp_dem_opts = gdal.WarpOptions(
    dstSRS="EPSG:32748",
    xRes=pixel_size,
    yRes=pixel_size,
    cutlineDSName=admin_prov,
    cropToCutline=True,
    dstNodata=-9999,
    resampleAlg="bilinear"
)
gdal.Warp(aligned_dem, raw_dem, options=warp_dem_opts)

# Get reference raster metadata
ref_ds = gdal.Open(aligned_dem)
ref_gt = ref_ds.GetGeoTransform()
ref_proj = ref_ds.GetProjection()
cols = ref_ds.RasterXSize
rows = ref_ds.RasterYSize
bounds_utm = [ref_gt[0], ref_gt[3] + rows * ref_gt[5], ref_gt[0] + cols * ref_gt[1], ref_gt[3]]
print(f" -> Grid referensi: {cols} x {rows} piksel (~{cols*pixel_size/1000:.1f} x {rows*pixel_size/1000:.1f} km)")
ref_ds = None
sys.stdout.flush()

# 2. Warp & Mask Soil Texture to match exact reference grid
aligned_soil = f"{proc_dir}/soil_utm48s_100m.tif"
print("2. Menyelaraskan Tekstur Tanah ke UTM 48S...")
warp_soil_opts = gdal.WarpOptions(
    dstSRS="EPSG:32748",
    outputBounds=bounds_utm,
    xRes=pixel_size,
    yRes=pixel_size,
    cutlineDSName=admin_prov,
    cropToCutline=True,
    dstNodata=-9999,
    resampleAlg="near" # Nearest neighbor for categorical texture
)
gdal.Warp(aligned_soil, raw_soil, options=warp_soil_opts)

# 3. Warp & Mask CHIRPS to match exact reference grid
aligned_chirps = f"{proc_dir}/chirps_utm48s_100m.tif"
print("3. Menyelaraskan Curah Hujan ke UTM 48S...")
warp_chirps_opts = gdal.WarpOptions(
    dstSRS="EPSG:32748",
    outputBounds=bounds_utm,
    xRes=pixel_size,
    yRes=pixel_size,
    cutlineDSName=admin_prov,
    cropToCutline=True,
    dstNodata=-9999,
    resampleAlg="bilinear"
)
gdal.Warp(aligned_chirps, raw_chirps, options=warp_chirps_opts)
print("Harmonisasi ketiga layer raster selesai!\n")
sys.stdout.flush()

print("=== FASE 2: REKLASIFIKASI BIOFISIK KESESUAIAN KOPI ROBUSTA ===")
sys.stdout.flush()

# Read arrays
dem_ds = gdal.Open(aligned_dem)
dem_arr = dem_ds.GetRasterBand(1).ReadAsArray().astype(np.float32)

soil_ds = gdal.Open(aligned_soil)
soil_arr = soil_ds.GetRasterBand(1).ReadAsArray().astype(np.int16)

chirps_ds = gdal.Open(aligned_chirps)
chirps_arr = chirps_ds.GetRasterBand(1).ReadAsArray().astype(np.float32)

# Valid mask where pixel is inside Lampung boundary
valid_mask = (dem_arr != -9999) & (soil_arr != -9999) & (chirps_arr != -9999) & (chirps_arr > 0)
total_valid_pixels = np.count_nonzero(valid_mask)
total_area_ha = total_valid_pixels * (pixel_size * pixel_size) / 10000.0
print(f"Total piksel valid daratan Lampung: {total_valid_pixels} piksel ({total_area_ha:,.1f} Hektar / {total_area_ha/100:,.1f} km²)")

# 1. Reklasifikasi Elevasi (Ketinggian MDPL)
# S1 (4): 300 - 800 mdpl
# S2 (3): 100 - 300 mdpl ATAU 800 - 1000 mdpl
# S3 (2): < 100 mdpl ATAU 1000 - 1200 mdpl
# N  (1): > 1200 mdpl
skor_dem = np.full((rows, cols), -9999, dtype=np.int16)

c_s1 = (dem_arr >= 300) & (dem_arr <= 800)
c_s2 = ((dem_arr >= 100) & (dem_arr < 300)) | ((dem_arr > 800) & (dem_arr <= 1000))
c_s3 = (dem_arr < 100) | ((dem_arr > 1000) & (dem_arr <= 1200))
c_n = dem_arr > 1200

skor_dem[valid_mask & c_s1] = 4
skor_dem[valid_mask & c_s2] = 3
skor_dem[valid_mask & c_s3] = 2
skor_dem[valid_mask & c_n] = 1

# 2. Reklasifikasi Tekstur Tanah
# USDA Codes:
# 1: Clay, 2: Silty Clay, 3: Sandy Clay -> S3 (Skor 2)
# 4: Clay Loam, 5: Silty Clay Loam, 10: Sandy Loam -> S2 (Skor 3)
# 6: Sandy Clay Loam, 7: Loam, 8: Silt Loam -> S1 (Skor 4)
# 9: Silt, 11: Loamy Sand, 12: Sand -> N (Skor 1)
skor_soil = np.full((rows, cols), -9999, dtype=np.int16)

soil_s1 = (soil_arr == 6) | (soil_arr == 7) | (soil_arr == 8)
soil_s2 = (soil_arr == 4) | (soil_arr == 5) | (soil_arr == 10)
soil_s3 = (soil_arr == 1) | (soil_arr == 2) | (soil_arr == 3)
soil_n = (soil_arr == 9) | (soil_arr == 11) | (soil_arr == 12)

skor_soil[valid_mask & soil_s1] = 4
skor_soil[valid_mask & soil_s2] = 3
skor_soil[valid_mask & soil_s3] = 2
skor_soil[valid_mask & soil_n] = 1

# 3. Reklasifikasi Curah Hujan Tahunan (mm/tahun)
# S1 (4): 1500 - 2500 mm
# S2 (3): 1250 - 1500 mm ATAU 2500 - 3000 mm
# S3 (2): 1000 - 1250 mm ATAU 3000 - 3500 mm
# N  (1): < 1000 mm ATAU > 3500 mm
skor_chirps = np.full((rows, cols), -9999, dtype=np.int16)

ch_s1 = (chirps_arr >= 1500) & (chirps_arr <= 2500)
ch_s2 = ((chirps_arr >= 1250) & (chirps_arr < 1500)) | ((chirps_arr > 2500) & (chirps_arr <= 3000))
ch_s3 = ((chirps_arr >= 1000) & (chirps_arr < 1250)) | ((chirps_arr > 3000) & (chirps_arr <= 3500))
ch_n = (chirps_arr < 1000) | (chirps_arr > 3500)

skor_chirps[valid_mask & ch_s1] = 4
skor_chirps[valid_mask & ch_s2] = 3
skor_chirps[valid_mask & ch_s3] = 2
skor_chirps[valid_mask & ch_n] = 1

print("Reklasifikasi skor individual 1-4 selesai!\n")
sys.stdout.flush()

print("=== FASE 3: ANALISIS OVERLAY & KLASIFIKASI KESESUAIAN AKHIR ===")
sys.stdout.flush()

# Method A: Weighted Overlay (MCE)
# Elevasi (35%), Curah Hujan (35%), Tekstur Tanah (30%)
score_mce = np.full((rows, cols), -9999.0, dtype=np.float32)
score_mce[valid_mask] = (
    0.35 * skor_dem[valid_mask] +
    0.35 * skor_chirps[valid_mask] +
    0.30 * skor_soil[valid_mask]
)

# Kelas Kesesuaian MCE (1=N, 2=S3, 3=S2, 4=S1)
kelas_mce = np.full((rows, cols), -9999, dtype=np.int16)
kelas_mce[valid_mask & (score_mce >= 3.25)] = 4 # S1
kelas_mce[valid_mask & (score_mce >= 2.50) & (score_mce < 3.25)] = 3 # S2
kelas_mce[valid_mask & (score_mce >= 1.75) & (score_mce < 2.50)] = 2 # S3
kelas_mce[valid_mask & (score_mce < 1.75)] = 1 # N

# Method B: Limiting Factor (Hukum Minimum Liebig)
kelas_min = np.full((rows, cols), -9999, dtype=np.int16)
kelas_min[valid_mask] = np.minimum(
    skor_dem[valid_mask],
    np.minimum(skor_soil[valid_mask], skor_chirps[valid_mask])
)

# Save classified rasters
def save_raster(arr, out_path, dtype, nodata_val):
    driver = gdal.GetDriverByName('GTiff')
    out_ds = driver.Create(out_path, cols, rows, 1, dtype, ["COMPRESS=LZW", "TILED=YES"])
    out_ds.SetGeoTransform(ref_gt)
    out_ds.SetProjection(ref_proj)
    band = out_ds.GetRasterBand(1)
    band.WriteArray(arr)
    band.SetNoDataValue(nodata_val)
    out_ds.FlushCache()
    out_ds = None

save_raster(skor_dem, f"{proc_dir}/skor_elevasi.tif", gdal.GDT_Int16, -9999)
save_raster(skor_soil, f"{proc_dir}/skor_tekstur_tanah.tif", gdal.GDT_Int16, -9999)
save_raster(skor_chirps, f"{proc_dir}/skor_curah_hujan.tif", gdal.GDT_Int16, -9999)
save_raster(score_mce, f"{proc_dir}/indeks_kesesuaian_relatif.tif", gdal.GDT_Float32, -9999.0)
save_raster(kelas_mce, f"{proc_dir}/kesesuaian_kopi_weighted_overlay.tif", gdal.GDT_Int16, -9999)
save_raster(kelas_min, f"{proc_dir}/kesesuaian_kopi_faktor_pembatas.tif", gdal.GDT_Int16, -9999)

print("Seluruh raster hasil reklasifikasi dan overlay berhasil disimpan!")

# Print Provincial Statistics
class_names = {4: "S1 (Sangat Sesuai)", 3: "S2 (Cukup Sesuai)", 2: "S3 (Sesuai Marjinal)", 1: "N (Tidak Sesuai)"}
print("\n--- DISTRIBUSI KESESUAIAN PROVINSI LAMPUNG (WEIGHTED OVERLAY) ---")
for code in [4, 3, 2, 1]:
    cnt = np.count_nonzero(kelas_mce == code)
    pct = (cnt / total_valid_pixels) * 100
    ha = cnt * (pixel_size * pixel_size) / 10000.0
    print(f"Kelas {class_names[code]}: {ha:,.1f} Ha ({pct:.2f}%)")

print("\n--- DISTRIBUSI KESESUAIAN PROVINSI LAMPUNG (FAKTOR PEMBATAS MINIMUM) ---")
for code in [4, 3, 2, 1]:
    cnt = np.count_nonzero(kelas_min == code)
    pct = (cnt / total_valid_pixels) * 100
    ha = cnt * (pixel_size * pixel_size) / 10000.0
    print(f"Kelas {class_names[code]}: {ha:,.1f} Ha ({pct:.2f}%)")

sys.stdout.flush()
