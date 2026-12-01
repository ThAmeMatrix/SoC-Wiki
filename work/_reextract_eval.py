"""Sample the archive manifest and check how many of its objects still exist
byte-identically in the CURRENT game client (6356725). This measures whether
deleting objects/ is recoverable from the installed client."""
import gzip, json, pathlib, hashlib, random, sys
R = pathlib.Path('.')
man = R/'output/archive/versions/20261031-234456/manifest.json.gz'
root = pathlib.Path(r'C:\Game\SwordofConvallaria\SoCLauncher\SwordOfConvallaria')
data = json.loads(gzip.open(man, 'rt', encoding='utf8').read())
print('manifest type', type(data).__name__)
if isinstance(data, dict):
    print('keys', list(data.keys())[:8])
    entries = data.get('entries') or data.get('files') or data.get('items') or []
    if isinstance(entries, dict):
        items = [(k, v) for k, v in entries.items()]
    else:
        items = [(e.get('path') or e.get('p'), e) for e in entries]
else:
    items = [(e.get('path') or e.get('p'), e) for e in data]
print('entries', len(items), '| sample', json.dumps(items[:2], ensure_ascii=False)[:400])
# Resolve the hash field name
if items:
    _, first = items[0]
    print('entry keys', list(first.keys())[:14] if isinstance(first, dict) else type(first))
