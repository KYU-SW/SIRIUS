"""v1.0: v0.7 pool + BraTS 2024 MEN-RT slices skull-stripped with HD-BET (ml/hdbet_masks_v10.py, ml/render_v10_menrt.py) only
(no native MEN-RT renders), same recipe (imported unchanged from train_v05_finetune.py). Pre-declared in reports/v10-training-config.json.

Folds: the v0.6/v0.7/v0.8 folds for the v0.7 pool; MEN-RT patients keep their v0.8 fold (all 500 sorted patient ids,
random.Random(42).shuffle, fold = position mod 5). Training side of fold k = v0.7 training side + stripped MEN-RT slices of the
other four folds' patients (HD-BET renders). Validation for selection and best-epoch choice = the v0.6 validation fold (original images only).

Selection (pre-declared): v1.0 is selected iff
  (a) mean CV macro-F1 >= recorded v0.7 mean 0.99304 - 0.003,
  (b) pooled held-out MEN-RT patient-level meningioma recall (majority vote over HD-BET renders) >= 0.90,
  (c) pooled share of non-stripped IXI normal validation slices predicted as meningioma <= 0.05,
  (d) pooled pituitary recall on the development-source pituitary validation images >= 0.95.
The final v1.0 model (whole pool, median best epoch) is trained only if selected.

  python ml/train_v10_finetune.py --root C:/neuro --v06 C:/neuro/ml/experiments/run-011-v06-finetune --v07 C:/neuro/ml/experiments/run-012-v07-finetune --output C:/neuro/ml/experiments/run-015-v10-finetune
"""
import argparse
import datetime
import hashlib
import json
import random
from pathlib import Path

import numpy as np
import sklearn
from sklearn.model_selection import StratifiedGroupKFold
import torch
from torch.utils.data import DataLoader

from features import CLASS_DIRS
from train_v05 import AUGMENT
from train_v05_finetune import SETTINGS, Images, make_model, predict, train
from train_v06_finetune import load_pool_v06, scores

