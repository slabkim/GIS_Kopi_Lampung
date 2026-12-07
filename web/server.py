import http.server
import socketserver
import os
import sys
import json
import math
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

# Deteksi driver MySQL (mendukung pymysql maupun mysql-connector-python)
MYSQL_DRIVER = None
try:
    import pymysql
    import pymysql.cursors
    MYSQL_DRIVER = "pymysql"
except ImportError:
    try:
        import mysql.connector as mysql_connector
        MYSQL_DRIVER = "mysql-connector"
    except ImportError:
        MYSQL_DRIVER = None

# Path relatif terhadap lokasi file ini (portabel untuk hosting di komputer mana pun)
DIRECTORY = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(DIRECTORY)
PROC_DIR = f"{BASE_DIR}/data_processed"
ADMIN_SHP = f"{BASE_DIR}/data_raw/admin/batas_kabupaten_lampung.shp"


def load_env_file(path):
    """Muat file .env sederhana tanpa ketergantungan library eksternal."""
    if not os.path.isfile(path):
        return
    try:
        with open(path, "r", encoding="utf-8") as f:
            for raw_line in f:
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, val = line.split("=", 1)
                key = key.strip()
                val = val.strip()
                if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
                    val = val[1:-1]
                if key and key not in os.environ:
                    os.environ[key] = val
    except OSError as e:
        print(f"Peringatan: gagal membaca file env {path}: {e}")


# Muat env lokal (.env / database/kopi-webgis.env) atau env VPS (/etc/kopi-webgis.env) bila tersedia
load_env_file(os.path.join(BASE_DIR, ".env"))
load_env_file(os.path.join(BASE_DIR, "database", "kopi-webgis.env"))
load_env_file(os.path.join(BASE_DIR, "database", ".env"))
load_env_file("/etc/kopi-webgis.env")

PORT = int(os.environ.get("PORT", 8085))
MYSQL_HOST = os.environ.get("MYSQL_HOST", "127.0.0.1")
MYSQL_PORT = int(os.environ.get("MYSQL_PORT", 3306))
MYSQL_DATABASE = os.environ.get("MYSQL_DATABASE", "kopi_lampung")
MYSQL_USER = os.environ.get("MYSQL_USER", "").strip()
MYSQL_PASSWORD = os.environ.get("MYSQL_PASSWORD", "")
MYSQL_UNIX_SOCKET = os.environ.get("MYSQL_UNIX_SOCKET", "").strip()
EXPECTED_KAB_COUNT = 15
MAX_BODY_BYTES = 256 * 1024

print("=" * 60)
print("MEMULAI SERVER WEBGIS INTERAKTIF (POINT IDENTIFY + API MYSQL)")
print("=" * 60)
sys.stdout.flush()


def is_mysql_configured():
    return bool(MYSQL_DRIVER and MYSQL_USER)


def get_db_connection():
    """Buka koneksi MySQL singkat per request agar aman dari timeout & multithreading."""
    if not MYSQL_DRIVER:
        raise RuntimeError("Driver Python MySQL belum terpasang (install python3-pymysql).")
    if not MYSQL_USER:
        raise RuntimeError("Konfigurasi MYSQL_USER belum diatur.")

    if MYSQL_DRIVER == "pymysql":
        kwargs = dict(
            user=MYSQL_USER,
            password=MYSQL_PASSWORD,
            database=MYSQL_DATABASE,
            charset="utf8mb4",
            connect_timeout=5,
            read_timeout=10,
            write_timeout=10,
            autocommit=False,
            cursorclass=pymysql.cursors.DictCursor,
        )
        if MYSQL_UNIX_SOCKET:
            kwargs["unix_socket"] = MYSQL_UNIX_SOCKET
        else:
            kwargs["host"] = MYSQL_HOST
            kwargs["port"] = MYSQL_PORT
        return pymysql.connect(**kwargs)

    # Fallback: mysql-connector-python
    kwargs = dict(
        user=MYSQL_USER,
        password=MYSQL_PASSWORD,
        database=MYSQL_DATABASE,
        charset="utf8mb4",
        connection_timeout=5,
        autocommit=False,
    )
    if MYSQL_UNIX_SOCKET:
        kwargs["unix_socket"] = MYSQL_UNIX_SOCKET
    else:
        kwargs["host"] = MYSQL_HOST
        kwargs["port"] = MYSQL_PORT
    return mysql_connector.connect(**kwargs)


