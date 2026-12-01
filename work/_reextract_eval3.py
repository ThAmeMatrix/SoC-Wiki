import gzip, json, pathlib, collections
R = pathlib.Path('.')
root = pathlib.Path(r'C:\Game\SwordofConvallaria\SoCLauncher\SwordOfConvallaria')
d = json.loads(gzip.open(R/'output/archive/versions/20261031-234456/manifest.json.gz', 'rt', encoding='utf8').read())
F = {k:i for i,k in enumerate(d['fields'])}
rows = d['entries']
print('entries', len(rows))
# Per-category bytes
cat = collections.defaultdict(lambda: [0,0])
for e in rows:
    cat[e[F['cat']]][0] += 1
    cat[e[F['cat']]][1] += e[F['size']] or 0
print('categories (count / GB):')
for k,(n,b) in sorted(cat.items(), key=lambda x:-x[1][1]):
    print(f'  {k:<12} {n:>7}  {b/1073741824:7.2f} GB')
# Unique source client files
srcs = {}
for e in rows:
    s = e[F['src']]
    if s: srcs.setdefault(s, 0); srcs[s] += 1
print('\nunique src files', len(srcs))
# Resolve each src against the current client (candidate prefixes)
cands = lambda s: [root/s, root/('assets'/pathlib.Path(s)) if not s.startswith('assets/') else root/s,
                   root/('SoC_Data'/pathlib.Path(s)) if not s.startswith('SoC_Data/') else root/s]
exist = miss = 0
miss_samples = []
for s in srcs:
    hit = next((p for p in cands(s) if p.is_file()), None)
    if hit: exist += 1
    else:
        miss += 1
        if len(miss_samples) < 6: miss_samples.append(s)
print(f'  still present in CURRENT client: {exist} ({exist/len(srcs)*100:.1f}%)')
print(f'  missing: {miss} ({miss/len(srcs)*100:.1f}%)  samples: {miss_samples}')
# How many archive OBJECTS (by bytes) come from missing srcs
lost_bytes = sum(e[F['size']] or 0 for e in rows if e[F['src']] and
                 not any(p.is_file() for p in cands(e[F['src']])))
total_bytes = sum(e[F['size']] or 0 for e in rows)
print(f'\nbytes sourced from MISSING client files: {lost_bytes/1073741824:.2f} GB / {total_bytes/1073741824:.2f} GB '
      f'({lost_bytes/total_bytes*100:.1f}%)')
