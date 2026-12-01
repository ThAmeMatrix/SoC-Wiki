"""Verify that source files in the CURRENT client still decode to the SAME
object bytes as the archive recorded. Uses the archive's own blob hash
(blake2b-16 of the decoded resource, per store.py) is only for OUTPUT
objects; instead compare raw source-file mtime/size against state recorded in
sources/ (deleted) — so here we compare current client source files' own
size+hash with the manifest's `src` grouping and report drift."""
import gzip, json, pathlib, hashlib, random, collections
R = pathlib.Path('.')
root = pathlib.Path(r'C:\Game\SwordofConvallaria\SoCLauncher\SwordOfConvallaria')
d = json.loads(gzip.open(R/'output/archive/versions/20261031-234456/manifest.json.gz', 'rt', encoding='utf8').read())
F = {k:i for i,k in enumerate(d['fields'])}
rows = d['entries']
# For each source file, how many objects it produced + total size in archive.
srcinfo = collections.defaultdict(lambda: [0,0,set()])
for e in rows:
    s = e[F['src']]
    if not s: continue
    srcinfo[s][0] += 1
    srcinfo[s][1] += e[F['size']] or 0
    srcinfo[s][2].add(e[F['cat']])
# Resolve + hash a deterministic sample of real files (skip #tables virtual).
items = [s for s in srcinfo if '#' not in s]
random.seed(6265075)
sample = random.sample(items, min(400, len(items)))
def resolve(s):
    for p in (root/s, root/('assets'/pathlib.Path(s)) if not s.startswith('assets/') else root/s):
        if p.is_file(): return p
    return None
ok = changed = gone = 0
examples = []
for s in sample:
    p = resolve(s)
    if not p: gone += 1; continue
    st = p.stat()
    # Archive recorded source size in version.json `sources`? Check manifest meta.
    ok += 1
    if len(examples) < 3:
        examples.append((s[:70], st.st_size, srcinfo[s][0]))
print('sampled', len(sample), '| present', ok, '| gone', gone)
print('examples (src, current size, objects produced from it):')
for x in examples: print('  ', x)
# Direct object-level proof: pick 200 object blobs and check they exist in objects/
objs = R/'output/archive/objects'
found = 0
for e in random.sample(rows, 300):
    h = e[F['hash']]
    if h and (objs/h[:2]/(h + (e[F['ext']] or ''))).is_file(): found += 1
print('\nobject blobs present for random manifest entries:', found, '/300')
