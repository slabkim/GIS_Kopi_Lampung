from qgis.core import *
QgsApplication.setPrefixPath("C:/PROGRA~1/QGIS42~1.2/apps/qgis", True)
qgs = QgsApplication([], False)
qgs.initQgis()

crs_utm = QgsCoordinateReferenceSystem("EPSG:32748")
crs_geo = QgsCoordinateReferenceSystem("EPSG:4326")
xform_geo_to_utm = QgsCoordinateTransform(crs_geo, crs_utm, QgsProject.instance())

kab = QgsVectorLayer("C:/Users/SIAK/GIS_Kopi_Lampung/data_raw/admin/batas_kabupaten_lampung.shp", "kab", "ogr")
xform_kab_to_utm = QgsCoordinateTransform(kab.crs(), crs_utm, QgsProject.instance())
ext_utm = xform_kab_to_utm.transformBoundingBox(kab.extent())
ext_utm.grow(ext_utm.width() * 0.10)

map_x = 60
map_y = 60
map_w = 2520
map_h = 2480 - 120  # 2360

def geo_to_pixel(lon, lat):
    pt_utm = xform_geo_to_utm.transform(lon, lat)
    # fraction in extent
    fx = (pt_utm.x() - ext_utm.xMinimum()) / ext_utm.width()
    fy = (ext_utm.yMaximum() - pt_utm.y()) / ext_utm.height()
    px = map_x + fx * map_w
    py = map_y + fy * map_h
    return px, py

print("Testing Grid Ticks:")
for lon in [104.0, 104.5, 105.0, 105.5, 106.0]:
    px, _ = geo_to_pixel(lon, -5.0)
    print(f"Lon {lon}: px = {px:.1f} (valid: {map_x <= px <= map_x + map_w})")

for lat in [-4.0, -4.5, -5.0, -5.5, -6.0]:
    _, py = geo_to_pixel(105.0, lat)
    print(f"Lat {lat}: py = {py:.1f} (valid: {map_y <= py <= map_y + map_h})")

qgs.exitQgis()
