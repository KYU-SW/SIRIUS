"""v0.8 amendment 3: re-make the skull-stripped MEN-RT renders with a quality gate (before any training).

Visual QA of the first render (ml/render_v08_menrt.py) showed that brain_mask_3d, tuned on non-contrast IXI T1, often fails on
contrast-enhanced, non-stripped MEN-RT T1c: bright scalp/dura/vessels stay connected to the brain, so the mask keeps the scalp
ring or fragments of brain. Such images are not 'skull-stripped meningioma' and would teach artefacts.

Fix (native 'menrt' renders unchanged):
  1. for each patient, brain_mask_3d-style masks are computed with core erosion 5, 8 and 11 mm (dilated back by the same
     distance within the foreground, then 8 mm closing and hole filling exactly as in render_v06_training.brain_mask_3d);
  2. the mask is united with the GTV (extra-axial tumour kept);
  3. per selected slice, quality gate: solidity (mask area / convex-hull area) >= 0.85 AND mask area / head area in
     [0.45, 0.95] (head = Otsu foreground, holes filled) AND median intensity of the mask's outer 3 mm band <= 1.1 x the
     median of its interior (GTV excluded from both; rejects residual scalp fat / dura); the erosion radius with the most passing slices is used
     (ties -> smaller radius);
  4. only slices passing the gate get a stripped render (same rendering rule on the stripped volume); others get none.
Labels, patients, folds unchanged; patients without any passing slice keep their native renders only.

  python ml/restrip_v08_menrt.py --zip <training zip> --fix-zip <0402 zip> --root C:/neuro/datasets/v08 --workers 4
Rewrites <root>/images/menrt-stripped/, <root>/manifest.json and adds 'restrip' to <root>/render_summary.json.
"""
import argparse
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import nibabel as nb
import numpy as np
from scipy import ndimage
from scipy.spatial import ConvexHull

from render_v06_training import _dilate, _erode, load_nifti, otsu_threshold, render_slice, save, window
from render_v08_menrt import members_of

RADII = (5.0, 8.0, 11.0)
ZIPS = {}


def mask_with(vol, fg, zooms, r):
    core = _erode(fg, r, zooms)
    labels, n = ndimage.label(core)
    if n == 0:
        return None
    sizes = ndimage.sum(core, labels, range(1, n + 1))
    brain = labels == (1 + int(np.argmax(sizes)))
    brain = _dilate(brain, r, zooms) & fg
    brain = _erode(_dilate(brain, 8.0, zooms), 8.0, zooms)
    brain = ndimage.binary_fill_holes(brain)
    for k in range(brain.shape[2]):
        brain[:, :, k] = ndimage.binary_fill_holes(brain[:, :, k])
    return brain


def solidity(m):
    pts = np.argwhere(m)
    if len(pts) < 10:
        return 0.0
    try:
        return float(m.sum() / ConvexHull(pts).volume)
    except Exception:
        return 0.0


def gate(brain_slice, head_slice, img, gtv_slice, zooms):
    area = brain_slice.sum()
    head = head_slice.sum()
    if head == 0 or area == 0:
        return False
    if not (solidity(brain_slice) >= 0.85 and 0.45 <= area / head <= 0.95):
        return False
    # residual scalp fat / dura: the outer 3 mm band of the mask (tumour excluded) must not be brighter than the interior
    inner = ndimage.distance_transform_edt(brain_slice, sampling=zooms[:2]) > 3.0
    band = brain_slice & ~inner & ~gtv_slice
    core = inner & ~gtv_slice
    if band.sum() < 10 or core.sum() < 10:
        return False
    return float(np.median(img[band])) <= 1.1 * float(np.median(img[core]))


