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
    QgsMarkerSymbol,
    QgsLineSymbol,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsRectangle,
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
    QgsLegendStyle
)
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QColor, QFont

print("=" * 65)
print("MEMBANGUN & MEMPERBARUI BERKAS PROYEK QGIS (.QGZ) DENGAN LAYOUT LENGKAP")
print("=" * 65)
sys.stdout.flush()

# Inisialisasi QGIS
QgsApplication.setPrefixPath("C:/PROGRA~1/QGIS42~1.2/apps/qgis", True)
qgs = QgsApplication([], False)
qgs.initQgis()

base_dir = "C:/Users/SIAK/GIS_Kopi_Lampung"
data_raw = f"{base_dir}/data_raw"
proc_dir = f"{base_dir}/data_processed"
project_file = f"{base_dir}/Kesesuaian_Kopi_Robusta_Lampung.qgz"

project = QgsProject.instance()
project.clear()
project.setTitle("Peta Kesesuaian Biofisik Lahan Kopi Robusta & Layer Dasar Lampung")

crs_utm = QgsCoordinateReferenceSystem("EPSG:32748")
crs_geo = QgsCoordinateReferenceSystem("EPSG:4326")
project.setCrs(crs_utm)

# -------------------------------------------------------------
# 1. PETA DASAR (OPENSTREETMAP)
# -------------------------------------------------------------
print("1. Menambahkan Peta Dasar OpenStreetMap...")
osm_url = "type=xyz&url=https://tile.openstreetmap.org/{z}/{x}/{y}.png&zmax=19&zmin=0"
osm_layer = QgsRasterLayer(osm_url, "OpenStreetMap Standard", "wms")
project.addMapLayer(osm_layer, False)

# -------------------------------------------------------------
# 2. RASTER DATA DASAR (DEM, SOIL, CHIRPS)
# -------------------------------------------------------------
print("2. Menambahkan Layer Raster Data Dasar (DEM, Tanah, Hujan)...")
dem_layer = QgsRasterLayer(f"{proc_dir}/dem_utm48s_100m.tif", "Elevasi Topografi (DEM 100m)")
project.addMapLayer(dem_layer, False)

soil_layer = QgsRasterLayer(f"{proc_dir}/soil_utm48s_100m.tif", "Tekstur Tanah (SoilGrids 0-30cm)")
project.addMapLayer(soil_layer, False)

chirps_layer = QgsRasterLayer(f"{proc_dir}/chirps_utm48s_100m.tif", "Curah Hujan Kontinu (CHIRPS)")
project.addMapLayer(chirps_layer, False)

# -------------------------------------------------------------
# 3. RASTER HASIL KESESUAIAN LAHAN (MCE)
# -------------------------------------------------------------
print("3. Menambahkan & Menata Simbologi Kesesuaian Lahan Kopi (MCE)...")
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
# 4. LAYER CURAH HUJAN (POLIGON ZONA, ISOHYET, POS HUJAN BMKG)
# -------------------------------------------------------------
print("4. Menambahkan & Menata Simbologi Curah Hujan (BMKG & Isohyet)...")

# A. Zona Poligon
zona_ch_layer = QgsVectorLayer(f"{data_raw}/curah_hujan/zona_curah_hujan_lampung.shp", "Zona Agroklimat Curah Hujan (Poligon)", "ogr")
project.addMapLayer(zona_ch_layer, False)

# B. Garis Isohyet
isohyet_layer = QgsVectorLayer(f"{data_raw}/curah_hujan/isohyet_garis_lampung.shp", "Garis Isohyet Curah Hujan (Interval 250 mm)", "ogr")
isohyet_sym = QgsLineSymbol.createSimple({'color': '#0284c7', 'width': '0.35', 'line_style': 'dash'})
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

