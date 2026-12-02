"""
DINAMIS 01 - Unduh CHIRPS v2.0 curah hujan TAHUNAN (mm/tahun) untuk Lampung.
Periode: 2018-2024 (2018-2023 = data baseline time-series WebGIS,
         2024 = disimpan sebagai "data periode baru" untuk demo input live).

Menggunakan local HTTP Range proxy agar GDAL/rasterio (/vsicurl/) hanya mengambil
byte range wilayah Lampung (hemat bandwidth ~99% vs unduh penuh 55 MB/tahun)
sambil tetap memakai verifikasi TLS standar Python/Windows.

Sumber: Climate Hazards Center UCSB, https://data.chc.ucsb.edu/products/CHIRPS/v2.0/global_annual/tifs/
Jalankan:  .venv\\Scripts\\python.exe scripts\\dinamis_01_download_chirps.py
"""
import os
import sys
import threading
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import rasterio
from rasterio.windows import from_bounds

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(BASE, "data_raw", "chirps")
os.makedirs(OUT_DIR, exist_ok=True)

YEARS = list(range(2018, 2025))
BBOX = (103.4, -6.3, 106.1, -3.6)
REMOTE_BASE = "https://data.chc.ucsb.edu/products/CHIRPS/v2.0/global_annual/tifs"


class RangeProxyHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, format, *args):
        pass

    def _forward(self, method):
        url = f"{REMOTE_BASE}{self.path}"
        headers = {}
        if "Range" in self.headers:
            headers["Range"] = self.headers["Range"]
        req = urllib.request.Request(url, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                body = b"" if method == "HEAD" else resp.read()
                self.send_response(resp.status)
                self.send_header("Content-Length", str(len(body) if method != "HEAD" else resp.headers.get("Content-Length", "0")))
                for k in ("Content-Range", "Accept-Ranges", "Content-Type"):
                    v = resp.headers.get(k)
                    if v:
                        self.send_header(k, v)
                self.end_headers()
                if method != "HEAD":
                    self.wfile.write(body)
        except urllib.error.HTTPError as e:
            print(f"  [proxy] {method} {self.path} -> HTTP {e.code}")
            self.send_response(e.code)
            self.send_header("Content-Length", "0")
            self.end_headers()
        except Exception as e:
            print(f"  [proxy] {method} {self.path} -> ERR {e}")
            self.send_response(502)
            self.send_header("Content-Length", "0")
            self.end_headers()

    def do_HEAD(self):
        self._forward("HEAD")

    def do_GET(self):
        self._forward("GET")


os.environ["NO_PROXY"] = "127.0.0.1,localhost"
os.environ["no_proxy"] = "127.0.0.1,localhost"

srv = ThreadingHTTPServer(("127.0.0.1", 0), RangeProxyHandler)
port = srv.server_address[1]
t = threading.Thread(target=srv.serve_forever, daemon=True)
t.start()

env = rasterio.Env(
    GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR",
    CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif",
    GDAL_HTTP_TIMEOUT="60",
    GDAL_HTTP_MAX_RETRY="3",
)

with env:
    for y in YEARS:
        out = os.path.join(OUT_DIR, f"chirps_{y}_lampung.tif")
        if os.path.exists(out) and os.path.getsize(out) > 5000:
            print(f"{y}: sudah ada ({os.path.getsize(out)} bytes), lewati")
            sys.stdout.flush()
            continue

        url = f"/vsicurl/http://127.0.0.1:{port}/chirps-v2.0.{y}.tif"
        print(f"{y}: mengambil potongan Lampung dari CHIRPS...")
        sys.stdout.flush()
        try:
            with rasterio.open(url) as src:
                win = from_bounds(*BBOX, transform=src.transform).round_offsets().round_lengths()
                arr = src.read(1, window=win)
                prof = src.profile.copy()
                prof.update(
                    driver="GTiff",
                    height=arr.shape[0],
                    width=arr.shape[1],
                    transform=src.window_transform(win),
                    compress="lzw",
                    tiled=False,
                )
                prof.pop("blockxsize", None)
                prof.pop("blockysize", None)
                with rasterio.open(out, "w", **prof) as dst:
                    dst.write(arr, 1)
            valid = arr[arr > 0]
            print(f"{y}: OK {arr.shape} | rata-rata {valid.mean():.0f} mm (min {valid.min():.0f}, max {valid.max():.0f})")
        except Exception as e:
            print(f"{y}: GAGAL -> {e}")
        sys.stdout.flush()

srv.shutdown()
print("Selesai.")
