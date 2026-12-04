"""v1.0 stage B: skull-stripped MEN-RT renders from HD-BET masks (ml/hdbet_masks_v10.py).

Per patient: T1c and GTV as in ml/restrip_v08_menrt.py (RAS+ canonical), HD-BET mask resampled the same way (same grid, so
as_closest_canonical), brain = HD-BET mask OR GTV (extra-axial tumour kept). Sanity gate per patient: mask volume in
[800, 2200] mL. Per slice gate: brain area / head area (Otsu foreground, holes filled) in [0.35, 0.95].
The SAME slices as the native 'menrt' renders in datasets/v08/manifest.json are rendered from the stripped volume with
render_v06_training.render_slice and the stripped-volume window. Native renders are not copied (not used for training).

  python ml/render_v10_menrt.py --zip <training zip> --fix-zip <0402 zip> --v08 C:/neuro/datasets/v08 --root C:/neuro/datasets/v10 --workers 4
Writes <root>/images/menrt-hdbet/*.png, <root>/manifest.json, <root>/render_summary.json.
"""
import argparse
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import nibabel as nb
import numpy as np
from scipy import ndimage

from render_v06_training import load_nifti, otsu_threshold, render_slice, save, window
from render_v08_menrt import members_of

ZIPS = {}
VOL_ML = (800.0, 2200.0)
AREA = (0.35, 0.95)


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
    mk = nb.as_closest_canonical(nb.load(str(Path(root) / 'masks' / f'{pid}.nii.gz')))
    vol = np.asarray(t1.dataobj, dtype=np.float32)
    lab = np.asarray(gt.dataobj) > 0
    brain = np.asarray(mk.dataobj) > 0
    if brain.shape != vol.shape:
        return pid, 'grid_mismatch', None, []
    zooms = t1.header.get_zooms()[:3]
    ml = float(brain.sum() * np.prod(zooms) / 1000.0)
    if not VOL_ML[0] <= ml <= VOL_ML[1]:
        return pid, 'mask_volume', ml, []
    brain = brain | lab
    fg = vol > otsu_threshold(vol[vol > 0])
    stripped = vol * brain
    lo, hi = window(stripped)
    rows = []
    for i in slices:
        head = ndimage.binary_fill_holes(fg[:, :, i] | brain[:, :, i]).sum()
        if head == 0 or not AREA[0] <= brain[:, :, i].sum() / head <= AREA[1]:
            continue
        row = save(render_slice(stripped, i, lo, hi), Path(root) / 'images' / 'menrt-hdbet' / f'{pid}_{i:03d}.png', Path(root))
        rows.append({**row, 'label': 1, 'source': 'menrt-hdbet', 'subject': f'menrt-{pid}'})
    return pid, 'ok' if rows else 'no_slice_passed', ml, rows


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--zip', type=Path, required=True)
    p.add_argument('--fix-zip', type=Path)
    p.add_argument('--v08', type=Path, required=True)
    p.add_argument('--root', type=Path, required=True)
    p.add_argument('--workers', type=int, default=4)
    p.add_argument('--limit', type=int, default=0)
    args = p.parse_args()
    native = [r for r in json.loads((args.v08 / 'manifest.json').read_text()) if r['source'] == 'menrt']
    by_pid = {}
    for r in native:
        by_pid.setdefault(r['subject'].split('-', 1)[1], []).append(int(Path(r['path']).stem.split('_')[1]))
    have = {f.name[:-7] for f in (args.root / 'masks').glob('*.nii.gz')}
    main_members = members_of(args.zip)
    cases = {}
    for (case, kind) in main_members:
        cases.setdefault(case.split('-')[3], set()).add(case)
    zpaths = {'main': str(args.zip)}
    if args.fix_zip:
        zpaths['fix'] = str(args.fix_zip)
    jobs = [(pid, min(cases[pid], key=lambda c: int(c.split('-')[4])), sorted(s), zpaths, str(args.root))
            for pid, s in sorted(by_pid.items()) if pid in have]
    if args.limit:
        jobs = jobs[:args.limit]
    rows, status, vols = [], Counter(), []
    with ProcessPoolExecutor(args.workers) as ex:
        for n, (pid, st, ml, out) in enumerate(ex.map(work, jobs, chunksize=2), start=1):
            rows.extend(out)
            status[st] += 1
            if ml is not None:
                vols.append(ml)
            if n % 50 == 0:
                print(n, dict(status), len(rows), flush=True)
    (args.root / 'manifest.json').write_text(json.dumps(rows))
    summary = {'tool': 'HD-BET 2.0.1 (weights Zenodo 14445620 release_v1.5.0, md5 f97a36f89f8eb3071ff05c6f9ac66b56), CPU, no TTA',
               'rule': f'brain = HD-BET mask OR GTV; patient kept if mask volume in {list(VOL_ML)} mL; slice kept if brain/head area in {list(AREA)}; same slices as the native renders',
               'patients_with_mask': len(jobs), 'patient_status': dict(status), 'stripped_slices': len(rows),
               'patients_with_stripped': len({r['subject'] for r in rows}), 'native_slices_considered': sum(len(j[2]) for j in jobs),
               'mask_volume_ml': {'median': float(np.median(vols)) if vols else None, 'min': float(min(vols)) if vols else None,
                                  'max': float(max(vols)) if vols else None}}
    (args.root / 'render_summary.json').write_text(json.dumps(summary, indent=1))
    print(json.dumps(summary), flush=True)


if __name__ == '__main__':
    main()