# C. Stasiun & Pos Hujan BMKG
stasiun_layer = QgsVectorLayer(f"{data_raw}/curah_hujan/stasiun_pos_hujan_lampung.shp", "Stasiun & Pos Hujan BMKG (61 Titik)", "ogr")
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
# 5. LAYER KETINGGIAN TITIK (RBI 1:25.000 & PUNCAK GUNUNG)
# -------------------------------------------------------------
print("5. Menambahkan Titik Ketinggian RBI 1:25.000 & Puncak Gunung...")

# A. Titik Tinggi RBI (16.849 Titik)
tt_layer = QgsVectorLayer(f"{data_raw}/ketinggian/titik_tinggi_lampung_rbi25k.shp", "Titik Tinggi Lapangan RBI 1:25.000 (BIG)", "ogr")
tt_sym = QgsMarkerSymbol.createSimple({'name': 'cross', 'color': '#475569', 'size': '1.0', 'outline_width': '0.2'})
tt_layer.setRenderer(QgsSingleSymbolRenderer(tt_sym))
project.addMapLayer(tt_layer, False)

# B. Titik Puncak Gunung
gunung_layer = QgsVectorLayer(f"{data_raw}/ketinggian/titik_puncak_gunung_lampung.shp", "Titik Puncak Gunung Utama Lampung", "ogr")
g_sym = QgsMarkerSymbol.createSimple({
    'name': 'triangle',
    'color': '#dc2626',
    'outline_color': '#ffffff',
    'outline_width': '0.6',
    'size': '3.4'
})
gunung_layer.setRenderer(QgsSingleSymbolRenderer(g_sym))

# Label Gunung
pal_g = QgsPalLayerSettings()
pal_g.isExpression = True
pal_g.fieldName = "replace(\"NAMA_GUNUN\", 'Gunung ', 'Gn. ') || ' (' || \"ELEVASI_M\" || 'm)'"
pal_g.placement = QgsPalLayerSettings.Placement.OrderedPositionsAroundPoint
pal_g.priority = 10
pal_g.displayAll = False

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
print("6. Menambahkan Batas Administrasi Resmi BIG (Provinsi & 15 Kab/Kota)...")

# A. Batas Provinsi
prov_layer = QgsVectorLayer(f"{data_raw}/admin/batas_provinsi_lampung.shp", "Batas Wilayah Provinsi Lampung (BIG)", "ogr")
prov_sym = QgsFillSymbol.createSimple({'color': '0,0,0,0', 'outline_color': '#1e293b', 'outline_width': '0.9'})
prov_layer.setRenderer(QgsSingleSymbolRenderer(prov_sym))
project.addMapLayer(prov_layer, False)

# B. Batas 15 Kabupaten/Kota
kab_layer = QgsVectorLayer(f"{data_raw}/admin/batas_kabupaten_lampung.shp", "Batas Administrasi 15 Kabupaten/Kota (BIG)", "ogr")
kab_sym = QgsFillSymbol.createSimple({'color': '0,0,0,0', 'outline_color': '#0f172a', 'outline_width': '0.55'})
kab_layer.setRenderer(QgsSingleSymbolRenderer(kab_sym))

# Label Kabupaten
pal_kab = QgsPalLayerSettings()
pal_kab.isExpression = True
pal_kab.fieldName = "upper(replace(replace(\"KAB_KOTA\", 'Kabupaten ', ''), 'Kota ', ''))"
pal_kab.priority = 4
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
# 7. MENYUSUN POHON LAYER (LAYER TREE) DENGAN 5 GRUP RESMI
# -------------------------------------------------------------
print("7. Mengatur Struktur Grup Layer Tree QGIS...")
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

# -------------------------------------------------------------
# 8. MEMBANGUN PRINT LAYOUT RESMI DALAM PROYEK QGIS
# -------------------------------------------------------------
print("8. Membangun Print Layout Kartografis A4 ke dalam Project...")

layout_mgr = project.layoutManager()
layout_name = "Peta Kesesuaian Lahan Kopi Robusta A4"

