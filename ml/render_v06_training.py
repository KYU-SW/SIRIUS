"""v0.6 training data: render 2D slices from BraTS 2023 adult glioma (BraTS-GLI) and IXI healthy T1 volumes.

TRAINING ONLY. The external cohorts (BDNeuro-MRI, PitNET, BraTS-MEN) are never used for training;
BraTS-MEN files are read only by --men-cases to prove that no selected glioma volume equals a
BraTS-MEN volume (array-hash comparison, counts only).

Rendering follows exactly the rule used to render the external 3D cohorts (BraTS-MEN protocol 0e8a12f,
PitNET protocol 73f6f36), implemented once in render_slice()/tumour_slices():
  nibabel.as_closest_canonical (RAS+), axial = slices along S, full slice (no crop), window = 1st-99th
  percentile of the nonzero voxels of the whole volume, scale to 0-255 uint8, np.fliplr(np.rot90(.)),
  8-bit grayscale PNG at native resolution.

BraTS-GLI (label glioma_tumor): t1c + seg; tumour = labels 1 or 3; axial slices with tumour area >= 50%
  of the patient's maximum, at most 5 (largest first, ties -> lower index); lowest timepoint per patient;
  same exclusions as BraTS-MEN (grid mismatch, load failure, no label 1/3, S-extent < 3 mm).
  Patients used: --n-gli drawn at random (seed --seed) from the sorted patient list.
IXI T1 (label no_tumor): head mask = voxels above the volume's Otsu threshold; vertex = highest axial slice
  whose head mask covers >= 1% of the slice; 5 axial slices at 30, 42, 54, 66, 78 mm below the vertex.
  Each slice is rendered twice: as acquired ('ixi') and skull-stripped ('ixi-stripped': approximate 3D
  brain mask, see brain_mask_3d(); voxels outside set to 0 and the same rendering rule applied to the
  stripped volume, as BraTS volumes are stripped before rendering).

  python ml/render_v06_training.py --gli-zip <zip> --ixi-tar <tar> --men-cases <dir> --out C:/neuro/datasets/v06
Writes <out>/images/..., <out>/manifest.json (paths, labels, subject, sha256, pHash) and <out>/render_summary.json.
"""
import argparse
import gzip
import hashlib
import io
import json
import random
import re
import tarfile
import zipfile
from collections import Counter
from pathlib import Path

import nibabel as nb
import numpy as np
from PIL import Image
from scipy import ndimage

from audit_dataset import fingerprint

IXI_MM_BELOW_VERTEX = [30, 42, 54, 66, 78]
TUMOUR_LABELS = (1, 3)


def load_nifti(data):
    if data[:2] == b'\x1f\x8b':
        data = gzip.decompress(data)
    return nb.Nifti1Image.from_bytes(data)


def window(vol):
    nz = vol[vol != 0]
    return np.percentile(nz, [1, 99])


def render_slice(vol, i, lo, hi):
    img = np.clip((vol[:, :, i] - lo) / (hi - lo), 0, 1) * 255
    return np.fliplr(np.rot90(img)).astype(np.uint8)


def tumour_slices(mask, zoom_s):
    """Same slice rule as the BraTS-MEN / PitNET render scripts. Returns (indices, exclusion reason or None)."""
    if not mask.any():
        return [], 'no-label-1-or-3'
    area = mask.sum(axis=(0, 1))
    if np.count_nonzero(area) * float(zoom_s) < 3.0:
        return [], 'tumour-extent-below-3mm'
    keep = sorted([i for i in range(len(area)) if area[i] >= 0.5 * area.max()], key=lambda i: (-area[i], i))[:5]
    return sorted(keep), None


def otsu_threshold(values, bins=512):
    hist, edges = np.histogram(values, bins=bins)
    centers = (edges[:-1] + edges[1:]) / 2
    w = np.cumsum(hist).astype(np.float64)
    m = np.cumsum(hist * centers)
    total, mt = w[-1], m[-1]
    valid = (w > 0) & (w < total)
    between = np.zeros(bins)
    between[valid] = (mt * w[valid] / total - m[valid]) ** 2 / (w[valid] * (total - w[valid]) / total)
    return centers[int(np.argmax(between))]


def _dilate(mask, mm, zooms):
    return ndimage.distance_transform_edt(~mask, sampling=zooms) <= mm


def _erode(mask, mm, zooms):
    return ndimage.distance_transform_edt(mask, sampling=zooms) > mm


