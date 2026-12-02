import sys
import osgeo.gdal as gdal
import numpy as np

c_ds = gdal.Open("C:/Users/SIAK/GIS_Kopi_Lampung/data_raw/soil/clay_0_30cm_lampung.tif")
s_ds = gdal.Open("C:/Users/SIAK/GIS_Kopi_Lampung/data_raw/soil/sand_0_30cm_lampung.tif")
si_ds = gdal.Open("C:/Users/SIAK/GIS_Kopi_Lampung/data_raw/soil/silt_0_30cm_lampung.tif")

clay = c_ds.GetRasterBand(1).ReadAsArray()
sand = s_ds.GetRasterBand(1).ReadAsArray()
silt = si_ds.GetRasterBand(1).ReadAsArray()

gt = c_ds.GetGeoTransform()
proj = c_ds.GetProjection()
rows, cols = clay.shape

# Normalize fractions to 100%
total = clay + sand + silt
valid_mask = total > 0
c = np.zeros_like(clay)
s = np.zeros_like(sand)
si = np.zeros_like(silt)

c[valid_mask] = (clay[valid_mask] / total[valid_mask]) * 100.0
s[valid_mask] = (sand[valid_mask] / total[valid_mask]) * 100.0
si[valid_mask] = (silt[valid_mask] / total[valid_mask]) * 100.0

# USDA Texture Classification
# 1: Clay, 2: Silty Clay, 3: Sandy Clay, 4: Clay Loam, 5: Silty Clay Loam,
# 6: Sandy Clay Loam, 7: Loam, 8: Silt Loam, 9: Silt, 10: Sandy Loam, 11: Loamy Sand, 12: Sand
tex = np.zeros((rows, cols), dtype=np.int16)

for r in range(rows):
    for col in range(cols):
        if not valid_mask[r, col]:
            tex[r, col] = -9999
            continue
        cl, sa, sl = c[r, col], s[r, col], si[r, col]
        if cl >= 40 and sl >= 40:
            tex[r, col] = 2 # Silty Clay
        elif cl >= 40 and sa <= 45:
            tex[r, col] = 1 # Clay
        elif cl >= 35 and sa >= 45:
            tex[r, col] = 3 # Sandy Clay
        elif cl >= 27 and cl < 40 and sa < 20:
            tex[r, col] = 5 # Silty Clay Loam
        elif cl >= 27 and cl < 40 and sa >= 20 and sa <= 45:
            tex[r, col] = 4 # Clay Loam
        elif cl >= 20 and cl < 35 and sl < 28 and sa > 45:
            tex[r, col] = 6 # Sandy Clay Loam
        elif sl >= 80 and cl < 12:
            tex[r, col] = 9 # Silt
        elif (sl >= 50 and cl >= 12 and cl < 27) or (sl >= 50 and sl < 80 and cl < 12):
            tex[r, col] = 8 # Silt Loam
        elif cl >= 7 and cl < 27 and sl >= 28 and sl <= 50 and sa <= 52:
            tex[r, col] = 7 # Loam
        elif sa >= 85 and (sl + 1.5 * cl < 15):
            tex[r, col] = 12 # Sand
        elif sa >= 70 and sa <= 90 and (sl + 1.5 * cl >= 15):
            tex[r, col] = 11 # Loamy Sand
        else:
            tex[r, col] = 10 # Sandy Loam

out_tex = "C:/Users/SIAK/GIS_Kopi_Lampung/data_raw/soil/soil_texture_usda_lampung.tif"
driver = gdal.GetDriverByName('GTiff')
out_ds = driver.Create(out_tex, cols, rows, 1, gdal.GDT_Int16)
out_ds.SetGeoTransform(gt)
out_ds.SetProjection(proj)
band = out_ds.GetRasterBand(1)
band.WriteArray(tex)
band.SetNoDataValue(-9999)
out_ds.FlushCache()
out_ds = None

print(f"Klasifikasi Tekstur Tanah USDA berhasil dibuat: {out_tex}")
# Hitung distribusi tekstur
vals, counts = np.unique(tex[tex > 0], return_counts=True)
tex_labels = {
    1: "Clay", 2: "Silty Clay", 3: "Sandy Clay", 4: "Clay Loam", 5: "Silty Clay Loam",
    6: "Sandy Clay Loam", 7: "Loam", 8: "Silt Loam", 9: "Silt", 10: "Sandy Loam", 11: "Loamy Sand", 12: "Sand"
}
for v, cnt in zip(vals, counts):
    pct = (cnt / np.sum(counts)) * 100
    print(f" - {tex_labels.get(v, str(v))}: {pct:.1f}%")
sys.stdout.flush()