def work(job):
    pid, case, slices, zpaths, root = job
    if not ZIPS:
        for k, p in zpaths.items():
            ZIPS[k] = members_of(Path(p))
    members = dict(ZIPS['main'])
    members.update(ZIPS.get('fix', {}))
    zt, nt = members[(case, 't1c')]
    zg, ng = members[(case, 'gtv')]
    t1 = nb.as_closest_canonical(load_nifti(zt.read(nt)))
    gt = nb.as_closest_canonical(load_nifti(zg.read(ng)))
    vol = np.asarray(t1.dataobj, dtype=np.float32)
    lab = np.asarray(gt.dataobj) > 0
    zooms = tuple(float(z) for z in t1.header.get_zooms()[:3])
    fg = vol > otsu_threshold(vol[vol > 0])
    head = fg.copy()
    for k in range(head.shape[2]):
        head[:, :, k] = ndimage.binary_fill_holes(head[:, :, k])
    best = None
    for r in RADII:
        b = mask_with(vol, fg, zooms, r)
        if b is None:
            continue
        b = b | lab
        ok = [i for i in slices if gate(b[:, :, i], head[:, :, i] | b[:, :, i], vol[:, :, i], lab[:, :, i], zooms)]
        if best is None or len(ok) > len(best[1]):
            best = (r, ok, b)
    rows = []
    if best and best[1]:
        r, ok, b = best
        stripped = vol * b
        slo, shi = window(stripped)
        for i in ok:
            row = save(render_slice(stripped, i, slo, shi), Path(root) / 'images' / 'menrt-stripped' / f'{pid}_{i:03d}.png', Path(root))
            rows.append({**row, 'label': 1, 'source': 'menrt-stripped', 'subject': f'menrt-{pid}'})
    return pid, (best[0] if best and best[1] else None), len(slices), rows


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--zip', type=Path, required=True)
    p.add_argument('--fix-zip', type=Path)
    p.add_argument('--root', type=Path, required=True)
    p.add_argument('--workers', type=int, default=4)
    args = p.parse_args()
    root = args.root
    rows = json.loads((root / 'manifest.json').read_text())
    native = [r for r in rows if r['source'] == 'menrt']
    old = root / 'images' / 'menrt-stripped'
    if old.exists():
        for f in old.glob('*.png'):
            f.unlink()
    by_pid = {}
    for r in native:
        pid = r['subject'].split('-', 1)[1]
        by_pid.setdefault(pid, []).append(int(Path(r['path']).stem.split('_')[1]))
    main_members = members_of(args.zip)
    cases = {}
    for (case, kind) in main_members:
        cases.setdefault(case.split('-')[3], set()).add(case)
    zpaths = {'main': str(args.zip)}
    if args.fix_zip:
        zpaths['fix'] = str(args.fix_zip)
    jobs = [(pid, min(cases[pid], key=lambda c: int(c.split('-')[4])), sorted(s), zpaths, str(root)) for pid, s in sorted(by_pid.items())]
    new, radius, kept = [], Counter(), Counter()
    with ProcessPoolExecutor(args.workers) as ex:
        for n, (pid, r, total, out) in enumerate(ex.map(work, jobs, chunksize=2), start=1):
            new.extend(out)
            radius[str(r)] += 1
            kept['slices_total'] += total
            kept['slices_kept'] += len(out)
            if n % 50 == 0:
                print(n, dict(radius), dict(kept), flush=True)
    (root / 'manifest.json').write_text(json.dumps(native + new))
    summary = json.loads((root / 'render_summary.json').read_text())
    summary['restrip'] = {'rule': 'amendment 3 (reports/v08-training-config.json): erosion radius in {5,8,11} mm chosen per patient by '
                                  'most slices passing the gate (solidity >= 0.85, mask/head area in [0.45, 0.95]); only passing slices get a stripped render',
                          'patients_by_radius': dict(radius), 'native_slices': kept['slices_total'], 'stripped_slices_kept': kept['slices_kept'],
                          'patients_with_stripped': len({r['subject'] for r in new})}
    summary['menrt']['stripped_images_rendered'] = len(new)
    (root / 'render_summary.json').write_text(json.dumps(summary, indent=1))
    print(json.dumps(summary['restrip']), flush=True)


if __name__ == '__main__':
    main()
