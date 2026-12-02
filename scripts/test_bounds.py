from qgis.core import *
QgsApplication.setPrefixPath("C:/PROGRA~1/QGIS42~1.2/apps/qgis", True)
qgs = QgsApplication([], False)
qgs.initQgis()

kab = QgsVectorLayer("C:/Users/SIAK/GIS_Kopi_Lampung/data_raw/admin/batas_kabupaten_lampung.shp", "kab", "ogr")
crs_utm = QgsCoordinateReferenceSystem("EPSG:32748")
crs_geo = QgsCoordinateReferenceSystem("EPSG:4326")
xform = QgsCoordinateTransform(kab.crs(), crs_utm, QgsProject.instance())
ext_utm = xform.transformBoundingBox(kab.extent())
ext_utm.grow(ext_utm.width() * 0.10)
print(f"UTM Bounds: X [{ext_utm.xMinimum():.1f}, {ext_utm.xMaximum():.1f}], Y [{ext_utm.yMinimum():.1f}, {ext_utm.yMaximum():.1f}]")

xform_back = QgsCoordinateTransform(crs_utm, crs_geo, QgsProject.instance())
pt_ll = xform_back.transform(ext_utm.xMinimum(), ext_utm.yMinimum())
pt_ur = xform_back.transform(ext_utm.xMaximum(), ext_utm.yMaximum())
print(f"Geo Bounds: Lon [{pt_ll.x():.3f}, {pt_ur.x():.3f}], Lat [{pt_ll.y():.3f}, {pt_ur.y():.3f}]")

qgs.exitQgis()