def brain_mask_3d(vol, zooms):
    """Approximate skull stripping (no external tool): Otsu foreground -> 3D erosion (5 mm) to cut the
    brain from scalp/skull -> largest component -> dilation back (5 mm) within the foreground -> 3D closing
    (8 mm) to take back sulcal/peripheral CSF -> hole filling (3D, then slice by slice). Morphology uses
    Euclidean distance transforms in mm. Training-data variant only; not a validated segmentation."""
    zooms = tuple(float(z) for z in zooms[:3])
    fg = vol > otsu_threshold(vol[vol > 0])
    core = _erode(fg, 5.0, zooms)
    labels, n = ndimage.label(core)
    if n == 0:
        return None
    sizes = ndimage.sum(core, labels, range(1, n + 1))
    brain = labels == (1 + int(np.argmax(sizes)))
    brain = _dilate(brain, 5.0, zooms) & fg
    brain = _erode(_dilate(brain, 8.0, zooms), 8.0, zooms)
    brain = ndimage.binary_fill_holes(brain)
    for k in range(brain.shape[2]):
        brain[:, :, k] = ndimage.binary_fill_holes(brain[:, :, k])
    return brain


def save(img, path, root):
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(img, 'L').save(path)
    digest, phash = fingerprint(path)
    return {'path': path.relative_to(root).as_posix(), 'input_sha256': digest, 'phash': f'{phash:016x}'}


def array_digest(img):
    return hashlib.sha256(np.ascontiguousarray(np.asarray(img.dataobj)).tobytes()).hexdigest()


def render_gli(args, rows, summary, root):
    z = zipfile.ZipFile(args.gli_zip)
    pat = re.compile(r'(BraTS-GLI-(\d+)-(\d+))-(t1c|seg)\.nii\.gz$')
    members = {}
    for n in z.namelist():
        m = pat.search(n)
        if m:
            members[(m.group(1), m.group(4))] = n
    cases = sorted({k[0] for k in members})
    first = {}
    for c in cases:
        pid, tp = c.split('-')[2], int(c.split('-')[3])
        if pid not in first or tp < first[pid][1]:
            first[pid] = (c, tp)
    patients = sorted(first)
    chosen = sorted(random.Random(args.seed).sample(patients, min(args.n_gli, len(patients))))
    summary['brats_gli'] = {'case_folders': len(cases), 'patients': len(patients), 'later_timepoints_dropped': len(cases) - len(patients),
                            'patients_sampled': len(chosen), 'sampling': f'random.Random({args.seed}).sample(sorted patient ids, {args.n_gli})'}
    excl, digests = Counter(), set()
    for pid in chosen:
        case = first[pid][0]
        try:
            t1 = load_nifti(z.read(members[(case, 't1c')]))
            sg = load_nifti(z.read(members[(case, 'seg')]))
            if t1.shape != sg.shape or not np.allclose(t1.affine, sg.affine, atol=1e-3):
                excl['grid-mismatch'] += 1
                continue
            digests.add(array_digest(t1))
            t1, sg = nb.as_closest_canonical(t1), nb.as_closest_canonical(sg)
            vol = np.asarray(t1.dataobj, dtype=np.float32)
            lab = np.asarray(sg.dataobj)
        except Exception:
            excl['load-failure'] += 1
            continue
        keep, reason = tumour_slices(np.isin(lab, TUMOUR_LABELS), t1.header.get_zooms()[2])
        if reason:
            excl[reason] += 1
            continue
        lo, hi = window(vol)
        for i in keep:
            r = save(render_slice(vol, i, lo, hi), root / 'images' / 'gli' / f'{pid}_{i:03d}.png', root)
            rows.append({**r, 'label': 0, 'source': 'brats-gli', 'subject': f'gli-{pid}'})
    summary['brats_gli'].update({'excluded': dict(excl), 'patients_rendered': len({r['subject'] for r in rows if r['source'] == 'brats-gli'}),
                                 'images_rendered': sum(r['source'] == 'brats-gli' for r in rows)})
    return digests


def men_overlap(men_dir, gli_digests):
    n, hits = 0, 0
    for f in sorted(Path(men_dir).glob('*-t1c.nii.gz')):
        n += 1
        hits += array_digest(nb.load(str(f))) in gli_digests
    return {'brats_men_volumes_checked': n, 'brats_gli_volumes_checked': len(gli_digests), 'identical_t1c_arrays': hits,
            'note': 'BraTS-GLI and BraTS-MEN are separate BraTS 2023 challenge collections with separate case IDs; '
                    'additionally no selected BraTS-GLI t1c voxel array is byte-identical to any BraTS-MEN t1c array used for external evaluation.'}


