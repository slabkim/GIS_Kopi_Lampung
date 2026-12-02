import sys
import os
import math
from PIL import Image, ImageDraw, ImageFont

from qgis.core import (
    QgsApplication,
    QgsProject,
    QgsRasterLayer,
    QgsVectorLayer,
    QgsPalettedRasterRenderer,
    QgsPalLayerSettings,
    QgsVectorLayerSimpleLabeling,
    QgsTextFormat,
    QgsTextBufferSettings,
    QgsSingleSymbolRenderer,
    QgsFillSymbol,
    QgsMarkerSymbol,
    QgsLineSymbol,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsRectangle,
    QgsMapSettings,
    QgsMapRendererSequentialJob
)
from qgis.PyQt.QtCore import Qt, QSize
from qgis.PyQt.QtGui import QColor, QFont

print("=" * 65)
print("PEMBARUAN & PENYEMPURNAAN KARTOGRAFI PETA KESESUAIAN KOPI LAMPUNG")
print("=" * 65)
sys.stdout.flush()

# Inisialisasi Mesin QGIS
QgsApplication.setPrefixPath("C:/PROGRA~1/QGIS42~1.2/apps/qgis", True)
qgs = QgsApplication([], False)
qgs.initQgis()

base_dir = "C:/Users/SIAK/GIS_Kopi_Lampung"
data_raw = f"{base_dir}/data_raw"
proc_dir = f"{base_dir}/data_processed"

project = QgsProject.instance()
project.clear()
project.setTitle("Kesesuaian Lahan Kopi Robusta & Layer Dasar Provinsi Lampung")

crs_utm = QgsCoordinateReferenceSystem("EPSG:32748")
crs_geo = QgsCoordinateReferenceSystem("EPSG:4326")
project.setCrs(crs_utm)

# -------------------------------------------------------------
# 1. PETA DASAR (OPENSTREETMAP XYZ)
# -------------------------------------------------------------
print("1. Menyiapkan Basemap OpenStreetMap...")
osm_url = "type=xyz&url=https://tile.openstreetmap.org/{z}/{x}/{y}.png&zmax=19&zmin=0"
osm_layer = QgsRasterLayer(osm_url, "Peta Dasar (OpenStreetMap)", "wms")
project.addMapLayer(osm_layer, False)

# -------------------------------------------------------------
# 2. RASTER DATA DASAR (DEM, SOIL, CHIRPS)
# -------------------------------------------------------------
print("2. Menyiapkan Raster Dasar (DEM, Tanah, Hujan)...")
dem_layer = QgsRasterLayer(f"{proc_dir}/dem_utm48s_100m.tif", "Elevasi Topografi (DEM 100m)")
project.addMapLayer(dem_layer, False)

soil_layer = QgsRasterLayer(f"{proc_dir}/soil_utm48s_100m.tif", "Tekstur Tanah (SoilGrids 0-30cm)")
project.addMapLayer(soil_layer, False)

chirps_layer = QgsRasterLayer(f"{proc_dir}/chirps_utm48s_100m.tif", "Curah Hujan Kontinu (CHIRPS)")
project.addMapLayer(chirps_layer, False)

# -------------------------------------------------------------
# 3. RASTER KESESUAIAN LAHAN (MCE)
# -------------------------------------------------------------
print("3. Menyiapkan & Menata Gaya Raster Kesesuaian Lahan (MCE)...")
suit_path = f"{proc_dir}/kesesuaian_kopi_weighted_overlay.tif"
suit_layer = QgsRasterLayer(suit_path, "Kesesuaian Lahan Kopi Robusta (MCE)")

classes = [
    QgsPalettedRasterRenderer.Class(1, QColor("#ef4444"), "N - Tidak Sesuai"),
    QgsPalettedRasterRenderer.Class(2, QColor("#eab308"), "S3 - Sesuai Marjinal"),
    QgsPalettedRasterRenderer.Class(3, QColor("#84cc16"), "S2 - Cukup Sesuai"),
    QgsPalettedRasterRenderer.Class(4, QColor("#15803d"), "S1 - Sangat Sesuai")
]
renderer_mce = QgsPalettedRasterRenderer(suit_layer.dataProvider(), 1, classes)
suit_layer.setRenderer(renderer_mce)
suit_layer.setOpacity(0.82)
project.addMapLayer(suit_layer, False)

# -------------------------------------------------------------
# 4. LAYER CURAH HUJAN (ISOHYET & STASIUN BMKG)
# -------------------------------------------------------------
print("4. Menyiapkan Garis Isohyet & Stasiun Hujan BMKG...")

