import sys
import os
import json
import osgeo.gdal as gdal
import osgeo.ogr as ogr
import osgeo.osr as osr

gdal.UseExceptions()
ogr.UseExceptions()

base_dir = "C:/Users/SIAK/GIS_Kopi_Lampung"
proc_dir = f"{base_dir}/data_processed"

# 1. Enrich lampung_kabupaten.geojson with Zonal Stats
print("1. Menggabungkan atribut statistik kesesuaian ke lampung_kabupaten.geojson...")
with open(f"{proc_dir}/rekap_kesesuaian_kabupaten.json", "r", encoding="utf-8") as f:
    stats_list = json.load(f)

stats_map = {item["kabupaten"]: item for item in stats_list}

with open(f"{base_dir}/data_raw/admin/lampung_kabupaten.geojson", "r", encoding="utf-8") as f:
    kab_geo = json.load(f)

for feat in kab_geo["features"]:
    name = feat["properties"].get("KAB_KOTA")
    if name in stats_map:
        st = stats_map[name]
        feat["properties"].update({
            "luas_ha": st["total_ha"],
            "luas_km2": st["total_km2"],
            "s1_ha": st["s1_ha"],
            "s1_pct": st["s1_pct"],
            "s2_ha": st["s2_ha"],
            "s2_pct": st["s2_pct"],
            "s3_ha": st["s3_ha"],
            "s3_pct": st["s3_pct"],
            "n_ha": st["n_ha"],
            "n_pct": st["n_pct"],
            "potensi_s1_s2_pct": round(st["s1_pct"] + st["s2_pct"], 2),
            "skor_relatif": st["mean_score"],
            "rata_elevasi_mdpl": st["mean_elev_mdpl"],
            "rata_hujan_mm": st["mean_rain_mm"],
            "tekstur_tanah": st["dominant_texture"]
        })

kab_enriched_file = f"{proc_dir}/lampung_kabupaten_rekap.geojson"
with open(kab_enriched_file, "w", encoding="utf-8") as f:
    json.dump(kab_geo, f, indent=2)
print(f" -> Berhasil disimpan: {kab_enriched_file}")

# 2. Resample raster to web resolution (~500m / 0.005 deg) for fast polygonization and lightweight web loading
print("\n2. Melakukan poligonasi raster kesesuaian lahan untuk WebGIS...")
raw_raster = f"{proc_dir}/kesesuaian_kopi_weighted_overlay.tif"
resampled_tif = f"{proc_dir}/kesesuaian_resampled_4326.tif"

warp_opts = gdal.WarpOptions(
    dstSRS="EPSG:4326",
    xRes=0.005, # ~500 meter for lightweight vectorization
    yRes=0.005,
    resampleAlg="mode",
    dstNodata=-9999
)
gdal.Warp(resampled_tif, raw_raster, options=warp_opts)

# Polygonize to Shapefile / GeoJSON
r_ds = gdal.Open(resampled_tif)
band = r_ds.GetRasterBand(1)

out_geojson = f"{proc_dir}/kesesuaian_kopi_poligon.geojson"
if os.path.exists(out_geojson):
    os.remove(out_geojson)

srs_4326 = osr.SpatialReference()
srs_4326.ImportFromEPSG(4326)

drv = ogr.GetDriverByName("GeoJSON")
dst_ds = drv.CreateDataSource(out_geojson)
dst_layer = dst_ds.CreateLayer("kesesuaian_kopi", srs=srs_4326)

fd_code = ogr.FieldDefn("kelas_kode", ogr.OFTInteger)
fd_label = ogr.FieldDefn("kelas_nama", ogr.OFTString)
fd_color = ogr.FieldDefn("warna_hex", ogr.OFTString)
dst_layer.CreateField(fd_code)
dst_layer.CreateField(fd_label)
dst_layer.CreateField(fd_color)

print(" -> Menjalankan gdal.Polygonize...")
gdal.Polygonize(band, None, dst_layer, 0, [], callback=None)

# Set labels and colors
labels = {
    4: ("S1 - Sangat Sesuai", "#15803d"),      # Dark green
    3: ("S2 - Cukup Sesuai", "#84cc16"),       # Light green
    2: ("S3 - Sesuai Marjinal", "#eab308"),    # Yellow
    1: ("N - Tidak Sesuai", "#ef4444")         # Red
}

dst_layer.ResetReading()
for f in dst_layer:
    val = f.GetField("kelas_kode")
    if val in labels:
        f.SetField("kelas_nama", labels[val][0])
        f.SetField("warna_hex", labels[val][1])
        dst_layer.SetFeature(f)
    else:
        # Delete invalid / nodata polygons
        dst_layer.DeleteFeature(f.GetFID())

dst_ds.FlushCache()
dst_ds = None
r_ds = None

print(f"Poligonasi selesai! File tersimpan: {out_geojson}")
sys.stdout.flush()
