import sys
import osgeo.gdal as gdal
import numpy as np

gdal.UseExceptions()

layers = ["clay", "sand", "silt"]
depths = [
    ("0-5cm", 5),
    ("5-15cm", 10),
    ("15-30cm", 15)
]

output_dir = "C:/Users/SIAK/GIS_Kopi_Lampung/data_raw/soil"
bounds = [103.4, -6.3, 106.1, -3.6]
warp_opts = gdal.WarpOptions(
    dstSRS="EPSG:4326",
    outputBounds=bounds,
    xRes=0.008333,
    yRes=0.008333,
    resampleAlg="bilinear"
)

results = {}

for prop in layers:
    print(f"\nMemproses fraksi tanah: {prop.upper()}...")
    sys.stdout.flush()
    prop_arrays = []
    total_depth = sum(d[1] for d in depths)
    
    ref_gt = None
    ref_proj = None
    ref_size = None

    for depth_str, weight in depths:
        url = f"/vsicurl/https://files.isric.org/soilgrids/latest/data_aggregated/1000m/{prop}/{prop}_{depth_str}_mean_1000.tif"
        temp_out = f"{output_dir}/temp_{prop}_{depth_str}.tif"
        print(f" -> Mengunduh {prop} ({depth_str})...")
        sys.stdout.flush()
        ds = gdal.Warp(temp_out, url, options=warp_opts)
        arr = ds.GetRasterBand(1).ReadAsArray().astype(float)
        if ref_gt is None:
            ref_gt = ds.GetGeoTransform()
            ref_proj = ds.GetProjection()
            ref_size = (ds.RasterXSize, ds.RasterYSize)
        ds = None
        prop_arrays.append(arr * weight)

    # Weighted mean for 0-30cm depth
    depth_weighted_mean = sum(prop_arrays) / total_depth
    # Convert g/kg to percentage (%)
    pct_arr = depth_weighted_mean / 10.0
    
    out_file = f"{output_dir}/{prop}_0_30cm_lampung.tif"
    driver = gdal.GetDriverByName('GTiff')
    out_ds = driver.Create(out_file, ref_size[0], ref_size[1], 1, gdal.GDT_Float32)
    out_ds.SetGeoTransform(ref_gt)
    out_ds.SetProjection(ref_proj)
    band = out_ds.GetRasterBand(1)
    band.WriteArray(pct_arr)
    band.SetNoDataValue(-9999.0)
    out_ds.FlushCache()
    out_ds = None

    val = pct_arr[pct_arr > 0]
    print(f" -> Berhasil disimpan ke {out_file}")
    print(f"    Rata-rata {prop} 0-30cm: Min = {val.min():.1f}%, Max = {val.max():.1f}%, Mean = {val.mean():.1f}%")
    sys.stdout.flush()

print("\nSeluruh layer fraksi tanah SoilGrids (Clay, Sand, Silt 0-30cm) berhasil diunduh dan diproses!")
