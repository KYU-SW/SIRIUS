"""v0.8 training data: render 2D slices from BraTS 2024 MEN-RT (pre-radiotherapy meningioma, T1c + GTV).

TRAINING ONLY. The external cohorts (BDNeuro-MRI, PitNET, BraTS-MEN 2023) are never used for training. BraTS-MEN 2023
files are read only by the overlap audit (counts only, nothing per case enters Git):
  1. array hash: sha256 of every MEN-RT t1c voxel array vs every BraTS-MEN 2023 t1c voxel array;
  2. near-duplicate render check: every rendered MEN-RT slice (native and stripped) vs every rendered BraTS-MEN 2023
     evaluation slice; candidate = perceptual hash Hamming <= 4 (audit_dataset.fingerprint), confirmed = Pearson r >= 0.95
     of the 64x64 downsampled pixels.
Any MEN-RT patient with a hit in either check is excluded before training. Same-patient, different-scan overlap cannot be
ruled out this way (BraTS-MEN 2023 and MEN-RT share contributing institutions); this is recorded as a limitation.

Rendering is exactly the 3D rule of the external cohorts and of v0.6 (render_v06_training.render_slice/tumour_slices):
  nibabel.as_closest_canonical (RAS+), axial slices, full slice, window = 1st-99th percentile of the nonzero voxels of the
  whole volume, 0-255 uint8, np.fliplr(np.rot90(.)), 8-bit PNG at native resolution. Tumour = GTV label > 0; axial slices
  with GTV area >= 50% of the patient's maximum, at most 5 (largest first, ties -> lower index); exclusions as before
  (grid mismatch, load failure, empty GTV, S-extent < 3 mm). One timepoint per patient (lowest).
MEN-RT volumes are native-space and NOT skull-stripped (defaced), unlike BraTS-MEN 2023. Each selected slice is therefore
rendered twice, as for IXI in v0.6: as distributed ('menrt') and approximately skull-stripped ('menrt-stripped':
render_v06_training.brain_mask_3d, the GTV added back to the mask so an extra-axial tumour is never cut away, voxels outside
set to 0, same rendering rule on the stripped volume).

  python ml/render_v08_menrt.py --zip <training zip> --fix-zip <BraTS-MEN-RT-0402-1.zip> --men-cases <dir> --men-renders <dir> --out C:/neuro/datasets/v08
Writes <out>/images/..., <out>/manifest.json (paths, labels, subject, sha256, pHash; outside Git) and <out>/render_summary.json.
"""
import argparse
import json
import re
import zipfile
from collections import Counter
from pathlib import Path

import nibabel as nb
import numpy as np
from PIL import Image

from audit_dataset import fingerprint
from render_v06_training import array_digest, brain_mask_3d, load_nifti, render_slice, save, tumour_slices, window

PAT = re.compile(r'(BraTS-MEN-RT-(\d+)-(\d+))[-_](t1c|gtv)\.nii(\.gz)?$')


def small(path):
    """64x64 grayscale, standardised (zero mean, unit variance) for Pearson correlation by dot product."""
    with Image.open(path) as im:
        a = np.asarray(im.convert('L').resize((64, 64)), dtype=np.float32).ravel()
    return (a - a.mean()) / (a.std() + 1e-6)


