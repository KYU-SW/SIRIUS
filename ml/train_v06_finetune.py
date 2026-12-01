"""v0.6: same EfficientNet-B0 full fine-tune recipe as v0.5 (imported unchanged from train_v05_finetune.py) on a larger
training pool, compared with the v0.5 recipe on the SAME grouped folds. Pre-declared in reports/v06-training-config.json.

Pool = v0.5 pool (8,582 images, load_pool) + rendered BraTS-GLI glioma slices + IXI healthy slices (as acquired and
skull-stripped), see ml/render_v06_training.py. External cohorts (BDNeuro-MRI, PitNET, BraTS-MEN) are never read.

Groups: union of pHash<=4 near-duplicate components (as in v0.5) and subject identity (all slices and both IXI
variants of one subject share a group). Folds: StratifiedGroupKFold(5, shuffle=True, random_state=42) on the v0.6 pool.

Arms, per fold, both scored on the full v0.6 validation fold (originals only, no augmentation):
  v06  trained on all fit images of the fold
  v05  v0.5 recipe and data: trained only on fit images from the v0.5 sources (development, pmram, bangladesh)
Per fold and arm the best epoch is the one with the highest validation macro-F1 (same rule as v0.5).
Selection (pre-declared): v0.6 is selected iff mean CV macro-F1(v06) > mean CV macro-F1(v05) on these folds.
The final v0.6 model is trained on the whole pool for the median best epoch of the v06 arm in either case
(it is needed for the pre-registered external comparison); the selection flag is recorded before any external use.

  python ml/train_v06_finetune.py --root C:/neuro --output C:/neuro/ml/experiments/run-011-v06-finetune [--final-only]
"""
import argparse
import datetime
import hashlib
import json
from pathlib import Path

import numpy as np
import sklearn
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import StratifiedGroupKFold
import torch
from torch.utils.data import DataLoader

from features import CLASS_DIRS
from train_v05 import AUGMENT, load_pool
from train_v05_finetune import SETTINGS, Images, make_model, predict, train

V05_SOURCES = ('development', 'pmram', 'bangladesh')
NEW_SOURCES = ('brats-gli', 'ixi', 'ixi-stripped')


def load_pool_v06(root):
    pool, _ = load_pool(root)
    for r in pool:
        r['subject'] = None
    seen = {r['sha'] for r in pool}
    for r in json.loads((root / 'datasets/v06/manifest.json').read_text(encoding='utf-8')):
        if r['input_sha256'] in seen:
            continue
        seen.add(r['input_sha256'])
        pool.append({'path': 'datasets/v06/' + r['path'], 'label': int(r['label']), 'sha': r['input_sha256'], 'phash': r['phash'],
                     'source': r['source'], 'subject': r['subject']})
    return pool


def groups_v06(pool, threshold=4):
    """Connected components of (same subject) OR (pHash Hamming distance <= threshold where at least one image is from
    a 2D source without subject IDs). Two rendered 3D slices are linked only through their subject: between different
    subjects, pHash similarity of rendered axial slices reflects anatomy, not duplication (amendment before training)."""
    n = len(pool)
    parent = np.arange(n)

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def union(a, b):
        a, b = find(a), find(b)
        if a != b:
            parent[a] = b

    values = np.asarray([int(r['phash'], 16) for r in pool], dtype=np.uint64)
    flat = np.asarray([r['subject'] is None for r in pool])
    for i in range(1, n):
        close = np.bitwise_count(values[:i] ^ values[i]) <= threshold
        if not flat[i]:
            close &= flat[:i]
        for j in np.nonzero(close)[0]:
            union(i, int(j))
    first = {}
    for i, r in enumerate(pool):
        if r['subject'] is not None:
            if r['subject'] in first:
                union(i, first[r['subject']])
            else:
                first[r['subject']] = i
    return np.asarray([find(i) for i in range(n)])


