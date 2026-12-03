"""v0.8: v0.7 pool + BraTS 2024 MEN-RT meningioma slices (native and approximately skull-stripped, ml/render_v08_menrt.py),
same recipe (imported unchanged from train_v05_finetune.py). Pre-declared in reports/v08-training-config.json.

Folds: the v0.6/v0.7 folds exactly for the v0.7 pool (v0.6 pool, run-011-v06-finetune/groups.npy,
StratifiedGroupKFold(5, shuffle=True, random_state=42); v0.7 stripped copies on the training side of their source image's
fold). MEN-RT patients are assigned to folds by patient: sorted patient ids, random.Random(42).shuffle, fold = position mod 5;
both renders (native, stripped) of a patient stay in that patient's fold.
Training side of fold k = v0.7 training side + MEN-RT patients of the other four folds.
Validation for selection and best-epoch choice = the v0.6 validation fold (original images only), so the v0.8 score is
directly comparable with the recorded v0.7 fold scores. Descriptive only: meningioma recall of the same best-epoch model on the
held-out MEN-RT patients of fold k (native and stripped renders, patient-level majority vote also reported).

Selection (pre-declared, amendment 2 before any score): v0.8 is selected iff (a) its mean CV macro-F1 on these folds is
>= v0.7's recorded 0.99304 - 0.003 (noise margin) AND (b) its pooled held-out MEN-RT patient-level meningioma recall is higher
than that of the frozen v0.7 final model (never trained on MEN-RT) on the same patients. The final v0.8 model is trained (whole v0.8 pool, median best epoch) only if selected; otherwise the frozen v0.7
model (model.pth 05a75188...) stays the final model.

  python ml/train_v08_finetune.py --root C:/neuro --v06 C:/neuro/ml/experiments/run-011-v06-finetune --v07 C:/neuro/ml/experiments/run-012-v07-finetune --output C:/neuro/ml/experiments/run-013-v08-finetune
"""
import argparse
import datetime
import hashlib
import json
import random
from pathlib import Path

import numpy as np
import sklearn
from sklearn.metrics import f1_score
from sklearn.model_selection import StratifiedGroupKFold
import torch
from torch.utils.data import DataLoader

from features import CLASS_DIRS
from train_v05 import AUGMENT
from train_v05_finetune import SETTINGS, Images, make_model, predict, train
from train_v06_finetune import load_pool_v06, scores

