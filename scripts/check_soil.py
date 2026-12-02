import sys
import osgeo.gdal as gdal
import numpy as np

ds = gdal.Open('C:/Users/SIAK/GIS_Kopi_Lampung/data_raw/soil/clay_0_5cm_lampung.tif')
arr = ds.GetRasterBand(1).ReadAsArray().astype(float)
valid = arr[arr > 0]
print(f"Shape: {arr.shape}")
print(f"Min: {valid.min():.1f} g/kg, Max: {valid.max():.1f} g/kg, Mean: {valid.mean():.1f} g/kg")
# SoilGrids stores texture fractions in g/kg (permille, 10 g/kg = 1%)
print(f"Dalam Persen: Min = {valid.min()/10:.1f}%, Max = {valid.max()/10:.1f}%, Mean = {valid.mean()/10:.1f}%")
sys.stdout.flush()