# Hapus jika layout lama ada
old_layout = layout_mgr.layoutByName(layout_name)
if old_layout:
    layout_mgr.removeLayout(old_layout)

layout = QgsPrintLayout(project)
layout.initializeDefaults()
layout.setName(layout_name)

# Halaman A4 Landscape (297 x 210 mm)
page = layout.pageCollection().pages()[0]
page.setPageSize(QgsLayoutSize(297, 210, QgsUnitTypes.LayoutMillimeters))

# Hitung Eksten Peta Utama dalam UTM 48S
xform_kab = QgsCoordinateTransform(kab_layer.crs(), crs_utm, project)
ext_utm = xform_kab.transformBoundingBox(kab_layer.extent())
ext_utm.grow(ext_utm.width() * 0.10)

# A. Main Map Item (x: 8mm, y: 8mm, w: 212mm, h: 194mm)
map_item = QgsLayoutItemMap(layout)
map_item.attemptMove(QgsLayoutPoint(8, 8, QgsUnitTypes.LayoutMillimeters))
map_item.attemptResize(QgsLayoutSize(212, 194, QgsUnitTypes.LayoutMillimeters))
map_item.setCrs(crs_utm)
map_item.setExtent(ext_utm)
map_item.setLayers([gunung_layer, stasiun_layer, kab_layer, prov_layer, isohyet_layer, suit_layer, osm_layer])
map_item.setFrameEnabled(True)
map_item.setFrameStrokeWidth(QgsLayoutMeasurement(0.6, QgsUnitTypes.LayoutMillimeters))
map_item.setBackgroundColor(QColor("#e0f2fe"))
layout.addLayoutItem(map_item)

# B. Inset Map Item (x: 12mm, y: 12mm, w: 48mm, h: 36mm)
inset_item = QgsLayoutItemMap(layout)
inset_item.attemptMove(QgsLayoutPoint(12, 12, QgsUnitTypes.LayoutMillimeters))
inset_item.attemptResize(QgsLayoutSize(48, 36, QgsUnitTypes.LayoutMillimeters))
inset_item.setCrs(crs_geo)
inset_item.setExtent(QgsRectangle(101.2, -7.6, 107.8, -2.2))
prov_inset_layer = QgsVectorLayer(f"{data_raw}/admin/batas_provinsi_lampung.shp", "Provinsi Inset", "ogr")
fill_inset = QgsFillSymbol.createSimple({'color': '239,68,68,180', 'outline_color': '#991b1b', 'outline_width': '1.0'})
prov_inset_layer.setRenderer(QgsSingleSymbolRenderer(fill_inset))
project.addMapLayer(prov_inset_layer, False)
inset_item.setLayers([prov_inset_layer, osm_layer])
inset_item.setFrameEnabled(True)
inset_item.setFrameStrokeWidth(QgsLayoutMeasurement(0.4, QgsUnitTypes.LayoutMillimeters))
inset_item.setBackgroundColor(QColor("#dbeafe"))
layout.addLayoutItem(inset_item)

# Label Inset Header
inset_lbl = QgsLayoutItemLabel(layout)
inset_lbl.setText("INSET REGIONAL")
font_in = QFont("Arial", 6)
font_in.setBold(True)
inset_lbl.setFont(font_in)
inset_lbl.setHAlign(Qt.AlignmentFlag.AlignHCenter)
inset_lbl.attemptMove(QgsLayoutPoint(12, 12, QgsUnitTypes.LayoutMillimeters))
inset_lbl.attemptResize(QgsLayoutSize(48, 4, QgsUnitTypes.LayoutMillimeters))
layout.addLayoutItem(inset_lbl)

