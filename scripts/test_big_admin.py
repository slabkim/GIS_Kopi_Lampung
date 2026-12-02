import urllib.request
import json
import ssl

ssl_context = ssl._create_unverified_context()
url = "https://geoservices.big.go.id/rbi/rest/services/Hosted/Wilayah_Administrasi_Kabupaten__Kota/FeatureServer/0/query?where=1%3D1&outFields=WADMKK,WADMPR,NAMOBJ&f=json&resultRecordCount=10"

try:
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    with urllib.request.urlopen(req, timeout=15, context=ssl_context) as response:
        res = json.loads(response.read().decode())
        print("Fields:", [f['name'] for f in res.get('fields', [])])
        print("Features count:", len(res.get('features', [])))
        for f in res.get('features', [])[:3]:
            print(f['attributes'])
except Exception as e:
    print("Error:", e)
