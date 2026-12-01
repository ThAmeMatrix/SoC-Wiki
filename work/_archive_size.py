import pathlib, os, collections
R = pathlib.Path('output/archive')
def walk(p):
    for f in p.rglob('*'):
        if f.is_file():
            try: yield f, f.stat()
            except OSError: pass
print('=== 各子项：逻辑大小 / 去重后实际占用 / 文件数 ===')
seen_all = {}
for name in ['objects', 'library', 'versions', 'sources', 'thumbs']:
    p = R/name
    if not p.exists(): continue
    logical = 0; n = 0; unique = 0; local = set()
    for f, st in walk(p):
        logical += st.st_size; n += 1
        key = (st.st_dev, st.st_ino)
        local.add(key)
        seen_all.setdefault(key, st.st_size)
    unique = sum(seen_all[k] for k in local)
    print(f'  {name:<10} logical={logical/1073741824:7.2f} GB  unique-in-dir={unique/1073741824:7.2f} GB  files={n}')
for name in ['state.json', 'index.json']:
    p = R/name
    if p.exists(): print(f'  {name:<10} {p.stat().st_size/1048576:8.2f} MB')
print('\n=== 全 archive 去重后真实占用 ===')
allkeys = {}
for f, st in walk(R): allkeys[(st.st_dev, st.st_ino)] = st.st_size
print('  unique bytes', round(sum(allkeys.values())/1073741824, 2), 'GB',
      '| unique files', len(allkeys))
print('\n=== objects 硬链接计数抽样（>1 表示 library 也指向它） ===')
cnt = collections.Counter()
for f, st in walk(R/'objects'): cnt[st.st_nlink] += 1
print(' ', dict(cnt.most_common(6)))
print('\n=== sources / thumbs / state / index 明细 ===')
for name in ['sources', 'thumbs']:
    p = R/name
    if p.exists():
        fs = list(walk(p))
        print(f'  {name}: {len(fs)} files, {sum(s.st_size for _,s in fs)/1048576:.1f} MB, top:')
        for f, s in sorted(fs, key=lambda x: -x[1].st_size)[:4]:
            print(f'     {s.st_size/1048576:8.2f} MB  {f.as_posix()[:90]}')
