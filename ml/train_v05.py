"""v0.5 candidate: frozen EfficientNet-B0 features + logistic head, more training data and domain augmentation.

Selection uses ONLY grouped 5-fold CV on the training pool (pHash groups). External cohorts
(BDNeuro-MRI / MRI 12K, PitNET, BraTS-MEN) are never read here: they are evaluation-only.

Training pool
  - development train manifest (run-004-grouped, 4,425 images; the exploratory test is not used)
  - PMRAM raw residual images after the overlap audits and the BDNeuro cross-audit (glioma/meningioma/normal)
  - Brain Cancer MRI residual images after the same audits (glioma/meningioma only)

Recipes compared (all with class_weight='balanced', C in {0.01, 0.1, 1}):
  R0  v0.4 recipe: development images only, no augmentation
  R1  full pool, no augmentation
  R2  full pool + 2 augmented copies per training image (AUGMENT below)
Validation folds always score original images only.

  python ml/train_v05.py --root C:/neuro --output C:/neuro/ml/experiments/run-009-v05
"""
import argparse
import datetime
import hashlib
import json
import time
from pathlib import Path

import joblib
import numpy as np
from PIL import Image, ImageFilter, ImageOps
from scipy import ndimage
import sklearn
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
import torch
from torchvision.models import efficientnet_b0, EfficientNet_B0_Weights

from features import CLASS_DIRS
from train_candidates import metrics, perceptual_groups

# Fixed before any v0.5 external evaluation; designed from training images only.
AUGMENT = {
    'copies_per_image': 2,
    'seed': 20261202,
    'brain_mask_probability': 0.5,
    'brain_mask': 'Otsu threshold on grayscale -> largest component -> fill holes -> erode by 2-6% of the short side -> zero outside (approximate skull/scalp removal)',
    'intensity_renormalise_probability': 0.5,
    'intensity_renormalise': 'clip to 1st-99th percentile of nonzero pixels, rescale to 0-255',
    'gamma_range': [0.7, 1.5],
    'zoom_range': [0.7, 1.3],
    'translate_fraction': 0.1,
    'rotation_degrees': 15,
    'hflip_probability': 0.5,
    'blur_probability': 0.2,
}
PMRAM_MAP = {'512Glioma': 0, '512Meningioma': 1, '512Normal': 3}
BANGLADESH_MAP = {'brain_glioma': 0, 'brain_menin': 1}


def otsu(values):
    hist, edges = np.histogram(values, bins=256, range=(0, 256))
    w = np.cumsum(hist)
    m = np.cumsum(hist * np.arange(256))
    total, mt = w[-1], m[-1]
    between = np.zeros(256)
    valid = (w > 0) & (w < total)
    wb, wf = w[valid], total - w[valid]
    between[valid] = (mt * wb / total - m[valid]) ** 2 / (wb * wf / total)
    return int(np.argmax(between))


def brain_mask(gray, rng):
    t = otsu(gray.ravel())
    mask = gray > t
    labels, n = ndimage.label(mask)
    if n == 0:
        return np.ones_like(mask)
    sizes = ndimage.sum(mask, labels, range(1, n + 1))
    mask = ndimage.binary_fill_holes(labels == (1 + int(np.argmax(sizes))))
    radius = max(1, int(rng.uniform(0.02, 0.06) * min(gray.shape)))
    eroded = ndimage.binary_erosion(mask, iterations=radius)
    return eroded if eroded.sum() > 0.2 * mask.sum() else mask


