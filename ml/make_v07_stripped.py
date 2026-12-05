"""v0.7 training data: one approximately skull-stripped copy of EVERY 2D training image (all four classes alike).

Purpose: in v0.6 the only skull-stripped / BraTS-style training images were glioma (BraTS-GLI) and normal (IXI-stripped),
so "stripped tumour -> glioma" was a usable shortcut. Giving every 2D image of every class a stripped copy makes the
stripped style class-balanced. Training images only; external cohorts and the hold-out are never read.

Stripping (deterministic, 2D): grayscale -> Otsu threshold -> largest component -> fill holes -> erode by 4% of the
short side (kept only if >= 20% of the mask survives) -> zero outside; then, as in the 3D render rule, clip the nonzero
pixels to their 1st-99th percentile and rescale to 0-255 (8-bit PNG, native size).

  python ml/make_v07_stripped.py --root C:/neuro --out C:/neuro/datasets/v07-stripped
Writes <out>/images/<sha256 of source>.png and <out>/manifest.json (source_sha, path, label, sha256, phash).
"""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

from audit_dataset import fingerprint
from train_v05 import load_pool, otsu


def strip(gray):
    t = otsu(gray.ravel())
    mask = gray > t
    labels, n = ndimage.label(mask)
    if n == 0:
        return None
    sizes = ndimage.sum(mask, labels, range(1, n + 1))
    mask = ndimage.binary_fill_holes(labels == (1 + int(np.argmax(sizes))))
    radius = max(1, int(0.04 * min(gray.shape)))
    eroded = ndimage.binary_erosion(mask, iterations=radius)
    mask = eroded if eroded.sum() > 0.2 * mask.sum() else mask
    out = gray.astype(np.float32) * mask
    nz = out[out > 0]
    if nz.size < 100:
        return None
    lo, hi = np.percentile(nz, [1, 99])
    if hi <= lo:
        return None
    return np.where(out > 0, np.clip((out - lo) / (hi - lo), 0, 1) * 255, 0).astype(np.uint8)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--root', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True)
    args = p.parse_args()
    (args.out / 'images').mkdir(parents=True, exist_ok=True)
    pool, _ = load_pool(args.root)
    rows, failed = [], 0
    for r in pool:
        with Image.open(args.root / r['path']) as im:
            gray = np.asarray(im.convert('L'))
        img = strip(gray)
        if img is None:
            failed += 1
            continue
        path = args.out / 'images' / f"{r['sha']}.png"
        Image.fromarray(img, 'L').save(path)
        digest, phash = fingerprint(path)
        rows.append({'source_sha': r['sha'], 'path': path.relative_to(args.out).as_posix(), 'label': r['label'], 'source': r['source'],
                     'input_sha256': digest, 'phash': f'{phash:016x}'})
    (args.out / 'manifest.json').write_text(json.dumps(rows))
    summary = {'source_images': len(pool), 'stripped_images': len(rows), 'failed': failed,
               'by_label': {int(k): sum(r['label'] == k for r in rows) for k in range(4)}}
    (args.out / 'summary.json').write_text(json.dumps(summary, indent=1))
    print(json.dumps(summary))


if __name__ == '__main__':
    main()
