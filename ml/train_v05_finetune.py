"""v0.5 stage 2: full fine-tuning of EfficientNet-B0 on the same training pool, folds and augmentation as train_v05.py.

External cohorts are never read. Per fold, the best epoch is chosen on that fold's validation
images (originals only); the final model is trained on the whole pool for the median best epoch.

  python ml/train_v05_finetune.py --root C:/neuro --output C:/neuro/ml/experiments/run-010-v05-finetune [--final-only]
"""
import argparse
import datetime
import hashlib
import json
import time
from pathlib import Path

import numpy as np
from PIL import Image
import sklearn
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import StratifiedGroupKFold
import torch
from torch.utils.data import DataLoader, Dataset
from torchvision.models import efficientnet_b0, EfficientNet_B0_Weights

from features import CLASS_DIRS
from train_candidates import perceptual_groups
from train_v05 import AUGMENT, augment, load_pool

SETTINGS = {'epochs': 8, 'batch_size': 32, 'lr': 3e-4, 'weight_decay': 1e-4, 'label_smoothing': 0.05,
            'augment_probability': 2 / 3, 'scheduler': 'cosine', 'loss': 'class-weighted cross-entropy (inverse frequency)',
            'seed': 42}
TRANSFORM = EfficientNet_B0_Weights.IMAGENET1K_V1.transforms()


def make_model(pretrained=True):
    model = efficientnet_b0(weights=EfficientNet_B0_Weights.IMAGENET1K_V1 if pretrained else None)
    model.classifier = torch.nn.Sequential(torch.nn.Dropout(0.2), torch.nn.Linear(1280, 4))
    return model


class Images(Dataset):
    def __init__(self, paths, labels, train):
        self.paths, self.labels, self.train = paths, labels, train

    def __len__(self):
        return len(self.paths)

    def __getitem__(self, i):
        rng = np.random.default_rng()
        with Image.open(self.paths[i]) as image:
            image = image.convert('RGB')
            if self.train and rng.random() < SETTINGS['augment_probability']:
                image = augment(image, rng).convert('RGB')
            return TRANSFORM(image), int(self.labels[i])


def predict(model, loader):
    model.eval()
    probs = []
    with torch.inference_mode():
        for xb, _ in loader:
            probs.append(model(xb).softmax(1).numpy())
    return np.concatenate(probs)


def train(paths, y, epochs, val=None, log=print):
    torch.manual_seed(SETTINGS['seed'])
    model = make_model()
    counts = np.bincount(y, minlength=4).astype(np.float32)
    weight = torch.tensor(counts.sum() / (4 * np.maximum(counts, 1)), dtype=torch.float32)
    loss_fn = torch.nn.CrossEntropyLoss(weight=weight, label_smoothing=SETTINGS['label_smoothing'])
    opt = torch.optim.AdamW(model.parameters(), lr=SETTINGS['lr'], weight_decay=SETTINGS['weight_decay'])
    loader = DataLoader(Images(paths, y, True), batch_size=SETTINGS['batch_size'], shuffle=True, num_workers=4, persistent_workers=True)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=epochs * len(loader))
    history = []
    for epoch in range(1, epochs + 1):
        model.train()
        t0 = time.time()
        for xb, yb in loader:
            opt.zero_grad()
            loss = loss_fn(model(xb), yb)
            loss.backward()
            opt.step()
            sched.step()
        row = {'epoch': epoch, 'seconds': round(time.time() - t0)}
        if val is not None:
            vp, vy = val
            p = predict(model, DataLoader(Images(vp, vy, False), batch_size=64, num_workers=4)).argmax(1)
            row.update({'macro_f1': float(f1_score(vy, p, average='macro')), 'accuracy': float(accuracy_score(vy, p))})
            row['state'] = {k: v.clone() for k, v in model.state_dict().items()}
        history.append(row)
        log(json.dumps({k: v for k, v in row.items() if k != 'state'}))
    return model, history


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

    pool, _ = load_pool(args.root)
    y = np.asarray([r['label'] for r in pool])
    source = np.asarray([r['source'] for r in pool])
    groups = perceptual_groups([int(r['phash'], 16) for r in pool])
    paths = np.asarray([str(args.root / r['path']) for r in pool])
    folds = list(StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=42).split(np.zeros((len(y), 1)), y, groups))
    progress_file = args.output / 'cv-progress.json'
    progress = json.loads(progress_file.read_text()) if progress_file.exists() else []
    if not args.final_only:
        for index, (fit, val) in enumerate(folds, start=1):
            if any(p['fold'] == index for p in progress):
                continue
            log(f'fold {index}/5 fit={len(fit)} val={len(val)}')
            _, history = train(paths[fit], y[fit], SETTINGS['epochs'], (paths[val], y[val]), log)
            best = max(history, key=lambda h: h['macro_f1'])
            model = make_model(pretrained=False)
            model.load_state_dict(best['state'])
            vp = predict(model, DataLoader(Images(paths[val], y[val], False), batch_size=64, num_workers=4)).argmax(1)
            dv = source[val] == 'development'
            progress.append({'fold': index, 'best_epoch': best['epoch'], 'macro_f1': best['macro_f1'], 'accuracy': best['accuracy'],
                             'dev_subset_macro_f1': float(f1_score(y[val][dv], vp[dv], average='macro')),
                             'epochs': [{k: v for k, v in h.items() if k != 'state'} for h in history]})
            progress_file.write_text(json.dumps(progress, indent=2))
    cv = {'mean_macro_f1': float(np.mean([p['macro_f1'] for p in progress])), 'std_macro_f1': float(np.std([p['macro_f1'] for p in progress])),
          'mean_accuracy': float(np.mean([p['accuracy'] for p in progress])),
          'dev_subset_mean_macro_f1': float(np.mean([p['dev_subset_macro_f1'] for p in progress])), 'folds': progress}
    (args.output / 'cross-validation.json').write_text(json.dumps(cv, indent=2))
    log(json.dumps({k: v for k, v in cv.items() if k != 'folds'}))
    epochs = int(np.median([p['best_epoch'] for p in progress]))
    log(f'final model on whole pool for {epochs} epochs')
    model, _ = train(paths, y, epochs, None, log)
    torch.save(model.state_dict(), args.output / 'model.pth')
    meta = {'name': 'efficientnet_b0 fine-tuned v0.5 candidate (demonstration only)', 'architecture': 'efficientnet_b0_finetuned',
            'classes': CLASS_DIRS, 'sklearn_version': sklearn.__version__, 'torch_version': torch.__version__,
            'trained_at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
            'files_sha256': {'model.pth': hashlib.sha256((args.output / 'model.pth').read_bytes()).hexdigest()},
            'settings': SETTINGS, 'augmentation': AUGMENT, 'final_epochs': epochs,
            'grouped_cv_macro_f1': cv['mean_macro_f1'], 'clinical_validation': False, 'external_cohorts_used': False}
    (args.output / 'model_meta.json').write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding='utf-8')
    log('done')


if __name__ == '__main__':
    main()
