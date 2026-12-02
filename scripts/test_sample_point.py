import osgeo.gdal as gdal
import osgeo.osr as osr

proc_dir = "C:/Users/SIAK/GIS_Kopi_Lampung/data_processed"
dem_ds = gdal.Open(f"{proc_dir}/dem_utm48s_100m.tif")
rain_ds = gdal.Open(f"{proc_dir}/chirps_utm48s_100m.tif")
soil_ds = gdal.Open(f"{proc_dir}/soil_utm48s_100m.tif")
suit_ds = gdal.Open(f"{proc_dir}/kesesuaian_kopi_weighted_overlay.tif")
score_ds = gdal.Open(f"{proc_dir}/indeks_kesesuaian_relatif.tif")

srs_utm = osr.SpatialReference()
srs_utm.ImportFromWkt(dem_ds.GetProjection())
srs_geo = osr.SpatialReference()
srs_geo.ImportFromEPSG(4326)
trans = osr.CoordinateTransformation(srs_geo, srs_utm)

gt = dem_ds.GetGeoTransform()

def sample(lat, lon):
    pt_x, pt_y, _ = trans.TransformPoint(lat, lon)
    col = int((pt_x - gt[0]) / gt[1])
    row = int((pt_y - gt[3]) / gt[5])
    
    if 0 <= col < dem_ds.RasterXSize and 0 <= row < dem_ds.RasterYSize:
        elev = float(dem_ds.GetRasterBand(1).ReadAsArray(col, row, 1, 1)[0, 0])
        rain = float(rain_ds.GetRasterBand(1).ReadAsArray(col, row, 1, 1)[0, 0])
        soil = int(soil_ds.GetRasterBand(1).ReadAsArray(col, row, 1, 1)[0, 0])
        suit = int(suit_ds.GetRasterBand(1).ReadAsArray(col, row, 1, 1)[0, 0])
        score = float(score_ds.GetRasterBand(1).ReadAsArray(col, row, 1, 1)[0, 0])
        return {"col": col, "row": row, "elev_mdpl": elev, "rain_mm": rain, "soil_code": soil, "suit_class": suit, "mce_score": score}
    return None

p1 = sample(-5.113, 105.300)
p2 = sample(-5.125, 105.320)
p3 = sample(-5.016, 104.083)
p4 = sample(-5.426, 104.708)

print("Metro 1 (-5.113, 105.300):", p1)
print("Metro 2 (-5.125, 105.320):", p2)
print("Liwa (-5.016, 104.083):", p3)
print("Gn. Tanggamus (-5.426, 104.708):", p4)
