import pathlib, json, os
R = pathlib.Path('.')
# 1. Recorded client root + version from the archive.
cu = json.loads((R/'output/client-update.json').read_text('utf8'))
print('client-update.json:', json.dumps(cu, ensure_ascii=False)[:300])
vdir = R/'output/archive/versions'
for d in sorted(vdir.iterdir()):
    vf = d/'version.json'
    if vf.exists():
        v = json.loads(vf.read_text('utf8'))
        print('\nversion.json:', json.dumps({k:v.get(k) for k in v if k in
              ('id','game','gameRoot','root','resourceVersion','clientVersion','durationSeconds','parentId','createdAt','counts','stats')},
              ensure_ascii=False)[:600])
        print('all keys:', list(v.keys())[:30])
# 2. Is the client still there?
root = cu.get('gameRoot') or cu.get('game_root') or cu.get('root') or cu.get('path')
if not root:
    for k, val in cu.items():
        if isinstance(val, str) and ('Game' in val or ':' in val): root = val; break
print('\nclient root resolved:', root)
if root:
    p = pathlib.Path(root)
    print('  exists:', p.exists(), '| is_dir:', p.is_dir())
    if p.exists():
        for rel in ['assets/lua/lua_db.unity3d',
                    'SoC_Data/Plugins/x86_64/slua.dll',
                    'assets/resource_version.unity3d',
                    'assets/asset_bundle.unity3d']:
            q = p/rel
            print(f'  {rel:<48} exists={q.exists()} size={q.stat().st_size if q.exists() else 0}')
        # resource version file content if it is readable text
        rv = p/'assets/resource_version.unity3d'
        if rv.exists():
            print('  resource_version head:', rv.read_bytes()[:80])
