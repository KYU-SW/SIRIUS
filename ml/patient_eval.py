"""Patient-level evaluation helpers for an external cohort (no torch needed).

The functions here take per-image class probabilities that were already computed
by a frozen model, and turn them into image-level and patient-level metrics with
patient-cluster bootstrap confidence intervals.

Privacy rules (same as audit_patient_groups.py):
- raw patient identifiers are replaced by salted SHA-256 digests as soon as they
  are read, and only aggregate counts and metrics are ever returned;
- image paths, per-image predictions and patient digests never appear in the
  summary that is meant to be published.
"""
from collections import Counter, defaultdict
import hashlib
import hmac

import numpy as np

from features import CLASS_DIRS

MIN_PATIENTS_PER_CLASS = 20


def opaque_patient(raw_id, salt):
    """Return a salted digest of a patient identifier; the raw id is not kept."""
    raw = str(raw_id).strip()
    if not raw:
        raise ValueError('Missing patient identifier')
    if not salt:
        raise ValueError('A private salt is required to hash patient identifiers')
    return hmac.new(salt.encode('utf-8'), raw.encode('utf-8'), hashlib.sha256).hexdigest()


def label_index(label):
    if label not in CLASS_DIRS:
        raise ValueError('Unknown class label')
    return CLASS_DIRS.index(label)


def confusion(y_true, y_pred, n_classes):
    matrix = np.zeros((n_classes, n_classes), dtype=int)
    for t, p in zip(y_true, y_pred):
        matrix[t, p] += 1
    return matrix


def class_metrics(matrix, present):
    """Per-class precision/recall/F1 and macro-F1 over classes present in the truth."""
    rows = {}
    f1s = []
    for c in range(matrix.shape[0]):
        tp = matrix[c, c]
        support = int(matrix[c].sum())
        predicted = int(matrix[:, c].sum())
        precision = tp / predicted if predicted else 0.0
        recall = tp / support if support else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        rows[CLASS_DIRS[c]] = {
            'support': support,
            'precision': round(float(precision), 4),
            'recall': round(float(recall), 4),
            'f1': round(float(f1), 4),
        }
        if c in present:
            f1s.append(f1)
    macro = float(np.mean(f1s)) if f1s else 0.0
    return rows, macro


def score(y_true, y_pred):
    y_true = np.asarray(y_true, dtype=int)
    y_pred = np.asarray(y_pred, dtype=int)
    matrix = confusion(y_true, y_pred, len(CLASS_DIRS))
    present = sorted(set(y_true.tolist()))
    per_class, macro = class_metrics(matrix, present)
    accuracy = float((y_true == y_pred).mean()) if len(y_true) else 0.0
    return {
        'n': int(len(y_true)),
        'accuracy': round(accuracy, 4),
        'macro_f1': round(macro, 4),
        'classes_present': [CLASS_DIRS[c] for c in present],
        'per_class': per_class,
        'confusion_matrix': matrix.tolist(),
    }


def patient_table(rows):
    """Group image rows by patient and average their probabilities.

    rows: iterable of dicts with keys patient (digest), label (index),
          probs (sequence of class probabilities) and optional site.
    A patient whose images carry different labels is rejected, because a
    patient-level label must be unambiguous.
    """
    grouped = defaultdict(list)
    labels, sites = {}, {}
    for row in rows:
        patient = row['patient']
        if patient in labels and labels[patient] != row['label']:
            raise ValueError('A patient has images with conflicting labels')
        labels[patient] = row['label']
        sites[patient] = row.get('site') or 'unspecified'
        probs = np.asarray(row['probs'], dtype=float)
        if probs.shape != (len(CLASS_DIRS),) or not np.isfinite(probs).all():
            raise ValueError('Invalid probability vector')
        grouped[patient].append(probs)
    patients = sorted(grouped)
    mean_probs = np.stack([np.mean(grouped[p], axis=0) for p in patients])
    return patients, np.asarray([labels[p] for p in patients]), mean_probs, [sites[p] for p in patients]


def bootstrap_ci(patient_rows, n_boot=2000, seed=0, level=0.95):
    """Patient-cluster bootstrap: resample patients, keep all of their images."""
    rng = np.random.default_rng(seed)
    patients = list(patient_rows)
    if not patients:
        return None
    accs, f1s = [], []
    for _ in range(n_boot):
        pick = rng.integers(0, len(patients), len(patients))
        y_true, y_pred = [], []
        for i in pick:
            t, p = patient_rows[patients[i]]
            y_true.extend(t)
            y_pred.extend(p)
        result = score(y_true, y_pred)
        accs.append(result['accuracy'])
        f1s.append(result['macro_f1'])
    lo, hi = (1 - level) / 2 * 100, (1 + level) / 2 * 100
    return {
        'method': 'patient-cluster bootstrap',
        'resamples': n_boot,
        'level': level,
        'accuracy': [round(float(np.percentile(accs, lo)), 4), round(float(np.percentile(accs, hi)), 4)],
        'macro_f1': [round(float(np.percentile(f1s, lo)), 4), round(float(np.percentile(f1s, hi)), 4)],
    }


def evaluate(rows, development_patients=(), n_boot=2000, seed=0, min_patients=MIN_PATIENTS_PER_CLASS):
    """Return a publishable summary (aggregates only) for an external cohort."""
    rows = list(rows)
    if not rows:
        raise ValueError('No evaluation rows')
    development = set(development_patients)
    overlap = {row['patient'] for row in rows} & development
    if overlap:
        # Leakage makes the evaluation invalid; report only the count.
        raise ValueError(f'{len(overlap)} evaluation patients also appear in development data')

    y_true = [row['label'] for row in rows]
    y_pred = [int(np.argmax(row['probs'])) for row in rows]
    image_level = score(y_true, y_pred)

    patients, p_true, p_probs, p_sites = patient_table(rows)
    patient_level = score(p_true, np.argmax(p_probs, axis=1))

    per_patient = defaultdict(lambda: ([], []))
    for row, pred in zip(rows, y_pred):
        per_patient[row['patient']][0].append(row['label'])
        per_patient[row['patient']][1].append(pred)

    patients_per_class = Counter(CLASS_DIRS[int(t)] for t in p_true)
    insufficient = sorted(c for c in CLASS_DIRS if patients_per_class.get(c, 0) < min_patients)

    by_site = {}
    for site in sorted(set(p_sites)):
        idx = [i for i, s in enumerate(p_sites) if s == site]
        by_site[site] = score(p_true[idx], np.argmax(p_probs[idx], axis=1))

    return {
        'patients': len(patients),
        'images': len(rows),
        'patients_per_class': {c: patients_per_class.get(c, 0) for c in CLASS_DIRS},
        'development_patient_overlap': 0,
        'image_level': image_level,
        'image_level_ci': bootstrap_ci(dict(per_patient), n_boot=n_boot, seed=seed),
        'patient_level': patient_level,
        'patient_level_by_site': by_site,
        'classes_below_minimum': insufficient,
        'minimum_patients_per_class': min_patients,
        'interpretable_as_four_class_result': not insufficient,
    }