def members_of(path):
    z = zipfile.ZipFile(path)
    out = {}
    for n in z.namelist():
        m = PAT.search(n)
        if m:
            out[(m.group(1), m.group(4))] = (z, n)
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--zip', type=Path, required=True)
    p.add_argument('--fix-zip', type=Path)
    p.add_argument('--men-cases', type=Path, required=True)
    p.add_argument('--men-renders', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True)
    args = p.parse_args()
    root = args.out
    root.mkdir(parents=True, exist_ok=True)

    members = members_of(args.zip)
    replaced = 0
    if args.fix_zip:
        fix = members_of(args.fix_zip)
        replaced = len({k[0] for k in fix})
        members.update(fix)
    cases = sorted({k[0] for k in members if (k[0], 't1c') in members and (k[0], 'gtv') in members})
    first = {}
    for c in cases:
        pid, tp = c.split('-')[3], int(c.split('-')[4])
        if pid not in first or tp < first[pid][1]:
            first[pid] = (c, tp)
    summary = {'menrt': {'case_folders_with_t1c_and_gtv': len(cases), 'patients': len(first), 'cases_replaced_by_fix_zip': replaced}}

    men_digests = {array_digest(nb.load(str(f))) for f in sorted(args.men_cases.glob('*-t1c.nii.gz'))}
    men_hashes, men_small = [], []
    for f in sorted(args.men_renders.rglob('*.png')):
        men_hashes.append(fingerprint(f)[1])
        men_small.append(small(f))
    men_hashes = np.asarray(men_hashes, dtype=np.uint64)
    men_small = np.stack(men_small)
    summary['overlap_audit'] = {'brats_men_2023_t1c_volumes': len(men_digests), 'brats_men_2023_rendered_slices': int(len(men_hashes))}
    candidates = 0

    def near(r):
        """Two-stage near-duplicate test: pHash Hamming <= 4 (candidate), confirmed by Pearson r >= 0.95 of the 64x64
        downsampled pixels. pHash alone links many different patients' skull-stripped slices (seen in v0.6 grouping)."""
        nonlocal candidates
        x = np.uint64(int(r['phash'], 16)) ^ men_hashes
        bits = np.unpackbits(x.view(np.uint8).reshape(-1, 8), axis=1).sum(axis=1)
        cand = np.nonzero(bits <= 4)[0]
        if not len(cand):
            return False
        candidates += 1
        a = small(root / r['path'])
        return bool((men_small[cand] @ a / a.size >= 0.95).any())

    rows, excl = [], Counter()
    array_hits, phash_hit_patients, phash_hit_slices = 0, 0, 0
    for pid in sorted(first):
        case = first[pid][0]
        try:
            zt, nt = members[(case, 't1c')]
            zg, ng = members[(case, 'gtv')]
            t1 = load_nifti(zt.read(nt))
            gt = load_nifti(zg.read(ng))
            if t1.shape != gt.shape or not np.allclose(t1.affine, gt.affine, atol=1e-3):
                excl['grid-mismatch'] += 1
                continue
            if array_digest(t1) in men_digests:
                array_hits += 1
                excl['identical-array-in-brats-men-2023'] += 1
                continue
            t1, gt = nb.as_closest_canonical(t1), nb.as_closest_canonical(gt)
            vol = np.asarray(t1.dataobj, dtype=np.float32)
            lab = np.asarray(gt.dataobj) > 0
            zooms = t1.header.get_zooms()
        except Exception:
            excl['load-failure'] += 1
            continue
        keep, reason = tumour_slices(lab, zooms[2])
        if reason:
            excl[reason.replace('label-1-or-3', 'gtv')] += 1
            continue
        brain = brain_mask_3d(vol, zooms)
        if brain is None:
            excl['brain-mask-failed'] += 1
            continue
        stripped = vol * (brain | lab)
        lo, hi = window(vol)
        slo, shi = window(stripped)
        new = []
        for i in keep:
            r = save(render_slice(vol, i, lo, hi), root / 'images' / 'menrt' / f'{pid}_{i:03d}.png', root)
            new.append({**r, 'label': 1, 'source': 'menrt', 'subject': f'menrt-{pid}'})
            r = save(render_slice(stripped, i, slo, shi), root / 'images' / 'menrt-stripped' / f'{pid}_{i:03d}.png', root)
            new.append({**r, 'label': 1, 'source': 'menrt-stripped', 'subject': f'menrt-{pid}'})
        hits = sum(near(r) for r in new)
        if hits:
            phash_hit_patients += 1
            phash_hit_slices += hits
            excl['near-duplicate-of-brats-men-2023-render'] += 1
            for r in new:
                (root / r['path']).unlink()
            continue
        rows.extend(new)
    summary['menrt'].update({'excluded': dict(excl), 'patients_rendered': len({r['subject'] for r in rows}),
                             'images_rendered': sum(r['source'] == 'menrt' for r in rows),
                             'stripped_images_rendered': sum(r['source'] == 'menrt-stripped' for r in rows)})
    summary['overlap_audit'].update({
        'identical_t1c_arrays': array_hits, 'patients_with_near_duplicate_slice': phash_hit_patients,
        'near_duplicate_slices': phash_hit_slices,
        'slices_with_phash_candidate': candidates,
        'rule': 'patients with any hit (identical t1c array, or a slice with pHash Hamming <= 4 AND 64x64 pixel Pearson r >= 0.95 '
                'to a BraTS-MEN 2023 render) are excluded before training',
        'limitation': 'BraTS-MEN 2023 volumes are co-registered to SRI24 and skull-stripped while MEN-RT volumes are native-space; '
                      'the checks catch identical or re-exported scans of the same geometry, not the same patient scanned at a '
                      'different session or re-registered. Shared contributing institutions make patient overlap possible.'})
    (root / 'manifest.json').write_text(json.dumps(rows))
    (root / 'render_summary.json').write_text(json.dumps(summary, indent=1))
    print(json.dumps(summary), flush=True)


if __name__ == '__main__':
    main()