# A. Zona Poligon Curah Hujan
zona_ch_layer = QgsVectorLayer(f"{data_raw}/curah_hujan/zona_curah_hujan_lampung.shp", "Zona Agroklimat Curah Hujan (Poligon)", "ogr")
project.addMapLayer(zona_ch_layer, False)

# B. Garis Kontur Isohyet
isohyet_layer = QgsVectorLayer(f"{data_raw}/curah_hujan/isohyet_garis_lampung.shp", "Garis Isohyet Curah Hujan (Interval 250 mm)", "ogr")
isohyet_sym = QgsLineSymbol.createSimple({
    'color': '#0284c7',
    'width': '0.35',
    'line_style': 'dash'
})
isohyet_layer.setRenderer(QgsSingleSymbolRenderer(isohyet_sym))

pal_iso = QgsPalLayerSettings()
pal_iso.fieldName = "concat(CH_MM, ' mm')"
pal_iso.isExpression = True
tf_iso = QgsTextFormat()
tf_iso.setFont(QFont("Arial", 7))
tf_iso.setColor(QColor("#0369a1"))
buf_iso = QgsTextBufferSettings()
buf_iso.setEnabled(True)
buf_iso.setSize(0.8)
buf_iso.setColor(QColor("#ffffff"))
tf_iso.setBuffer(buf_iso)
pal_iso.setFormat(tf_iso)
isohyet_layer.setLabeling(QgsVectorLayerSimpleLabeling(pal_iso))
isohyet_layer.setLabelsEnabled(True)
project.addMapLayer(isohyet_layer, False)

# C. Titik Stasiun BMKG
stasiun_layer = QgsVectorLayer(f"{data_raw}/curah_hujan/stasiun_pos_hujan_lampung.shp", "Stasiun & Pos Hujan BMKG", "ogr")
st_sym = QgsMarkerSymbol.createSimple({
    'name': 'circle',
    'color': '#0284c7',
    'outline_color': '#ffffff',
    'outline_width': '0.5',
    'size': '2.3'
})
stasiun_layer.setRenderer(QgsSingleSymbolRenderer(st_sym))
project.addMapLayer(stasiun_layer, False)

# -------------------------------------------------------------
# 5. LAYER KETINGGIAN TITIK (RBI 25K & PUNCAK GUNUNG)
# -------------------------------------------------------------
print("5. Menyiapkan Titik Ketinggian RBI 25K & Puncak Gunung (Bebas Tabrakan Teks)...")

# A. Titik Ketinggian RBI 1:25.000 BIG (16.849 Titik)
tt_layer = QgsVectorLayer(f"{data_raw}/ketinggian/titik_tinggi_lampung_rbi25k.shp", "Titik Tinggi Lapangan RBI 1:25.000 (BIG)", "ogr")
tt_sym = QgsMarkerSymbol.createSimple({
    'name': 'cross',
    'color': '#475569',
    'size': '1.0',
    'outline_width': '0.2'
})
tt_layer.setRenderer(QgsSingleSymbolRenderer(tt_sym))
project.addMapLayer(tt_layer, False)

# B. Titik Puncak Gunung Utama (Anti-Collision Labeling)
gunung_layer = QgsVectorLayer(f"{data_raw}/ketinggian/titik_puncak_gunung_lampung.shp", "Titik Puncak Gunung Utama Lampung", "ogr")

g_sym = QgsMarkerSymbol.createSimple({
    'name': 'triangle',
    'color': '#dc2626',
    'outline_color': '#ffffff',
    'outline_width': '0.6',
    'size': '3.4'
})
gunung_layer.setRenderer(QgsSingleSymbolRenderer(g_sym))

# Penataan Label Puncak Gunung yang Kompak & Bebas Tabrakan
pal_g = QgsPalLayerSettings()
pal_g.isExpression = True
# Format ringkas 1 baris: "Gn. Pesagi (2262m)"
pal_g.fieldName = "replace(\"NAMA_GUNUN\", 'Gunung ', 'Gn. ') || ' (' || \"ELEVASI_M\" || 'm)'"
pal_g.placement = QgsPalLayerSettings.Placement.OrderedPositionsAroundPoint
pal_g.priority = 10  # Prioritas tertinggi agar tidak tertutup layer lain
pal_g.displayAll = False  # Aktifkan algoritma anti-tabrakan otomatis QGIS

tf_g = QgsTextFormat()
font_g = QFont("Arial", 7)
font_g.setBold(True)
tf_g.setFont(font_g)
tf_g.setColor(QColor("#7f1d1d"))

