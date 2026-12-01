"""Remove ONLY archive derivatives that are rebuildable from the retained
objects/ + versions/ without any game client.

KEEP (irreplaceable): objects/ (old client build 6265075 sole copy),
versions/ (manifest + diff + report), library/ (hard-link VIEW that all
generators read for 配置表 — deleting it breaks 12 scripts and frees ~0 space).
DELETE: sources/ (per-source parse cache), thumbs/ (on-demand previews),
state.json (incremental scan state), index.json (auto-rebuilt by Store.index()).
"""
from __future__ import annotations
import pathlib, subprocess

R = pathlib.Path('output/archive')
tracked = set(subprocess.run(['git', 'ls-files'], capture_output=True, text=True,
                             encoding='utf8').stdout.splitlines())

def sz(p):
    if p.is_file(): return p.stat().st_size
    return sum(f.stat().st_size for f in p.rglob('*') if f.is_file())

targets = ['sources', 'thumbs', 'state.json', 'index.json']
freed = 0
for name in targets:
    p = R / name
    if not p.exists():
        print(f'  skip (absent)  {name}')
        continue
    rel = p.as_posix()
    if any(x == rel or x.startswith(rel + '/') for x in tracked):
        print(f'  REFUSE tracked  {name}')
        continue
    n = sz(p)
    count = sum(1 for f in p.rglob('*') if f.is_file()) if p.is_dir() else 1
    print(f'  will delete {n/1048576:8.2f} MB  {count:>5} files  {rel}')
    freed += n
print(f'\nTOTAL to free: {freed/1048576:.2f} MB')
