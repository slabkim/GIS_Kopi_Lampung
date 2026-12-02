import sys
import os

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
    QgsPrintLayout,
    QgsLayoutItemMap,
    QgsLayoutItemLabel,
    QgsLayoutItemLegend,
    QgsLayoutItemScaleBar,
    QgsLayoutItemShape,
    QgsLayoutPoint,
    QgsLayoutSize,
    QgsLayoutMeasurement,
    QgsUnitTypes,
    QgsLayoutExporter,
    QgsCoordinateReferenceSystem,
    QgsMapSettings,
    QgsMapRendererSequentialJob
)
from qgis.PyQt.QtCore import Qt, QSize
from qgis.PyQt.QtGui import QColor, QFont

print("=== MEMBANGUN PROYEK & PETA KARTOGRAFI QGIS LENGKAP ===")
sys.stdout.flush()

QgsApplication.setPrefixPath("C:/PROGRA~1/QGIS42~1.2/apps/qgis", True)
qgs = QgsApplication([], False)
qgs.initQgis()

base_dir = "C:/Users/SIAK/GIS_Kopi_Lampung"
proc_dir = f"{base_dir}/data_processed"

project = QgsProject.instance()
project.clear()
project.setTitle("Peta Kesesuaian Lahan Kopi Robusta Provinsi Lampung")

crs_utm = QgsCoordinateReferenceSystem("EPSG:32748")
project.setCrs(crs_utm)

# 1. Basemap (OpenStreetMap)
print("1. Menambahkan Basemap OSM...")
osm_url = "type=xyz&url=https://tile.openstreetmap.org/{z}/{x}/{y}.png&zmax=19&zmin=0"
osm_layer = QgsRasterLayer(osm_url, "Peta Dasar (OpenStreetMap)", "wms")
project.addMapLayer(osm_layer, False)

# 2. Raster Kesesuaian Lahan (MCE)
print("2. Menyiapkan Layer Tematik Kesesuaian Lahan Kopi...")
suit_path = f"{proc_dir}/kesesuaian_kopi_weighted_overlay.tif"
suit_layer = QgsRasterLayer(suit_path, "Kesesuaian Lahan Kopi Robusta (MCE)")

classes = [
    QgsPalettedRasterRenderer.Class(1, QColor("#ef4444"), "N - Tidak Sesuai"),
    QgsPalettedRasterRenderer.Class(2, QColor("#eab308"), "S3 - Sesuai Marjinal"),
    QgsPalettedRasterRenderer.Class(3, QColor("#84cc16"), "S2 - Cukup Sesuai"),
    QgsPalettedRasterRenderer.Class(4, QColor("#15803d"), "S1 - Sangat Sesuai")
]
renderer = QgsPalettedRasterRenderer(suit_layer.dataProvider(), 1, classes)
suit_layer.setRenderer(renderer)
suit_layer.setOpacity(0.85)
project.addMapLayer(suit_layer, False)

# 3. Layer Batas Kabupaten (UTM 48S)
print("3. Menyiapkan Vektor Batas Kabupaten & Label Toponimi...")
kab_path = f"{proc_dir}/lampung_kabupaten_utm48s.geojson"
kab_layer = QgsVectorLayer(kab_path, "Batas Administrasi Kabupaten", "ogr")

# Transparent fill with crisp dark outline (0.6 mm)
symbol_props = {
    'color': '0,0,0,0',
    'outline_color': '#0f172a',
    'outline_width': '0.6',
    'outline_style': 'solid'
}
fill_sym = QgsFillSymbol.createSimple(symbol_props)
kab_layer.setRenderer(QgsSingleSymbolRenderer(fill_sym))

# Clean compact labels (strip "Kabupaten " and "Kota ")
pal = QgsPalLayerSettings()
pal.isExpression = True
pal.fieldName = "replace(replace(\"KAB_KOTA\", 'Kabupaten ', ''), 'Kota ', '')"

tf = QgsTextFormat()
font = QFont("Arial", 8)
font.setBold(True)
tf.setFont(font)
tf.setColor(QColor("#0f172a"))

buf = QgsTextBufferSettings()
buf.setEnabled(True)
buf.setSize(1.2)
buf.setColor(QColor("#ffffff"))
tf.setBuffer(buf)

pal.setFormat(tf)
# Ensure labels don't get hidden
pal.displayAll = True
kab_layer.setLabeling(QgsVectorLayerSimpleLabeling(pal))
kab_layer.setLabelsEnabled(True)
project.addMapLayer(kab_layer, False)

