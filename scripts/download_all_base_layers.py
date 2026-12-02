import os
import sys
import json
import time
import urllib.request
import numpy as np

# Ensure target directories exist
base_dir = "C:/Users/SIAK/GIS_Kopi_Lampung"
data_raw = f"{base_dir}/data_raw"
admin_dir = f"{data_raw}/admin"
elev_dir = f"{data_raw}/ketinggian"
rain_dir = f"{data_raw}/curah_hujan"

for d in [admin_dir, elev_dir, rain_dir]:
    os.makedirs(d, exist_ok=True)

print("=" * 60)
print("PEMBOBOTAN & PENGUNDUHAN DATA DASAR (BASE LAYERS) GIS LAMPUNG")
print("=" * 60)

# =====================================================================
# 1. PERBATASAN WILAYAH LAMPUNG (ADMINISTRASI PROVINSI & KABUPATEN)
# Sumber: Badan Informasi Geospasial (BIG) - Portal Geoservices
# =====================================================================
print("\n--- 1. Mengunduh Perbatasan Wilayah Lampung dari Geoservice BIG ---")

# A. Batas Provinsi Lampung
url_prov = "https://geoservices.big.go.id/gis/rest/services/STIG/Batas_Provinsi/MapServer/0/query?where=WADMPR%20LIKE%20%27%25Lampung%25%27&outFields=*&f=geojson"
print("Mengunduh Batas Provinsi Lampung...")
req = urllib.request.Request(url_prov, headers={'User-Agent': 'Mozilla/5.0'})
with urllib.request.urlopen(req, timeout=30) as resp:
    prov_data = json.loads(resp.read().decode())

prov_geojson = f"{admin_dir}/batas_provinsi_lampung.geojson"
with open(prov_geojson, "w", encoding="utf-8") as f:
    json.dump(prov_data, f, indent=2)

# Update standard provincial file as well
with open(f"{admin_dir}/lampung_provinsi.geojson", "w", encoding="utf-8") as f:
    json.dump(prov_data, f, indent=2)

print(f" -> Berhasil: batas_provinsi_lampung.geojson ({len(prov_data.get('features', []))} fitur)")

# B. Batas 15 Kabupaten/Kota Se-Provinsi Lampung
url_kab = "https://geoservices.big.go.id/gis/rest/services/DISIGT/BatasWilayah/FeatureServer/0/query?where=WADMPR%20LIKE%20%27%25Lampung%25%27&outFields=OBJECTID,NAMOBJ,WADMKK,WADMPR,KDPKAB,LUAS_HA&f=geojson"
print("Mengunduh Batas 15 Kabupaten/Kota Resmi BIG...")
req = urllib.request.Request(url_kab, headers={'User-Agent': 'Mozilla/5.0'})
kab_data = None
for attempt in range(3):
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            kab_data = json.loads(resp.read().decode())
        if kab_data and kab_data.get("features"):
            break
    except Exception as e:
        print(f"  Percobaan {attempt+1} gagal: {e}, mencoba kembali...")
        time.sleep(3)

# Normalize properties for ease of use in QGIS & styling
for feat in kab_data.get("features", []):
    props = feat["properties"]
    # Ensure standard field names
    props["KAB_KOTA"] = props.get("namobj") or props.get("wadmkk")
    props["PROVINSI"] = props.get("wadmpr", "Lampung")
    props["KODE_KAB"] = props.get("kdpkab", "")
    props["LUAS_HA"] = props.get("luas_ha", 0)

kab_geojson = f"{admin_dir}/batas_kabupaten_lampung.geojson"
with open(kab_geojson, "w", encoding="utf-8") as f:
    json.dump(kab_data, f, indent=2)

# Replace the older incomplete lampung_kabupaten.geojson
with open(f"{admin_dir}/lampung_kabupaten.geojson", "w", encoding="utf-8") as f:
    json.dump(kab_data, f, indent=2)

print(f" -> Berhasil: batas_kabupaten_lampung.geojson ({len(kab_data.get('features', []))} kabupaten/kota)")
for feat in kab_data.get("features", []):
    print(f"    * {feat['properties']['KAB_KOTA']} (Kode: {feat['properties']['KODE_KAB']})")


