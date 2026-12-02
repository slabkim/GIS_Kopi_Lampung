"""
DINAMIS 02 - Bangun grid analisis time-series untuk WebGIS (EPSG:4326, sel 0.01 deg ~ 1,1 km).

Input : data_processed/skor_elevasi.tif, skor_tekstur_tanah.tif, dem_utm48s_100m.tif, soil_utm48s_100m.tif
        data_raw/chirps/chirps_{tahun}_lampung.tif  (2018-2024)
        web/data/lampung_kabupaten_rekap.geojson
Output: web/data/dinamis/grid_kopi.json             -> dipakai app.js (dihitung ulang di browser)
        web/data/dinamis/contoh_input_2024.csv      -> data periode baru utk demo input live
        data_processed/tren_kesesuaian_tahunan.csv  -> tabel tren (laporan)
        data_processed/tren_hujan_kabupaten.csv     -> rata-rata CH per kabupaten per tahun

Metode (sama persis dengan run_suitability_analysis.py & app.js):
  skor_total = 0.35*skor_elevasi + 0.35*skor_curah_hujan + 0.30*skor_tekstur
  S1 >= 3.25 | S2 2.50-3.25 | S3 1.75-2.50 | N < 1.75
Elevasi & tekstur tanah statis; curah hujan berubah tiap tahun (CHIRPS).
"""
import os, json, base64, csv
import numpy as np
import rasterio
from rasterio.warp import reproject, Resampling
from rasterio.features import rasterize
from rasterio.transform import from_origin

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(BASE, *a)
OUT_DIR = P("web", "data", "dinamis"); os.makedirs(OUT_DIR, exist_ok=True)

BASE_YEARS = list(range(2018, 2024))   # time-series baseline (6 periode)
DEMO_YEAR = 2024                       # periode baru utk demo input
CELL = 0.01

# ---------- 1. Grid & kabupaten ----------
kab = json.load(open(P("web", "data", "lampung_kabupaten_rekap.geojson"), encoding="utf-8"))
names = [f["properties"]["KAB_KOTA"] for f in kab["features"]]

def walk(c):
    if isinstance(c[0], (int, float)):
        yield c
    else:
        for x in c:
            yield from walk(x)
xs, ys = [], []
for f in kab["features"]:
    for pt in walk(f["geometry"]["coordinates"]):
        xs.append(pt[0]); ys.append(pt[1])
minx = np.floor(min(xs) / CELL) * CELL - CELL
maxx = np.ceil(max(xs) / CELL) * CELL + CELL
miny = np.floor(min(ys) / CELL) * CELL - CELL
maxy = np.ceil(max(ys) / CELL) * CELL + CELL
W = int(round((maxx - minx) / CELL)); H = int(round((maxy - miny) / CELL))
T = from_origin(minx, maxy, CELL, CELL)
print(f"Grid {W} x {H} sel, bounds {minx:.2f},{miny:.2f},{maxx:.2f},{maxy:.2f}")

def strip_z(c):
    if isinstance(c[0], (int, float)):
        return c[:2]
    return [strip_z(x) for x in c]
shapes = [({"type": f["geometry"]["type"], "coordinates": strip_z(f["geometry"]["coordinates"])}, i + 1)
          for i, f in enumerate(kab["features"])]
kab_idx = rasterize(shapes, out_shape=(H, W), transform=T, fill=0, dtype="uint8")

def warp(path, resampling, dtype="float32"):
    with rasterio.open(path) as src:
        dst = np.full((H, W), np.nan, dtype="float32")
        reproject(rasterio.band(src, 1), dst, src_transform=src.transform, src_crs=src.crs,
                  src_nodata=src.nodata if src.nodata is not None else -9999,
                  dst_transform=T, dst_crs="EPSG:4326", dst_nodata=np.nan, resampling=resampling)
    return dst

def fill_nan(a, iters=6):
    """Isi sel kosong di tepi pantai dengan rata-rata tetangga (CHIRPS tidak ada di laut)."""
    a = a.copy()
    for _ in range(iters):
        m = np.isnan(a)
        if not m.any():
            break
        pad = np.pad(a, 1, constant_values=np.nan)
        stack = np.stack([pad[i:i + H, j:j + W] for i in range(3) for j in range(3)])
        with np.errstate(all="ignore"):
            mean = np.nanmean(stack, axis=0)
        a[m] = mean[m]
    return a

sdem = warp(P("data_processed", "skor_elevasi.tif"), Resampling.mode)
ssoil = warp(P("data_processed", "skor_tekstur_tanah.tif"), Resampling.mode)
elev = warp(P("data_processed", "dem_utm48s_100m.tif"), Resampling.average)
soil = warp(P("data_processed", "soil_utm48s_100m.tif"), Resampling.mode)
sdem, ssoil, elev, soil = [fill_nan(a, 3) for a in (sdem, ssoil, elev, soil)]

rain = {}
for y in BASE_YEARS + [DEMO_YEAR]:
    f = P("data_raw", "chirps", f"chirps_{y}_lampung.tif")
    if not os.path.exists(f):
        print(f"!! CHIRPS {y} tidak ada, dilewati"); continue
    r = warp(f, Resampling.bilinear)
    r[r <= 0] = np.nan
    rain[y] = fill_nan(r)

