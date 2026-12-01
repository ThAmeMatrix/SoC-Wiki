import sys, json, pathlib
sys.path.insert(0, str(pathlib.Path('scripts').resolve()))
from socdecode import client
root = pathlib.Path(r'C:\Game\SwordofConvallaria\SoCLauncher\SwordOfConvallaria')
try:
    d = json.loads(client.text_assets(root / 'assets/resource_version.unity3d')['resource_version'])
    print('CURRENT client change_number:', d.get('change_number'))
    print('full:', json.dumps(d, ensure_ascii=False)[:300])
except Exception as e:
    print('decode failed:', type(e).__name__, e)
# compare with archive record
v = json.loads((pathlib.Path('output/archive/versions/20261031-234456/version.json')).read_text('utf8'))
print('ARCHIVE recorded change_number:', v.get('game', {}).get('changeNumber'))