buf_g = QgsTextBufferSettings()
buf_g.setEnabled(True)
buf_g.setSize(1.1)
buf_g.setColor(QColor("#ffffff"))
tf_g.setBuffer(buf_g)
pal_g.setFormat(tf_g)

gunung_layer.setLabeling(QgsVectorLayerSimpleLabeling(pal_g))
gunung_layer.setLabelsEnabled(True)
project.addMapLayer(gunung_layer, False)

# -------------------------------------------------------------
# 6. BATAS ADMINISTRASI RESMI BIG
# -------------------------------------------------------------
print("6. Menyiapkan Batas Wilayah Provinsi & 15 Kabupaten/Kota BIG...")

# A. Batas Provinsi
prov_layer = QgsVectorLayer(f"{data_raw}/admin/batas_provinsi_lampung.shp", "Batas Wilayah Provinsi Lampung (BIG)", "ogr")
prov_sym = QgsFillSymbol.createSimple({
    'color': '0,0,0,0',
    'outline_color': '#1e293b',
    'outline_width': '0.9',
    'outline_style': 'solid'
})
prov_layer.setRenderer(QgsSingleSymbolRenderer(prov_sym))
project.addMapLayer(prov_layer, False)

# B. Batas 15 Kabupaten/Kota
kab_layer = QgsVectorLayer(f"{data_raw}/admin/batas_kabupaten_lampung.shp", "Batas Administrasi 15 Kabupaten/Kota (BIG)", "ogr")
kab_sym = QgsFillSymbol.createSimple({
    'color': '0,0,0,0',
    'outline_color': '#0f172a',
    'outline_width': '0.55',
    'outline_style': 'solid'
})
kab_layer.setRenderer(QgsSingleSymbolRenderer(kab_sym))

# Label Toponimi Kabupaten
pal_kab = QgsPalLayerSettings()
pal_kab.isExpression = True
pal_kab.fieldName = "upper(replace(replace(\"KAB_KOTA\", 'Kabupaten ', ''), 'Kota ', ''))"
pal_kab.priority = 4  # Prioritas lebih rendah agar memberi ruang untuk label puncak gunung
pal_kab.placement = QgsPalLayerSettings.Placement.AroundPoint

tf_kab = QgsTextFormat()
font_kab = QFont("Arial", 8)
font_kab.setBold(True)
tf_kab.setFont(font_kab)
tf_kab.setColor(QColor("#0f172a"))
buf_kab = QgsTextBufferSettings()
buf_kab.setEnabled(True)
buf_kab.setSize(1.2)
buf_kab.setColor(QColor("#ffffff"))
tf_kab.setBuffer(buf_kab)
pal_kab.setFormat(tf_kab)
pal_kab.displayAll = True
kab_layer.setLabeling(QgsVectorLayerSimpleLabeling(pal_kab))
kab_layer.setLabelsEnabled(True)
project.addMapLayer(kab_layer, False)

# -------------------------------------------------------------
# 7. MENYUSUN LAYER TREE QGIS (GRUP & VISIBILITAS)
# -------------------------------------------------------------
print("7. Menyusun Pohon Layer (Layer Tree) QGIS...")
root = project.layerTreeRoot()
root.clear()

grp_admin = root.addGroup("1. Batas Wilayah Administrasi (BIG)")
grp_admin.addLayer(kab_layer)
grp_admin.addLayer(prov_layer)

grp_elev = root.addGroup("2. Hipsografi & Ketinggian Titik (BIG RBI)")
grp_elev.addLayer(gunung_layer)
grp_elev.addLayer(tt_layer)
grp_elev.addLayer(dem_layer)

grp_rain = root.addGroup("3. Curah Hujan & Agroklimat (BMKG & CHIRPS)")
grp_rain.addLayer(stasiun_layer)
grp_rain.addLayer(isohyet_layer)
grp_rain.addLayer(zona_ch_layer)
grp_rain.addLayer(chirps_layer)

grp_suit = root.addGroup("4. Hasil Evaluasi Kesesuaian Lahan (MCE)")
grp_suit.addLayer(suit_layer)

grp_base = root.addGroup("5. Data Tanah & Peta Dasar")
grp_base.addLayer(soil_layer)
grp_base.addLayer(osm_layer)

visible_default = [
    kab_layer.name(),
    prov_layer.name(),
    gunung_layer.name(),
    stasiun_layer.name(),
    suit_layer.name(),
    osm_layer.name()
]

def apply_visibility(tree_node):
    for child in tree_node.children():
        if hasattr(child, 'children') and child.children():
            apply_visibility(child)
        else:
            if child.name() in visible_default:
                child.setItemVisibilityChecked(True)
            else:
                child.setItemVisibilityChecked(False)

apply_visibility(root)

