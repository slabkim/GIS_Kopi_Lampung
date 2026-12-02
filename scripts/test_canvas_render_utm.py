import sys
from qgis.core import (
    QgsApplication,
    QgsProject,
    QgsRasterLayer,
    QgsVectorLayer,
    QgsMapSettings,
    QgsMapRendererSequentialJob,
    QgsPalettedRasterRenderer,
    QgsPalLayerSettings,
    QgsVectorLayerSimpleLabeling,
    QgsTextFormat,
    QgsTextBufferSettings,
    QgsSimpleLineSymbolLayer,
    QgsSingleSymbolRenderer,
    QgsFillSymbol
)
from qgis.PyQt.QtCore import QSize
from qgis.PyQt.QtGui import QColor, QFont

QgsApplication.setPrefixPath("C:/PROGRA~1/QGIS42~1.2/apps/qgis", True)
qgs = QgsApplication([], False)
qgs.initQgis()

project = QgsProject.instance()
project.clear()

base_dir = "C:/Users/SIAK/GIS_Kopi_Lampung"
proc_dir = f"{base_dir}/data_processed"

# 1. Raster
suit_layer = QgsRasterLayer(f"{proc_dir}/kesesuaian_kopi_weighted_overlay.tif", "Kesesuaian")
classes = [
    QgsPalettedRasterRenderer.Class(1, QColor("#ef4444"), "N - Tidak Sesuai"),
    QgsPalettedRasterRenderer.Class(2, QColor("#eab308"), "S3 - Sesuai Marjinal"),
    QgsPalettedRasterRenderer.Class(3, QColor("#84cc16"), "S2 - Cukup Sesuai"),
    QgsPalettedRasterRenderer.Class(4, QColor("#15803d"), "S1 - Sangat Sesuai")
]
renderer = QgsPalettedRasterRenderer(suit_layer.dataProvider(), 1, classes)
suit_layer.setRenderer(renderer)

# 2. Vector
kab_layer = QgsVectorLayer(f"{proc_dir}/lampung_kabupaten_utm48s.geojson", "Batas Kabupaten", "ogr")

line_sym = QgsSimpleLineSymbolLayer(QColor("#0f172a"), 0.4)
fill_sym = QgsFillSymbol()
fill_sym.changeSymbolLayer(0, line_sym)
fill_sym.setColor(QColor(0, 0, 0, 0))
kab_layer.setRenderer(QgsSingleSymbolRenderer(fill_sym))

# Label
pal = QgsPalLayerSettings()
pal.fieldName = "KAB_KOTA"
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

settings = QgsMapSettings()
settings.setLayers([kab_layer, suit_layer])
settings.setDestinationCrs(suit_layer.crs())
ext = suit_layer.extent()
ext.grow(ext.width() * 0.03)
settings.setExtent(ext)
settings.setOutputSize(QSize(2000, 1800))
settings.setOutputDpi(300)
settings.setBackgroundColor(QColor("#f8fafc"))

job = QgsMapRendererSequentialJob(settings)
job.start()
job.waitForFinished()
out_img = f"{proc_dir}/test_render_utm.png"
job.renderedImage().save(out_img, "PNG")
print(f"Render berhasil: {out_img}")

qgs.exitQgis()