MEN = CLASS_DIRS.index('meningioma_tumor')


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--v06', type=Path, required=True)
    parser.add_argument('--v07', type=Path, required=True)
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

    # v0.7 stripped copies, exactly as in train_v07_finetune.py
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
    v07_info = json.loads((args.v07 / 'pool.json').read_text())
    assert len(stripped) == v07_info['stripped_copies']

    # MEN-RT, patient-level folds
    men = [r for r in json.loads((args.root / 'datasets/v08/manifest.json').read_text()) if r['input_sha256'] not in seen]
    patients = sorted({r['subject'] for r in men})
    order = patients[:]
    random.Random(42).shuffle(order)
    pfold = {p: (i % 5) + 1 for i, p in enumerate(order)}
    m_paths = np.asarray([str(args.root / 'datasets/v08' / r['path']) for r in men])
    m_y = np.asarray([int(r['label']) for r in men])
    m_fold = np.asarray([pfold[r['subject']] for r in men])
    m_src = np.asarray([r['source'] for r in men])
    m_subj = np.asarray([r['subject'] for r in men])
    assert (m_y == MEN).all()
    info = {'v07_pool': len(pool) + len(stripped), 'menrt_patients': len(patients), 'menrt_images': len(men),
            'menrt_by_source': {s: int((m_src == s).sum()) for s in sorted(set(m_src))},
            'v08_pool': len(pool) + len(stripped) + len(men),
            'menrt_patients_per_fold': {k: sum(v == k for v in pfold.values()) for k in range(1, 6)}}
    (args.output / 'pool.json').write_text(json.dumps(info, indent=2))
    log(json.dumps(info))

    def patient_recall(pred_by_index):
        """Pooled patient-level meningioma recall: majority vote over all of a patient's MEN-RT renders (native + stripped),
        ties -> lowest class index (np.argmax), as in the external patient-level protocols."""
        votes = {}
        for i, c in pred_by_index.items():
            votes.setdefault(m_subj[int(i)], []).append(int(c))
        return float(np.mean([np.bincount(v, minlength=4).argmax() == MEN for v in votes.values()])), len(votes)

    v07_menrt_file = args.output / 'v07-final-on-menrt.json'
    if not v07_menrt_file.exists():
        ref = make_model(pretrained=False)
        ref.load_state_dict(torch.load(args.v07 / 'model.pth', map_location='cpu'))
        rp = predict(ref, DataLoader(Images(m_paths, m_y, False), batch_size=64, num_workers=4)).argmax(1)
        v07_menrt_file.write_text(json.dumps({int(i): int(c) for i, c in enumerate(rp)}))
        del ref
    v07_menrt_pred = {int(i): int(c) for i, c in json.loads(v07_menrt_file.read_text()).items()}
    v07_menrt_recall, n_pat = patient_recall(v07_menrt_pred)
    log(json.dumps({'v07_final_menrt_patient_recall': v07_menrt_recall, 'patients': n_pat}))

    v07 = json.loads((args.v07 / 'cv-progress.json').read_text())
    progress_file = args.output / 'cv-progress.json'
    progress = json.loads(progress_file.read_text()) if progress_file.exists() else []
    for k, (fit, val) in enumerate(folds, start=1):
        if any(p['fold'] == k for p in progress):
            continue
        fit_set = set(fit.tolist())
        s_fit = np.asarray([i for i, s in enumerate(s_src) if s in fit_set], dtype=int)
        m_fit = np.nonzero(m_fold != k)[0]
        m_val = np.nonzero(m_fold == k)[0]
        fp = np.concatenate([paths[fit], s_paths[s_fit], m_paths[m_fit]])
        fy = np.concatenate([y[fit], s_y[s_fit], m_y[m_fit]])
        log(f'fold {k}/5 arm=v08 fit={len(fp)} (v07-stripped {len(s_fit)}, menrt {len(m_fit)}) val={len(val)} (menrt held out {len(m_val)})')
        _, history = train(fp, fy, SETTINGS['epochs'], (paths[val], y[val]), log)
        best = max(history, key=lambda h: h['macro_f1'])
        model = make_model(pretrained=False)
        model.load_state_dict(best['state'])
        vp = predict(model, DataLoader(Images(paths[val], y[val], False), batch_size=64, num_workers=4)).argmax(1)
        mp = predict(model, DataLoader(Images(m_paths[m_val], m_y[m_val], False), batch_size=64, num_workers=4)).argmax(1)
        menrt = {}
        for s in sorted(set(m_src[m_val])):
            sel = m_src[m_val] == s
            subj = m_subj[m_val][sel]
            pred = mp[sel]
            votes = [np.bincount(pred[subj == u], minlength=4).argmax() for u in sorted(set(subj))]
            menrt[s] = {'images': int(sel.sum()), 'image_recall': float((pred == MEN).mean()),
                        'patients': len(votes), 'patient_majority_recall': float(np.mean(np.asarray(votes) == MEN)),
                        'predicted_counts': {CLASS_DIRS[c]: int((pred == c).sum()) for c in range(4)}}
        progress.append({'fold': k, 'arm': 'v08', 'best_epoch': best['epoch'], **scores(y[val], vp, source[val]),
                         'menrt_heldout': menrt, 'menrt_pred': {int(i): int(c) for i, c in zip(m_val, mp)},
                         'epochs': [{kk: vv for kk, vv in h.items() if kk != 'state'} for h in history]})
        progress_file.write_text(json.dumps(progress, indent=2))
        log(json.dumps({'fold': k, 'macro_f1': progress[-1]['macro_f1'], 'menrt_heldout': menrt}))
        del model, history, best

    v08_mean = float(np.mean([p['macro_f1'] for p in progress]))
    v07_mean = float(np.mean([p['macro_f1'] for p in v07]))
    srcs = sorted({s for p in progress for s in p['menrt_heldout']})
    cv = {'v08': {'mean_macro_f1': v08_mean, 'std_macro_f1': float(np.std([p['macro_f1'] for p in progress])),
                  'mean_dev_subset_macro_f1': float(np.mean([p['dev_subset_macro_f1'] for p in progress])),
                  'menrt_heldout_mean_image_recall': {s: float(np.mean([p['menrt_heldout'][s]['image_recall'] for p in progress])) for s in srcs},
                  'menrt_heldout_mean_patient_recall': {s: float(np.mean([p['menrt_heldout'][s]['patient_majority_recall'] for p in progress])) for s in srcs},
                  'folds': [{kk: vv for kk, vv in p.items() if kk != 'epochs'} for p in progress]},
          'v07_recorded': {'mean_macro_f1': v07_mean, 'folds': [{'fold': p['fold'], 'macro_f1': p['macro_f1']} for p in v07]},
          'rule': 'amended (reports/v08-training-config.json amendment 2): v0.8 selected iff (a) mean CV macro-F1 on the v0.6 folds '
                  '(original validation images) >= recorded v0.7 mean - 0.003 AND (b) pooled held-out MEN-RT patient-level meningioma '
                  'recall > v0.7 final model recall on the same patients'}
    pooled = {}
    for p in progress:
        pooled.update(p['menrt_pred'])
    v08_menrt_recall, n08 = patient_recall(pooled)
    assert n08 == n_pat
    crit_a = v08_mean >= v07_mean - 0.003
    crit_b = v08_menrt_recall > v07_menrt_recall
    cv['menrt_patient_recall'] = {'v08_pooled_heldout': v08_menrt_recall, 'v07_final': v07_menrt_recall, 'patients': n_pat}
    cv['criteria'] = {'a_non_inferior_cv': crit_a, 'b_menrt_recall_higher': crit_b, 'original_rule_strictly_higher_cv': v08_mean > v07_mean}
    for p in cv['v08']['folds']:
        p.pop('menrt_pred', None)
    cv['selected'] = 'v08' if crit_a and crit_b else 'v07'
    (args.output / 'cross-validation.json').write_text(json.dumps(cv, indent=2))
    log(json.dumps({'v08': v08_mean, 'v07': v07_mean, 'selected': cv['selected']}))
    if cv['selected'] != 'v08':
        log('v0.8 not selected: no final v0.8 model trained; frozen v0.7 stays final')
        return
    epochs = int(np.median([p['best_epoch'] for p in progress]))
    ap = np.concatenate([paths, s_paths, m_paths])
    ay = np.concatenate([y, s_y, m_y])
    log(f'final v0.8 model on whole pool ({len(ay)} images) for {epochs} epochs')
    model, _ = train(ap, ay, epochs, None, log)
    torch.save(model.state_dict(), args.output / 'model.pth')
    meta = {'name': 'efficientnet_b0 fine-tuned v0.8 candidate (demonstration only)', 'architecture': 'efficientnet_b0_finetuned',
            'classes': CLASS_DIRS, 'sklearn_version': sklearn.__version__, 'torch_version': torch.__version__,
            'trained_at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
            'files_sha256': {'model.pth': hashlib.sha256((args.output / 'model.pth').read_bytes()).hexdigest()},
            'settings': SETTINGS, 'augmentation': AUGMENT, 'final_epochs': epochs, 'pool_total': int(len(ay)),
            'grouped_cv_macro_f1': v08_mean, 'v07_same_folds_macro_f1': v07_mean,
            'training_data_licences': 'includes BraTS 2024 MEN-RT (CC BY-NC 4.0): non-commercial use only',
            'clinical_validation': False, 'external_cohorts_used': False, 'holdout_used': False}
    (args.output / 'model_meta.json').write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding='utf-8')
    log('done')


if __name__ == '__main__':
    main()