def make_cursor(conn):
    if MYSQL_DRIVER == "mysql-connector":
        return conn.cursor(dictionary=True)
    return conn.cursor()


def test_mysql_connection():
    if not is_mysql_configured():
        return False, "MYSQL_USER belum diatur atau driver pymysql belum terpasang."
    conn = None
    try:
        conn = get_db_connection()
        cur = make_cursor(conn)
        cur.execute("SELECT 1 AS ok")
        cur.fetchone()
        cur.close()
        return True, f"Terhubung ke MySQL ({MYSQL_DATABASE}@{MYSQL_HOST}:{MYSQL_PORT})"
    except Exception as e:
        return False, str(e)
    finally:
        if conn:
            try:
                conn.close()
            except Exception:
                pass


def opt_float(val, lo=None, hi=None):
    if val is None or val == "":
        return None
    v = float(val)
    if not math.isfinite(v):
        raise ValueError("Nilai angka tidak valid.")
    if lo is not None and v < lo:
        raise ValueError(f"Nilai di bawah batas minimum ({lo}).")
    if hi is not None and v > hi:
        raise ValueError(f"Nilai melebihi batas maksimum ({hi}).")
    return v


def db_list_input_periods():
    conn = get_db_connection()
    try:
        cur = make_cursor(conn)
        cur.execute(
            """
            SELECT tahun, metode, sumber, persen_skenario, updated_at
            FROM periode_analisis
            WHERE tipe = 'input'
            ORDER BY tahun ASC
            """
        )
        period_rows = cur.fetchall()

        cur.execute(
            """
            SELECT c.tahun, c.kabupaten_id, c.curah_hujan_mm
            FROM curah_hujan_kabupaten c
            JOIN periode_analisis p ON p.tahun = c.tahun
            WHERE p.tipe = 'input'
            ORDER BY c.tahun ASC, c.kabupaten_id ASC
            """
        )
        rain_rows = cur.fetchall()
        cur.close()

        rain_by_year = {}
        for r in rain_rows:
            y = int(r["tahun"])
            rain_by_year.setdefault(y, {})[int(r["kabupaten_id"])] = float(r["curah_hujan_mm"])

        result = []
        for p in period_rows:
            y = int(p["tahun"])
            metode = p["metode"]
            item = {
                "year": y,
                "metode": metode,
                "sumber": p["sumber"],
                "updated_at": str(p["updated_at"]) if p.get("updated_at") is not None else None,
            }
            if metode == "skenario":
                item["pct"] = float(p["persen_skenario"]) if p["persen_skenario"] is not None else 0.0
            else:
                kmap = rain_by_year.get(y, {})
                item["kab"] = [round(kmap.get(i, 0.0), 2) for i in range(1, EXPECTED_KAB_COUNT + 1)]
            result.append(item)
        return result
    finally:
        conn.close()