project_file = f"{base_dir}/Kesesuaian_Kopi_Robusta_Lampung.qgz"
project.write(project_file)
print(f" -> Proyek QGIS tersimpan: {project_file}")
sys.stdout.flush()

# -------------------------------------------------------------
# 8. MERENDER KANVAS PETA UTAMA (300 DPI)
# -------------------------------------------------------------
print("\n8. Merender Kanvas Peta Utama (Resolusi Tinggi 300 DPI)...")

map_settings = QgsMapSettings()
active_render_layers = [
    kab_layer,
    prov_layer,
    gunung_layer,
    stasiun_layer,
    isohyet_layer,
    suit_layer,
    osm_layer
]
map_settings.setLayers(active_render_layers)
map_settings.setDestinationCrs(crs_utm)

xform_kab = QgsCoordinateTransform(kab_layer.crs(), crs_utm, project)
ext_utm = xform_kab.transformBoundingBox(kab_layer.extent())
ext_utm.grow(ext_utm.width() * 0.10)
map_settings.setExtent(ext_utm)
map_settings.setOutputSize(QSize(2800, 2400))
map_settings.setOutputDpi(300)
map_settings.setBackgroundColor(QColor("#e0f2fe"))

canvas_img_path = f"{proc_dir}/rendered_main_map_refined.png"
job = QgsMapRendererSequentialJob(map_settings)
job.start()
job.waitForFinished()
job.renderedImage().save(canvas_img_path, "PNG")
print(f" -> Kanvas peta utama selesai dirender: {canvas_img_path}")
sys.stdout.flush()

# -------------------------------------------------------------
# 9. MERENDER PETA INSET REGIONAL (SUMATERA & JAWA BARAT)
# -------------------------------------------------------------
print("\n9. Merender Peta Inset Regional (Posisi Lampung di Indonesia)...")

prov_inset_layer = QgsVectorLayer(f"{data_raw}/admin/batas_provinsi_lampung.shp", "Provinsi Lampung Inset", "ogr")
fill_inset = QgsFillSymbol.createSimple({
    'color': '239,68,68,180',  # merah koral kontras
    'outline_color': '#991b1b',
    'outline_width': '1.2'
})
prov_inset_layer.setRenderer(QgsSingleSymbolRenderer(fill_inset))

inset_settings = QgsMapSettings()
inset_settings.setLayers([prov_inset_layer, osm_layer])
inset_settings.setDestinationCrs(crs_geo)
# Cakupan Inset: Sumatera Bagian Selatan & Jawa Bagian Barat
inset_settings.setExtent(QgsRectangle(101.2, -7.6, 107.8, -2.2))
inset_settings.setOutputSize(QSize(700, 520))
inset_settings.setOutputDpi(200)
inset_settings.setBackgroundColor(QColor("#dbeafe"))

inset_img_path = f"{proc_dir}/rendered_inset_map.png"
job_inset = QgsMapRendererSequentialJob(inset_settings)
job_inset.start()
job_inset.waitForFinished()
job_inset.renderedImage().save(inset_img_path, "PNG")
print(f" -> Kanvas peta inset selesai dirender: {inset_img_path}")
sys.stdout.flush()

# -------------------------------------------------------------
# 10. MENYUSUN LEMBAR LAYOUT CETAK KARTOGRAFI A4 (LANDSCAPE)
# -------------------------------------------------------------
print("\n10. Menyusun Layout Kartografi Peta Cetak A4 Lengkap...")

page_w, page_h = 3508, 2480  # A4 300 DPI
sheet = Image.new("RGB", (page_w, page_h), color="#ffffff")
draw = ImageDraw.Draw(sheet)

# Garis Tepi Ganda Luar (Neatline)
draw.rectangle([40, 40, page_w - 40, page_h - 40], outline="#0f172a", width=6)
draw.rectangle([50, 50, page_w - 50, page_h - 50], outline="#0f172a", width=2)

# Frame Peta Utama
map_x = 60
map_y = 60
map_w = 2520
map_h = page_h - 120

main_map_img = Image.open(canvas_img_path)
main_map_resized = main_map_img.resize((map_w, map_h), Image.Resampling.LANCZOS)
sheet.paste(main_map_resized, (map_x, map_y))
draw.rectangle([map_x, map_y, map_x + map_w, map_y + map_h], outline="#0f172a", width=4)

# -------------------------------------------------------------
# 11. MENAMBAHKAN GRATICULE / GRID KOORDINAT & TICK MARKS
# -------------------------------------------------------------
print("11. Menambahkan Grid Koordinat Kartografis & Label Bujur/Lintang...")