# C. Sidebar Panel Kanan (x: 224mm, y: 8mm, w: 65mm, h: 194mm)
panel_bg = QgsLayoutItemShape(layout)
panel_bg.setShapeType(QgsLayoutItemShape.Rectangle)
panel_bg.attemptMove(QgsLayoutPoint(224, 8, QgsUnitTypes.LayoutMillimeters))
panel_bg.attemptResize(QgsLayoutSize(65, 194, QgsUnitTypes.LayoutMillimeters))
panel_bg.setFrameEnabled(True)
panel_bg.setFrameStrokeWidth(QgsLayoutMeasurement(0.6, QgsUnitTypes.LayoutMillimeters))
layout.addLayoutItem(panel_bg)

# D. Judul Peta
title_lbl = QgsLayoutItemLabel(layout)
title_lbl.setText("PETA KESESUAIAN BIOFISIK LAHAN\nKOPI ROBUSTA PROVINSI LAMPUNG")
font_t = QFont("Arial", 8)
font_t.setBold(True)
title_lbl.setFont(font_t)
title_lbl.setHAlign(Qt.AlignmentFlag.AlignHCenter)
title_lbl.attemptMove(QgsLayoutPoint(226, 11, QgsUnitTypes.LayoutMillimeters))
title_lbl.attemptResize(QgsLayoutSize(61, 14, QgsUnitTypes.LayoutMillimeters))
layout.addLayoutItem(title_lbl)

sub_lbl = QgsLayoutItemLabel(layout)
sub_lbl.setText("Integrasi Data Dasar BIG, BMKG, & Evaluasi Lahan MCE")
font_s = QFont("Arial", 5)
sub_lbl.setFont(font_s)
sub_lbl.setHAlign(Qt.AlignmentFlag.AlignHCenter)
sub_lbl.attemptMove(QgsLayoutPoint(226, 25, QgsUnitTypes.LayoutMillimeters))
sub_lbl.attemptResize(QgsLayoutSize(61, 6, QgsUnitTypes.LayoutMillimeters))
layout.addLayoutItem(sub_lbl)

# E. Arah Mata Angin
north_lbl = QgsLayoutItemLabel(layout)
north_lbl.setText("▲\nU")
font_n = QFont("Arial", 11)
font_n.setBold(True)
north_lbl.setFont(font_n)
north_lbl.setHAlign(Qt.AlignmentFlag.AlignHCenter)
north_lbl.attemptMove(QgsLayoutPoint(276, 31, QgsUnitTypes.LayoutMillimeters))
north_lbl.attemptResize(QgsLayoutSize(10, 11, QgsUnitTypes.LayoutMillimeters))
layout.addLayoutItem(north_lbl)

# F. Skala Batang
scalebar = QgsLayoutItemScaleBar(layout)
scalebar.setStyle("Single Box")
scalebar.setLinkedMap(map_item)
scalebar.setUnits(QgsUnitTypes.DistanceKilometers)
scalebar.setNumberOfSegments(4)
scalebar.setUnitsPerSegment(25)
scalebar.setUnitLabel("km")
scalebar.attemptMove(QgsLayoutPoint(226, 33, QgsUnitTypes.LayoutMillimeters))
scalebar.attemptResize(QgsLayoutSize(48, 8, QgsUnitTypes.LayoutMillimeters))
layout.addLayoutItem(scalebar)

scale_txt = QgsLayoutItemLabel(layout)
scale_txt.setText("SKALA 1 : 1.250.000")
font_sc = QFont("Arial", 6)
font_sc.setBold(True)
scale_txt.setFont(font_sc)
scale_txt.attemptMove(QgsLayoutPoint(226, 41, QgsUnitTypes.LayoutMillimeters))
scale_txt.attemptResize(QgsLayoutSize(50, 4, QgsUnitTypes.LayoutMillimeters))
layout.addLayoutItem(scale_txt)