def db_save_input_period(payload):
    if not isinstance(payload, dict):
        raise ValueError("Payload JSON harus berupa objek.")

    try:
        year = int(payload.get("year"))
    except (TypeError, ValueError):
        raise ValueError("Tahun harus berupa bilangan bulat.")
    if year < 1981 or year > 2100:
        raise ValueError("Tahun harus berada di antara 1981 dan 2100.")

    metode = str(payload.get("metode", "")).strip()
    if metode not in ("kabupaten", "skenario"):
        raise ValueError("Metode harus 'kabupaten' atau 'skenario'.")

    sumber = str(payload.get("sumber", "")).strip() or (
        "Skenario iklim" if metode == "skenario" else "Input pengguna"
    )
    sumber = sumber[:150]

    pct = None
    kab_vals = None
    if metode == "skenario":
        pct = opt_float(payload.get("pct"), lo=-90.0, hi=200.0)
        if pct is None:
            raise ValueError("Persentase skenario wajib diisi.")
    else:
        raw_kab = payload.get("kab")
        if not isinstance(raw_kab, list) or len(raw_kab) != EXPECTED_KAB_COUNT:
            raise ValueError(f"Data curah hujan kabupaten harus berisi tepat {EXPECTED_KAB_COUNT} nilai.")
        kab_vals = [opt_float(v, lo=0.0, hi=20000.0) for v in raw_kab]
        if any(v is None for v in kab_vals) or not any(v > 0 for v in kab_vals):
            raise ValueError("Nilai curah hujan kabupaten tidak valid.")

    prov = payload.get("prov") if isinstance(payload.get("prov"), dict) else {}
    kab_stats = payload.get("kab_stats") if isinstance(payload.get("kab_stats"), list) else []

    ch_prov = opt_float(prov.get("ch"), lo=0.0, hi=20000.0)
    s1_ha = opt_float(prov.get("s1"), lo=0.0)
    s1_pct = opt_float(prov.get("s1p"), lo=0.0, hi=100.0)
    s2_ha = opt_float(prov.get("s2"), lo=0.0)
    s2_pct = opt_float(prov.get("s2p"), lo=0.0, hi=100.0)
    s3_ha = opt_float(prov.get("s3"), lo=0.0)
    s3_pct = opt_float(prov.get("s3p"), lo=0.0, hi=100.0)
    n_ha = opt_float(prov.get("n"), lo=0.0)
    n_pct = opt_float(prov.get("np"), lo=0.0, hi=100.0)
    skor_rata = opt_float(prov.get("skor"), lo=0.0, hi=4.0)

    conn = get_db_connection()
    try:
        cur = make_cursor(conn)
        cur.execute("SELECT tipe FROM periode_analisis WHERE tahun = %s", (year,))
        existing = cur.fetchone()
        if existing and existing["tipe"] == "baseline":
            cur.close()
            raise PermissionError(f"Tahun {year} adalah data baseline CHIRPS dan tidak dapat ditimpa.")

        cur.execute(
            """
            INSERT INTO periode_analisis (
                tahun, tipe, metode, sumber, persen_skenario,
                ch_rata_provinsi_mm, s1_ha, s1_pct, s2_ha, s2_pct,
                s3_ha, s3_pct, n_ha, n_pct, skor_rata
            ) VALUES (
                %s, 'input', %s, %s, %s,
                %s, %s, %s, %s, %s,
                %s, %s, %s, %s, %s
            )
            ON DUPLICATE KEY UPDATE
                metode = VALUES(metode),
                sumber = VALUES(sumber),
                persen_skenario = VALUES(persen_skenario),
                ch_rata_provinsi_mm = VALUES(ch_rata_provinsi_mm),
                s1_ha = VALUES(s1_ha), s1_pct = VALUES(s1_pct),
                s2_ha = VALUES(s2_ha), s2_pct = VALUES(s2_pct),
                s3_ha = VALUES(s3_ha), s3_pct = VALUES(s3_pct),
                n_ha = VALUES(n_ha), n_pct = VALUES(n_pct),
                skor_rata = VALUES(skor_rata)
            """,
            (
                year, metode, sumber, pct,
                ch_prov, s1_ha, s1_pct, s2_ha, s2_pct,
                s3_ha, s3_pct, n_ha, n_pct, skor_rata,
            ),
        )

        # Simpan detail 15 kabupaten (baik untuk input CSV/manual maupun hasil skenario)
        detail_rows = []
        for idx in range(EXPECTED_KAB_COUNT):
            st = kab_stats[idx] if idx < len(kab_stats) and isinstance(kab_stats[idx], dict) else {}
            if kab_vals is not None:
                ch_val = round(kab_vals[idx], 2)
            else:
                ch_val = opt_float(st.get("ch"), lo=0.0, hi=20000.0)
                if ch_val is None:
                    continue
                ch_val = round(ch_val, 2)

            detail_rows.append((
                year,
                idx + 1,
                ch_val,
                opt_float(st.get("s1"), lo=0.0),
                opt_float(st.get("s1p"), lo=0.0, hi=100.0),
                opt_float(st.get("s2"), lo=0.0),
                opt_float(st.get("s2p"), lo=0.0, hi=100.0),
                opt_float(st.get("s3"), lo=0.0),
                opt_float(st.get("s3p"), lo=0.0, hi=100.0),
                opt_float(st.get("n"), lo=0.0),
                opt_float(st.get("np"), lo=0.0, hi=100.0),
                opt_float(st.get("skor"), lo=0.0, hi=4.0),
            ))

        if detail_rows:
            cur.executemany(
                """
                INSERT INTO curah_hujan_kabupaten (
                    tahun, kabupaten_id, curah_hujan_mm,
                    s1_ha, s1_pct, s2_ha, s2_pct,
                    s3_ha, s3_pct, n_ha, n_pct, skor_rata
                ) VALUES (
                    %s, %s, %s,
                    %s, %s, %s, %s,
                    %s, %s, %s, %s, %s
                )
                ON DUPLICATE KEY UPDATE
                    curah_hujan_mm = VALUES(curah_hujan_mm),
                    s1_ha = VALUES(s1_ha), s1_pct = VALUES(s1_pct),
                    s2_ha = VALUES(s2_ha), s2_pct = VALUES(s2_pct),
                    s3_ha = VALUES(s3_ha), s3_pct = VALUES(s3_pct),
                    n_ha = VALUES(n_ha), n_pct = VALUES(n_pct),
                    skor_rata = VALUES(skor_rata)
                """,
                detail_rows,
            )

        conn.commit()
        cur.close()
        return year
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def db_delete_input_period(year=None):
    conn = get_db_connection()
    try:
        cur = make_cursor(conn)
        if year is not None:
            cur.execute("SELECT tipe FROM periode_analisis WHERE tahun = %s", (year,))
            existing = cur.fetchone()
            if existing and existing["tipe"] == "baseline":
                cur.close()
                raise PermissionError(f"Tahun {year} adalah data baseline CHIRPS dan tidak dapat dihapus.")
            cur.execute("DELETE FROM periode_analisis WHERE tahun = %s AND tipe = 'input'", (year,))
        else:
            cur.execute("DELETE FROM periode_analisis WHERE tipe = 'input'")
        deleted = cur.rowcount
        conn.commit()
        cur.close()
        return deleted
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


