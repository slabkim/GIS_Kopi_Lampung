import os
import time
import osgeo.gdal as gdal
import osgeo.osr as osr
import numpy as np

proc_dir = "C:/Users/SIAK/GIS_Kopi_Lampung/data_processed"

t0 = time.time()
print("Loading rasters into memory...")
dem_ds = gdal.Open(f"{proc_dir}/dem_utm48s_100m.tif")
gt = dem_ds.GetGeoTransform()
srs_utm = osr.SpatialReference()
srs_utm.ImportFromWkt(dem_ds.GetProjection())
srs_geo = osr.SpatialReference()
srs_geo.ImportFromEPSG(4326)
trans = osr.CoordinateTransformation(srs_geo, srs_utm)

dem_arr = dem_ds.GetRasterBand(1).ReadAsArray()
rain_ds = gdal.Open(f"{proc_dir}/chirps_utm48s_100m.tif")
rain_arr = rain_ds.GetRasterBand(1).ReadAsArray()

soil_ds = gdal.Open(f"{proc_dir}/soil_utm48s_100m.tif")
soil_arr = soil_ds.GetRasterBand(1).ReadAsArray()

suit_ds = gdal.Open(f"{proc_dir}/kesesuaian_kopi_weighted_overlay.tif")
suit_arr = suit_ds.GetRasterBand(1).ReadAsArray()

score_ds = gdal.Open(f"{proc_dir}/indeks_kesesuaian_relatif.tif")
score_arr = score_ds.GetRasterBand(1).ReadAsArray()
print(f"Rasters loaded in {time.time()-t0:.2f}s. Grid shape: {dem_arr.shape}")

soil_types = {
    1: "Clay (Liat Berat)",
    2: "Silty Clay (Liat Berdebu)",
    3: "Sandy Clay (Liat Berpasir)",
    4: "Clay Loam (Lempung Berliat)",
    5: "Silty Clay Loam (Lempung Liat Berdebu)",
    6: "Sandy Clay Loam (Lempung Liat Berpasir)",
    7: "Loam (Lempung Sedang)",
    8: "Silt Loam (Lempung Berdebu)",
    9: "Silt (Debu)",
    10: "Sandy Loam (Lempung Berpasir)",
    11: "Loamy Sand (Pasir Berlempung)",
    12: "Sand (Pasir Kasar)"
}

suit_labels = {
    4: ("S1 - Sangat Sesuai", "#15803d", "Kondisi biofisik ideal (elevasi 300-800m, hujan optimal, drainase baik). Sangat produktif untuk kopi robusta mutu tinggi."),
    3: ("S2 - Cukup Sesuai", "#84cc16", "Kondisi fisik baik dengan pembatas minor. Produktivitas tinggi jika didukung pemupukan berimbang dan naungan."),
    2: ("S3 - Sesuai Marjinal", "#eab308", "Kondisi marjinal (dataran rendah atau tanah berat). Memerlukan perbaikan aerasi, bahan organik, dan irigasi/drainase."),
    1: ("N - Tidak Sesuai", "#ef4444", "Kondisi biofisik tidak mendukung tanaman kopi robusta (lereng curam > 1200 mdpl atau resiko kebasahan/jamur ekstrem).")
}

def identify(lat, lon):
    pt_x, pt_y, _ = trans.TransformPoint(lat, lon)
    col = int((pt_x - gt[0]) / gt[1])
    row = int((pt_y - gt[3]) / gt[5])
    
    rows, cols = dem_arr.shape
    if 0 <= col < cols and 0 <= row < rows:
        elev = float(dem_arr[row, col])
        if elev <= -9990:
            return {"valid": False, "msg": "Koordinat di luar batas daratan Lampung"}
        
        rain = float(rain_arr[row, col])
        soil_code = int(soil_arr[row, col])
        suit_code = int(suit_arr[row, col])
        score = float(score_arr[row, col])
        
        label, color, desc = suit_labels.get(suit_code, ("Tidak Diketahui", "#94a3b8", "-"))
        soil_desc = soil_types.get(soil_code, "Tidak Terklasifikasi")
        
        return {
            "valid": True,
            "lat": lat,
            "lon": lon,
            "elev_mdpl": round(elev, 1),
            "rain_mm": round(rain, 1),
            "soil_code": soil_code,
            "soil_name": soil_desc,
            "suit_code": suit_code,
            "suit_label": label,
            "suit_color": color,
            "mce_score": round(score, 2),
            "recommendation": desc
        }
    return {"valid": False, "msg": "Koordinat di luar grid wilayah"}

# Test Benchmark
t1 = time.time()
r1 = identify(-5.113, 105.300)  # Metro Point A
r2 = identify(-5.125, 105.320)  # Metro Point B
r3 = identify(-5.016, 104.083)  # Liwa
r4 = identify(-5.426, 104.708)  # Tanggamus
print(f"4 queries finished in {(time.time()-t1)*1000:.3f} ms!")
print("R1 (Metro A):", r1)
print("R2 (Metro B):", r2)
print("R3 (Liwa):", r3)
