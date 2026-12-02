"""v0.7: v0.6 pool + one approximately skull-stripped copy of every 2D training image (all classes alike, ml/make_v07_stripped.py),
same recipe (imported unchanged from train_v05_finetune.py). Pre-declared in reports/v07-training-config.json.

Folds are the v0.6 folds exactly: the v0.6 pool, its saved groups (run-011-v06-finetune/groups.npy) and
StratifiedGroupKFold(5, shuffle=True, random_state=42). Each stripped copy joins the fold of its source image (training
side only). Validation = the v0.6 validation fold (original images only), so the v0.7 score is directly comparable with
the recorded v0.6 fold scores. Descriptive only: the same best-epoch model is also scored on the stripped copies of the
validation images.

Selection (pre-declared): v0.7 is selected iff its mean CV macro-F1 on these folds is strictly greater than v0.6's
recorded 0.99274. The final v0.7 model is trained (whole v0.7 pool, median best epoch) only if selected; otherwise
the frozen v0.6 model (model.pth 5811edcc...) stays the final model.

  python ml/train_v07_finetune.py --root C:/neuro --v06 C:/neuro/ml/experiments/run-011-v06-finetune --output C:/neuro/ml/experiments/run-012-v07-finetune
"""
import argparse
import datetime
import hashlib
import json
from pathlib import Path

import numpy as np
import sklearn
from sklearn.metrics import confusion_matrix, f1_score
from sklearn.model_selection import StratifiedGroupKFold
import torch
from torch.utils.data import DataLoader