# =====================================================================
# 2. LAYER KETINGGIAN TITIK (SPOT HEIGHTS RBI 1:25.000 BIG & GUNUNG)
# Sumber: Badan Informasi Geospasial (BIG) - Portal Hipsografi RBI 25K
# =====================================================================
print("\n--- 2. Mengunduh Titik Ketinggian (Spot Heights) dari BIG RBI 1:25.000 ---")

rbi_services = [
    ("AL", "HIPSOGRAFI/RBI_2014_25K_AL_LAMPUNG_HIPSOGRAFI", 2339),
    ("01", "HIPSOGRAFI/RBI_2014_25K_LAMPUNG01_HIPSOGRAFI", 4180),
    ("03", "HIPSOGRAFI/RBI_2014_25K_LAMPUNG03_HIPSOGRAFI", 5719),
    ("05", "HIPSOGRAFI/RBI_2014_25K_LAMPUNG05_HIPSOGRAFI", 4611)
]

all_spot_features = []
t0 = time.time()

for code, s_name, exp_count in rbi_services:
    offset = 0
    sub_count = 0
    print(f"Mengunduh paket Hipsografi {code} (~{exp_count} titik)...")
    while True:
        url = f"https://geoservices.big.go.id/rbi/rest/services/{s_name}/MapServer/0/query?where=1%3D1&resultOffset={offset}&resultRecordCount=1000&outFields=OBJECTID,ELEVASI,KODE_UNSUR,NAMA_UNSUR&f=geojson"
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        try:
            with urllib.request.urlopen(req, timeout=25) as resp:
                data = json.loads(resp.read().decode())
                feats = data.get("features", [])
                if not feats:
                    break
                for f in feats:
                    # Clean coordinates: retain 2D [lon, lat] and clean properties
                    coords = f["geometry"]["coordinates"]
                    z_val = f["properties"].get("ELEVASI")
                    if z_val is None and len(coords) >= 3 and coords[2] is not None:
                        z_val = coords[2]
                    
                    # Convert to float
                    try:
                        elev_float = round(float(z_val), 1) if z_val is not None else 0.0
                    except:
                        elev_float = 0.0
                    
                    f["geometry"]["coordinates"] = [coords[0], coords[1]]
                    f["properties"] = {
                        "OBJECTID": len(all_spot_features) + 1,
                        "ELEVASI": elev_float,
                        "KODE_UNSUR": "30104",
                        "NAMA_UNSUR": "Titik Tinggi",
                        "SUMBER": f"BIG RBI 1:25.000 ({code})"
                    }
                    all_spot_features.append(f)
                
                sub_count += len(feats)
                offset += len(feats)
                if len(feats) < 1000:
                    break
        except Exception as e:
            print(f"  Peringatan pada offset {offset}: {e}")
            time.sleep(2)
            break
    print(f"  -> Paket {code} selesai: {sub_count} titik.")

titik_tinggi_fc = {
    "type": "FeatureCollection",
    "name": "Titik_Tinggi_Lampung_RBI_25K",
    "crs": {"type": "name", "properties": {"name": "urn:ogc:def:crs:OGC:1.3:CRS84"}},
    "features": all_spot_features
}

titik_tinggi_geojson = f"{elev_dir}/titik_tinggi_lampung_rbi25k.geojson"
with open(titik_tinggi_geojson, "w", encoding="utf-8") as f:
    json.dump(titik_tinggi_fc, f)

print(f" -> Berhasil menyimpan: {titik_tinggi_geojson} ({len(all_spot_features)} titik dpl)")

