import sys
import os
import json
import csv
import numpy as np
import osgeo.gdal as gdal
import osgeo.ogr as ogr

gdal.UseExceptions()
ogr.UseExceptions()

base_dir = "C:/Users/SIAK/GIS_Kopi_Lampung"
proc_dir = f"{base_dir}/data_processed"
admin_kab = f"{base_dir}/data_raw/admin/lampung_kabupaten.geojson"

# Open rasters
r_mce = gdal.Open(f"{proc_dir}/kesesuaian_kopi_weighted_overlay.tif")
r_score = gdal.Open(f"{proc_dir}/indeks_kesesuaian_relatif.tif")
r_dem = gdal.Open(f"{proc_dir}/dem_utm48s_100m.tif")
r_chirps = gdal.Open(f"{proc_dir}/chirps_utm48s_100m.tif")
r_soil = gdal.Open(f"{proc_dir}/soil_utm48s_100m.tif")

gt = r_mce.GetGeoTransform()
proj = r_mce.GetProjection()
cols = r_mce.RasterXSize
rows = r_mce.RasterYSize

arr_mce = r_mce.GetRasterBand(1).ReadAsArray()
arr_score = r_score.GetRasterBand(1).ReadAsArray()
arr_dem = r_dem.GetRasterBand(1).ReadAsArray()
arr_chirps = r_chirps.GetRasterBand(1).ReadAsArray()
arr_soil = r_soil.GetRasterBand(1).ReadAsArray()

# Open vector
vec_ds = ogr.Open(admin_kab)
layer = vec_ds.GetLayer()

# Reproject layer geometry to UTM 48S for rasterization mask
srs_in = layer.GetSpatialRef()
srs_utm = ogr.osr.SpatialReference()
srs_utm.ImportFromEPSG(32748)
coord_trans = ogr.osr.CoordinateTransformation(srs_in, srs_utm)

tex_names = {
    1: "Clay", 2: "Silty Clay", 3: "Sandy Clay", 4: "Clay Loam", 5: "Silty Clay Loam",
    6: "Sandy Clay Loam", 7: "Loam", 8: "Silt Loam", 9: "Silt", 10: "Sandy Loam", 11: "Loamy Sand", 12: "Sand"
}

summary_list = []

print("Menghitung statistik kesesuaian per Kabupaten/Kota...")
sys.stdout.flush()

for feat in layer:
    name = feat.GetField("KAB_KOTA") or feat.GetField("WADMKK") or feat.GetField("KODE_KAB")
    geom = feat.GetGeometryRef().Clone()
    geom.Transform(coord_trans)
    
    # Create memory vector layer for this single polygon
    mem_drv = ogr.GetDriverByName('Memory')
    mem_ds = mem_drv.CreateDataSource('mem')
    mem_layer = mem_ds.CreateLayer('poly', srs=srs_utm, geom_type=ogr.wkbMultiPolygon)
    f_defn = mem_layer.GetLayerDefn()
    new_f = ogr.Feature(f_defn)
    new_f.SetGeometry(geom)
    mem_layer.CreateFeature(new_f)
    
    # Rasterize to memory mask
    mem_raster_drv = gdal.GetDriverByName('MEM')
    mask_ds = mem_raster_drv.Create('', cols, rows, 1, gdal.GDT_Byte)
    mask_ds.SetGeoTransform(gt)
    mask_ds.SetProjection(proj)
    gdal.RasterizeLayer(mask_ds, [1], mem_layer, burn_values=[1])
    
    mask = mask_ds.GetRasterBand(1).ReadAsArray() == 1
    # Only keep valid land pixels
    k_mask = mask & (arr_mce > 0)
    
    k_pixels = np.count_nonzero(k_mask)
    if k_pixels == 0:
        continue
        
    area_ha = k_pixels * 1.0 # 100m x 100m = 1 Ha per pixel
    s1_cnt = np.count_nonzero(k_mask & (arr_mce == 4))
    s2_cnt = np.count_nonzero(k_mask & (arr_mce == 3))
    s3_cnt = np.count_nonzero(k_mask & (arr_mce == 2))
    n_cnt = np.count_nonzero(k_mask & (arr_mce == 1))
    
    s1_ha = s1_cnt * 1.0
    s2_ha = s2_cnt * 1.0
    s3_ha = s3_cnt * 1.0
    n_ha = n_cnt * 1.0
    
    mean_score = float(np.mean(arr_score[k_mask]))
    mean_elev = float(np.mean(arr_dem[k_mask]))
    mean_rain = float(np.mean(arr_chirps[k_mask]))
    
    # Dominant soil texture
    soils, counts = np.unique(arr_soil[k_mask], return_counts=True)
    dom_soil_code = soils[np.argmax(counts)]
    dom_soil = tex_names.get(dom_soil_code, "Other")
    
    row_data = {
        "kabupaten": name,
        "total_ha": round(area_ha, 1),
        "total_km2": round(area_ha / 100.0, 1),
        "s1_ha": round(s1_ha, 1),
        "s1_pct": round((s1_ha / area_ha) * 100, 2),
        "s2_ha": round(s2_ha, 1),
        "s2_pct": round((s2_ha / area_ha) * 100, 2),
        "s3_ha": round(s3_ha, 1),
        "s3_pct": round((s3_ha / area_ha) * 100, 2),
        "n_ha": round(n_ha, 1),
        "n_pct": round((n_ha / area_ha) * 100, 2),
        "mean_score": round(mean_score, 2),
        "mean_elev_mdpl": round(mean_elev, 1),
        "mean_rain_mm": round(mean_rain, 1),
        "dominant_texture": dom_soil
    }
    summary_list.append(row_data)

# Sort by potential area (S1 + S2) descending
summary_list.sort(key=lambda x: (x["s1_ha"] + x["s2_ha"]), reverse=True)

# Save JSON
json_out = f"{proc_dir}/rekap_kesesuaian_kabupaten.json"
with open(json_out, "w", encoding="utf-8") as f:
    json.dump(summary_list, f, indent=2)

# Save CSV
csv_out = f"{proc_dir}/rekap_kesesuaian_kabupaten.csv"
keys = summary_list[0].keys()
with open(csv_out, "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=keys)
    writer.writeheader()
    writer.writerows(summary_list)

print(f"Rekapitulasi berhasil disimpan ke:\n - {json_out}\n - {csv_out}")
sys.stdout.flush()
