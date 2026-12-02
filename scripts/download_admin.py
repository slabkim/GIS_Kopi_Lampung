import urllib.request
import json
import os

output_dir = "C:/Users/SIAK/GIS_Kopi_Lampung/data_raw/admin"
os.makedirs(output_dir, exist_ok=True)

# 1. Download Provincial Boundary
prov_url = "https://raw.githubusercontent.com/mashadinoor/Indonesia-Geojson-2026/main/Provinsi/Lampung.json"
prov_file = os.path.join(output_dir, "lampung_provinsi.geojson")

print("Mengunduh Batas Provinsi Lampung...")
req = urllib.request.Request(prov_url, headers={'User-Agent': 'Mozilla/5.0'})
with urllib.request.urlopen(req) as resp:
    prov_data = json.loads(resp.read().decode())
    with open(prov_file, "w", encoding="utf-8") as f:
        json.dump(prov_data, f, indent=2)
print("Berhasil menyimpan lampung_provinsi.geojson")

# 2. Download all 15 Kabupaten/Kota files
kab_base_url = "https://raw.githubusercontent.com/mashadinoor/Indonesia-Geojson-2026/main/Kabupaten/Lampung"
kabupaten_names = [
    "Kabupaten_Lampung_Barat",
    "Kabupaten_Lampung_Selatan",
    "Kabupaten_Lampung_Tengah",
    "Kabupaten_Lampung_Timur",
    "Kabupaten_Lampung_Utara",
    "Kabupaten_Mesuji",
    "Kabupaten_Pesawaran",
    "Kabupaten_Pesisir_Barat",
    "Kabupaten_Pringsewu",
    "Kabupaten_Tanggamus",
    "Kabupaten_Tulang_Bawang",
    "Kabupaten_Tulang_Bawang_Barat",
    "Kabupaten_Way_Kanan",
    "Kota_Bandar_Lampung",
    "Kota_Metro"
]

all_features = []
print("Mengunduh 15 Kabupaten/Kota...")

for name in kabupaten_names:
    kab_url = f"{kab_base_url}/{name}.json"
    req = urllib.request.Request(kab_url, headers={'User-Agent': 'Mozilla/5.0'})
    try:
        with urllib.request.urlopen(req) as resp:
            kab_data = json.loads(resp.read().decode())
            # Save single kab file
            single_path = os.path.join(output_dir, f"{name}.geojson")
            with open(single_path, "w", encoding="utf-8") as f:
                json.dump(kab_data, f, indent=2)
            
            features = kab_data.get("features", [])
            for feat in features:
                # normalize name in properties
                clean_name = name.replace("_", " ")
                feat["properties"]["KAB_KOTA"] = clean_name
                all_features.append(feat)
            print(f" -> {clean_name}: OK ({len(features)} feature)")
    except Exception as e:
        print(f" -> {name}: Gagal ({e})")

# Save merged Kabupaten FeatureCollection
merged_data = {
    "type": "FeatureCollection",
    "name": "Batas_Kabupaten_Provinsi_Lampung",
    "crs": {
        "type": "name",
        "properties": {"name": "urn:ogc:def:crs:OGC:1.3:CRS84"}
    },
    "features": all_features
}

merged_file = os.path.join(output_dir, "lampung_kabupaten.geojson")
with open(merged_file, "w", encoding="utf-8") as f:
    json.dump(merged_data, f, indent=2)

print(f"\nSelesai! Total kabupaten tergabung: {len(all_features)} features di {merged_file}")