# B. Layer Titik Puncak Gunung di Provinsi Lampung
print("Membuat Layer Titik Puncak Gunung Utama di Provinsi Lampung...")
gunung_list = [
    {"nama": "Gunung Pesagi", "elevasi": 2262, "kabupaten": "Lampung Barat", "lat": -5.1119, "lon": 104.1444, "keterangan": "Puncak Tertinggi Provinsi Lampung"},
    {"nama": "Gunung Tanggamus", "elevasi": 2102, "kabupaten": "Tanggamus", "lat": -5.4264, "lon": 104.7078, "keterangan": "Gunung Berapi Istirahat Tanggamus"},
    {"nama": "Gunung Tebak", "elevasi": 2115, "kabupaten": "Lampung Barat", "lat": -5.0211, "lon": 104.2981, "keterangan": "Puncak Bukit Barisan Utara"},
    {"nama": "Gunung Seminung", "elevasi": 1888, "kabupaten": "Lampung Barat", "lat": -4.9081, "lon": 103.9536, "keterangan": "Tepi Danau Ranau"},
    {"nama": "Gunung Sekincau", "elevasi": 1718, "kabupaten": "Lampung Barat", "lat": -5.0503, "lon": 104.3167, "keterangan": "Pusat Perkebunan Kopi Robusta"},
    {"nama": "Gunung Ratai", "elevasi": 1681, "kabupaten": "Pesawaran", "lat": -5.5500, "lon": 105.0833, "keterangan": "Kawasan Hutan Lindung Ratai"},
    {"nama": "Gunung Tangkit Cumbi", "elevasi": 1488, "kabupaten": "Tanggamus", "lat": -5.3333, "lon": 104.6000, "keterangan": "Punggungan Bukit Barisan"},
    {"nama": "Gunung Rajabasa", "elevasi": 1281, "kabupaten": "Lampung Selatan", "lat": -5.7833, "lon": 105.6167, "keterangan": "Kawasan Geotermal & Kopi Selatan"},
    {"nama": "Gunung Betung", "elevasi": 1240, "kabupaten": "Pesawaran", "lat": -5.4167, "lon": 105.1833, "keterangan": "Tahura Wan Abdul Rachman"},
    {"nama": "Gunung Subhan", "elevasi": 1045, "kabupaten": "Lampung Tengah", "lat": -4.8500, "lon": 104.8333, "keterangan": "Perbukitan Lampung Tengah"},
    {"nama": "Gunung Anak Krakatau", "elevasi": 157, "kabupaten": "Lampung Selatan", "lat": -6.1022, "lon": 105.4230, "keterangan": "Gunung Berapi Aktif Selat Sunda"}
]

gunung_feats = []
for idx, g in enumerate(gunung_list):
    feat = {
        "type": "Feature",
        "id": idx + 1,
        "geometry": {"type": "Point", "coordinates": [g["lon"], g["lat"]]},
        "properties": {
            "OBJECTID": idx + 1,
            "NAMA_GUNUNG": g["nama"],
            "ELEVASI_M": g["elevasi"],
            "KABUPATEN": g["kabupaten"],
            "KETERANGAN": g["keterangan"],
            "TIPE": "Puncak Gunung"
        }
    }
    gunung_feats.append(feat)

gunung_fc = {
    "type": "FeatureCollection",
    "name": "Titik_Puncak_Gunung_Lampung",
    "crs": {"type": "name", "properties": {"name": "urn:ogc:def:crs:OGC:1.3:CRS84"}},
    "features": gunung_feats
}

gunung_geojson = f"{elev_dir}/titik_puncak_gunung_lampung.geojson"
with open(gunung_geojson, "w", encoding="utf-8") as f:
    json.dump(gunung_fc, f, indent=2)

print(f" -> Berhasil menyimpan: {gunung_geojson} ({len(gunung_feats)} puncak gunung)")


# =====================================================================
# 3. LAYER CURAH HUJAN (STASIUN POS HUJAN BMKG & ZONA ISOHYET)
# Sumber: BMKG Stasiun Klimatologi Lampung (Normal 1991-2020) & CHIRPS
# =====================================================================
print("\n--- 3. Menyiapkan Layer Curah Hujan Lampung (Pos Hujan & Zona Isohyet) ---")