def augment(image, rng):
    gray = np.asarray(image.convert('L'), dtype=np.float32)
    if rng.random() < AUGMENT['brain_mask_probability']:
        gray = gray * brain_mask(gray.astype(np.uint8), rng)
    if rng.random() < AUGMENT['intensity_renormalise_probability']:
        nz = gray[gray > 0]
        if nz.size > 100:
            lo, hi = np.percentile(nz, [1, 99])
            if hi > lo:
                gray = np.where(gray > 0, np.clip((gray - lo) / (hi - lo), 0, 1) * 255, 0)
    gamma = rng.uniform(*AUGMENT['gamma_range'])
    gray = 255 * (np.clip(gray, 0, 255) / 255) ** gamma
    img = Image.fromarray(gray.astype(np.uint8), 'L')
    if rng.random() < AUGMENT['hflip_probability']:
        img = ImageOps.mirror(img)
    w, h = img.size
    zoom = rng.uniform(*AUGMENT['zoom_range'])
    angle = rng.uniform(-AUGMENT['rotation_degrees'], AUGMENT['rotation_degrees'])
    tx, ty = (rng.uniform(-1, 1) * AUGMENT['translate_fraction'] * s for s in (w, h))
    img = img.rotate(angle, resample=Image.Resampling.BILINEAR, translate=(tx, ty), fillcolor=0)
    nw, nh = max(8, int(w * zoom)), max(8, int(h * zoom))
    scaled = img.resize((nw, nh), Image.Resampling.BILINEAR)
    canvas = Image.new('L', (w, h), 0)
    canvas.paste(scaled.crop(((nw - w) // 2, (nh - h) // 2, (nw - w) // 2 + w, (nh - h) // 2 + h)) if zoom > 1 else scaled,
                 (0, 0) if zoom > 1 else ((w - nw) // 2, (h - nh) // 2))
    if rng.random() < AUGMENT['blur_probability']:
        canvas = canvas.filter(ImageFilter.GaussianBlur(rng.uniform(0.5, 1.2)))
    return canvas


def embed(paths, model, transform, rng=None, label='originals'):
    out = []
    t0 = time.time()
    for start in range(0, len(paths), 64):
        batch = []
        for p in paths[start:start + 64]:
            with Image.open(p) as image:
                image = image.convert('RGB')
                if rng is not None:
                    image = augment(image, rng).convert('RGB')
                batch.append(transform(image))
        with torch.inference_mode():
            out.append(model.avgpool(model.features(torch.stack(batch))).flatten(1).numpy())
        if start % 1280 == 0:
            print(f'{label} {min(start + 64, len(paths))}/{len(paths)} {time.time() - t0:.0f}s', flush=True)
    return np.concatenate(out)


def load_pool(root):
    dev = json.loads((root / 'ml/experiments/run-004-grouped/evaluation.json').read_text(encoding='utf-8'))
    audit = json.loads((root / 'datasets/audit-7023.json').read_text(encoding='utf-8'))
    phash = {r['input_sha256']: r['phash'] for rows in audit['records'].values() for r in rows}
    pool = [{'path': r['path'], 'label': r['label'], 'sha': r['input_sha256'], 'phash': phash[r['input_sha256']], 'source': 'development'}
            for r in dev['manifest']['train']]
    for name, mapping in (('pmram', PMRAM_MAP), ('bangladesh', BANGLADESH_MAP)):
        for r in json.loads((root / f'datasets/v05-{name}-eligible.json').read_text(encoding='utf-8')):
            if r['raw_class'] in mapping:
                pool.append({'path': r['path'], 'label': mapping[r['raw_class']], 'sha': r['input_sha256'], 'phash': r['phash'], 'source': name})
    seen, unique = set(), []
    for r in pool:
        if r['sha'] not in seen:
            seen.add(r['sha'])
            unique.append(r)
    return unique, dev


def head(c):
    return make_pipeline(StandardScaler(), LogisticRegression(C=c, max_iter=3000, class_weight='balanced', random_state=42))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists() and (args.output / 'classifier.joblib').exists():
        raise ValueError('Use a new experiment output path')
    args.output.mkdir(parents=True, exist_ok=True)
    torch.set_num_threads(8)
    torch.manual_seed(42)
    torch.hub.set_dir(str((args.root / '.cache-models').resolve()))
    pool, dev = load_pool(args.root)
    y = np.asarray([r['label'] for r in pool])
    source = np.asarray([r['source'] for r in pool])
    groups = perceptual_groups([int(r['phash'], 16) for r in pool])
    paths = [str(args.root / r['path']) for r in pool]
    weights = EfficientNet_B0_Weights.IMAGENET1K_V1
    backbone = efficientnet_b0(weights=weights).eval()
    transform = weights.transforms()

    cache = args.output / 'features.npz'
    if cache.exists():
        with np.load(cache) as c:
            x, xa, xt = c['x'], c['xa'], c['xt']
    else:
        x = embed(paths, backbone, transform)
        rng = np.random.default_rng(AUGMENT['seed'])
        xa = np.stack([embed(paths, backbone, transform, rng, f'augment copy {k + 1}') for k in range(AUGMENT['copies_per_image'])])
        test_paths = [str(args.root / r['path']) for r in dev['manifest']['test']]
        xt = embed(test_paths, backbone, transform, label='exploratory test')
        np.savez_compressed(cache, x=x, xa=xa, xt=xt, y=y)
    yt = np.asarray([r['label'] for r in dev['manifest']['test']])

    folds = list(StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=42).split(np.zeros((len(y), 1)), y, groups))
    recipes = {'R0-dev-only-no-aug': ('dev', False), 'R1-pool-no-aug': ('pool', False), 'R2-pool-aug': ('pool', True)}
    cv = {}
    for name, (subset, aug) in recipes.items():
        for c in (0.01, 0.1, 1.0):
            scores, dev_scores = [], []
            for fit, val in folds:
                if subset == 'dev':
                    fit = fit[source[fit] == 'development']
                xf, yf = x[fit], y[fit]
                if aug:
                    xf = np.concatenate([xf] + [xa[k][fit] for k in range(xa.shape[0])])
                    yf = np.concatenate([yf] * (1 + xa.shape[0]))
                model = head(c).fit(xf, yf)
                scores.append(metrics(model, x[val], y[val]))
                dv = val[source[val] == 'development']
                dev_scores.append(metrics(model, x[dv], y[dv]))
            key = f'{name}/C={c}'
            cv[key] = {'mean_macro_f1': float(np.mean([s['macro_f1'] for s in scores])),
                       'std_macro_f1': float(np.std([s['macro_f1'] for s in scores])),
                       'mean_accuracy': float(np.mean([s['accuracy'] for s in scores])),
                       'dev_subset_mean_macro_f1': float(np.mean([s['macro_f1'] for s in dev_scores])),
                       'dev_subset_std_macro_f1': float(np.std([s['macro_f1'] for s in dev_scores])),
                       'folds': [{'macro_f1': s['macro_f1'], 'accuracy': s['accuracy']} for s in scores]}
            print(key, round(cv[key]['mean_macro_f1'], 4), 'dev-subset', round(cv[key]['dev_subset_mean_macro_f1'], 4), flush=True)
    candidates = {k: v for k, v in cv.items() if not k.startswith('R0')}
    winner = max(candidates, key=lambda k: candidates[k]['mean_macro_f1'])
    recipe, c = winner.split('/C=')
    subset, aug = recipes[recipe]
    xf, yf = x, y
    if aug:
        xf = np.concatenate([x] + [xa[k] for k in range(xa.shape[0])])
        yf = np.concatenate([y] * (1 + xa.shape[0]))
    final = head(float(c)).fit(xf, yf)
    joblib.dump(final, args.output / 'classifier.joblib', compress=3)
    torch.save(backbone.state_dict(), args.output / 'backbone.pth')
    test = metrics(final, xt, yt)
    meta = {
        'name': 'efficientnet_b0 frozen features + MRI logistic head v0.5 candidate (demonstration only)',
        'architecture': 'efficientnet_b0', 'weights': 'IMAGENET1K_V1', 'classes': CLASS_DIRS,
        'sklearn_version': sklearn.__version__, 'torch_version': torch.__version__,
        'trained_at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'files_sha256': {f: hashlib.sha256((args.output / f).read_bytes()).hexdigest() for f in ['classifier.joblib', 'backbone.pth']},
        'selection': {'metric': 'mean grouped 5-fold CV macro_f1 on the training pool (R0 excluded as the v0.4 reference)', 'winner': winner, 'C': float(c)},
        'grouped_cv_macro_f1': candidates[winner]['mean_macro_f1'],
        'exploratory_test_accuracy': test['accuracy'], 'exploratory_test_macro_f1': test['macro_f1'],
        'clinical_validation': False,
        'external_cohorts_used': False,
    }
    report = {
        'pool_counts': {s: {CLASS_DIRS[k]: int(((source == s) & (y == k)).sum()) for k in range(4)} for s in sorted(set(source))},
        'pool_total': len(y), 'groups': int(len(set(groups.tolist()))), 'folds': 5, 'fold_seed': 42,
        'augmentation': AUGMENT, 'cv': cv, 'winner': winner,
        'exploratory_test': {'n': len(yt), 'v05': test, 'note': 'run-004 exploratory test, inspected in earlier experiments; not independent'},
        'external_cohorts_used': False,
        'limitations': ['PMRAM and Brain Cancer MRI are Bangladeshi collections like BDNeuro-MRI; patient overlap cannot be checked (no patient IDs).',
                        'Grouped CV uses pHash groups, not patients; it is internal model selection, not independent validation.',
                        'R0 differs slightly from the published v0.4 CV because folds are drawn on the larger pool.'],
    }
    (args.output / 'model_meta.json').write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding='utf-8')
    (args.output / 'evaluation.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'winner': winner, 'cv': candidates[winner]['mean_macro_f1'], 'test': test['macro_f1']}), flush=True)


if __name__ == '__main__':
    main()
