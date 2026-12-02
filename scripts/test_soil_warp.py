import sys
import osgeo.gdal as gdal

gdal.UseExceptions()

url = "/vsicurl/https://files.isric.org/soilgrids/latest/data_aggregated/1000m/clay/clay_0-5cm_mean_1000.tif"
out_path = "C:/Users/SIAK/GIS_Kopi_Lampung/data_raw/soil/clay_0_5cm_lampung.tif"

print("Testing gdal.Warp for SoilGrids clay...")
sys.stdout.flush()

try:
    warp_opts = gdal.WarpOptions(
        dstSRS="EPSG:4326",
        outputBounds=[103.4, -6.3, 106.1, -3.6],
        xRes=0.008333,
        yRes=0.008333,
        resampleAlg="bilinear"
    )
    ds = gdal.Warp(out_path, url, options=warp_opts)
    ds = None
    print(f"Berhasil mengunduh dan reproject ke {out_path}!")
except Exception as e:
    print(f"Gagal: {e}")
sys.stdout.flush()