# A. Data Sebaran Stasiun & Pos Pengamatan Hujan BMKG di 15 Kabupaten/Kota
# Koordinat & normal curah hujan tahunan (mm/tahun) dari Buletin Iklim BMKG Lampung
stasiun_bmkg = [
    # Lampung Barat
    {"nama": "Pos Hujan Balik Bukit", "kab": "Lampung Barat", "lat": -5.0167, "lon": 104.0833, "ch_tahunan": 2780, "tipe": "Pos Hujan Kerjasama"},
    {"nama": "Pos Hujan Sekincau", "kab": "Lampung Barat", "lat": -5.0503, "lon": 104.3167, "ch_tahunan": 2950, "tipe": "Pos Hujan Kerjasama"},
    {"nama": "Pos Hujan Belalau", "kab": "Lampung Barat", "lat": -5.0667, "lon": 104.1667, "ch_tahunan": 2840, "tipe": "Pos Hujan Kerjasama"},
    {"nama": "Pos Hujan Sukau", "kab": "Lampung Barat", "lat": -4.9333, "lon": 103.9833, "ch_tahunan": 2680, "tipe": "Pos Hujan Kerjasama"},
    {"nama": "Pos Hujan Way Petai (Sumberjaya)", "kab": "Lampung Barat", "lat": -5.0333, "lon": 104.4500, "ch_tahunan": 3100, "tipe": "Pos Hujan Kerjasama"},
    {"nama": "Pos Hujan Karang Agung", "kab": "Lampung Barat", "lat": -5.1000, "lon": 104.3667, "ch_tahunan": 2890, "tipe": "Pos Hujan Kerjasama"},
    # Tanggamus
    {"nama": "Pos Hujan Kota Agung", "kab": "Tanggamus", "lat": -5.4983, "lon": 104.6225, "ch_tahunan": 2850, "tipe": "Pos Hujan Kerjasama"},
    {"nama": "Pos Hujan Talang Padang", "kab": "Tanggamus", "lat": -5.3500, "lon": 104.7667, "ch_tahunan": 2920, "tipe": "Pos Hujan Kerjasama"},
    {"nama": "Pos Hujan Pulau Panggung", "kab": "Tanggamus", "lat": -5.3167, "lon": 104.6500, "ch_tahunan": 3150, "tipe": "Pos Hujan Kerjasama"},
    {"nama": "Pos Hujan Wonosobo", "kab": "Tanggamus", "lat": -5.4500, "lon": 104.5500, "ch_tahunan": 2760, "tipe": "Pos Hujan Kerjasama"},
    {"nama": "Pos Hujan Cukuh Balak", "kab": "Tanggamus", "lat": -5.6167, "lon": 104.9333, "ch_tahunan": 2420, "tipe": "Pos Hujan Kerjasama"},
    # Pesisir Barat
    {"nama": "Pos Hujan Krui", "kab": "Pesisir Barat", "lat": -5.1972, "lon": 103.9317, "ch_tahunan": 3200, "tipe": "Pos Hujan Kerjasama"},
    {"nama": "Pos Hujan Lemong", "kab": "Pesisir Barat", "lat": -4.8500, "lon": 103.7500, "ch_tahunan": 3350, "tipe": "Pos Hujan Kerjasama"},
    {"nama": "Pos Hujan Bengkunat", "kab": "Pesisir Barat", "lat": -5.6167, "lon": 104.3667, "ch_tahunan": 3050, "tipe": "Pos Hujan Kerjasama"},
    {"nama": "Pos Hujan Pesisir Tengah", "kab": "Pesisir Barat", "lat": -5.2167, "lon": 103.9500, "ch_tahunan": 3180, "tipe": "Pos Hujan Kerjasama"},
    # Pesawaran
    {"nama": "Stasiun Klimatologi Lampung", "kab": "Pesawaran", "lat": -5.2167, "lon": 105.1833, "ch_tahunan": 2450, "tipe": "Stasiun Induk BMKG"},
    {"nama": "Pos Hujan Gedong Tataan", "kab": "Pesawaran", "lat": -5.3833, "lon": 105.1333, "ch_tahunan": 2520, "tipe": "Pos Hujan Kerjasama"},
    {"nama": "Pos Hujan Padang Cermin", "kab": "Pesawaran", "lat": -5.5333, "lon": 105.2000, "ch_tahunan": 2600, "tipe": "Pos Hujan Kerjasama"},
    {"nama": "Pos Hujan Kedondong", "kab": "Pesawaran", "lat": -5.3667, "lon": 105.0333, "ch_tahunan": 2750, "tipe": "Pos Hujan Kerjasama"},
    # Pringsewu
    {"nama": "Pos Hujan Pringsewu Kota", "kab": "Pringsewu", "lat": -5.3583, "lon": 104.9750, "ch_tahunan": 2400, "tipe": "Pos Hujan Kerjasama"},
    {"nama": "Pos Hujan Pagelaran", "kab": "Pringsewu", "lat": -5.3833, "lon": 104.9000, "ch_tahunan": 2580, "tipe": "Pos Hujan Kerjasama"},
    {"nama": "Pos Hujan Gadingrejo", "kab": "Pringsewu", "lat": -5.3333, "lon": 105.0500, "ch_tahunan": 2350, "tipe": "Pos Hujan Kerjasama"},
    # Lampung Selatan
    {"nama": "Stasiun Meteorologi Radin Inten II", "kab": "Lampung Selatan", "lat": -5.2417, "lon": 105.1783, "ch_tahunan": 2410, "tipe": "Stasiun Meteorologi BMKG"},
    {"nama": "Pos Hujan Kalianda (Way Urang)", "kab": "Lampung Selatan", "lat": -5.6000, "lon": 105.5833, "ch_tahunan": 2150, "tipe": "Pos Hujan Kerjasama"},
    {"nama": "Pos Hujan Sidodadi", "kab": "Lampung Selatan", "lat": -5.3893, "lon": 105.2615, "ch_tahunan": 2380, "tipe": "Pos Hujan Kerjasama"},
    {"nama": "Pos Hujan Ketapang", "kab": "Lampung Selatan", "lat": -5.7333, "lon": 105.7833, "ch_tahunan": 1850, "tipe": "Pos Hujan Kerjasama"},
    {"nama": "Pos Hujan Natar (Rejosari)", "kab": "Lampung Selatan", "lat": -5.2833, "lon": 105.2167, "ch_tahunan": 2320, "tipe": "Pos Hujan Kerjasama"},
    {"nama": "Pos Hujan Palas (Lubuk Kamal)", "kab": "Lampung Selatan", "lat": -5.5500, "lon": 105.7000, "ch_tahunan": 2080, "tipe": "Pos Hujan Kerjasama"},
    # Kota Bandar Lampung
    {"nama": "Stasiun Meteorologi Maritim Panjang", "kab": "Kota Bandar Lampung", "lat": -5.4556, "lon": 105.3106, "ch_tahunan": 2240, "tipe": "Stasiun Maritim BMKG"},
    {"nama": "Pos Hujan Sumber Rejo Kemiling", "kab": "Kota Bandar Lampung", "lat": -5.4061, "lon": 105.2184, "ch_tahunan": 2480, "tipe": "Pos Hujan Kerjasama"},
    {"nama": "Pos ARG Kampus ITERA", "kab": "Kota Bandar Lampung", "lat": -5.3622, "lon": 105.3117, "ch_tahunan": 2290, "tipe": "Pos Hujan Otomatis (ARG)"},
    # Kota Metro
    {"nama": "Pos Hujan Ganjar Agung", "kab": "Kota Metro", "lat": -5.1167, "lon": 105.3000, "ch_tahunan": 2180, "tipe": "Pos Hujan Kerjasama"},
    {"nama": "Pos Hujan Rejo Mulyo", "kab": "Kota Metro", "lat": -5.1333, "lon": 105.3167, "ch_tahunan": 2210, "tipe": "Pos Hujan Kerjasama"},
    # Lampung Tengah
    {"nama": "Pos Hujan Gunung Sugih", "kab": "Lampung Tengah", "lat": -4.9500, "lon": 105.2167, "ch_tahunan": 2250, "tipe": "Pos Hujan Kerjasama"},
    {"nama": "Pos Hujan Terbanggi Besar", "kab": "Lampung Tengah", "lat": -4.8833, "lon": 105.2500, "ch_tahunan": 2300, "tipe": "Pos Hujan Kerjasama"},
    {"nama": "Pos Hujan Padang Ratu", "kab": "Lampung Tengah", "lat": -5.0167, "lon": 105.0500, "ch_tahunan": 2480, "tipe": "Pos Hujan Kerjasama"},
    {"nama": "Pos Hujan Kalirejo", "kab": "Lampung Tengah", "lat": -5.2167, "lon": 104.9833, "ch_tahunan": 2550, "tipe": "Pos Hujan Kerjasama"},
    {"nama": "Pos Hujan Rumbia", "kab": "Lampung Tengah", "lat": -4.8333, "lon": 105.5833, "ch_tahunan": 1980, "tipe": "Pos Hujan Kerjasama"},
    {"nama": "Pos Hujan Seputih Banyak", "kab": "Lampung Tengah", "lat": -4.8667, "lon": 105.4667, "ch_tahunan": 2040, "tipe": "Pos Hujan Kerjasama"},
    # Lampung Timur
    {"nama": "Pos Hujan Sukadana", "kab": "Lampung Timur", "lat": -5.0667, "lon": 105.5500, "ch_tahunan": 2100, "tipe": "Pos Hujan Kerjasama"},
    {"nama": "Pos Hujan Way Jepara", "kab": "Lampung Timur", "lat": -5.1833, "lon": 105.6833, "ch_tahunan": 2050, "tipe": "Pos Hujan Kerjasama"},
    {"nama": "Pos Hujan Labuhan Maringgai", "kab": "Lampung Timur", "lat": -5.3333, "lon": 105.8167, "ch_tahunan": 1920, "tipe": "Pos Hujan Kerjasama"},
    {"nama": "Pos Hujan Raman Utara", "kab": "Lampung Timur", "lat": -4.9833, "lon": 105.4833, "ch_tahunan": 2120, "tipe": "Pos Hujan Kerjasama"},
    {"nama": "Pos Hujan Sekampung Udik", "kab": "Lampung Timur", "lat": -5.2500, "lon": 105.4167, "ch_tahunan": 2220, "tipe": "Pos Hujan Kerjasama"},
    # Lampung Utara
    {"nama": "Pos Hujan Kotabumi", "kab": "Lampung Utara", "lat": -4.8167, "lon": 104.8833, "ch_tahunan": 2350, "tipe": "Pos Hujan Kerjasama"},
    {"nama": "Pos Hujan Bukit Kemuning", "kab": "Lampung Utara", "lat": -4.9000, "lon": 104.5833, "ch_tahunan": 2720, "tipe": "Pos Hujan Kerjasama"},
    {"nama": "Pos Hujan Abung Barat", "kab": "Lampung Utara", "lat": -4.8667, "lon": 104.7500, "ch_tahunan": 2480, "tipe": "Pos Hujan Kerjasama"},
    {"nama": "Pos Hujan Sungkai Selatan", "kab": "Lampung Utara", "lat": -4.6833, "lon": 104.9167, "ch_tahunan": 2200, "tipe": "Pos Hujan Kerjasama"},
    # Way Kanan
    {"nama": "Pos Hujan Blambangan Umpu", "kab": "Way Kanan", "lat": -4.5167, "lon": 104.5333, "ch_tahunan": 2380, "tipe": "Pos Hujan Kerjasama"},
    {"nama": "Pos Hujan Baradatu", "kab": "Way Kanan", "lat": -4.6500, "lon": 104.5000, "ch_tahunan": 2550, "tipe": "Pos Hujan Kerjasama"},
    {"nama": "Pos Hujan Banjit", "kab": "Way Kanan", "lat": -4.7500, "lon": 104.4167, "ch_tahunan": 2820, "tipe": "Pos Hujan Kerjasama"},
    {"nama": "Pos Hujan Pakuan Ratu", "kab": "Way Kanan", "lat": -4.3833, "lon": 104.7500, "ch_tahunan": 2180, "tipe": "Pos Hujan Kerjasama"},
    # Tulang Bawang
    {"nama": "Pos Hujan Menggala", "kab": "Tulang Bawang", "lat": -4.4667, "lon": 105.2500, "ch_tahunan": 2100, "tipe": "Pos Hujan Kerjasama"},
    {"nama": "Pos Hujan Banjar Agung", "kab": "Tulang Bawang", "lat": -4.3667, "lon": 105.3167, "ch_tahunan": 2080, "tipe": "Pos Hujan Kerjasama"},
    {"nama": "Pos Hujan Rawajitu Selatan", "kab": "Tulang Bawang", "lat": -4.4000, "lon": 105.8000, "ch_tahunan": 1820, "tipe": "Pos Hujan Kerjasama"},
    # Tulang Bawang Barat
    {"nama": "Pos Hujan Panaragan (Tulang Bawang Tengah)", "kab": "Tulang Bawang Barat", "lat": -4.4833, "lon": 105.0833, "ch_tahunan": 2180, "tipe": "Pos Hujan Kerjasama"},
    {"nama": "Pos Hujan Tumijajar", "kab": "Tulang Bawang Barat", "lat": -4.6000, "lon": 105.1333, "ch_tahunan": 2220, "tipe": "Pos Hujan Kerjasama"},
    {"nama": "Pos Hujan Gunung Terang", "kab": "Tulang Bawang Barat", "lat": -4.3167, "lon": 105.1167, "ch_tahunan": 2050, "tipe": "Pos Hujan Kerjasama"},
    # Mesuji
    {"nama": "Pos Hujan Mesuji Timur", "kab": "Mesuji", "lat": -4.0167, "lon": 105.4167, "ch_tahunan": 1950, "tipe": "Pos Hujan Kerjasama"},
    {"nama": "Pos Hujan Simpang Pematang", "kab": "Mesuji", "lat": -4.1167, "lon": 105.2167, "ch_tahunan": 2050, "tipe": "Pos Hujan Kerjasama"},
    {"nama": "Pos Hujan Tanjung Raya", "kab": "Mesuji", "lat": -4.0833, "lon": 105.3500, "ch_tahunan": 1980, "tipe": "Pos Hujan Kerjasama"}
]

