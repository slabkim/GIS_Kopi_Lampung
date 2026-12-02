import sys
import os

from qgis.core import (
    QgsApplication,
    QgsProject,
    QgsRasterLayer,
    QgsVectorLayer,
    QgsPalettedRasterRenderer,
    QgsSingleBandPseudoColorRenderer,
    QgsColorRampShader,
    QgsRasterShader,
    QgsPalLayerSettings,
    QgsVectorLayerSimpleLabeling,
    QgsTextFormat,
    QgsTextBufferSettings,
    QgsSimpleLineSymbolLayer,
    QgsSingleSymbolRenderer,
    QgsFillSymbol,
    QgsPrintLayout,
    QgsLayoutItemMap,
    QgsLayoutItemLabel,
    QgsLayoutItemLegend,
    QgsLayoutItemScaleBar,
    QgsLayoutItemPicture,
    QgsLayoutPoint,
    QgsLayoutSize,
    QgsUnitTypes,
    QgsCoordinateReferenceSystem,
    QgsLayoutExporter
)
from qgis.PyQt.QtCore import QSize, Qt
from qgis.PyQt.QtGui import QColor, QFont

print("Inisialisasi QGIS Application...")
sys.stdout.flush()

QgsApplication.setPrefixPath("C:/PROGRA~1/QGIS42~1.2/apps/qgis", True)
qgs = QgsApplication([], False)
qgs.initQgis()

project = QgsProject.instance()
project.clear()
project.setTitle("Kesesuaian Lahan Kopi Robusta Provinsi Lampung")

# Set Project CRS to UTM 48S (EPSG:32748)
crs_utm = QgsCoordinateReferenceSystem("EPSG:32748")
project.setCrs(crs_utm)

base_dir = "C:/Users/SIAK/GIS_Kopi_Lampung"
proc_dir = f"{base_dir}/data_processed"
raw_dir = f"{base_dir}/data_raw"

# 1. Add Basemap (OpenStreetMap XYZ)
print("1. Menambahkan Basemap OpenStreetMap...")
osm_url = "type=xyz&url=https://tile.openstreetmap.org/{z}/{x}/{y}.png&zmax=19&zmin=0"
osm_layer = QgsRasterLayer(osm_url, "OpenStreetMap Standard", "wms")
if osm_layer.isValid():
    project.addMapLayer(osm_layer, False)

# 2. Add DEM Lampung
print("2. Menambahkan Layer DEM Lampung...")
dem_path = f"{proc_dir}/dem_utm48s_100m.tif"
dem_layer = QgsRasterLayer(dem_path, "Elevasi (DEM 100m)")
project.addMapLayer(dem_layer, False)

# 3. Add Soil Texture
print("3. Menambahkan Layer Tekstur Tanah...")
soil_path = f"{proc_dir}/soil_utm48s_100m.tif"
soil_layer = QgsRasterLayer(soil_path, "Tekstur Tanah (SoilGrids)")
project.addMapLayer(soil_layer, False)

# 4. Add CHIRPS Rainfall
print("4. Menambahkan Layer Curah Hujan Tahunan...")
chirps_path = f"{proc_dir}/chirps_utm48s_100m.tif"
chirps_layer = QgsRasterLayer(chirps_path, "Curah Hujan (CHIRPS)")
project.addMapLayer(chirps_layer, False)

# 5. Add Suitability Raster (Weighted Overlay) - PRIMARY THEMATIC
print("5. Menambahkan & Menata Gaya Layer Kesesuaian Kopi (MCE)...")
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
suit_layer.setOpacity(0.75) # 75% opacity so basemap and terrain peek through nicely
project.addMapLayer(suit_layer, False)

# 6. Add Administrative Boundary (Top Layer)
print("6. Menambahkan & Menata Gaya Batas Kabupaten...")
kab_path = f"{proc_dir}/lampung_kabupaten_rekap.geojson"
kab_layer = QgsVectorLayer(kab_path, "Batas Kabupaten Lampung", "ogr")

# Transparent fill with solid dark outline (0.4 mm)
line_sym = QgsSimpleLineSymbolLayer(QColor("#0f172a"), 0.4)
fill_sym = QgsFillSymbol()
fill_sym.changeSymbolLayer(0, line_sym)
fill_sym.setColor(QColor(0, 0, 0, 0)) # transparent
kab_layer.setRenderer(QgsSingleSymbolRenderer(fill_sym))

# Toponym Labels with White Halo
pal = QgsPalLayerSettings()
pal.fieldName = "KAB_KOTA"
pal.isExpression = False

tf = QgsTextFormat()
font = QFont("Arial", 8)
font.setBold(True)
tf.setFont(font)
tf.setColor(QColor("#0f172a"))

buf = QgsTextBufferSettings()
buf.setEnabled(True)
buf.setSize(1.0)
buf.setColor(QColor("#ffffff"))
tf.setBuffer(buf)

pal.setFormat(tf)
kab_layer.setLabeling(QgsVectorLayerSimpleLabeling(pal))
kab_layer.setLabelsEnabled(True)
project.addMapLayer(kab_layer, False)

# Set Layer Tree Order (Top to Bottom)
root = project.layerTreeRoot()
root.clear()
root.addLayer(kab_layer)
root.addLayer(suit_layer)
root.addLayer(dem_layer)
root.addLayer(soil_layer)
root.addLayer(chirps_layer)
root.addLayer(osm_layer)

# Enable kab_layer and suit_layer and osm_layer by default
for node in root.children():
    name = node.name()
    if name in ["Batas Kabupaten Lampung", "Kesesuaian Lahan Kopi Robusta (MCE)", "OpenStreetMap Standard"]:
        node.setItemVisibilityChecked(True)
    else:
        node.setItemVisibilityChecked(False)

# Save QGIS Project File
project_file = f"{base_dir}/Kesesuaian_Kopi_Robusta_Lampung.qgz"
project.write(project_file)
print(f"\nProyek QGIS berhasil disimpan ke: {project_file}")
sys.stdout.flush()

qgs.exitQgis()
