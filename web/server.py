import http.server
import socketserver
import os
import sys
import json
import urllib.parse
import time

try:
    import osgeo.gdal as gdal
    import osgeo.osr as osr
    import osgeo.ogr as ogr
    import numpy as np
    HAS_GDAL = True
except ImportError:
    HAS_GDAL = False

PORT = int(os.environ.get("PORT", 8085))
# Path relatif terhadap lokasi file ini (portabel untuk hosting di komputer mana pun)
DIRECTORY = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(DIRECTORY)
PROC_DIR = f"{BASE_DIR}/data_processed"
ADMIN_SHP = f"{BASE_DIR}/data_raw/admin/batas_kabupaten_lampung.shp"

print("=" * 60)
print("MEMULAI SERVER WEBGIS INTERAKTIF DENGAN POINT IDENTIFY TOOL")
print("=" * 60)
sys.stdout.flush()

# Inisialisasi Engine Analisis Titik Koordinat (GDAL / Raster)
raster_engine = None

if HAS_GDAL:
    try:
        t0 = time.time()
        print("Memuat dataset raster ke memori server...")
        dem_ds = gdal.Open(f"{PROC_DIR}/dem_utm48s_100m.tif")
        gt = dem_ds.GetGeoTransform()
        srs_utm = osr.SpatialReference()
        srs_utm.ImportFromWkt(dem_ds.GetProjection())
        srs_geo = osr.SpatialReference()
        srs_geo.ImportFromEPSG(4326)
        trans = osr.CoordinateTransformation(srs_geo, srs_utm)

        dem_arr = dem_ds.GetRasterBand(1).ReadAsArray()

        rain_ds = gdal.Open(f"{PROC_DIR}/chirps_utm48s_100m.tif")
        rain_arr = rain_ds.GetRasterBand(1).ReadAsArray()

        soil_ds = gdal.Open(f"{PROC_DIR}/soil_utm48s_100m.tif")
        soil_arr = soil_ds.GetRasterBand(1).ReadAsArray()

        suit_ds = gdal.Open(f"{PROC_DIR}/kesesuaian_kopi_weighted_overlay.tif")
        suit_arr = suit_ds.GetRasterBand(1).ReadAsArray()

        score_ds = gdal.Open(f"{PROC_DIR}/indeks_kesesuaian_relatif.tif")
        score_arr = score_ds.GetRasterBand(1).ReadAsArray()

        admin_ds = ogr.Open(ADMIN_SHP) if os.path.exists(ADMIN_SHP) else None

        print(f" -> Seluruh raster berhasil dimuat dalam {time.time()-t0:.2f} detik. Resolusi grid: {dem_arr.shape}")
        
        soil_types = {
            1: "Clay (Liat Berat)",
            2: "Silty Clay (Liat Berdebu)",
            3: "Sandy Clay (Liat Berpasir)",
            4: "Clay Loam (Lempung Berliat)",
            5: "Silty Clay Loam (Lempung Liat Berdebu)",
            6: "Sandy Clay Loam (Lempung Liat Berpasir)",
            7: "Loam (Lempung Sedang)",
            8: "Silt Loam (Lempung Berdebu)",
            9: "Silt (Debu)",
            10: "Sandy Loam (Lempung Berpasir)",
            11: "Loamy Sand (Pasir Berlempung)",
            12: "Sand (Pasir Kasar)"
        }

        suit_labels = {
            4: ("S1 - Sangat Sesuai", "#15803d", "Kondisi fisik ideal (300-800 mdpl, hujan 1500-2500 mm, tekstur lempung subur). Sangat direkomendasikan untuk pengembangan kebun kopi mutu tinggi / specialty."),
            3: ("S2 - Cukup Sesuai", "#84cc16", "Kondisi fisik baik dengan pembatas minor (elevasi sedang atau hujan musiman). Produktivitas tinggi jika didukung pemupukan berimbang dan pohon naungan."),
            2: ("S3 - Sesuai Marjinal", "#eab308", "Kondisi fisik marjinal (dataran rendah < 100 mdpl atau tanah liat berat). Memerlukan perbaikan aerasi tanah, penambahan bahan organik, dan manajemen drainase."),
            1: ("N - Tidak Sesuai", "#ef4444", "Kondisi biofisik tidak mendukung budidaya kopi robusta (dataran sangat tinggi curam > 1200 mdpl atau zona resapan hujan ekstrem > 3500 mm).")
        }

        def get_district_at(lat, lon):
            if not admin_ds:
                return "Provinsi Lampung"
            lyr = admin_ds.GetLayer()
            pt = ogr.Geometry(ogr.wkbPoint)
            pt.AddPoint(lon, lat)
            lyr.SetSpatialFilter(pt)
            name = "Provinsi Lampung"
            for f in lyr:
                name = f.GetField("KAB_KOTA") or f.GetField("NAMOBJ") or f.GetField("WADMKK")
                break
            lyr.SetSpatialFilter(None)
            return name

        def query_pixel(lat, lon):
            pt_x, pt_y, _ = trans.TransformPoint(lat, lon)
            col = int((pt_x - gt[0]) / gt[1])
            row = int((pt_y - gt[3]) / gt[5])
            
            rows, cols = dem_arr.shape
            if 0 <= col < cols and 0 <= row < rows:
                elev = float(dem_arr[row, col])
                if elev <= -9990 or np.isnan(elev):
                    return {"valid": False, "msg": "Koordinat berada di luar daratan Provinsi Lampung (perairan/laut)."}
                
                rain = float(rain_arr[row, col])
                soil_code = int(soil_arr[row, col])
                suit_code = int(suit_arr[row, col])
                score = float(score_arr[row, col])
                
                label, color, desc = suit_labels.get(suit_code, ("Tidak Diketahui", "#94a3b8", "-"))
                soil_name = soil_types.get(soil_code, "Tidak Terklasifikasi")
                dist_name = get_district_at(lat, lon)
                
                return {
                    "valid": True,
                    "lat": round(lat, 5),
                    "lon": round(lon, 5),
                    "kabupaten": dist_name,
                    "elevasi_mdpl": round(elev, 1),
                    "curah_hujan_mm": round(rain, 1),
                    "tekstur_tanah": soil_name,
                    "kelas_kode": suit_code,
                    "kelas_kesesuaian": label,
                    "warna_hex": color,
                    "skor_mce": round(score, 2),
                    "rekomendasi": desc
                }
            return {"valid": False, "msg": "Koordinat di luar cakupan peta Lampung."}

        raster_engine = query_pixel
    except Exception as e:
        print(f"Peringatan: Gagal menginisialisasi Raster Engine ({e})")
        sys.stdout.flush()


class WebGISRequestHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=DIRECTORY, **kwargs)

    def end_headers(self):
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Cache-Control', 'no-cache, no-store, must-revalidate')
        super().end_headers()

    def guess_type(self, path):
        if path.endswith('.geojson'):
            return 'application/geo+json'
        if path.endswith('.json'):
            return 'application/json'
        if path.endswith('.pdf'):
            return 'application/pdf'
        return super().guess_type(path)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        
        # Endpoint API: /api/identify?lat={lat}&lon={lon}
        if parsed.path == '/api/identify':
            params = urllib.parse.parse_qs(parsed.query)
            try:
                lat = float(params.get('lat', [0])[0])
                lon = float(params.get('lon', [0])[0])
                
                if not raster_engine:
                    # 503 -> browser otomatis memakai grid 1 km (dinamis.js)
                    self.send_response(503)
                    self.send_header('Content-Type', 'application/json; charset=utf-8')
                    self.end_headers()
                    self.wfile.write(json.dumps({"valid": False, "msg": "Raster engine (GDAL) tidak aktif"}).encode('utf-8'))
                    return
                res_data = raster_engine(lat, lon)
                
                self.send_response(200)
                self.send_header('Content-Type', 'application/json; charset=utf-8')
                self.end_headers()
                self.wfile.write(json.dumps(res_data).encode('utf-8'))
                return
            except Exception as e:
                self.send_response(500)
                self.send_header('Content-Type', 'application/json; charset=utf-8')
                self.end_headers()
                self.wfile.write(json.dumps({"valid": False, "error": str(e)}).encode('utf-8'))
                return

        # Default static file handler
        return super().do_GET()


print(f"Menyajikan direktori: {DIRECTORY}")
print(f"Server API aktif di http://localhost:{PORT}")
sys.stdout.flush()

socketserver.TCPServer.allow_reuse_address = True
with socketserver.TCPServer(("", PORT), WebGISRequestHandler) as httpd:
    print(f"WebGIS & API Point Identify siap melayani di http://localhost:{PORT}")
    sys.stdout.flush()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nServer dihentikan.")