# Cek status MySQL saat startup
mysql_ok, mysql_msg = test_mysql_connection()
if mysql_ok:
    print(f" -> MySQL siap: {mysql_msg}")
else:
    print(f" -> Info MySQL: {mysql_msg} (WebGIS tetap berjalan dengan fallback browser)")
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
            4: ("S1 - Sangat Sesuai", "#15803d", "Lahan sangat sesuai untuk robusta. Kondisi idealnya meliputi tanah lempung, ketinggian 300–800 mdpl, dan hujan 1.500–2.500 mm per tahun."),
            3: ("S2 - Cukup Sesuai", "#84cc16", "Lahan cukup sesuai untuk robusta. Pemupukan berimbang dan pohon naungan dapat membantu pertumbuhan tanaman."),
            2: ("S3 - Sesuai Marjinal", "#eab308", "Lahan memiliki kendala, misalnya dataran rendah atau tanah liat berat. Tambahkan bahan organik dan perbaiki aliran air serta udara di dalam tanah."),
            1: ("N - Tidak Sesuai", "#ef4444", "Kondisi lahan tidak sesuai untuk robusta, misalnya pada lereng curam di atas 1.200 mdpl atau daerah dengan hujan lebih dari 3.500 mm per tahun.")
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
                    return {"valid": False, "msg": "Titik ini berada di luar daratan Lampung. Pilih titik di darat."}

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
            return {"valid": False, "msg": "Titik ini di luar area peta. Pilih titik di Lampung."}

        raster_engine = query_pixel
    except Exception as e:
        print(f"Peringatan: Gagal menginisialisasi Raster Engine ({e})")
        sys.stdout.flush()


class WebGISRequestHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=DIRECTORY, **kwargs)

    def end_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
        super().end_headers()

    def send_json(self, status_code, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def guess_type(self, path):
        if path.endswith(".geojson"):
            return "application/geo+json"
        if path.endswith(".json"):
            return "application/json"
        if path.endswith(".pdf"):
            return "application/pdf"
        return super().guess_type(path)

    def do_OPTIONS(self):
        self.send_response(204)
        self.end_headers()

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)

        # Endpoint status server & koneksi MySQL: /api/health
        if parsed.path == "/api/health":
            db_ok, db_msg = test_mysql_connection()
            self.send_json(200, {
                "ok": True,
                "gdal_ready": bool(raster_engine),
                "mysql_driver": MYSQL_DRIVER,
                "mysql_configured": is_mysql_configured(),
                "mysql_connected": db_ok,
                "storage": "mysql" if db_ok else "browser",
                "detail": db_msg if not db_ok else "OK",
            })
            return

        # Endpoint daftar periode input tersimpan di MySQL: GET /api/periods
        if parsed.path in ("/api/periods", "/api/periods/"):
            if not is_mysql_configured():
                self.send_json(503, {
                    "ok": False,
                    "storage": "unavailable",
                    "msg": "Database MySQL belum dikonfigurasi di server.",
                })
                return
            try:
                periods = db_list_input_periods()
                self.send_json(200, {"ok": True, "storage": "mysql", "periods": periods})
            except Exception as e:
                self.send_json(503, {"ok": False, "storage": "error", "msg": f"Gagal membaca MySQL: {e}"})
            return

        # Endpoint API: /api/identify?lat={lat}&lon={lon}
        if parsed.path == "/api/identify":
            params = urllib.parse.parse_qs(parsed.query)
            try:
                lat = float(params.get("lat", [0])[0])
                lon = float(params.get("lon", [0])[0])

                if not raster_engine:
                    # 503 -> browser otomatis memakai grid 1 km (dinamis.js)
                    self.send_json(503, {"valid": False, "msg": "Data lahan per titik belum tersedia. Coba lagi nanti."})
                    return
                res_data = raster_engine(lat, lon)
                self.send_json(200, res_data)
                return
            except Exception as e:
                self.send_json(500, {"valid": False, "error": str(e)})
                return

        # Default static file handler
        return super().do_GET()

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path not in ("/api/periods", "/api/periods/"):
            self.send_json(404, {"ok": False, "msg": "Endpoint tidak ditemukan."})
            return

        if not is_mysql_configured():
            self.send_json(503, {"ok": False, "msg": "Database MySQL belum dikonfigurasi di server."})
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self.send_json(400, {"ok": False, "msg": "Header Content-Length tidak valid."})
            return
        if length <= 0 or length > MAX_BODY_BYTES:
            self.send_json(413 if length > MAX_BODY_BYTES else 400, {
                "ok": False,
                "msg": "Ukuran data permintaan tidak valid.",
            })
            return

        try:
            raw = self.rfile.read(length)
            payload = json.loads(raw.decode("utf-8"))
        except Exception:
            self.send_json(400, {"ok": False, "msg": "Format JSON tidak valid."})
            return

        try:
            year = db_save_input_period(payload)
            self.send_json(200, {"ok": True, "storage": "mysql", "year": year})
        except PermissionError as e:
            self.send_json(409, {"ok": False, "msg": str(e)})
        except ValueError as e:
            self.send_json(400, {"ok": False, "msg": str(e)})
        except Exception as e:
            self.send_json(500, {"ok": False, "msg": f"Gagal menyimpan ke MySQL: {e}"})

    def do_DELETE(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path.rstrip("/")

        if path != "/api/periods" and not path.startswith("/api/periods/"):
            self.send_json(404, {"ok": False, "msg": "Endpoint tidak ditemukan."})
            return

        if not is_mysql_configured():
            self.send_json(503, {"ok": False, "msg": "Database MySQL belum dikonfigurasi di server."})
            return

        year = None
        if path.startswith("/api/periods/"):
            year_str = path[len("/api/periods/"):]
            if not year_str.isdigit():
                self.send_json(400, {"ok": False, "msg": "Parameter tahun tidak valid."})
                return
            year = int(year_str)

        try:
            deleted = db_delete_input_period(year)
            self.send_json(200, {"ok": True, "storage": "mysql", "deleted": deleted, "year": year})
        except PermissionError as e:
            self.send_json(409, {"ok": False, "msg": str(e)})
        except Exception as e:
            self.send_json(500, {"ok": False, "msg": f"Gagal menghapus data di MySQL: {e}"})


print(f"Menyajikan direktori: {DIRECTORY}")
class WebGISServer(socketserver.ThreadingTCPServer):
    # Windows dapat membagi port antardua proses jika SO_REUSEADDR aktif.
    allow_reuse_address = os.name != "nt"
    daemon_threads = True

    def server_bind(self):
        if os.name == "nt":
            import socket
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


with WebGISServer(("", PORT), WebGISRequestHandler) as httpd:
    print(f"WebGIS & API siap melayani di http://127.0.0.1:{PORT}")
    sys.stdout.flush()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nServer dihentikan.")
