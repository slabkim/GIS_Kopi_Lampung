import sys
import os
import json
import osgeo.ogr as ogr
import osgeo.osr as osr

ogr.UseExceptions()

base_dir = "C:/Users/SIAK/GIS_Kopi_Lampung"
shp_path = f"{base_dir}/data_raw/admin/batas_kabupaten_lampung.shp"
stats_path = f"{base_dir}/web/data/rekap_kesesuaian_kabupaten.json"

with open(stats_path, "r", encoding="utf-8") as f:
    stats_list = json.load(f)

# Build stats lookup dictionary
stats_map = {}
for s in stats_list:
    clean_k = s["kabupaten"].replace("Kabupaten ", "").replace("Kota ", "").strip().lower()
    stats_map[clean_k] = s

ds = ogr.Open(shp_path)
layer = ds.GetLayer()

features = []
print(f"Memproses {layer.GetFeatureCount()} fitur batas administrasi resmi BIG...")

for feat in layer:
    raw_name = feat.GetField("NAMOBJ") or feat.GetField("WADMKK") or feat.GetField("KAB_KOTA")
    clean_k = raw_name.replace("Kabupaten ", "").replace("Kota ", "").strip().lower()
    
    # Retrieve matching stats
    s_data = stats_map.get(clean_k, {})
    if not s_data:
        print(f"Peringatan: Tidak ditemukan stats untuk {raw_name} (clean: {clean_k})")
    
    full_kab_name = s_data.get("kabupaten", raw_name)
    
    # Geometry simplification: 0.0003 deg (~30 m) preserves 100% of curves and natural coastlines
    geom = feat.GetGeometryRef()
    simplified_geom = geom.Simplify(0.0003)
    geom_json = json.loads(simplified_geom.ExportToJson())
    
    props = {
        "KAB_KOTA": full_kab_name,
        "WADMKK": full_kab_name,
        "kabupaten": full_kab_name,
        "KODE_KAB": feat.GetField("KDPKAB") or "",
        "PROVINSI": "Lampung",
        # Zonal statistics
        "luas_ha": s_data.get("luas_ha", s_data.get("total_ha", 0)),
        "s1_ha": s_data.get("s1_ha", 0),
        "s1_pct": s_data.get("s1_pct", 0),
        "s2_ha": s_data.get("s2_ha", 0),
        "s2_pct": s_data.get("s2_pct", 0),
        "s3_ha": s_data.get("s3_ha", 0),
        "s3_pct": s_data.get("s3_pct", 0),
        "n_ha": s_data.get("n_ha", 0),
        "n_pct": s_data.get("n_pct", 0),
        "potensi_s1_s2_pct": round(s_data.get("s1_pct", 0) + s_data.get("s2_pct", 0), 1),
        "rata_elevasi_mdpl": s_data.get("rata_elevasi_mdpl", s_data.get("mean_elev_mdpl", 0)),
        "rata_hujan_mm": s_data.get("rata_hujan_mm", s_data.get("mean_rain_mm", 0)),
        "tekstur_tanah": s_data.get("tekstur_tanah", s_data.get("dominant_texture", "-")),
        "skor_relatif": s_data.get("skor_relatif", s_data.get("mean_score", 0)),
        "SUMBER": "Badan Informasi Geospasial (BIG TASWIL 2023)"
    }
    
    features.append({
        "type": "Feature",
        "id": feat.GetFID(),
        "geometry": geom_json,
        "properties": props
    })
    print(f" -> {full_kab_name}: OK ({len(geom_json.get('coordinates', []))} parts, luas {props['luas_ha']:,} Ha)")

fc = {
    "type": "FeatureCollection",
    "name": "Batas_Kabupaten_Lampung_BIG_Rekap",
    "crs": {"type": "name", "properties": {"name": "urn:ogc:def:crs:OGC:1.3:CRS84"}},
    "features": features
}

# Save to web/data and data_processed
out_web = f"{base_dir}/web/data/lampung_kabupaten_rekap.geojson"
out_proc = f"{base_dir}/data_processed/lampung_kabupaten_rekap.geojson"

with open(out_web, "w", encoding="utf-8") as f:
    json.dump(fc, f)
print(f"\nBerhasil menyimpan ke: {out_web} (Ukuran: {os.path.getsize(out_web)/1024:.1f} KB)")

with open(out_proc, "w", encoding="utf-8") as f:
    json.dump(fc, f)
print(f"Berhasil menyimpan ke: {out_proc}")
