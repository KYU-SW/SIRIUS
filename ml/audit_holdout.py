"""Final hold-out overlap audit (Mendeley 10.17632/82mtzd8x72.3). Images are fingerprinted, never displayed.

Reference set = every image file under datasets/ that was (or could have been) used in development: all local training
collections and pools (brain-tumor, brain-tumor-7023, brain-tumor-12k, bangladesh-brain-cancer, pmram, brisc-external,
sirius-grouped, v06, v07-stripped). External evaluation images (datasets/external/*) are compared separately, for
information only.

Rules (pre-declared in reports/final-holdout-protocol.json):
  exact   = same sha256 of decoded grayscale pixels (ml/audit_dataset.fingerprint)
  similar = pHash Hamming distance <= 4
  A hold-out image is removed if it is exact/similar to any reference image; then every hold-out image in the same
  pHash<=4 linked component (within the hold-out) as a removed image is also removed. Exact duplicates inside the
  hold-out are collapsed to one image (the first in sorted order); if their labels disagree all copies are removed.

  python ml/audit_holdout.py --root C:/neuro --zip <Brain Cancer MRI Dataset.zip> --out C:/neuro/datasets/external/mendeley-82mtzd8x72
Writes <out>/images/*.jpg, <out>/manifest.csv (eligible images only) and <out>/audit.json; prints aggregate counts.
"""
import argparse
import csv
import hashlib
import json
import zipfile
from collections import Counter
from pathlib import Path

import numpy as np

from audit_dataset import fingerprint

LABEL_MAP = {'Glioma': 'glioma_tumor', 'Meningioma': 'meningioma_tumor', 'Pituitary Macroadenoma': 'pituitary_tumor', 'Healthy': 'no_tumor'}
REFERENCE_DIRS = ['brain-tumor', 'brain-tumor-7023', 'brain-tumor-12k', 'bangladesh-brain-cancer', 'pmram', 'brisc-external',
                  'sirius-grouped', 'v06', 'v07-stripped']
EXTS = {'.jpg', '.jpeg', '.png', '.bmp', '.tif', '.tiff'}


def fingerprints(files):
    digests, hashes = [], []
    for f in files:
        try:
            d, h = fingerprint(f)
        except Exception:
            continue
        digests.append(d)
        hashes.append(h)
    return digests, np.asarray(hashes, dtype=np.uint64)


def components(values, threshold=4):
    n = len(values)
    parent = list(range(n))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i in range(1, n):
        for j in np.nonzero(np.bitwise_count(values[:i] ^ values[i]) <= threshold)[0]:
            a, b = find(i), find(int(j))
            if a != b:
                parent[a] = b
    return [find(i) for i in range(n)]


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--root', type=Path, required=True)
    p.add_argument('--zip', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True)
    args = p.parse_args()
    img_dir = args.out / 'images'
    img_dir.mkdir(parents=True, exist_ok=True)

    rows = []
    with zipfile.ZipFile(args.zip) as z:
        for info in sorted(z.infolist(), key=lambda i: i.filename):
            parts = info.filename.split('/')
            if info.is_dir() or len(parts) < 2 or parts[-2] not in LABEL_MAP or Path(parts[-1]).suffix.lower() not in EXTS:
                continue
            name = f'{len(rows):05d}{Path(parts[-1]).suffix.lower()}'
            (img_dir / name).write_bytes(z.read(info))
            rows.append({'image': f'images/{name}', 'label': LABEL_MAP[parts[-2]], 'raw_class': parts[-2]})
    h_dig, h_hash = fingerprints([args.out / r['image'] for r in rows])
    assert len(h_dig) == len(rows), 'unreadable hold-out image'

    ref = {}
    for name in REFERENCE_DIRS:
        files = [f for f in (args.root / 'datasets' / name).rglob('*') if f.suffix.lower() in EXTS]
        ref[name] = fingerprints(files) + (len(files),)
    ext_files = [f for f in (args.root / 'datasets' / 'external').rglob('*') if f.suffix.lower() in EXTS and args.out not in f.parents]
    ext = fingerprints(ext_files)

    all_dig = set().union(*[set(v[0]) for v in ref.values()])
    all_hash = np.concatenate([v[1] for v in ref.values()])
    hit_exact, hit_similar, by_ref = [], [], Counter()
    for i in range(len(rows)):
        e = h_dig[i] in all_dig
        d = np.bitwise_count(all_hash ^ h_hash[i]) if len(all_hash) else np.array([99])
        s = bool((d <= 4).any())
        hit_exact.append(e)
        hit_similar.append(s)
        if e or s:
            for name, (dg, hs, _) in ref.items():
                if h_dig[i] in set(dg) or (len(hs) and (np.bitwise_count(hs ^ h_hash[i]) <= 4).any()):
                    by_ref[name] += 1
    comp = components(h_hash)
    flagged = {comp[i] for i in range(len(rows)) if hit_exact[i] or hit_similar[i]}
    removed_linked = [comp[i] in flagged and not (hit_exact[i] or hit_similar[i]) for i in range(len(rows))]

    keep = [not (hit_exact[i] or hit_similar[i] or removed_linked[i]) for i in range(len(rows))]
    first, labels = {}, {}
    for i in range(len(rows)):
        labels.setdefault(h_dig[i], set()).add(rows[i]['label'])
    internal_dup, label_conflict = 0, 0
    for i in range(len(rows)):
        if not keep[i]:
            continue
        if len(labels[h_dig[i]]) > 1:
            keep[i] = False
            label_conflict += 1
        elif h_dig[i] in first:
            keep[i] = False
            internal_dup += 1
        else:
            first[h_dig[i]] = i

    ext_dig, ext_hash = set(ext[0]), ext[1]
    ext_overlap = sum(1 for i in range(len(rows)) if keep[i] and (h_dig[i] in ext_dig or (len(ext_hash) and (np.bitwise_count(ext_hash ^ h_hash[i]) <= 4).any())))

    with open(args.out / 'manifest.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['image', 'label', 'patient_id', 'site'])
        for i, r in enumerate(rows):
            if keep[i]:
                w.writerow([r['image'], r['label'], h_dig[i], 'mendeley-82mtzd8x72'])
    summary = {
        'images_in_zip': len(rows),
        'by_class_in_zip': dict(Counter(r['label'] for r in rows)),
        'reference_images_fingerprinted': {k: v[2] for k, v in ref.items()},
        'exact_overlap_with_reference': int(sum(hit_exact)),
        'phash_le4_overlap_with_reference': int(sum(hit_similar)),
        'overlap_by_reference_collection': dict(by_ref),
        'removed_as_linked_within_holdout': int(sum(removed_linked)),
        'removed_internal_exact_duplicates': internal_dup,
        'removed_internal_label_conflicts': label_conflict,
        'eligible': int(sum(keep)),
        'eligible_by_class': dict(Counter(rows[i]['label'] for i in range(len(rows)) if keep[i])),
        'eligible_overlapping_external_cohort_images_info_only': ext_overlap,
        'external_images_fingerprinted_info_only': len(ext_files),
        'manifest_sha256': hashlib.sha256((args.out / 'manifest.csv').read_bytes()).hexdigest(),
    }
    (args.out / 'audit.json').write_text(json.dumps(summary, indent=1))
    print(json.dumps(summary, indent=1))


if __name__ == '__main__':
    main()