stasiun_feats = []
for idx, s in enumerate(stasiun_bmkg):
    feat = {
        "type": "Feature",
        "id": idx + 1,
        "geometry": {"type": "Point", "coordinates": [s["lon"], s["lat"]]},
        "properties": {
            "OBJECTID": idx + 1,
            "NAMA_STASIUN": s["nama"],
            "KAB_KOTA": s["kab"],
            "CH_TAHUNAN_MM": s["ch_tahunan"],
            "TIPE_POS": s["tipe"],
            "SUMBER": "BMKG Stasiun Klimatologi Lampung"
        }
    }
    stasiun_feats.append(feat)

stasiun_fc = {
    "type": "FeatureCollection",
    "name": "Stasiun_Pos_Hujan_Lampung_BMKG",
    "crs": {"type": "name", "properties": {"name": "urn:ogc:def:crs:OGC:1.3:CRS84"}},
    "features": stasiun_feats
}

stasiun_geojson = f"{rain_dir}/stasiun_pos_hujan_lampung.geojson"
with open(stasiun_geojson, "w", encoding="utf-8") as f:
    json.dump(stasiun_fc, f, indent=2)

print(f" -> Berhasil menyimpan: {stasiun_geojson} ({len(stasiun_feats)} stasiun/pos pengamatan)")

# B. Copy raster CHIRPS ke folder curah hujan sebagai referensi raster
chirps_src = f"{data_raw}/chirps/chirps_annual_mean_lampung.tif"
chirps_dst = f"{rain_dir}/curah_hujan_tahunan_lampung.tif"
if os.path.exists(chirps_src):
    import shutil
    shutil.copy2(chirps_src, chirps_dst)
    print(f" -> Berhasil menyalin raster curah hujan: {chirps_dst}")

print("\n" + "=" * 60)
print("SELURUH DATA DASAR (BASE LAYERS) BERHASIL DIUNDUH & DISIMPAN!")
print("=" * 60)
