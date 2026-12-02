import sys
import os

from qgis.core import (
    QgsApplication,
    QgsProject,
    QgsRasterLayer,
    QgsVectorLayer,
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
    QgsLegendStyle
)
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QColor, QFont

print("Menambahkan Print Layout ke Proyek QGIS...")
sys.stdout.flush()

QgsApplication.setPrefixPath("C:/PROGRA~1/QGIS42~1.2/apps/qgis", True)
qgs = QgsApplication([], False)
qgs.initQgis()

base_dir = "C:/Users/SIAK/GIS_Kopi_Lampung"
project_file = f"{base_dir}/Kesesuaian_Kopi_Robusta_Lampung.qgz"

project = QgsProject.instance()
project.read(project_file)

# Create Layout Manager and Print Layout
layout_manager = project.layoutManager()
layout_name = "Peta Kesesuaian Kopi Lampung A4"

# Remove if already exists
existing = layout_manager.layoutByName(layout_name)
if existing:
    layout_manager.removeLayout(existing)

layout = QgsPrintLayout(project)
layout.initializeDefaults()
layout.setName(layout_name)

# Page Settings: A4 Landscape (297 x 210 mm)
page = layout.pageCollection().pages()[0]
page.setPageSize(QgsLayoutSize(297, 210, QgsUnitTypes.LayoutMillimeters))

# Find Layers
suit_layer = None
kab_layer = None
osm_layer = None

for l in project.mapLayers().values():
    if "Kesesuaian" in l.name():
        suit_layer = l
    elif "Batas" in l.name():
        kab_layer = l
    elif "OpenStreetMap" in l.name():
        osm_layer = l

# 1. Main Map Item (x: 10mm, y: 10mm, w: 205mm, h: 190mm)
print("1. Menambahkan Peta Utama...")
map_item = QgsLayoutItemMap(layout)
map_item.setRect(10, 10, 205, 190)
map_item.attemptMove(QgsLayoutPoint(10, 10, QgsUnitTypes.LayoutMillimeters))
map_item.attemptResize(QgsLayoutSize(205, 190, QgsUnitTypes.LayoutMillimeters))

# Set map extent based on Lampung boundary
if kab_layer:
    ext = kab_layer.extent()
    ext.grow(ext.width() * 0.05)
    map_item.setExtent(ext)

map_item.setCrs(project.crs())
map_item.setFrameEnabled(True)
map_item.setFrameStrokeWidth(QgsLayoutMeasurement(0.5, QgsUnitTypes.LayoutMillimeters))

# Keep visible layers in map item
active_layers = [kab_layer, suit_layer, osm_layer]
map_item.setLayers([l for l in active_layers if l])
layout.addLayoutItem(map_item)

# 2. Sidebar Layout Frame for Cartographic Metadata (x: 220mm, y: 10mm, w: 67mm, h: 190mm)
print("2. Menambahkan Panel Kartografi Kanan...")
panel_bg = QgsLayoutItemShape(layout)
panel_bg.setShapeType(QgsLayoutItemShape.Rectangle)
panel_bg.attemptMove(QgsLayoutPoint(220, 10, QgsUnitTypes.LayoutMillimeters))
panel_bg.attemptResize(QgsLayoutSize(67, 190, QgsUnitTypes.LayoutMillimeters))
panel_bg.setFrameEnabled(True)
layout.addLayoutItem(panel_bg)

# 3. Title Label
print("3. Menambahkan Judul Peta...")
title_lbl = QgsLayoutItemLabel(layout)
title_lbl.setText("PETA KESESUAIAN BIOFISIK LAHAN\nKOPI ROBUSTA\nPROVINSI LAMPUNG")
title_font = QFont("Arial", 10)
title_font.setBold(True)
title_lbl.setFont(title_font)
title_lbl.setHAlign(Qt.AlignmentFlag.AlignHCenter)
title_lbl.attemptMove(QgsLayoutPoint(222, 14, QgsUnitTypes.LayoutMillimeters))
title_lbl.attemptResize(QgsLayoutSize(63, 20, QgsUnitTypes.LayoutMillimeters))
layout.addLayoutItem(title_lbl)

# Subtitle / Model Info
sub_lbl = QgsLayoutItemLabel(layout)
sub_lbl.setText("Berdasarkan Analisis Spasial Multi-Kriteria (MCE)\nElevasi, Tekstur Tanah, dan Curah Hujan")
sub_font = QFont("Arial", 7)
sub_lbl.setFont(sub_font)
sub_lbl.setHAlign(Qt.AlignmentFlag.AlignHCenter)
sub_lbl.attemptMove(QgsLayoutPoint(222, 34, QgsUnitTypes.LayoutMillimeters))
sub_lbl.attemptResize(QgsLayoutSize(63, 10, QgsUnitTypes.LayoutMillimeters))
layout.addLayoutItem(sub_lbl)