def render_ixi(args, rows, summary, root):
    tf = tarfile.open(args.ixi_tar)
    members = sorted((m for m in tf.getmembers() if m.name.endswith('-T1.nii.gz')), key=lambda m: m.name)
    excl, sites = Counter(), Counter()
    qa = []
    for m in members:
        sid = m.name.split('/')[-1].split('-')[0]
        site = m.name.split('/')[-1].split('-')[1]
        try:
            img = nb.as_closest_canonical(load_nifti(tf.extractfile(m).read()))
            vol = np.asarray(img.dataobj, dtype=np.float32)
            zooms = img.header.get_zooms()
        except Exception:
            excl['load-failure'] += 1
            continue
        head = vol > otsu_threshold(vol[vol > 0])
        cover = head.mean(axis=(0, 1))
        top = int(np.max(np.nonzero(cover >= 0.01)[0])) if (cover >= 0.01).any() else -1
        idx = [top - int(round(mm / float(zooms[2]))) for mm in IXI_MM_BELOW_VERTEX]
        if top < 0 or min(idx) < 0:
            excl['vertex-not-found-or-fov-too-short'] += 1
            continue
        brain = brain_mask_3d(vol, zooms)
        if brain is None:
            excl['brain-mask-failed'] += 1
            continue
        lo, hi = window(vol)
        stripped = vol * brain
        slo, shi = window(stripped)
        sites[site] += 1
        qa.append(float(brain[:, :, idx[2]].sum() / max(1, head[:, :, idx[2]].sum())))
        for i in idx:
            r = save(render_slice(vol, i, lo, hi), root / 'images' / 'ixi' / f'{sid}_{i:03d}.png', root)
            rows.append({**r, 'label': 3, 'source': 'ixi', 'subject': f'ixi-{sid}'})
            r = save(render_slice(stripped, i, slo, shi), root / 'images' / 'ixi-stripped' / f'{sid}_{i:03d}.png', root)
            rows.append({**r, 'label': 3, 'source': 'ixi-stripped', 'subject': f'ixi-{sid}'})
    summary['ixi'] = {'t1_volumes': len(members), 'excluded': dict(excl), 'subjects_rendered': sum(sites.values()),
                      'subjects_by_site': dict(sites), 'images_rendered': sum(r['source'] == 'ixi' for r in rows),
                      'stripped_images_rendered': sum(r['source'] == 'ixi-stripped' for r in rows),
                      'mm_below_vertex': IXI_MM_BELOW_VERTEX,
                      'brain_to_head_area_ratio_middle_slice': {'median': float(np.median(qa)), 'p05': float(np.percentile(qa, 5)),
                                                                'p95': float(np.percentile(qa, 95))} if qa else None}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--gli-zip', type=Path, required=True)
    p.add_argument('--ixi-tar', type=Path, required=True)
    p.add_argument('--men-cases', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--n-gli', type=int, default=500)
    p.add_argument('--seed', type=int, default=20261202)
    p.add_argument('--only', choices=['gli', 'ixi'])
    args = p.parse_args()
    root = args.out
    root.mkdir(parents=True, exist_ok=True)
    manifest = root / 'manifest.json'
    rows = [r for r in json.loads(manifest.read_text()) if args.only and r['source'] not in ({'brats-gli'} if args.only == 'gli' else {'ixi', 'ixi-stripped'})] if manifest.exists() and args.only else []
    summary_file = root / 'render_summary.json'
    summary = json.loads(summary_file.read_text()) if summary_file.exists() and args.only else {}
    if args.only in (None, 'gli'):
        digests = render_gli(args, rows, summary, root)
        summary['brats_men_overlap'] = men_overlap(args.men_cases, digests)
        print(json.dumps(summary['brats_gli']), json.dumps(summary['brats_men_overlap']), flush=True)
    if args.only in (None, 'ixi'):
        render_ixi(args, rows, summary, root)
        print(json.dumps(summary['ixi']), flush=True)
    manifest.write_text(json.dumps(rows))
    summary_file.write_text(json.dumps(summary, indent=1))


if __name__ == '__main__':
    main()
