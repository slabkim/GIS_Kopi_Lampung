import sys
from qgis.core import QgsApplication, QgsProject

QgsApplication.setPrefixPath("C:/PROGRA~1/QGIS42~1.2/apps/qgis", True)
qgs = QgsApplication([], False)
qgs.initQgis()

p = QgsProject.instance()
p.read("C:/Users/SIAK/GIS_Kopi_Lampung/Kesesuaian_Kopi_Robusta_Lampung.qgz")

for l in p.mapLayers().values():
    print(f"{l.name():<35} | CRS: {l.crs().authid():<10} | Extent: {l.extent().toString()}")
sys.stdout.flush()