# 4. North Arrow / Arah Mata Angin
north_lbl = QgsLayoutItemLabel(layout)
north_lbl.setText("▲\nU")
north_font = QFont("Arial", 16)
north_font.setBold(True)
north_lbl.setFont(north_font)
north_lbl.setHAlign(Qt.AlignmentFlag.AlignHCenter)
north_lbl.attemptMove(QgsLayoutPoint(245, 45, QgsUnitTypes.LayoutMillimeters))
north_lbl.attemptResize(QgsLayoutSize(16, 14, QgsUnitTypes.LayoutMillimeters))
layout.addLayoutItem(north_lbl)

# 5. Scale Bar
print("4. Menambahkan Skala Batang...")
scalebar = QgsLayoutItemScaleBar(layout)
scalebar.setStyle("Single Box")
scalebar.setLinkedMap(map_item)
scalebar.applyDefaultSize(QgsUnitTypes.DistanceKilometers)
scalebar.setUnits(QgsUnitTypes.DistanceKilometers)
scalebar.setNumberOfSegments(3)
scalebar.setNumberOfSegmentsLeft(0)
scalebar.setUnitsPerSegment(25)
scalebar.setUnitLabel("km")
scalebar.attemptMove(QgsLayoutPoint(224, 62, QgsUnitTypes.LayoutMillimeters))
scalebar.attemptResize(QgsLayoutSize(58, 12, QgsUnitTypes.LayoutMillimeters))
layout.addLayoutItem(scalebar)

# 6. Legend Item
print("5. Menambahkan Legenda...")
legend = QgsLayoutItemLegend(layout)
legend.setLinkedMap(map_item)
legend.setTitle("LEGENDA")

# Filter legend to only show thematic suit_layer and kab_layer
root_grp = legend.model().rootGroup()
root_grp.clear()
if suit_layer:
    root_grp.addLayer(suit_layer)
if kab_layer:
    root_grp.addLayer(kab_layer)

legend.attemptMove(QgsLayoutPoint(222, 76, QgsUnitTypes.LayoutMillimeters))
legend.attemptResize(QgsLayoutSize(63, 62, QgsUnitTypes.LayoutMillimeters))
legend.setFrameEnabled(False)
layout.addLayoutItem(legend)

# 7. Metadata / Citations Box
print("6. Menambahkan Sumber Data & Keterangan...")
meta_lbl = QgsLayoutItemLabel(layout)
meta_lbl.setText(
    "SUMBER DATA:\n"
    "1. Batas Wilayah: Badan Informasi Geospasial (BIG)\n"
    "2. Elevasi: Copernicus DEM GLO-30 (AWS Open Data)\n"
    "3. Tekstur Tanah: ISRIC SoilGrids 2.0 (0-30 cm)\n"
    "4. Curah Hujan: CHIRPS v2.0 Global Annual (UCSB)\n\n"
    "SISTEM KOORDINAT:\n"
    "Proyeksi: Universal Transverse Mercator (UTM)\n"
    "Zona: 48S (EPSG: 32748) | Datum: WGS 1984\n\n"
    "Disusun: Tahun 2026"
)
meta_font = QFont("Arial", 6)
meta_lbl.setFont(meta_font)
meta_lbl.attemptMove(QgsLayoutPoint(223, 142, QgsUnitTypes.LayoutMillimeters))
meta_lbl.attemptResize(QgsLayoutSize(62, 52, QgsUnitTypes.LayoutMillimeters))
layout.addLayoutItem(meta_lbl)

# Add Layout to project
layout_manager.addLayout(layout)
project.write()

# 8. Export to PDF and PNG
print("\n7. Mengekspor Peta Hasil Layout (300 DPI)...")
exporter = QgsLayoutExporter(layout)

# Export PNG
png_output = f"{base_dir}/Peta_Kesesuaian_Kopi_Robusta_Lampung_A4.png"
png_settings = QgsLayoutExporter.ImageExportSettings()
png_settings.dpi = 300
res_png = exporter.exportToImage(png_output, png_settings)
if res_png == QgsLayoutExporter.Success:
    print(f" -> Berhasil diekspor ke Gambar PNG: {png_output}")
else:
    print(f" -> Gagal ekspor PNG: kode {res_png}")

# Export PDF
pdf_output = f"{base_dir}/Peta_Kesesuaian_Kopi_Robusta_Lampung_A4.pdf"
pdf_settings = QgsLayoutExporter.PdfExportSettings()
pdf_settings.dpi = 300
pdf_settings.rasterizeWholeImage = False
res_pdf = exporter.exportToPdf(pdf_output, pdf_settings)
if res_pdf == QgsLayoutExporter.Success:
    print(f" -> Berhasil diekspor ke Dokumen PDF: {pdf_output}")
else:
    print(f" -> Gagal ekspor PDF: kode {res_pdf}")

sys.stdout.flush()
qgs.exitQgis()
