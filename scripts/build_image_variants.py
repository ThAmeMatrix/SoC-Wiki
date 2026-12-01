"""Build lightweight web variants of heavy wiki images.

The offline archive keeps every original image untouched (portraits up to
3676x3500 / 12 MB). Served from GitHub Pages those originals made list pages
and detail pages download hundreds of MB. This script writes two derived sets
that the UI prefers when present, falling back to the original otherwise:

  assets/thumb/<dir>/<name>.webp    long side <= 480 px, used by cards / lists
  assets/display/<dir>/<name>.webp  width <= 1280 and height <= 2048 (long
                                    strips only cap the width), used by detail
                                    views and rich text; the lightbox and the
                                    download button still open the original.

A variant is only kept when it is meaningfully smaller than its source, so
small icons are never duplicated. The list of available variants is written to
data/image-variants.js for the front end.

    python -X utf8 scripts/build_image_variants.py            # incremental
    python -X utf8 scripts/build_image_variants.py --force    # rebuild all
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from concurrent.futures.process import BrokenProcessPool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / 'assets'
SOURCES = ('client', 'wiki')
THUMB_SIDE = 480
THUMB_QUALITY = 76
DISPLAY_WIDTH = 1280
DISPLAY_HEIGHT = 2048
DISPLAY_QUALITY = 78
THUMB_MIN_BYTES = 60 * 1024        # smaller covers are already cheap
DISPLAY_MIN_BYTES = 600 * 1024     # only heavy images get a display copy
KEEP_RATIO = 0.7                   # variant must be < 70 % of the source


def cover_refs() -> set[str]:
    """Images used as cards / list covers (page.image, avatar, portraits)."""
    text = (ROOT / 'data' / 'index.js').read_text('utf8')
    data = json.JSONDecoder().raw_decode(text[text.index('=') + 1:])[0]
    refs = set()
    for page in data.get('pages', []):
        for key in ('image', 'avatar'):
            if page.get(key):
                refs.add(page[key])
        for item in page.get('portraits') or []:
            if item.get('src'):
                refs.add(item['src'])
    return {r for r in refs if r.startswith(tuple(f'assets/{d}/' for d in SOURCES))}


def _variant(job):
    """Worker: returns (kind, rel, status, src_bytes, out_bytes).

    ``status`` starts with ``error:`` for per-file failures; a worker never
    raises on a bad image so one corrupt/huge source cannot kill the pool.
    """
    kind, rel, force = job
    src = ROOT / rel
    sub = Path(rel).relative_to('assets')
    out = ASSETS / kind / sub.with_suffix('.webp')
    try:
        src_size = src.stat().st_size
        if not force and out.is_file() and out.stat().st_mtime >= src.stat().st_mtime:
            return kind, rel, 'kept', src_size, out.stat().st_size
        from PIL import Image, ImageFile
        ImageFile.MAX_IMAGE_PIXELS = 200_000_000
        with Image.open(src) as im:
            if getattr(im, 'is_animated', False):
                return kind, rel, 'animated', src_size, 0
            w, h = im.size
            if kind == 'thumb':
                scale = min(1.0, THUMB_SIDE / max(w, h))
                quality = THUMB_QUALITY
            else:
                long_strip = h / max(1, w) > 2.2
                scale = min(1.0, DISPLAY_WIDTH / w) if long_strip else \
                    min(1.0, DISPLAY_WIDTH / w, DISPLAY_HEIGHT / h)
                quality = DISPLAY_QUALITY
            target = (max(1, round(w * scale)), max(1, round(h * scale)))
            # Decode at reduced size where Pillow supports draft() (JPEG etc.).
            # For WEBP/PNG the full frame is decoded; convert + resize in one
            # step so only one large pixel buffer is alive at a time.
            try:
                im.draft('RGB', target)
            except Exception:
                pass
            frame = im.convert('RGBA' if im.mode in ('P', 'LA', 'RGBA') else 'RGB')
            if target != frame.size:
                frame = frame.resize(target, Image.LANCZOS)
            out.parent.mkdir(parents=True, exist_ok=True)
            tmp = out.with_suffix('.tmp')
            try:
                frame.save(tmp, 'WEBP', quality=quality, method=4)
            finally:
                frame.close()
        size = tmp.stat().st_size
        if size >= src_size * KEEP_RATIO:
            tmp.unlink()
            if out.is_file():
                out.unlink()
            return kind, rel, 'not-smaller', src_size, 0
        os.replace(tmp, out)
        return kind, rel, 'built', src_size, size
    except Exception as exc:  # pragma: no cover - reported, never fatal
        return kind, rel, f'error: {type(exc).__name__}: {exc}', 0, 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--force', action='store_true', help='rebuild every variant')
    parser.add_argument('--workers', type=int, default=max(1, (os.cpu_count() or 2) - 1))
    args = parser.parse_args(argv)
    try:
        import PIL  # noqa: F401
    except ImportError:
        print('跳过图片变体：未安装 Pillow（pip install pillow）。')
        return 0
    # A process pool that spawns one worker per core can exhaust memory when
    # several 12 MB WEBPs are decoded at once; cap workers for image work.
    args.workers = max(1, min(args.workers, 4))

    covers = cover_refs()
    jobs = []
    for rel in sorted(covers):
        p = ROOT / rel
        if p.is_file() and p.suffix.lower() != '.gif' and p.stat().st_size > THUMB_MIN_BYTES:
            jobs.append(('thumb', rel, args.force))
    for d in SOURCES:
        for p in sorted((ASSETS / d).glob('*')):
            if p.is_file() and p.suffix.lower() in ('.webp', '.png', '.jpg', '.jpeg') \
                    and p.stat().st_size > DISPLAY_MIN_BYTES:
                jobs.append(('display', p.relative_to(ROOT).as_posix(), args.force))
    print(f'图片变体：缩略图候选 {sum(1 for j in jobs if j[0] == "thumb")} 张，'
          f'展示图候选 {sum(1 for j in jobs if j[0] == "display")} 张，{args.workers} 进程', flush=True)

    available = {'thumb': [], 'display': []}
    totals = {'thumb': [0, 0], 'display': [0, 0]}
    status_count = {}
    started = time.time()
    done = 0
    def collect(result):
        kind, rel, status, src_size, out_size = result
        status_count[status.split(':')[0]] = status_count.get(status.split(':')[0], 0) + 1
        if status in ('built', 'kept'):
            available[kind].append(rel[len('assets/'):])
            totals[kind][0] += src_size
            totals[kind][1] += out_size
        elif status.startswith('error'):
            print('  ', rel, status, flush=True)

    def run_pool(worker_count, pending):
        """Run jobs in a pool; on a broken pool retry the remaining ones in-process."""
        nonlocal done
        if worker_count <= 1:
            for job in pending:
                collect(_variant(job))
                done += 1
                if done % 100 == 0 or done == len(jobs):
                    print(f'  {done}/{len(jobs)}  {time.time() - started:5.0f}s', flush=True)
            return
        futures = {}
        processed = set()
        try:
            with ProcessPoolExecutor(max_workers=worker_count) as pool:
                for job in pending:
                    futures[pool.submit(_variant, job)] = job
                for fut in as_completed(futures):
                    job = futures[fut]
                    try:
                        result = fut.result()
                    except Exception as exc:
                        result = _variant(job)  # worker died: retry in-process
                    processed.add(job)
                    collect(result)
                    done += 1
                    if done % 100 == 0 or done == len(jobs):
                        print(f'  {done}/{len(jobs)}  {time.time() - started:5.0f}s', flush=True)
        except BrokenProcessPool:
            remaining = [job for job in pending if job not in processed]
            print(f'  进程池中断，剩余 {len(remaining)} 张改为单进程处理。', flush=True)
            run_pool(1, remaining)

    run_pool(args.workers, jobs)

    # Drop stale variants whose source no longer qualifies.
    keep = {(k, r) for k in available for r in available[k]}
    for kind in ('thumb', 'display'):
        base = ASSETS / kind
        if not base.is_dir():
            continue
        for p in base.rglob('*.webp'):
            rel = p.relative_to(base).as_posix()
            if not any((kind, rel.rsplit('.', 1)[0] + ext) in keep
                       for ext in ('.webp', '.png', '.jpg', '.jpeg')):
                p.unlink()

    for kind in available:
        available[kind].sort()
    manifest = {'v': 1, 'thumb': available['thumb'], 'display': available['display']}
    (ROOT / 'data' / 'image-variants.js').write_text(
        'window.WIKI_IMAGE_VARIANTS=' + json.dumps(manifest, ensure_ascii=False, separators=(',', ':')) + ';\n',
        'utf8')
    for kind in ('thumb', 'display'):
        src, out = totals[kind]
        print(f'{kind}: {len(available[kind])} 张，原图 {src / 1048576:.1f} MiB → 变体 {out / 1048576:.1f} MiB')
    print('状态：', status_count)
    print('已写入 data/image-variants.js')
    return 0


if __name__ == '__main__':
    sys.exit(main())
