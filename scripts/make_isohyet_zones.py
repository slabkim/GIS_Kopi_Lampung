import sys
import os
import numpy as np
import osgeo.gdal as gdal
import osgeo.ogr as ogr
import osgeo.osr as osr

gdal.UseExceptions()
ogr.UseExceptions()

base_dir = "C:/Users/SIAK/GIS_Kopi_Lampung"
rain_dir = f"{base_dir}/data_raw/curah_hujan"
in_tif = f"{rain_dir}/curah_hujan_tahunan_lampung.tif"

ds = gdal.Open(in_tif)
gt = ds.GetGeoTransform()
proj = ds.GetProjection()
band = ds.GetRasterBand(1)
arr = band.ReadAsArray()
nodata = band.GetNoDataValue()

# Stats
valid = arr[arr > 0]
print(f"CH Tahunan Valid Min: {valid.min():.1f} mm, Max: {valid.max():.1f} mm, Mean: {valid.mean():.1f} mm")

# Reclassify to 4 standard suitability/climatic zones:
# 1: < 1750 mm (Rendah / Marjinal)
# 2: 1750 - 2000 mm (Cukup Sesuai)
# 3: 2000 - 2500 mm (Optimal / Sangat Sesuai untuk Kopi Robusta)
# 4: 2500 - 3000 mm (Tinggi / Cukup Sesuai)
# 5: > 3000 mm (Sangat Tinggi / Basah)

classified = np.zeros_like(arr, dtype=np.uint8)
classified[(arr > 0) & (arr < 1750)] = 1
classified[(arr >= 1750) & (arr < 2000)] = 2
classified[(arr >= 2000) & (arr < 2500)] = 3
classified[(arr >= 2500) & (arr < 3000)] = 4
classified[(arr >= 3000)] = 5

class_tif = f"{rain_dir}/temp_zona_ch.tif"
driver = gdal.GetDriverByName("GTiff")
out_ds = driver.Create(class_tif, ds.RasterXSize, ds.RasterYSize, 1, gdal.GDT_Byte)
out_ds.SetGeoTransform(gt)
out_ds.SetProjection(proj)
out_band = out_ds.GetRasterBand(1)
out_band.WriteArray(classified)
out_band.SetNoDataValue(0)
out_ds = None
ds = None

# Polygonize classified raster to GeoJSON
out_geojson = f"{rain_dir}/zona_curah_hujan_lampung.geojson"
if os.path.exists(out_geojson):
    os.remove(out_geojson)

srs = osr.SpatialReference()
srs.ImportFromWkt(proj)

ogr_driver = ogr.GetDriverByName("GeoJSON")
dst_ds = ogr_driver.CreateDataSource(out_geojson)
dst_layer = dst_ds.CreateLayer("zona_curah_hujan", srs, ogr.wkbPolygon)

fd_code = ogr.FieldDefn("ZONA_ID", ogr.OFTInteger)
dst_layer.CreateField(fd_code)
fd_name = ogr.FieldDefn("KLAS_HUJAN", ogr.OFTString)
fd_name.SetWidth(50)
dst_layer.CreateField(fd_name)
fd_range = ogr.FieldDefn("RENTANG_CH", ogr.OFTString)
fd_range.SetWidth(50)
dst_layer.CreateField(fd_range)
fd_suit = ogr.FieldDefn("KESESUAIAN", ogr.OFTString)
fd_suit.SetWidth(50)
dst_layer.CreateField(fd_suit)

src_ds = gdal.Open(class_tif)
src_band = src_ds.GetRasterBand(1)

# Polygonize
gdal.Polygonize(src_band, src_band.GetMaskBand(), dst_layer, 0, [], callback=None)

# Populate descriptive attributes
class_metadata = {
    1: ("Sangat Rendah (< 1.750 mm)", "< 1.750 mm/th", "Marjinal (Perlu Irigasi)"),
    2: ("Rendah (1.750 - 2.000 mm)", "1.750 - 2.000 mm/th", "Sesuai (Cukup Kering)"),
    3: ("Optimal Kopi (2.000 - 2.500 mm)", "2.000 - 2.500 mm/th", "Sangat Sesuai (Kondisi Ideal)"),
    4: ("Tinggi (2.500 - 3.000 mm)", "2.500 - 3.000 mm/th", "Sesuai (Kondisi Basah)"),
    5: ("Sangat Tinggi (> 3.000 mm)", "> 3.000 mm/th", "Cukup Sesuai (Rawan Jamur/Lembap)")
}

for i in range(dst_layer.GetFeatureCount()):
    feat = dst_layer.GetFeature(i)
    zid = feat.GetFieldAsInteger("ZONA_ID")
    if zid in class_metadata:
        c_name, c_range, c_suit = class_metadata[zid]
        feat.SetField("KLAS_HUJAN", c_name)
        feat.SetField("RENTANG_CH", c_range)
        feat.SetField("KESESUAIAN", c_suit)
        dst_layer.SetFeature(feat)

dst_ds = None
src_ds = None

if os.path.exists(class_tif):
    os.remove(class_tif)

print(f"Berhasil membuat Poligon Zona Curah Hujan: {out_geojson}")

# Generate Isohyet contour lines (lines every 250 mm)
contour_geojson = f"{rain_dir}/isohyet_garis_lampung.geojson"
if os.path.exists(contour_geojson):
    os.remove(contour_geojson)

dst_ds_c = ogr_driver.CreateDataSource(contour_geojson)
dst_layer_c = dst_ds_c.CreateLayer("isohyet_lines", srs, ogr.wkbLineString)
fd_elev = ogr.FieldDefn("CH_MM", ogr.OFTReal)
dst_layer_c.CreateField(fd_elev)

raw_ds = gdal.Open(in_tif)
raw_band = raw_ds.GetRasterBand(1)
gdal.ContourGenerate(raw_band, 250.0, 0.0, [], 0, -9999, dst_layer_c, 0, 0)
dst_ds_c = None
raw_ds = None
print(f"Berhasil membuat Garis Isohyet (interval 250 mm): {contour_geojson}")