# Set Layer Tree Order
root = project.layerTreeRoot()
root.clear()
root.addLayer(kab_layer)
root.addLayer(suit_layer)
root.addLayer(osm_layer)

for node in root.children():
    node.setItemVisibilityChecked(True)

# Save Project file
project_file = f"{base_dir}/Kesesuaian_Kopi_Robusta_Lampung.qgz"
project.write(project_file)
print(f" -> Proyek QGIS tersimpan: {project_file}")

# 4. Direct High-Resolution Thematic Map Render
print("\n4. Merender Kanvas Peta Utama Resolusi Tinggi (300 DPI)...")
map_settings = QgsMapSettings()
map_settings.setLayers([kab_layer, suit_layer, osm_layer])
map_settings.setDestinationCrs(crs_utm)

ext = suit_layer.extent()
ext.grow(ext.width() * 0.12) # 12% padding for full labels and coastline framing
map_settings.setExtent(ext)
map_settings.setOutputSize(QSize(2800, 2400))
map_settings.setOutputDpi(300)
map_settings.setBackgroundColor(QColor("#e0f2fe")) # Soft water blue

canvas_img_path = f"{proc_dir}/rendered_main_map.png"
job = QgsMapRendererSequentialJob(map_settings)
job.start()
job.waitForFinished()
job.renderedImage().save(canvas_img_path, "PNG")
print(f" -> Peta utama berhasil dirender: {canvas_img_path}")

# 5. Composite Final Layout into A4 Landscape using PIL / Graphics
print("\n5. Menyusun Lembar Peta Cetak Kartografis (Layout A4)...")
from PIL import Image, ImageDraw, ImageFont

# A4 at 300 DPI = 3508 x 2480 pixels
page_w, page_h = 3508, 2480
sheet = Image.new("RGB", (page_w, page_h), color="#ffffff")
draw = ImageDraw.Draw(sheet)

# Draw Outer Margin / Border (Garis Tepi Peta)
draw.rectangle([40, 40, page_w - 40, page_h - 40], outline="#0f172a", width=6)
draw.rectangle([50, 50, page_w - 50, page_h - 50], outline="#0f172a", width=2)

# Main Map Frame (x: 60, y: 60, w: 2500, h: 2360)
map_w = 2520
map_h = page_h - 120
main_map_img = Image.open(canvas_img_path)
main_map_resized = main_map_img.resize((map_w, map_h), Image.Resampling.LANCZOS)
sheet.paste(main_map_resized, (60, 60))
draw.rectangle([60, 60, 60 + map_w, 60 + map_h], outline="#0f172a", width=4)

# Sidebar Panel Frame (x: 2600, y: 60, w: 848, h: 2360)
side_x = 2600
side_w = page_w - side_x - 60
draw.rectangle([side_x, 60, side_x + side_w, 60 + map_h], fill="#f8fafc", outline="#0f172a", width=4)

# Load fonts
try:
    font_title = ImageFont.truetype("arialbd.ttf", 38)
    font_sub = ImageFont.truetype("arial.ttf", 26)
    font_sec = ImageFont.truetype("arialbd.ttf", 28)
    font_body = ImageFont.truetype("arial.ttf", 22)
    font_bold = ImageFont.truetype("arialbd.ttf", 22)
    font_small = ImageFont.truetype("arial.ttf", 18)
except Exception:
    font_title = ImageFont.load_default()
    font_sub = font_title
    font_sec = font_title
    font_body = font_title
    font_bold = font_title
    font_small = font_title

