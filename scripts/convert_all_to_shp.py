import os
import osgeo.gdal as gdal

base_dir = "C:/Users/SIAK/GIS_Kopi_Lampung/data_raw"

files_to_convert = [
    # Admin
    f"{base_dir}/admin/batas_provinsi_lampung.geojson",
    f"{base_dir}/admin/batas_kabupaten_lampung.geojson",
    # Ketinggian
    f"{base_dir}/ketinggian/titik_tinggi_lampung_rbi25k.geojson",
    f"{base_dir}/ketinggian/titik_puncak_gunung_lampung.geojson",
    # Curah Hujan
    f"{base_dir}/curah_hujan/stasiun_pos_hujan_lampung.geojson",
    f"{base_dir}/curah_hujan/zona_curah_hujan_lampung.geojson",
    f"{base_dir}/curah_hujan/isohyet_garis_lampung.geojson"
]

print("Mengonversi layer GeoJSON ke ESRI Shapefile (.shp)...")
for src in files_to_convert:
    if not os.path.exists(src):
        print(f"File tidak ditemukan: {src}")
        continue
    dst = src.replace(".geojson", ".shp")
    try:
        ds = gdal.VectorTranslate(dst, src, format="ESRI Shapefile")
        ds = None
        print(f" -> OK: {os.path.basename(dst)}")
    except Exception as e:
        print(f" -> Error {src}: {e}")

print("Selesai mengonversi semua layer dasar!")