from features import CLASS_DIRS
from train_v05 import AUGMENT
from train_v05_finetune import SETTINGS, Images, make_model, predict, train
from train_v06_finetune import load_pool_v06, scores


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--v06', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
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
    groups = np.load(args.v06 / 'groups.npy')
    v06_info = json.loads((args.v06 / 'pool.json').read_text())
    assert len(pool) == v06_info['pool_total'] == len(groups)
    y = np.asarray([r['label'] for r in pool])
    source = np.asarray([r['source'] for r in pool])
    paths = np.asarray([str(args.root / r['path']) for r in pool])
    folds = list(StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=42).split(np.zeros((len(y), 1)), y, groups))
    assert [len(v) for _, v in folds] == [f['val'] for f in v06_info['fold_sizes']]

    index = {r['sha']: i for i, r in enumerate(pool)}
    seen = {r['sha'] for r in pool}
    stripped = []
    for r in json.loads((args.root / 'datasets/v07-stripped/manifest.json').read_text()):
        if r['input_sha256'] in seen or r['source_sha'] not in index:
            continue
        seen.add(r['input_sha256'])
        stripped.append({'src': index[r['source_sha']], 'path': str(args.root / 'datasets/v07-stripped' / r['path']), 'label': int(r['label'])})
    s_src = np.asarray([s['src'] for s in stripped])
    s_paths = np.asarray([s['path'] for s in stripped])
    s_y = np.asarray([s['label'] for s in stripped])
    info = {'v06_pool': len(pool), 'stripped_copies': len(stripped), 'v07_pool': len(pool) + len(stripped),
            'stripped_by_class': {CLASS_DIRS[k]: int((s_y == k).sum()) for k in range(4)}}
    (args.output / 'pool.json').write_text(json.dumps(info, indent=2))
    log(json.dumps(info))

    v06 = [p for p in json.loads((args.v06 / 'cv-progress.json').read_text()) if p['arm'] == 'v06']
    progress_file = args.output / 'cv-progress.json'
    progress = json.loads(progress_file.read_text()) if progress_file.exists() else []
    for k, (fit, val) in enumerate(folds, start=1):
        if any(p['fold'] == k for p in progress):
            continue
        fit_set, val_set = set(fit.tolist()), set(val.tolist())
        s_fit = np.asarray([i for i, s in enumerate(s_src) if s in fit_set], dtype=int)
        s_val = np.asarray([i for i, s in enumerate(s_src) if s in val_set], dtype=int)
        fp = np.concatenate([paths[fit], s_paths[s_fit]])
        fy = np.concatenate([y[fit], s_y[s_fit]])
        log(f'fold {k}/5 arm=v07 fit={len(fp)} (stripped {len(s_fit)}) val={len(val)}')
        _, history = train(fp, fy, SETTINGS['epochs'], (paths[val], y[val]), log)
        best = max(history, key=lambda h: h['macro_f1'])
        model = make_model(pretrained=False)
        model.load_state_dict(best['state'])
        vp = predict(model, DataLoader(Images(paths[val], y[val], False), batch_size=64, num_workers=4)).argmax(1)
        sp = predict(model, DataLoader(Images(s_paths[s_val], s_y[s_val], False), batch_size=64, num_workers=4)).argmax(1)
        progress.append({'fold': k, 'arm': 'v07', 'best_epoch': best['epoch'], **scores(y[val], vp, source[val]),
                         'stripped_val_macro_f1': float(f1_score(s_y[s_val], sp, average='macro')),
                         'stripped_val_confusion': confusion_matrix(s_y[s_val], sp, labels=range(4)).tolist(),
                         'epochs': [{kk: vv for kk, vv in h.items() if kk != 'state'} for h in history]})
        progress_file.write_text(json.dumps(progress, indent=2))
        del model, history, best

    v07_mean = float(np.mean([p['macro_f1'] for p in progress]))
    v06_mean = float(np.mean([p['macro_f1'] for p in v06]))
    cv = {'v07': {'mean_macro_f1': v07_mean, 'std_macro_f1': float(np.std([p['macro_f1'] for p in progress])),
                  'mean_dev_subset_macro_f1': float(np.mean([p['dev_subset_macro_f1'] for p in progress])),
                  'mean_stripped_val_macro_f1': float(np.mean([p['stripped_val_macro_f1'] for p in progress])),
                  'folds': [{kk: vv for kk, vv in p.items() if kk != 'epochs'} for p in progress]},
          'v06_recorded': {'mean_macro_f1': v06_mean, 'folds': [{'fold': p['fold'], 'macro_f1': p['macro_f1']} for p in v06]},
          'rule': 'v0.7 selected iff mean CV macro-F1 on the v0.6 folds (original validation images) > recorded v0.6 mean'}
    cv['selected'] = 'v07' if v07_mean > v06_mean else 'v06'
    (args.output / 'cross-validation.json').write_text(json.dumps(cv, indent=2))
    log(json.dumps({'v07': v07_mean, 'v06': v06_mean, 'selected': cv['selected']}))
    if cv['selected'] != 'v07':
        log('v0.7 not selected: no final v0.7 model trained; frozen v0.6 stays final')
        return
    epochs = int(np.median([p['best_epoch'] for p in progress]))
    ap = np.concatenate([paths, s_paths])
    ay = np.concatenate([y, s_y])
    log(f'final v0.7 model on whole pool ({len(ay)} images) for {epochs} epochs')
    model, _ = train(ap, ay, epochs, None, log)
    torch.save(model.state_dict(), args.output / 'model.pth')
    meta = {'name': 'efficientnet_b0 fine-tuned v0.7 candidate (demonstration only)', 'architecture': 'efficientnet_b0_finetuned',
            'classes': CLASS_DIRS, 'sklearn_version': sklearn.__version__, 'torch_version': torch.__version__,
            'trained_at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
            'files_sha256': {'model.pth': hashlib.sha256((args.output / 'model.pth').read_bytes()).hexdigest()},
            'settings': SETTINGS, 'augmentation': AUGMENT, 'final_epochs': epochs, 'pool_total': int(len(ay)),
            'grouped_cv_macro_f1': v07_mean, 'v06_same_folds_macro_f1': v06_mean,
            'clinical_validation': False, 'external_cohorts_used': False, 'holdout_used': False}
    (args.output / 'model_meta.json').write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding='utf-8')
    log('done')


if __name__ == '__main__':
    main()