# G. Legenda QGIS
legend = QgsLayoutItemLegend(layout)
legend.setLinkedMap(map_item)
legend.setTitle("LEGENDA")
legend.setAutoUpdateModel(False)
root_grp = legend.model().rootGroup()
root_grp.clear()
root_grp.addLayer(suit_layer)
root_grp.addLayer(kab_layer)
root_grp.addLayer(gunung_layer)
root_grp.addLayer(stasiun_layer)
root_grp.addLayer(isohyet_layer)
legend.attemptMove(QgsLayoutPoint(225, 47, QgsUnitTypes.LayoutMillimeters))
legend.attemptResize(QgsLayoutSize(63, 68, QgsUnitTypes.LayoutMillimeters))
legend.setFrameEnabled(False)
layout.addLayoutItem(legend)

# H. Parameter & Pembobotan MCE
mce_lbl = QgsLayoutItemLabel(layout)
mce_lbl.setText(
    "PARAMETER & PEMBOBOTAN MCE:\n"
    "1. Elevasi Topografi (35%): S1: 300-800m | S2: 100-300m / 800-1000m\n"
    "2. Curah Hujan (35%): S1: 1500-2500 mm/th | S2: 2500-3000 mm/th\n"
    "3. Tekstur Tanah (30%): S1: Loam | S2: Clay Loam | S3: Clay\n"
    "Indeks = (0.35 x Elev) + (0.35 x Hujan) + (0.30 x Tanah)\n"
    "Standar: Balittri / FAO Land Evaluation Framework"
)
font_mce = QFont("Arial", 5)
mce_lbl.setFont(font_mce)
mce_lbl.attemptMove(QgsLayoutPoint(225, 118, QgsUnitTypes.LayoutMillimeters))
mce_lbl.attemptResize(QgsLayoutSize(63, 24, QgsUnitTypes.LayoutMillimeters))
layout.addLayoutItem(mce_lbl)

# I. Sistem Koordinat & Sumber Data
meta_lbl = QgsLayoutItemLabel(layout)
meta_lbl.setText(
    "SISTEM KOORDINAT & SUMBER DATA:\n"
    "• Proyeksi: Universal Transverse Mercator (UTM)\n"
    "• Grid: Zona 48S (EPSG: 32748) | Datum: WGS 1984\n"
    "• Resolusi Grid: 100 meter x 100 meter (1 Ha/sel)\n"
    "• Batas Wilayah: Badan Informasi Geospasial (BIG) 1:50.000\n"
    "• Titik Tinggi: BIG Rupabumi Indonesia (RBI) 1:25.000\n"
    "• Data Elevasi: Copernicus DEM GLO-30 (Resolusi 30 meter)\n"
    "• Pos Hujan: Badan Meteorologi, Klimatologi, dan Geofisika\n"
    "• Curah Hujan: CHIRPS v2.0 Global Annual (UCSB)\n"
    "• Sifat Tanah: ISRIC SoilGrids 2.0 (Tekstur USDA 0-30cm)\n"
    "• Tahun Penyusunan: 2026"
)
font_meta = QFont("Arial", 5)
meta_lbl.setFont(font_meta)
meta_lbl.attemptMove(QgsLayoutPoint(225, 144, QgsUnitTypes.LayoutMillimeters))
meta_lbl.attemptResize(QgsLayoutSize(63, 56, QgsUnitTypes.LayoutMillimeters))
layout.addLayoutItem(meta_lbl)

# Tambahkan layout ke Layout Manager
layout_mgr.addLayout(layout)

# Simpan Proyek QGIS ke File .qgz
print("9. Menyimpan Seluruh Perubahan ke Berkas Proyek QGIS (.qgz)...")
saved = project.write(project_file)
if saved:
    print(f" -> Berkas QGIS BERHASIL disimpan ke: {project_file}")
else:
    print(f" -> Peringatan: Gagal menyimpan ke {project_file}")

sys.stdout.flush()
qgs.exitQgis()

print("=" * 65)
print("SELESAI! PROYEK QGIS KINI LENGKAP DENGAN LAYER & PRINT LAYOUT A4")
print("=" * 65)
