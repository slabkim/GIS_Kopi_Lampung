import osgeo.gdal as gdal
import numpy as np

files = [
    "C:/Users/SIAK/GIS_Kopi_Lampung/data_raw/chirps/chirps_2021_lampung.tif",
    "C:/Users/SIAK/GIS_Kopi_Lampung/data_raw/chirps/chirps_2022_lampung.tif",
    "C:/Users/SIAK/GIS_Kopi_Lampung/data_raw/chirps/chirps_2023_lampung.tif"
]

arrays = []
ds_ref = gdal.Open(files[0])
gt = ds_ref.GetGeoTransform()
proj = ds_ref.GetProjection()
nodata = ds_ref.GetRasterBand(1).GetNoDataValue()

for f in files:
    ds = gdal.Open(f)
    arr = ds.GetRasterBand(1).ReadAsArray().astype(float)
    if nodata is not None:
        arr[arr == nodata] = np.nan
    arrays.append(arr)

mean_arr = np.nanmean(np.stack(arrays, axis=0), axis=0)
mean_arr = np.nan_to_num(mean_arr, nan=-9999.0)

out_file = "C:/Users/SIAK/GIS_Kopi_Lampung/data_raw/chirps/chirps_annual_mean_lampung.tif"
driver = gdal.GetDriverByName('GTiff')
out_ds = driver.Create(out_file, ds_ref.RasterXSize, ds_ref.RasterYSize, 1, gdal.GDT_Float32)
out_ds.SetGeoTransform(gt)
out_ds.SetProjection(proj)
band = out_ds.GetRasterBand(1)
band.WriteArray(mean_arr)
band.SetNoDataValue(-9999.0)
out_ds.FlushCache()
out_ds = None

print(f"Rata-rata curah hujan tahunan Lampung berhasil dibuat: {out_file}")
valid_vals = mean_arr[mean_arr > 0]
print(f"Statistik Curah Hujan Tahunan: Min = {valid_vals.min():.1f} mm, Max = {valid_vals.max():.1f} mm, Mean = {valid_vals.mean():.1f} mm")