# A. Header / Title Block
draw.rectangle([side_x, 60, side_x + side_w, 280], fill="#ffffff", outline="#0f172a", width=2)
draw.text((side_x + side_w // 2, 90), "PETA KESESUAIAN BIOFISIK", fill="#0f172a", font=font_title, anchor="mt")
draw.text((side_x + side_w // 2, 138), "LAHAN KOPI ROBUSTA", fill="#15803d", font=font_title, anchor="mt")
draw.text((side_x + side_w // 2, 186), "PROVINSI LAMPUNG", fill="#0f172a", font=font_title, anchor="mt")
draw.text((side_x + side_w // 2, 235), "Metode Multi-Criteria Evaluation (MCE)", fill="#475569", font=font_sub, anchor="mt")

# B. Orientation & Scale Block
draw.rectangle([side_x, 280, side_x + side_w, 550], fill="#ffffff", outline="#0f172a", width=2)
# North Arrow
arrow_x = side_x + 120
arrow_y = 410
draw.polygon([(arrow_x, arrow_y - 70), (arrow_x - 22, arrow_y + 20), (arrow_x, arrow_y), (arrow_x, arrow_y - 70)], fill="#0f172a")
draw.polygon([(arrow_x, arrow_y - 70), (arrow_x + 22, arrow_y + 20), (arrow_x, arrow_y), (arrow_x, arrow_y - 70)], fill="#94a3b8")
draw.text((arrow_x, arrow_y - 95), "U", fill="#0f172a", font=font_title, anchor="mt")

# Scale Text & Bar
scale_x = side_x + 240
draw.text((scale_x + 260, 330), "SKALA 1 : 1.250.000", fill="#0f172a", font=font_bold, anchor="mt")

# Metric Scale Bar: 0 - 25 - 50 - 75 - 100 km
bar_w = 480
seg_w = bar_w // 4
bar_y = 390
draw.rectangle([scale_x + 20, bar_y, scale_x + 20 + seg_w, bar_y + 18], fill="#0f172a", outline="#0f172a")
draw.rectangle([scale_x + 20 + seg_w, bar_y, scale_x + 20 + seg_w * 2, bar_y + 18], fill="#ffffff", outline="#0f172a")
draw.rectangle([scale_x + 20 + seg_w * 2, bar_y, scale_x + 20 + seg_w * 3, bar_y + 18], fill="#0f172a", outline="#0f172a")
draw.rectangle([scale_x + 20 + seg_w * 3, bar_y, scale_x + 20 + seg_w * 4, bar_y + 18], fill="#ffffff", outline="#0f172a")

draw.text((scale_x + 20, bar_y + 25), "0", fill="#0f172a", font=font_small, anchor="mt")
draw.text((scale_x + 20 + seg_w, bar_y + 25), "25", fill="#0f172a", font=font_small, anchor="mt")
draw.text((scale_x + 20 + seg_w * 2, bar_y + 25), "50", fill="#0f172a", font=font_small, anchor="mt")
draw.text((scale_x + 20 + seg_w * 3, bar_y + 25), "75", fill="#0f172a", font=font_small, anchor="mt")
draw.text((scale_x + 20 + seg_w * 4, bar_y + 25), "100 km", fill="#0f172a", font=font_small, anchor="mt")
draw.text((scale_x + 260, bar_y + 65), "1 cm di peta = 12,5 km di lapangan", fill="#64748b", font=font_small, anchor="mt")

# C. Legenda Block
draw.rectangle([side_x, 550, side_x + side_w, 1320], fill="#ffffff", outline="#0f172a", width=2)
draw.text((side_x + 40, 580), "LEGENDA", fill="#0f172a", font=font_sec)
draw.line([side_x + 40, 620, side_x + side_w - 40, 620], fill="#cbd5e1", width=2)

legend_items = [
    ("#15803d", "S1 - Sangat Sesuai", "36.468 Ha (1.1%)", "Elevasi 300-800 m, hujan 1500-2500 mm"),
    ("#84cc16", "S2 - Cukup Sesuai", "1.022.085 Ha (31.8%)", "Zona komoditas utama (100-300 / 800-1000 m)"),
    ("#eab308", "S3 - Sesuai Marjinal", "2.137.572 Ha (66.5%)", "Dataran rendah (< 100 m) / liat berat"),
    ("#ef4444", "N - Tidak Sesuai", "17.573 Ha (0.6%)", "Pegunungan curam (> 1200 m) / hujan ekstrem")
]

leg_y = 650
for color, label, area, desc in legend_items:
    draw.rectangle([side_x + 40, leg_y, side_x + 95, leg_y + 40], fill=color, outline="#0f172a", width=2)
    draw.text((side_x + 115, leg_y - 2), label, fill="#0f172a", font=font_bold)
    draw.text((side_x + side_w - 40, leg_y - 2), area, fill="#1e293b", font=font_bold, anchor="rt")
    draw.text((side_x + 115, leg_y + 24), desc, fill="#64748b", font=font_small)
    leg_y += 75

# Administrative Border Legend
leg_y += 15
draw.line([side_x + 40, leg_y + 15, side_x + 95, leg_y + 15], fill="#0f172a", width=4)
draw.text((side_x + 115, leg_y + 2), "Batas Administrasi Kabupaten", fill="#0f172a", font=font_bold)
draw.text((side_x + 115, leg_y + 26), "Garis batas resmi 15 Kabupaten/Kota", fill="#64748b", font=font_small)

# Inset Water Legend
leg_y += 65
draw.rectangle([side_x + 40, leg_y, side_x + 95, leg_y + 35], fill="#e0f2fe", outline="#94a3b8", width=1)
draw.text((side_x + 115, leg_y + 5), "Badan Air / Laut (Selat Sunda, Teluk)", fill="#0f172a", font=font_body)

# D. Matriks Kriteria Biofisik
draw.rectangle([side_x, 1320, side_x + side_w, 1780], fill="#ffffff", outline="#0f172a", width=2)
draw.text((side_x + 40, 1345), "PARAMETER & PEMBOBOTAN MCE", fill="#0f172a", font=font_sec)
draw.line([side_x + 40, 1385, side_x + side_w - 40, 1385], fill="#cbd5e1", width=2)

criteria = [
    ("1. Elevasi Topografi (Bobot 35%):", "S1: 300-800 m | S2: 100-300 & 800-1000 m | N: > 1200 m"),
    ("2. Curah Hujan Tahunan (Bobot 35%):", "S1: 1500-2500 mm | S2: 2500-3000 mm | N: > 3500 mm"),
    ("3. Tekstur Tanah 0-30cm (Bobot 30%):", "S1: Lempung/Loam | S2: Clay Loam | S3: Clay/Liat")
]

crit_y = 1410
for title_c, desc_c in criteria:
    draw.text((side_x + 40, crit_y), title_c, fill="#0f172a", font=font_bold)
    draw.text((side_x + 40, crit_y + 30), desc_c, fill="#475569", font=font_small)
    crit_y += 75

draw.rectangle([side_x + 40, crit_y + 10, side_x + side_w - 40, crit_y + 80], fill="#ecfdf5", outline="#a7f3d0")
draw.text((side_x + 60, crit_y + 25), "Indeks Kesesuaian Relatif = (0.35 x Elev) + (0.35 x Hujan) + (0.30 x Tanah)", fill="#065f46", font=font_small)
draw.text((side_x + 60, crit_y + 50), "Standar Evaluasi: FAO Land Evaluation & Balittri / BBSDLP Kementan", fill="#047857", font=font_small)

# E. Metadata & Proyeksi Block
draw.rectangle([side_x, 1780, side_x + side_w, 60 + map_h], fill="#ffffff", outline="#0f172a", width=2)
draw.text((side_x + 40, 1810), "SISTEM PROYEKSI & SUMBER DATA", fill="#0f172a", font=font_sec)
draw.line([side_x + 40, 1850, side_x + side_w - 40, 1850], fill="#cbd5e1", width=2)

meta_texts = [
    ("Proyeksi:", "Universal Transverse Mercator (UTM)"),
    ("Zona Grid:", "Zona 48S (EPSG: 32748)"),
    ("Datum Horisontal:", "WGS 1984"),
    ("Resolusi Spasial Grid:", "100 meter x 100 meter (1 Hektar/sel)"),
    ("Data Batas Wilayah:", "Badan Informasi Geospasial (BIG) & Kemendagri 2022"),
    ("Data Elevasi:", "Copernicus DEM GLO-30 (AWS Open Data 30m)"),
    ("Data Tekstur Tanah:", "ISRIC SoilGrids 2.0 (Sand, Silt, Clay 0-30 cm)"),
    ("Data Curah Hujan:", "CHIRPS v2.0 Global Annual (UCSB Climate Hazards)"),
    ("Penyusun & Tahun:", "Laboratorium SIG & Penginderaan Jauh (2026)")
]

my = 1870
for k, v in meta_texts:
    draw.text((side_x + 40, my), k, fill="#64748b", font=font_bold)
    draw.text((side_x + 270, my), v, fill="#0f172a", font=font_body if len(v) < 35 else font_small)
    my += 48

# Save Final Map Sheet
final_png = f"{base_dir}/Peta_Kesesuaian_Kopi_Robusta_Lampung_A4.png"
sheet.save(final_png, "PNG")
print(f" -> Peta Cetak A4 Standar Kartografis berhasil disimpan: {final_png}")

# Also save to PDF
final_pdf = f"{base_dir}/Peta_Kesesuaian_Kopi_Robusta_Lampung_A4.pdf"
sheet.save(final_pdf, "PDF", resolution=300.0)
print(f" -> Dokumen PDF Peta Cetak A4 berhasil disimpan: {final_pdf}")

# Clean intermediate canvas
if os.path.exists(canvas_img_path):
    os.remove(canvas_img_path)

qgs.exitQgis()
print("\nSeluruh berkas proyek QGIS dan peta cetak selesai dibuat!")
