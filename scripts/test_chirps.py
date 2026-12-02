import sys
import osgeo.gdal as gdal

url = '/vsicurl/https://data.chc.ucsb.edu/products/CHIRPS-2.0/global_annual/tifs/chirps-v2.0.2023.tif'
gdal.SetConfigOption('GDAL_HTTP_TIMEOUT', '15')
ds = gdal.Open(url)
if ds:
    print(f'SUCCESS: CHIRPS opened! Size: {ds.RasterXSize}x{ds.RasterYSize}')
else:
    print('Failed to open CHIRPS')
sys.stdout.flush()
