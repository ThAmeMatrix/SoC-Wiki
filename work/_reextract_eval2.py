import gzip, json, pathlib
R = pathlib.Path('.')
d = json.loads(gzip.open(R/'output/archive/versions/20261031-234456/manifest.json.gz', 'rt', encoding='utf8').read())
print('fields', d['fields'])
print('entries', len(d['entries']), '| first 3:')
for e in d['entries'][:3]: print('  ', json.dumps(e, ensure_ascii=False)[:300])
