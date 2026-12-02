import json

with open("C:/Users/SIAK/GIS_Kopi_Lampung/data_raw/admin/lampung_provinsi.geojson", "r", encoding="utf-8") as f:
    data = json.load(f)

min_x, min_y = float('inf'), float('inf')
max_x, max_y = float('-inf'), float('-inf')

def update_bbox(coords):
    global min_x, min_y, max_x, max_y
    if isinstance(coords[0], (int, float)):
        x, y = coords[0], coords[1]
        min_x = min(min_x, x)
        max_x = max(max_x, x)
        min_y = min(min_y, y)
        max_y = max(max_y, y)
    else:
        for sub in coords:
            update_bbox(sub)

for feat in data['features']:
    geom = feat['geometry']
    update_bbox(geom['coordinates'])

print(f"Bounding Box Lampung:")
print(f"Min Longitude (West): {min_x:.4f}")
print(f"Min Latitude (South): {min_y:.4f}")
print(f"Max Longitude (East): {max_x:.4f}")
print(f"Max Latitude (North): {max_y:.4f}")