valid = (kab_idx > 0) & ~np.isnan(sdem) & ~np.isnan(ssoil) & (sdem > 0) & (ssoil > 0)
for y, r in rain.items():
    valid &= ~np.isnan(r)
kab_idx[~valid] = 0
print(f"Sel valid: {valid.sum()}")

# luas sel (ha) per baris (berdasarkan lintang)
lat_c = maxy - (np.arange(H) + 0.5) * CELL
row_ha = (CELL * 111.32) * (CELL * 111.32 * np.cos(np.radians(lat_c))) * 100.0

# ---------- 2. Fungsi skor (identik dengan app.js) ----------
def skor_hujan(r):
    s = np.ones_like(r, dtype=np.int8)
    s[((r >= 1000) & (r < 1250)) | ((r > 3000) & (r <= 3500))] = 2
    s[((r >= 1250) & (r < 1500)) | ((r > 2500) & (r <= 3000))] = 3
    s[(r >= 1500) & (r <= 2500)] = 4
    return s

def kelas(score):
    k = np.ones_like(score, dtype=np.int8)
    k[score >= 1.75] = 2; k[score >= 2.50] = 3; k[score >= 3.25] = 4
    return k

area = np.repeat(row_ha[:, None], W, axis=1)
rows_tren, rows_hujan = [], []
for y in sorted(rain):
    r = rain[y]
    sc = 0.35 * sdem + 0.35 * skor_hujan(r) + 0.30 * ssoil
    kl = kelas(sc)
    tot = area[valid].sum()
    row = {"tahun": y, "status": "baseline" if y in BASE_YEARS else "periode_baru_demo",
           "ch_rata_mm": round(float(r[valid].mean()), 1)}
    for code, lab in [(4, "s1"), (3, "s2"), (2, "s3"), (1, "n")]:
        ha = area[valid & (kl == code)].sum()
        row[f"{lab}_ha"] = round(float(ha)); row[f"{lab}_pct"] = round(float(ha / tot * 100), 2)
    row["skor_rata"] = round(float(sc[valid].mean()), 3)
    rows_tren.append(row)
    for i, n in enumerate(names):
        m = kab_idx == i + 1
        rows_hujan.append({"tahun": y, "kabupaten": n, "ch_rata_mm": round(float(r[m].mean()), 1)})
    print(f"{y}: CH {row['ch_rata_mm']} mm | S1 {row['s1_pct']}% S2 {row['s2_pct']}% S3 {row['s3_pct']}% N {row['n_pct']}%")

with open(P("data_processed", "tren_kesesuaian_tahunan.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows_tren[0].keys())); w.writeheader(); w.writerows(rows_tren)
with open(P("data_processed", "tren_hujan_kabupaten.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=["tahun", "kabupaten", "ch_rata_mm"]); w.writeheader(); w.writerows(rows_hujan)

# contoh file input periode baru (data riil CHIRPS 2024, rata-rata per kabupaten)
if DEMO_YEAR in rain:
    with open(os.path.join(OUT_DIR, f"contoh_input_{DEMO_YEAR}.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["kabupaten", "curah_hujan_mm"])
        for rr in rows_hujan:
            if rr["tahun"] == DEMO_YEAR:
                w.writerow([rr["kabupaten"], rr["ch_rata_mm"]])

# ---------- 3. Ekspor JSON untuk WebGIS ----------
def b64(a, dtype):
    return base64.b64encode(np.ascontiguousarray(a.astype(dtype)).tobytes()).decode("ascii")

def clean(a, nod=0):
    a = np.where(valid, np.nan_to_num(a, nan=nod), nod)
    return np.round(a)

out = {
    "info": {
        "judul": "Grid time-series kesesuaian lahan Kopi Robusta Lampung",
        "crs": "EPSG:4326", "cell_deg": CELL,
        "sumber_hujan": "CHIRPS v2.0 annual (CHC-UCSB), mm/tahun",
        "sumber_elevasi": "Copernicus DEM GLO-30", "sumber_tanah": "ISRIC SoilGrids 2.0 (USDA texture)",
        "bobot": {"elevasi": 0.35, "hujan": 0.35, "tanah": 0.30},
    },
    "bounds": [float(minx), float(miny), float(maxx), float(maxy)],
    "width": W, "height": H,
    "kab_names": names,
    "row_ha": [round(float(v), 3) for v in row_ha],
    "years": [y for y in BASE_YEARS if y in rain],
    "layers": {
        "kab": b64(kab_idx, "<u1"),
        "sdem": b64(clean(sdem), "<u1"),
        "ssoil": b64(clean(ssoil), "<u1"),
        "soil": b64(clean(soil), "<u1"),
        "elev": b64(clean(elev), "<i2"),
    },
    "rain": {str(y): b64(clean(rain[y]), "<u2") for y in BASE_YEARS if y in rain},
}
with open(os.path.join(OUT_DIR, "grid_kopi.json"), "w") as f:
    json.dump(out, f, separators=(",", ":"))
print("Selesai ->", os.path.join(OUT_DIR, "grid_kopi.json"),
      f"{os.path.getsize(os.path.join(OUT_DIR, 'grid_kopi.json')) / 1e6:.2f} MB")
