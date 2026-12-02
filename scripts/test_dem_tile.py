import sys
import osgeo.gdal as gdal

tile = 'Copernicus_DSM_COG_10_S05_00_E104_00_DEM'
url = f'/vsicurl/https://copernicus-dem-30m.s3.amazonaws.com/{tile}/{tile}.tif'
gdal.SetConfigOption('GDAL_HTTP_TIMEOUT', '15')
ds = gdal.Open(url)
if ds:
    print(f'SUCCESS: {tile} opened! Size: {ds.RasterXSize}x{ds.RasterYSize}')
else:
    print(f'Failed to open {tile}')
sys.stdout.flush()