xform_geo_to_utm = QgsCoordinateTransform(crs_geo, crs_utm, project)

def geo_to_pixel(lon, lat):
    pt = xform_geo_to_utm.transform(lon, lat)
    fx = (pt.x() - ext_utm.xMinimum()) / ext_utm.width()
    fy = (ext_utm.yMaximum() - pt.y()) / ext_utm.height()
    return map_x + fx * map_w, map_y + fy * map_h

# Load fonts
try:
    font_title = ImageFont.truetype("arialbd.ttf", 36)
    font_sub = ImageFont.truetype("arial.ttf", 23)
    font_sec = ImageFont.truetype("arialbd.ttf", 26)
    font_body = ImageFont.truetype("arial.ttf", 20)
    font_bold = ImageFont.truetype("arialbd.ttf", 20)
    font_small = ImageFont.truetype("arial.ttf", 17)
    font_coord = ImageFont.truetype("arialbd.ttf", 16)
except Exception:
    font_title = ImageFont.load_default()
    font_sub = font_title
    font_sec = font_title
    font_body = font_title
    font_bold = font_title
    font_small = font_title
    font_coord = font_title

# Garis Grid Halus & Tick Marks Bujur (Meridians)
grid_lons = [
    (104.0, "104° 00' BT"),
    (104.5, "104° 30' BT"),
    (105.0, "105° 00' BT"),
    (105.5, "105° 30' BT"),
    (106.0, "106° 00' BT")
]

for lon_val, lon_label in grid_lons:
    px, _ = geo_to_pixel(lon_val, -5.0)
    if map_x < px < map_x + map_w:
        # Garis grid putus tipis di dalam peta
        draw.line([px, map_y, px, map_y + map_h], fill="#94a3b844", width=1)
        # Tick mark atas & bawah
        draw.line([px, map_y, px, map_y + 14], fill="#0f172a", width=3)
        draw.line([px, map_y + map_h - 14, px, map_y + map_h], fill="#0f172a", width=3)
        # Label koordinat bawah frame
        draw.rectangle([px - 45, map_y + map_h + 3, px + 45, map_y + map_h + 24], fill="#ffffff")
        draw.text((px, map_y + map_h + 12), lon_label, fill="#0f172a", font=font_coord, anchor="mm")
        # Label koordinat atas frame
        draw.rectangle([px - 45, map_y - 25, px + 45, map_y - 4], fill="#ffffff")
        draw.text((px, map_y - 14), lon_label, fill="#0f172a", font=font_coord, anchor="mm")

# Garis Grid Halus & Tick Marks Lintang (Parallels)
grid_lats = [
    (-4.0, "4° 00' LS"),
    (-4.5, "4° 30' LS"),
    (-5.0, "5° 00' LS"),
    (-5.5, "5° 30' LS"),
    (-6.0, "6° 00' LS")
]

for lat_val, lat_label in grid_lats:
    _, py = geo_to_pixel(105.0, lat_val)
    if map_y < py < map_y + map_h:
        # Garis grid horizontal halus
        draw.line([map_x, py, map_x + map_w, py], fill="#94a3b844", width=1)
        # Tick mark kiri & kanan
        draw.line([map_x, py, map_x + 14, py], fill="#0f172a", width=3)
        draw.line([map_x + map_w - 14, py, map_x + map_w, py], fill="#0f172a", width=3)
        # Label koordinat kiri frame
        draw.rectangle([map_x - 56, py - 12, map_x - 3, py + 12], fill="#ffffff")
        draw.text((map_x - 8, py), lat_label, fill="#0f172a", font=font_coord, anchor="rm")

# -------------------------------------------------------------
# 12. MENEMPELKAN PETA INSET PADA SUDUT KIRI ATAS
# -------------------------------------------------------------
print("12. Menempelkan Frame Peta Inset Regional...")

inset_x = map_x + 35
inset_y = map_y + 35
inset_w = 580
inset_h = 420

inset_img = Image.open(inset_img_path)
inset_resized = inset_img.resize((inset_w, inset_h - 45), Image.Resampling.LANCZOS)

