"""Evaluate the frozen model on an external cohort at image and patient level.

This script is the execution side of reports/patient-level-validation-protocol.json.
It has NOT been run on a real external cohort yet: the project does not have a
patient-identified dataset from a source unused in development. See
docs/VALIDATION_PLAN.md.

Usage (private manifest stays outside Git):

  set SIRIUS_PATIENT_SALT=<private random string>
  python ml/evaluate_external_cohort.py \
      --manifest datasets/external/manifest.csv \
      --protocol reports/patient-level-validation-protocol.json \
      --output reports/external-patient-level-result.json

manifest.csv columns: image,label,patient_id[,site]
  image       path relative to the manifest file
  label       one of glioma_tumor / meningioma_tumor / pituitary_tumor / no_tumor
  patient_id  identifier from the source cohort (hashed immediately, never written)
  site        optional acquisition site or scanner group

--predictions lets you pass precomputed probabilities (columns image,p0,p1,p2,p3)
so that metrics can be recomputed without torch.
"""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path

from features import CLASS_DIRS
from patient_eval import MIN_PATIENTS_PER_CLASS, evaluate, label_index, opaque_patient

HERE = Path(__file__).resolve().parent


def sha256(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def check_protocol(protocol, model_dir):
    """The model must be frozen before the cohort is opened: hashes must match."""
    for name, expected in protocol['frozen_model']['files_sha256'].items():
        if sha256(Path(model_dir) / name) != expected:
            raise SystemExit(f'{name} differs from the pre-registered frozen model')
    if protocol.get('selection_or_training_on_this_dataset') is not False:
        raise SystemExit('Protocol must state that the cohort is not used for selection or training')


def read_manifest(path, salt):
    root = Path(path).resolve().parent
    rows = []
    with open(path, newline='', encoding='utf-8-sig') as handle:
        for record in csv.DictReader(handle):
            image = (root / record['image']).resolve()
            if not image.is_relative_to(root):
                raise SystemExit('Manifest path escapes the cohort directory')
            rows.append({
                'image': image,
                'label': label_index(record['label'].strip()),
                'patient': opaque_patient(record['patient_id'], salt),
                'site': (record.get('site') or '').strip() or None,
            })
    return rows


def attach_predictions(rows, predictions):
    probs = {}
    with open(predictions, newline='', encoding='utf-8-sig') as handle:
        for record in csv.DictReader(handle):
            key = (Path(predictions).resolve().parent / record['image']).resolve()
            probs[key] = [float(record[f'p{i}']) for i in range(len(CLASS_DIRS))]
    for row in rows:
        if row['image'] not in probs:
            raise SystemExit('A manifest image has no precomputed prediction')
        row['probs'] = probs[row['image']]


def predict_with_model(rows, model_dir):
    os.environ['MODEL_DIR'] = str(model_dir)
    import infer_server
    infer_server.MODEL_DIR = str(model_dir)
    infer_server.MODEL, infer_server.META = infer_server.load_model()
    for row in rows:
        row['probs'] = infer_server.analyze(row['image'].read_bytes())['probs']


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--manifest', required=True)
    parser.add_argument('--protocol', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--model-dir', default=str(HERE))
    parser.add_argument('--predictions')
    parser.add_argument('--development-patients', help='text file of salted development patient digests, one per line')
    parser.add_argument('--bootstrap', type=int, default=2000)
    parser.add_argument('--min-patients', type=int, default=MIN_PATIENTS_PER_CLASS)
    args = parser.parse_args()

    salt = os.environ.get('SIRIUS_PATIENT_SALT', '')
    protocol = json.loads(Path(args.protocol).read_text(encoding='utf-8'))
    check_protocol(protocol, args.model_dir)

    rows = read_manifest(args.manifest, salt)
    if args.predictions:
        attach_predictions(rows, args.predictions)
    else:
        predict_with_model(rows, args.model_dir)

    development = []
    if args.development_patients:
        development = [line.strip() for line in Path(args.development_patients).read_text().splitlines() if line.strip()]

    summary = evaluate(rows, development, n_boot=args.bootstrap, min_patients=args.min_patients)
    summary['protocol_sha256'] = sha256(args.protocol)
    summary['manifest_sha256'] = sha256(args.manifest)
    summary['clinical_validation'] = False
    Path(args.output).write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(f"patients={summary['patients']} images={summary['images']} "
          f"patient-level macro-F1={summary['patient_level']['macro_f1']}")


if __name__ == '__main__':
    main()
