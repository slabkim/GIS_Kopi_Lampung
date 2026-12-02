import sys
import osgeo.gdal as gdal

print("Testing GDAL vsicurl...")
sys.stdout.flush()

url = '/vsicurl/https://files.isric.org/soilgrids/latest/data_aggregated/1000m/clay/clay_0-5cm_mean_1000.tif'
gdal.SetConfigOption('GDAL_HTTP_TIMEOUT', '15')
ds = gdal.Open(url)
if ds:
    print('SUCCESS! Dimensions:', ds.RasterXSize, ds.RasterYSize)
    print('Projection:', ds.GetProjection()[:60])
else:
    print('Failed to open')
sys.stdout.flush()
