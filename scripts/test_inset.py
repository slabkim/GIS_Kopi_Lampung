from qgis.core import *
from qgis.PyQt.QtCore import QSize
from qgis.PyQt.QtGui import QColor

QgsApplication.setPrefixPath("C:/PROGRA~1/QGIS42~1.2/apps/qgis", True)
qgs = QgsApplication([], False)
qgs.initQgis()

base_dir = "C:/Users/SIAK/GIS_Kopi_Lampung"
osm_url = "type=xyz&url=https://tile.openstreetmap.org/{z}/{x}/{y}.png&zmax=19&zmin=0"
osm_layer = QgsRasterLayer(osm_url, "OSM", "wms")

prov_path = f"{base_dir}/data_raw/admin/batas_provinsi_lampung.shp"
prov_layer = QgsVectorLayer(prov_path, "Provinsi Lampung", "ogr")

# Style Lampung as highlighted red/orange fill in inset
fill_sym = QgsFillSymbol.createSimple({
    'color': '239,68,68,160',  # semi-transparent red
    'outline_color': '#b91c1c',
    'outline_width': '1.0'
})
prov_layer.setRenderer(QgsSingleSymbolRenderer(fill_sym))

crs_geo = QgsCoordinateReferenceSystem("EPSG:4326")
ext_inset = QgsRectangle(101.5, -7.5, 107.5, -2.5)  # South Sumatra, Lampung, West Java, Banten

map_settings = QgsMapSettings()
map_settings.setLayers([prov_layer, osm_layer])
map_settings.setDestinationCrs(crs_geo)
map_settings.setExtent(ext_inset)
map_settings.setOutputSize(QSize(700, 480))
map_settings.setOutputDpi(200)
map_settings.setBackgroundColor(QColor("#dbeafe"))

out_inset = f"{base_dir}/data_processed/test_inset.png"
job = QgsMapRendererSequentialJob(map_settings)
job.start()
job.waitForFinished()
job.renderedImage().save(out_inset, "PNG")
print(f"Inset rendered: {out_inset}")

qgs.exitQgis()
