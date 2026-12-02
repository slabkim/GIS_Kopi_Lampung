import sys
import osgeo.gdal as gdal

gdal.UseExceptions()

years = [2020, 2021, 2022, 2023]
output_files = []

for yr in years:
    url = f"/vsicurl/https://data.chc.ucsb.edu/products/CHIRPS/v2.0/global_annual/tifs/chirps-v2.0.{yr}.tif"
    out_path = f"C:/Users/SIAK/GIS_Kopi_Lampung/data_raw/chirps/chirps_{yr}_lampung.tif"
    print(f"Mengunduh & memotong CHIRPS {yr} untuk Lampung...")
    sys.stdout.flush()
    try:
        # projWin = [ulx, uly, lrx, lry] = [min_lon, max_lat, max_lon, min_lat]
        ds = gdal.Translate(out_path, url, projWin=[103.4, -3.6, 106.1, -6.3])
        ds = None
        output_files.append(out_path)
        print(f" -> Berhasil disimpan ke {out_path}")
    except Exception as e:
        print(f" -> Gagal: {e}")
    sys.stdout.flush()

print(f"\nSelesai mengunduh {len(output_files)} tahun CHIRPS!")
