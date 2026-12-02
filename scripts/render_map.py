import sys
import os

from qgis.core import (
    QgsApplication,
    QgsProject,
    QgsRasterLayer,
    QgsVectorLayer,
    QgsColorRampShader,
    QgsRasterShader,
    QgsSingleBandPseudoColorRenderer,
    QgsPalettedRasterRenderer,
    QgsMapSettings,
    QgsMapRendererSequentialJob,
    QgsPalLayerSettings,
    QgsVectorLayerSimpleLabeling,
    QgsTextFormat,
    QgsTextBufferSettings,
    QgsSimpleLineSymbolLayer,
    QgsSingleSymbolRenderer,
    QgsFillSymbol
)
from qgis.PyQt.QtCore import QSize, Qt
from qgis.PyQt.QtGui import QColor, QFont

# Initialize QGIS Application
QgsApplication.setPrefixPath("C:/PROGRA~1/QGIS42~1.2/apps/qgis", True)
qgs = QgsApplication([], False)
qgs.initQgis()

project = QgsProject.instance()

base_dir = "C:/Users/SIAK/GIS_Kopi_Lampung"
proc_dir = f"{base_dir}/data_processed"

print("1. Menyiapkan Layer Raster Kesesuaian...")
raster_path = f"{proc_dir}/kesesuaian_kopi_weighted_overlay.tif"
raster_layer = QgsRasterLayer(raster_path, "Kesesuaian Lahan Kopi Robusta")

# Style Raster: 4=S1 (Hijau Tua), 3=S2 (Hijau Muda), 2=S3 (Kuning), 1=N (Merah)
classes = [
    QgsPalettedRasterRenderer.Class(1, QColor("#ef4444"), "N - Tidak Sesuai"),
    QgsPalettedRasterRenderer.Class(2, QColor("#eab308"), "S3 - Sesuai Marjinal"),
    QgsPalettedRasterRenderer.Class(3, QColor("#84cc16"), "S2 - Cukup Sesuai"),
    QgsPalettedRasterRenderer.Class(4, QColor("#15803d"), "S1 - Sangat Sesuai")
]
renderer = QgsPalettedRasterRenderer(raster_layer.dataProvider(), 1, classes)
raster_layer.setRenderer(renderer)
project.addMapLayer(raster_layer)

print("2. Menyiapkan Layer Vektor Batas Kabupaten...")
vector_path = f"{proc_dir}/lampung_kabupaten_rekap.geojson"
vector_layer = QgsVectorLayer(vector_path, "Batas Kabupaten", "ogr")

# Vector Symbology: Transparent fill, bold dark outline
line_sym = QgsSimpleLineSymbolLayer(QColor("#1f2937"), 0.5)
fill_sym = QgsFillSymbol()
fill_sym.changeSymbolLayer(0, line_sym)
fill_sym.setColor(QColor(0, 0, 0, 0)) # No brush / transparent
vector_layer.setRenderer(QSingleSymbolRenderer(fill_sym) if 'QSingleSymbolRenderer' in dir() else QgsSingleSymbolRenderer(fill_sym))

# Vector Labels: Kabupaten name with white buffer halo
pal = QgsPalLayerSettings()
pal.fieldName = "KAB_KOTA"
pal.isExpression = False

tf = QgsTextFormat()
font = QFont("Arial", 9)
font.setBold(True)
tf.setFont(font)
tf.setColor(QColor("#111827"))

# Halo Buffer
buf = QgsTextBufferSettings()
buf.setEnabled(True)
buf.setSize(1.2)
buf.setColor(QColor("#ffffff"))
tf.setBuffer(buf)

pal.setFormat(tf)
vector_layer.setLabeling(QgsVectorLayerSimpleLabeling(pal))
vector_layer.setLabelsEnabled(True)
project.addMapLayer(vector_layer)

print("3. Merender Peta Resolusi Tinggi (300 DPI)...")
settings = QgsMapSettings()
settings.setLayers([vector_layer, raster_layer])
settings.setDestinationCrs(raster_layer.crs())

extent = raster_layer.extent()
extent.grow(extent.width() * 0.05)
settings.setExtent(extent)
settings.setOutputSize(QSize(2400, 2400))
settings.setOutputDpi(300)
settings.setBackgroundColor(QColor("#f8fafc"))

output_img = f"{proc_dir}/peta_kesesuaian_kopi_lampung.png"
job = QgsMapRendererSequentialJob(settings)
job.start()
job.waitForFinished()
job.renderedImage().save(output_img, "PNG")

print(f"Peta resolusi tinggi berhasil disimpan ke: {output_img}")

qgs.exitQgis()
