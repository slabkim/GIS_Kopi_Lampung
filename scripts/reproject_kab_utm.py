import osgeo.gdal as gdal

src_geo = "C:/Users/SIAK/GIS_Kopi_Lampung/data_processed/lampung_kabupaten_rekap.geojson"
dst_geo = "C:/Users/SIAK/GIS_Kopi_Lampung/data_processed/lampung_kabupaten_utm48s.geojson"

ds = gdal.VectorTranslate(
    dst_geo,
    src_geo,
    dstSRS="EPSG:32748",
    srcSRS="EPSG:4326",
    reproject=True
)
ds = None
print("Reproject kabupaten ke UTM 48S berhasil!")
