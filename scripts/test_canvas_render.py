import sys
from qgis.core import (
    QgsApplication,
    QgsProject,
    QgsRasterLayer,
    QgsVectorLayer,
    QgsMapSettings,
    QgsMapRendererSequentialJob
)
from qgis.PyQt.QtCore import QSize
from qgis.PyQt.QtGui import QColor

QgsApplication.setPrefixPath("C:/PROGRA~1/QGIS42~1.2/apps/qgis", True)
qgs = QgsApplication([], False)
qgs.initQgis()

project = QgsProject.instance()
project.read("C:/Users/SIAK/GIS_Kopi_Lampung/Kesesuaian_Kopi_Robusta_Lampung.qgz")

layers = list(project.mapLayers().values())
print("Layers in project:", [l.name() for l in layers])

# Test rendering canvas
kab = [l for l in layers if "Batas" in l.name()][0]
suit = [l for l in layers if "Kesesuaian" in l.name()][0]

settings = QgsMapSettings()
settings.setLayers([kab, suit])
settings.setDestinationCrs(project.crs())
ext = kab.extent()
ext.grow(ext.width() * 0.05)
settings.setExtent(ext)
settings.setOutputSize(QSize(1800, 1600))
settings.setOutputDpi(300)
settings.setBackgroundColor(QColor("#f8fafc"))

job = QgsMapRendererSequentialJob(settings)
job.start()
job.waitForFinished()
out_img = "C:/Users/SIAK/GIS_Kopi_Lampung/data_processed/test_render_canvas.png"
job.renderedImage().save(out_img, "PNG")
print(f"Canvas render test saved: {out_img}")

qgs.exitQgis()