MEN = CLASS_DIRS.index('meningioma_tumor')
PIT = CLASS_DIRS.index('pituitary_tumor')
V07_MEAN = 0.99304


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--v06', type=Path, required=True)
    parser.add_argument('--v07', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--owner-exception', action='store_true',
                        help='train the final model although the pre-declared rule did not select v1.0 (owner decision after seeing CV; recorded in model_meta.json)')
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
    assert len(stripped) == json.loads((args.v07 / 'pool.json').read_text())['stripped_copies']

    # MEN-RT: v0.8 patient folds over all 500 patients; only stripped renders are trained on
    v08_rows = json.loads((args.root / 'datasets/v08/manifest.json').read_text())
    patients = sorted({r['subject'] for r in v08_rows})
    native_rows = [{**r, 'path': 'datasets/v08/' + r['path']} for r in v08_rows if r['source'] == 'menrt']
    hdbet_rows = [{**r, 'path': 'datasets/v10/' + r['path']} for r in json.loads((args.root / 'datasets/v10/manifest.json').read_text())]
    men = [r for r in native_rows + hdbet_rows if r['input_sha256'] not in seen]
    order = patients[:]
    random.Random(42).shuffle(order)
    pfold = {p: (i % 5) + 1 for i, p in enumerate(order)}
    m_paths = np.asarray([str(args.root / r['path']) for r in men])
    m_y = np.asarray([int(r['label']) for r in men])
    m_fold = np.asarray([pfold[r['subject']] for r in men])
    m_src = np.asarray([r['source'] for r in men])
    m_subj = np.asarray([r['subject'] for r in men])
    assert (m_y == MEN).all() and len(patients) == 500
    is_strip = m_src == 'menrt-hdbet'
    info = {'v07_pool': len(pool) + len(stripped), 'menrt_hdbet_images': int(is_strip.sum()),
            'menrt_hdbet_patients': len(set(m_subj[is_strip])), 'menrt_native_images_not_trained': int((~is_strip).sum()),
            'v10_pool': len(pool) + len(stripped) + int(is_strip.sum())}
    (args.output / 'pool.json').write_text(json.dumps(info, indent=2))
    log(json.dumps(info))

    def patient_recall(pred_by_index, src):
        votes = {}
        for i, c in pred_by_index.items():
            if m_src[int(i)] == src:
                votes.setdefault(m_subj[int(i)], []).append(int(c))
        return float(np.mean([np.bincount(v, minlength=4).argmax() == MEN for v in votes.values()])), len(votes)

    progress_file = args.output / 'cv-progress.json'
    progress = json.loads(progress_file.read_text()) if progress_file.exists() else []
    for k, (fit, val) in enumerate(folds, start=1):
        if any(p['fold'] == k for p in progress):
            continue
        fit_set = set(fit.tolist())
        s_fit = np.asarray([i for i, s in enumerate(s_src) if s in fit_set], dtype=int)
        m_fit = np.nonzero((m_fold != k) & is_strip)[0]
        m_val = np.nonzero(m_fold == k)[0]
        fp = np.concatenate([paths[fit], s_paths[s_fit], m_paths[m_fit]])
        fy = np.concatenate([y[fit], s_y[s_fit], m_y[m_fit]])
        log(f'fold {k}/5 arm=v10 fit={len(fp)} (v07-stripped {len(s_fit)}, menrt-hdbet {len(m_fit)}) val={len(val)} (menrt held out {len(m_val)})')
        _, history = train(fp, fy, SETTINGS['epochs'], (paths[val], y[val]), log)
        best = max(history, key=lambda h: h['macro_f1'])
        model = make_model(pretrained=False)
        model.load_state_dict(best['state'])
        vp = predict(model, DataLoader(Images(paths[val], y[val], False), batch_size=64, num_workers=4)).argmax(1)
        mp = predict(model, DataLoader(Images(m_paths[m_val], m_y[m_val], False), batch_size=64, num_workers=4)).argmax(1)
        ixi = source[val] == 'ixi'
        devpit = (source[val] == 'development') & (y[val] == PIT)
        by_source = {s: {'n': int((source[val] == s).sum()),
                         'predicted_counts': {CLASS_DIRS[c]: int((vp[source[val] == s] == c).sum()) for c in range(4)}}
                     for s in sorted(set(source[val]))}
        progress.append({'fold': k, 'arm': 'v10', 'best_epoch': best['epoch'], **scores(y[val], vp, source[val]),
                         'ixi_native_val': int(ixi.sum()), 'ixi_native_called_meningioma': int((vp[ixi] == MEN).sum()),
                         'dev_pituitary_val': int(devpit.sum()), 'dev_pituitary_correct': int((vp[devpit] == PIT).sum()),
                         'val_by_source': by_source,
                         'menrt_pred': {int(i): int(c) for i, c in zip(m_val, mp)},
                         'epochs': [{kk: vv for kk, vv in h.items() if kk != 'state'} for h in history]})
        progress_file.write_text(json.dumps(progress, indent=2))
        log(json.dumps({'fold': k, 'macro_f1': progress[-1]['macro_f1'], 'best_epoch': best['epoch'],
                        'ixi_native_called_meningioma': progress[-1]['ixi_native_called_meningioma'], 'ixi_native_val': int(ixi.sum())}))
        del model, history, best

    mean = float(np.mean([p['macro_f1'] for p in progress]))
    pooled = {}
    for p in progress:
        pooled.update({int(i): c for i, c in p['menrt_pred'].items()})
    rec_strip, n_strip = patient_recall(pooled, 'menrt-hdbet')
    rec_native, n_native = patient_recall(pooled, 'menrt')
    ixi_rate = sum(p['ixi_native_called_meningioma'] for p in progress) / sum(p['ixi_native_val'] for p in progress)
    pit_rec = sum(p['dev_pituitary_correct'] for p in progress) / sum(p['dev_pituitary_val'] for p in progress)
    crit = {'a_non_inferior_cv': mean >= V07_MEAN - 0.003, 'b_menrt_hdbet_patient_recall_ge_0_90': rec_strip >= 0.90,
            'c_ixi_native_called_meningioma_le_0_05': ixi_rate <= 0.05, 'd_dev_pituitary_recall_ge_0_95': pit_rec >= 0.95}
    cv = {'v10': {'mean_macro_f1': mean, 'std_macro_f1': float(np.std([p['macro_f1'] for p in progress])),
                  'mean_dev_subset_macro_f1': float(np.mean([p['dev_subset_macro_f1'] for p in progress])),
                  'folds': [{kk: vv for kk, vv in p.items() if kk not in ('epochs', 'menrt_pred')} for p in progress]},
          'v07_recorded_mean_macro_f1': V07_MEAN,
          'menrt_heldout': {'hdbet_patient_recall': rec_strip, 'hdbet_patients': n_strip,
                            'native_patient_recall_descriptive': rec_native, 'native_patients': n_native},
          'ixi_native_called_meningioma_rate': ixi_rate, 'dev_pituitary_recall': pit_rec,
          'criteria': crit, 'selected': 'v10' if all(crit.values()) else 'none',
          'rule': 'reports/v10-training-config.json: selected iff (a) and (b) and (c) and (d)'}
    (args.output / 'cross-validation.json').write_text(json.dumps(cv, indent=2))
    log(json.dumps({'mean': mean, 'menrt_hdbet_recall': rec_strip, 'dev_pituitary_recall': pit_rec, 'menrt_native_recall': rec_native,
                    'ixi_rate': ixi_rate, 'criteria': crit, 'selected': cv['selected']}))
    if cv['selected'] != 'v10' and not args.owner_exception:
        log('v1.0 not selected: no final model trained')
        return
    if cv['selected'] != 'v10':
        log('v1.0 not selected by the pre-declared rule; final model trained as an OWNER EXCEPTION after seeing CV results (see reports/model-selection-v10.json)')
    epochs = int(np.median([p['best_epoch'] for p in progress]))
    ap = np.concatenate([paths, s_paths, m_paths[is_strip]])
    ay = np.concatenate([y, s_y, m_y[is_strip]])
    log(f'final v1.0 model on whole pool ({len(ay)} images) for {epochs} epochs')
    model, _ = train(ap, ay, epochs, None, log)
    torch.save(model.state_dict(), args.output / 'model.pth')
    meta = {'name': 'efficientnet_b0 fine-tuned v1.0 candidate (demonstration only)', 'architecture': 'efficientnet_b0_finetuned',
            'classes': CLASS_DIRS, 'sklearn_version': sklearn.__version__, 'torch_version': torch.__version__,
            'trained_at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
            'files_sha256': {'model.pth': hashlib.sha256((args.output / 'model.pth').read_bytes()).hexdigest()},
            'settings': SETTINGS, 'augmentation': AUGMENT, 'final_epochs': epochs, 'pool_total': int(len(ay)),
            'grouped_cv_macro_f1': mean, 'v07_same_folds_macro_f1': V07_MEAN,
            'training_data_licences': 'includes BraTS 2024 MEN-RT (CC BY-NC 4.0): non-commercial use only',
            'selection': cv['selected'] if cv['selected'] == 'v10' else 'owner exception after CV results: pre-declared criterion (a) failed (mean CV macro-F1 below v0.7 - 0.003); (b)(c)(d) passed',
            'clinical_validation': False, 'external_cohorts_used': False, 'holdout_used': False}
    (args.output / 'model_meta.json').write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding='utf-8')
    log('done')


if __name__ == '__main__':
    main()