def scores(y, p, source):
    out = {'macro_f1': float(f1_score(y, p, average='macro')), 'accuracy': float(accuracy_score(y, p))}
    dev = source == 'development'
    out['dev_subset_macro_f1'] = float(f1_score(y[dev], p[dev], average='macro'))
    old = np.isin(source, V05_SOURCES)
    out['v05_pool_subset_macro_f1'] = float(f1_score(y[old], p[old], average='macro'))
    for s in NEW_SOURCES:
        m = source == s
        if m.any():
            out[f'{s}_correct_rate'] = float((p[m] == y[m]).mean())
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--final-only', action='store_true')
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    torch.set_num_threads(12)
    torch.hub.set_dir(str((args.root / '.cache-models').resolve()))
    log_file = open(args.output / 'train.log', 'a', encoding='utf-8')

    def log(msg):
        print(msg, flush=True)
        log_file.write(msg + '\n')
        log_file.flush()

    pool = load_pool_v06(args.root)
    y = np.asarray([r['label'] for r in pool])
    source = np.asarray([r['source'] for r in pool])
    paths = np.asarray([str(args.root / r['path']) for r in pool])
    groups_file = args.output / 'groups.npy'
    if groups_file.exists():
        groups = np.load(groups_file)
    else:
        groups = groups_v06(pool)
        np.save(groups_file, groups)
    folds = list(StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=42).split(np.zeros((len(y), 1)), y, groups))
    pool_info = {'pool_total': len(pool), 'groups': int(len(set(groups.tolist()))),
                 'pool_counts': {s: {CLASS_DIRS[k]: int(((source == s) & (y == k)).sum()) for k in range(4)} for s in sorted(set(source))},
                 'fold_sizes': [{'fit': len(f), 'fit_v05_sources': int(np.isin(source[f], V05_SOURCES).sum()), 'val': len(v)} for f, v in folds]}
    (args.output / 'pool.json').write_text(json.dumps(pool_info, indent=2))
    log(json.dumps({k: v for k, v in pool_info.items() if k != 'pool_counts'}))

    progress_file = args.output / 'cv-progress.json'
    progress = json.loads(progress_file.read_text()) if progress_file.exists() else []
    if not args.final_only:
        for index, (fit, val) in enumerate(folds, start=1):
            for arm in ('v06', 'v05'):
                if any(p['fold'] == index and p['arm'] == arm for p in progress):
                    continue
                f = fit if arm == 'v06' else fit[np.isin(source[fit], V05_SOURCES)]
                log(f'fold {index}/5 arm={arm} fit={len(f)} val={len(val)}')
                _, history = train(paths[f], y[f], SETTINGS['epochs'], (paths[val], y[val]), log)
                best = max(history, key=lambda h: h['macro_f1'])
                model = make_model(pretrained=False)
                model.load_state_dict(best['state'])
                vp = predict(model, DataLoader(Images(paths[val], y[val], False), batch_size=64, num_workers=4)).argmax(1)
                progress.append({'fold': index, 'arm': arm, 'best_epoch': best['epoch'], **scores(y[val], vp, source[val]),
                                 'epochs': [{k: v for k, v in h.items() if k != 'state'} for h in history]})
                progress_file.write_text(json.dumps(progress, indent=2))
                del model, history, best

    def summary(arm):
        rows = [p for p in progress if p['arm'] == arm]
        keys = [k for k in rows[0] if k not in ('fold', 'arm', 'best_epoch', 'epochs')]
        out = {f'mean_{k}': float(np.mean([r[k] for r in rows])) for k in keys}
        out['std_macro_f1'] = float(np.std([r['macro_f1'] for r in rows]))
        out['folds'] = [{k: v for k, v in r.items() if k != 'epochs'} for r in rows]
        return out

    cv = {'v06': summary('v06'), 'v05': summary('v05')}
    cv['selected'] = 'v06' if cv['v06']['mean_macro_f1'] > cv['v05']['mean_macro_f1'] else 'v05'
    cv['rule'] = 'v0.6 selected iff mean grouped 5-fold CV macro-F1 on the full v0.6 pool (v06 arm) > the v0.5 recipe retrained on the same folds (v05 arm)'
    (args.output / 'cross-validation.json').write_text(json.dumps(cv, indent=2))
    log(json.dumps({'v06': cv['v06']['mean_macro_f1'], 'v05': cv['v05']['mean_macro_f1'], 'selected': cv['selected']}))

    epochs = int(np.median([p['best_epoch'] for p in progress if p['arm'] == 'v06']))
    log(f'final v0.6 model on whole pool ({len(y)} images) for {epochs} epochs')
    model, _ = train(paths, y, epochs, None, log)
    torch.save(model.state_dict(), args.output / 'model.pth')
    meta = {'name': 'efficientnet_b0 fine-tuned v0.6 candidate (demonstration only)', 'architecture': 'efficientnet_b0_finetuned',
            'classes': CLASS_DIRS, 'sklearn_version': sklearn.__version__, 'torch_version': torch.__version__,
            'trained_at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
            'files_sha256': {'model.pth': hashlib.sha256((args.output / 'model.pth').read_bytes()).hexdigest()},
            'settings': SETTINGS, 'augmentation': AUGMENT, 'final_epochs': epochs, 'pool_total': len(y),
            'grouped_cv_macro_f1': cv['v06']['mean_macro_f1'], 'v05_recipe_same_folds_macro_f1': cv['v05']['mean_macro_f1'],
            'selected_by_internal_rule': cv['selected'] == 'v06', 'clinical_validation': False, 'external_cohorts_used': False}
    (args.output / 'model_meta.json').write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding='utf-8')
    log('done')


if __name__ == '__main__':
    main()
