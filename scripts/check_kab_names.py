import json
import osgeo.ogr as ogr

with open("C:/Users/SIAK/GIS_Kopi_Lampung/web/data/rekap_kesesuaian_kabupaten.json") as f:
    stats = json.load(f)
print("Stats kab names:")
for s in stats:
    print("  *", s["kabupaten"])

ds = ogr.Open("C:/Users/SIAK/GIS_Kopi_Lampung/data_raw/admin/batas_kabupaten_lampung.shp")
layer = ds.GetLayer()
print("\nBIG shapefile names:")
for f in layer:
    print("  *", f.GetField("NAMOBJ"), "| WADMKK:", f.GetField("WADMKK"), "| KAB_KOTA:", f.GetField("KAB_KOTA"))
