import sys
import os
import osgeo.gdal as gdal

gdal.UseExceptions()

output_dir = "C:/Users/SIAK/GIS_Kopi_Lampung/data_raw/dem"
os.makedirs(output_dir, exist_ok=True)

lat_prefixes = ["S04_00", "S05_00", "S06_00", "S07_00"]
lon_prefixes = ["E103_00", "E104_00", "E105_00", "E106_00"]

tiles_to_download = []
for lat in lat_prefixes:
    for lon in lon_prefixes:
        tile_name = f"Copernicus_DSM_COG_10_{lat}_{lon}_DEM"
        tiles_to_download.append(tile_name)

downloaded_tiles = []
print(f"Memeriksa & mengunduh {len(tiles_to_download)} tile Copernicus DEM 30m...")
sys.stdout.flush()

for tile in tiles_to_download:
    url = f"/vsicurl/https://copernicus-dem-30m.s3.amazonaws.com/{tile}/{tile}.tif"
    local_path = f"{output_dir}/{tile}.tif"
    if os.path.exists(local_path):
        print(f" -> {tile}: sudah ada.")
        downloaded_tiles.append(local_path)
        continue
    
    try:
        # Check if tile exists online
        ds = gdal.Open(url)
        if ds:
            print(f" -> Mengunduh {tile}...")
            sys.stdout.flush()
            # Copy to local file
            gdal.Translate(local_path, ds)
            ds = None
            downloaded_tiles.append(local_path)
            print(f"    Selesai.")
    except Exception as e:
        print(f" -> {tile}: tidak tersedia di server (kemungkinan laut lepas)")
    sys.stdout.flush()

print(f"\nBerhasil mengunduh {len(downloaded_tiles)} tile DEM!")

# Mosaic tiles together and clip to Lampung extent
print("Menggabungkan (Mosaic) tile DEM...")
sys.stdout.flush()

mosaic_path = f"{output_dir}/dem_lampung_mosaic.tif"
vrt_path = f"{output_dir}/dem_lampung.vrt"

vrt_ds = gdal.BuildVRT(vrt_path, downloaded_tiles)
vrt_ds = None

# Warp/clip to Lampung bounds
warp_opts = gdal.WarpOptions(
    dstSRS="EPSG:4326",
    outputBounds=[103.4, -6.3, 106.1, -3.6],
    xRes=0.000277777777778, # ~30 meters
    yRes=0.000277777777778,
    resampleAlg="bilinear",
    dstNodata=-9999
)
final_dem = f"{output_dir}/dem_lampung_30m.tif"
gdal.Warp(final_dem, vrt_path, options=warp_opts)

print(f"DEM Lampung 30m utuh berhasil dibuat: {final_dem}")
sys.stdout.flush()