# Background & Header Inset
draw.rectangle([inset_x, inset_y, inset_x + inset_w, inset_y + inset_h], fill="#ffffff", outline="#0f172a", width=3)
draw.rectangle([inset_x, inset_y, inset_x + inset_w, inset_y + 40], fill="#0f172a")
draw.text((inset_x + inset_w // 2, inset_y + 20), "PETA INSET: REGIONAL SUMATERA & JAWA", fill="#ffffff", font=font_bold, anchor="mm")

# Paste gambar peta inset
sheet.paste(inset_resized, (inset_x, inset_y + 40))
draw.rectangle([inset_x, inset_y + 40, inset_x + inset_w, inset_y + inset_h], outline="#0f172a", width=2)

# Label Petunjuk Inset
draw.rectangle([inset_x + 15, inset_y + inset_h - 38, inset_x + inset_w - 15, inset_y + inset_h - 10], fill="#ffffffdd", outline="#cbd5e1")
draw.text((inset_x + inset_w // 2, inset_y + inset_h - 24), "■ Provinsi Lampung disorot warna merah | Skala 1 : 8.500.000", fill="#991b1b", font=font_small, anchor="mm")

# -------------------------------------------------------------
# 13. MENYUSUN SIDEBAR INFORMASI KANAN
# -------------------------------------------------------------
print("13. Menyusun Panel Informasi & Legenda Lengkap...")

side_x = 2600
side_w = page_w - side_x - 60
draw.rectangle([side_x, 60, side_x + side_w, 60 + map_h], fill="#f8fafc", outline="#0f172a", width=4)

# A. Header Judul Peta
draw.rectangle([side_x, 60, side_x + side_w, 270], fill="#ffffff", outline="#0f172a", width=2)
draw.text((side_x + side_w // 2, 85), "PETA KESESUAIAN BIOFISIK", fill="#0f172a", font=font_title, anchor="mt")
draw.text((side_x + side_w // 2, 130), "LAHAN KOPI ROBUSTA", fill="#15803d", font=font_title, anchor="mt")
draw.text((side_x + side_w // 2, 175), "PROVINSI LAMPUNG", fill="#0f172a", font=font_title, anchor="mt")
draw.text((side_x + side_w // 2, 222), "Integrasi Data Dasar BIG, BMKG, & Evaluasi Lahan MCE", fill="#475569", font=font_sub, anchor="mt")

# B. Petunjuk Arah & Skala
draw.rectangle([side_x, 270, side_x + side_w, 510], fill="#ffffff", outline="#0f172a", width=2)
arrow_x = side_x + 110
arrow_y = 390
draw.polygon([(arrow_x, arrow_y - 65), (arrow_x - 20, arrow_y + 18), (arrow_x, arrow_y), (arrow_x, arrow_y - 65)], fill="#0f172a")
draw.polygon([(arrow_x, arrow_y - 65), (arrow_x + 20, arrow_y + 18), (arrow_x, arrow_y), (arrow_x, arrow_y - 65)], fill="#94a3b8")
draw.text((arrow_x, arrow_y - 90), "U", fill="#0f172a", font=font_title, anchor="mt")

scale_x = side_x + 230
draw.text((scale_x + 270, 310), "SKALA 1 : 1.250.000", fill="#0f172a", font=font_bold, anchor="mt")

bar_w = 480
seg_w = bar_w // 4
bar_y = 365
draw.rectangle([scale_x + 20, bar_y, scale_x + 20 + seg_w, bar_y + 16], fill="#0f172a", outline="#0f172a")
draw.rectangle([scale_x + 20 + seg_w, bar_y, scale_x + 20 + seg_w * 2, bar_y + 16], fill="#ffffff", outline="#0f172a")
draw.rectangle([scale_x + 20 + seg_w * 2, bar_y, scale_x + 20 + seg_w * 3, bar_y + 16], fill="#0f172a", outline="#0f172a")
draw.rectangle([scale_x + 20 + seg_w * 3, bar_y, scale_x + 20 + seg_w * 4, bar_y + 16], fill="#ffffff", outline="#0f172a")

draw.text((scale_x + 20, bar_y + 22), "0", fill="#0f172a", font=font_small, anchor="mt")
draw.text((scale_x + 20 + seg_w, bar_y + 22), "25", fill="#0f172a", font=font_small, anchor="mt")
draw.text((scale_x + 20 + seg_w * 2, bar_y + 22), "50", fill="#0f172a", font=font_small, anchor="mt")
draw.text((scale_x + 20 + seg_w * 3, bar_y + 22), "75", fill="#0f172a", font=font_small, anchor="mt")
draw.text((scale_x + 20 + seg_w * 4, bar_y + 22), "100 km", fill="#0f172a", font=font_small, anchor="mt")
draw.text((scale_x + 270, bar_y + 55), "1 cm di peta = 12,5 km di lapangan", fill="#64748b", font=font_small, anchor="mt")

# C. Legenda Lengkap (MCE + Base Layers)
draw.rectangle([side_x, 510, side_x + side_w, 1370], fill="#ffffff", outline="#0f172a", width=2)
draw.text((side_x + 35, 535), "LEGENDA PETA", fill="#0f172a", font=font_sec)
draw.line([side_x + 35, 570, side_x + side_w - 35, 570], fill="#cbd5e1", width=2)

# Bagian 1: Kelas Kesesuaian Kopi Robusta
draw.text((side_x + 35, 585), "Kelas Kesesuaian Lahan Kopi (MCE):", fill="#334155", font=font_bold)
mce_legend = [
    ("#15803d", "S1 - Sangat Sesuai", "36.468 Ha (1.1%)", "Elevasi 300-800 m, hujan 1500-2500 mm"),
    ("#84cc16", "S2 - Cukup Sesuai", "1.022.085 Ha (31.8%)", "Zona komoditas (100-300 / 800-1000 m)"),
    ("#eab308", "S3 - Sesuai Marjinal", "2.137.572 Ha (66.5%)", "Dataran rendah (< 100 m) / liat berat"),
    ("#ef4444", "N - Tidak Sesuai", "17.573 Ha (0.6%)", "Pegunungan curam (> 1200 m) / ekstrem")
]

leg_y = 620
for color, label, area, desc in mce_legend:
    draw.rectangle([side_x + 35, leg_y, side_x + 85, leg_y + 35], fill=color, outline="#0f172a", width=2)
    draw.text((side_x + 100, leg_y - 2), label, fill="#0f172a", font=font_bold)
    draw.text((side_x + side_w - 35, leg_y - 2), area, fill="#1e293b", font=font_bold, anchor="rt")
    draw.text((side_x + 100, leg_y + 22), desc, fill="#64748b", font=font_small)
    leg_y += 68

# Bagian 2: Base Layers (Puncak, Stasiun, Garis Batas & Isohyet)
draw.line([side_x + 35, leg_y + 10, side_x + side_w - 35, leg_y + 10], fill="#e2e8f0", width=1)
leg_y += 25
draw.text((side_x + 35, leg_y), "Unsur Rupa Bumi & Data Dasar:", fill="#334155", font=font_bold)
leg_y += 35

# Simbol Puncak Gunung (Segitiga Merah)
tri_cx, tri_cy = side_x + 60, leg_y + 16
draw.polygon([(tri_cx, tri_cy - 14), (tri_cx - 14, tri_cy + 12), (tri_cx + 14, tri_cy + 12)], fill="#dc2626", outline="#ffffff", width=2)
draw.text((side_x + 100, leg_y - 2), "Titik Puncak Gunung Utama", fill="#0f172a", font=font_bold)
draw.text((side_x + 100, leg_y + 22), "Gn. Pesagi (2262m), Gn. Tanggamus (2102m), dll.", fill="#64748b", font=font_small)
leg_y += 62

# Simbol Stasiun Pos Hujan BMKG (Lingkaran Biru)
draw.ellipse([side_x + 48, leg_y + 4, side_x + 72, leg_y + 28], fill="#0284c7", outline="#ffffff", width=2)
draw.text((side_x + 100, leg_y - 2), "Stasiun & Pos Hujan BMKG", fill="#0f172a", font=font_bold)
draw.text((side_x + 100, leg_y + 22), "61 titik pengamatan iklim BMKG Lampung", fill="#64748b", font=font_small)
leg_y += 62

# Garis Isohyet Curah Hujan
draw.line([side_x + 35, leg_y + 14, side_x + 85, leg_y + 14], fill="#0284c7", width=3)
draw.text((side_x + 100, leg_y - 2), "Garis Isohyet Curah Hujan", fill="#0f172a", font=font_bold)
draw.text((side_x + 100, leg_y + 22), "Kontur sebaran curah hujan (interval 250 mm)", fill="#64748b", font=font_small)
leg_y += 62

# Batas Administrasi Kabupaten BIG
draw.line([side_x + 35, leg_y + 14, side_x + 85, leg_y + 14], fill="#0f172a", width=4)
draw.text((side_x + 100, leg_y - 2), "Batas Administrasi Kabupaten (BIG)", fill="#0f172a", font=font_bold)
draw.text((side_x + 100, leg_y + 22), "Batas resmi 15 Kabupaten/Kota Provinsi Lampung", fill="#64748b", font=font_small)
leg_y += 62

# Badan Air / Laut
draw.rectangle([side_x + 35, leg_y + 2, side_x + 85, leg_y + 28], fill="#e0f2fe", outline="#94a3b8", width=1)
draw.text((side_x + 100, leg_y - 2), "Perairan / Laut / Selat", fill="#0f172a", font=font_body)
draw.text((side_x + 100, leg_y + 22), "Selat Sunda, Laut Jawa, dan Samudera Hindia", fill="#64748b", font=font_small)

# D. Parameter & Model Evaluasi Lahan
draw.rectangle([side_x, 1370, side_x + side_w, 1800], fill="#ffffff", outline="#0f172a", width=2)
draw.text((side_x + 35, 1395), "PARAMETER & PEMBOBOTAN MCE", fill="#0f172a", font=font_sec)
draw.line([side_x + 35, 1430, side_x + side_w - 35, 1430], fill="#cbd5e1", width=2)

crit_items = [
    ("1. Elevasi Topografi (Bobot 35%):", "S1: 300-800 m | S2: 100-300 & 800-1000 m | N: > 1200 m"),
    ("2. Curah Hujan Tahunan (Bobot 35%):", "S1: 1500-2500 mm | S2: 2500-3000 mm | N: > 3500 mm"),
    ("3. Tekstur Tanah 0-30cm (Bobot 30%):", "S1: Lempung/Loam | S2: Clay Loam | S3: Clay/Liat")
]

cy = 1450
for c_title, c_desc in crit_items:
    draw.text((side_x + 35, cy), c_title, fill="#0f172a", font=font_bold)
    draw.text((side_x + 35, cy + 28), c_desc, fill="#475569", font=font_small)
    cy += 70

draw.rectangle([side_x + 35, cy + 5, side_x + side_w - 35, cy + 70], fill="#ecfdf5", outline="#a7f3d0")
draw.text((side_x + 55, cy + 18), "Formula MCE: Indeks = (0.35 x Elev) + (0.35 x Hujan) + (0.30 x Tanah)", fill="#065f46", font=font_small)
draw.text((side_x + 55, cy + 42), "Pedoman: Kriteria Kesesuaian Lahan Tanaman Kopi (Balittri / FAO)", fill="#047857", font=font_small)

# E. Sumber Data Resmi & Metadata Proyeksi
draw.rectangle([side_x, 1800, side_x + side_w, 60 + map_h], fill="#ffffff", outline="#0f172a", width=2)
draw.text((side_x + 35, 1825), "SISTEM KOORDINAT & SUMBER DATA", fill="#0f172a", font=font_sec)
draw.line([side_x + 35, 1860, side_x + side_w - 35, 1860], fill="#cbd5e1", width=2)

meta_items = [
    ("Sistem Proyeksi:", "Universal Transverse Mercator (UTM)"),
    ("Zona Grid:", "Zona 48S (EPSG: 32748)"),
    ("Datum Horisontal:", "WGS 1984"),
    ("Resolusi Spasial:", "100 meter x 100 meter (1 Hektar/piksel)"),
    ("Batas Administrasi:", "Badan Informasi Geospasial (BIG) Skala 1:50.000"),
    ("Titik Tinggi Lapangan:", "Badan Informasi Geospasial (BIG) RBI Skala 1:25.000"),
    ("Data Elevasi DEM:", "Copernicus DEM GLO-30 (Resolusi 30 meter)"),
    ("Data Pos Hujan:", "Badan Meteorologi, Klimatologi, dan Geofisika (BMKG)"),
    ("Data Curah Hujan:", "CHIRPS v2.0 Global Annual (UCSB Climate Hazards)"),
    ("Sifat Fisik Tanah:", "ISRIC SoilGrids 2.0 (Tekstur USDA 0-30 cm)"),
    ("Tahun Penyusunan:", "2026")
]

my = 1880
for k, v in meta_items:
    draw.text((side_x + 35, my), k, fill="#64748b", font=font_bold)
    draw.text((side_x + 280, my), v, fill="#0f172a", font=font_body if len(v) < 32 else font_small)
    my += 44

# Simpan Gambar Hasil (PNG & PDF)
final_png = f"{base_dir}/Peta_Kesesuaian_Kopi_Robusta_Lampung_A4.png"
sheet.save(final_png, "PNG")
print(f" -> Peta Cetak A4 berhasil disimpan: {final_png}")

final_pdf = f"{base_dir}/Peta_Kesesuaian_Kopi_Robusta_Lampung_A4.pdf"
sheet.save(final_pdf, "PDF", resolution=300.0)
print(f" -> Dokumen PDF Peta Cetak A4 berhasil disimpan: {final_pdf}")

# Bersihkan file sementara
if os.path.exists(canvas_img_path):
    os.remove(canvas_img_path)
if os.path.exists(inset_img_path):
    os.remove(inset_img_path)

print("\n" + "=" * 65)
print("PEMBARUAN & PENYEMPURNAAN KARTOGRAFI SELESAI DENGAN SEMPURNA!")
print("=" * 65)
sys.stdout.flush()

qgs.exitQgis()
