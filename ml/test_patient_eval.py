import csv
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

from patient_eval import bootstrap_ci, evaluate, opaque_patient, patient_table

HERE = Path(__file__).resolve().parent


def onehot(c, strength=0.9):
    probs = np.full(4, (1 - strength) / 3)
    probs[c] = strength
    return probs.tolist()


def cohort(n_per_class=3, images=2, wrong_patient=None):
    rows = []
    for c in range(4):
        for p in range(n_per_class):
            patient = opaque_patient(f'P{c}-{p}', 'salt')
            for _ in range(images):
                pred = (c + 1) % 4 if patient == wrong_patient else c
                rows.append({'patient': patient, 'label': c, 'probs': onehot(pred), 'site': 'A' if p % 2 else 'B'})
    return rows


class PatientLevelEvaluation(unittest.TestCase):
    def test_patient_identifier_is_salted_and_not_reversible_text(self):
        digest = opaque_patient('SYNTHETIC-PID-123', 'salt-a')
        self.assertEqual(len(digest), 64)
        self.assertNotIn('SYNTHETIC', digest)
        self.assertNotEqual(digest, opaque_patient('SYNTHETIC-PID-123', 'salt-b'))
        with self.assertRaises(ValueError):
            opaque_patient('', 'salt')
        with self.assertRaises(ValueError):
            opaque_patient('PID', '')

    def test_perfect_cohort_scores_one_at_both_levels(self):
        summary = evaluate(cohort(), n_boot=50, min_patients=3)
        self.assertEqual(summary['patients'], 12)
        self.assertEqual(summary['images'], 24)
        self.assertEqual(summary['image_level']['macro_f1'], 1.0)
        self.assertEqual(summary['patient_level']['accuracy'], 1.0)
        self.assertTrue(summary['interpretable_as_four_class_result'])
        self.assertEqual(set(summary['patient_level_by_site']), {'A', 'B'})

    def test_patient_counts_once_even_with_many_images(self):
        wrong = opaque_patient('P0-0', 'salt')
        summary = evaluate(cohort(images=5, wrong_patient=wrong), n_boot=50, min_patients=3)
        self.assertEqual(summary['patient_level']['n'], 12)
        self.assertAlmostEqual(summary['patient_level']['accuracy'], round(11 / 12, 4))

    def test_development_overlap_is_rejected(self):
        rows = cohort()
        with self.assertRaisesRegex(ValueError, '1 evaluation patients'):
            evaluate(rows, development_patients=[rows[0]['patient']], n_boot=10)

    def test_conflicting_labels_within_patient_are_rejected(self):
        rows = cohort()
        rows[1] = dict(rows[1], label=(rows[1]['label'] + 1) % 4)
        with self.assertRaisesRegex(ValueError, 'conflicting labels'):
            patient_table(rows)

    def test_small_classes_are_flagged_not_hidden(self):
        rows = [r for r in cohort() if r['label'] != 2]
        summary = evaluate(rows, n_boot=20, min_patients=3)
        self.assertIn('pituitary_tumor', summary['classes_below_minimum'])
        self.assertFalse(summary['interpretable_as_four_class_result'])
        self.assertNotIn('pituitary_tumor', summary['patient_level']['classes_present'])

    def test_bootstrap_resamples_patients(self):
        ci = bootstrap_ci({'a': ([0, 0], [0, 0]), 'b': ([1], [0])}, n_boot=200, seed=1)
        self.assertEqual(ci['method'], 'patient-cluster bootstrap')
        self.assertLessEqual(ci['accuracy'][0], ci['accuracy'][1])

    def test_summary_contains_no_patient_digests_or_paths(self):
        rows = cohort()
        text = json.dumps(evaluate(rows, n_boot=20, min_patients=3))
        for row in rows:
            self.assertNotIn(row['patient'], text)


class ExternalCohortCommand(unittest.TestCase):
    def test_cli_with_precomputed_predictions_writes_aggregate_only(self):
        protocol = json.loads((HERE.parent / 'reports' / 'patient-level-validation-protocol.json').read_text(encoding='utf-8'))
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            with open(tmp / 'manifest.csv', 'w', newline='') as m, open(tmp / 'pred.csv', 'w', newline='') as p:
                mw, pw = csv.writer(m), csv.writer(p)
                mw.writerow(['image', 'label', 'patient_id', 'site'])
                pw.writerow(['image', 'p0', 'p1', 'p2', 'p3'])
                labels = ['glioma_tumor', 'meningioma_tumor', 'pituitary_tumor', 'no_tumor']
                for c, label in enumerate(labels):
                    for i in range(2):
                        name = f'img-{c}-{i}.png'
                        mw.writerow([name, label, f'SECRET-PID-{c}-{i}', 'S1'])
                        pw.writerow([name] + onehot(c))
            out = tmp / 'result.json'
            env = dict(os.environ, SIRIUS_PATIENT_SALT='test-salt')
            result = subprocess.run(
                [sys.executable, str(HERE / 'evaluate_external_cohort.py'), '--manifest', str(tmp / 'manifest.csv'),
                 '--protocol', str(HERE.parent / 'reports' / 'patient-level-validation-protocol.json'),
                 '--predictions', str(tmp / 'pred.csv'), '--output', str(out), '--bootstrap', '20', '--min-patients', '2'],
                capture_output=True, text=True, env=env, cwd=HERE)
            self.assertEqual(result.returncode, 0, result.stderr)
            text = out.read_text(encoding='utf-8')
            self.assertNotIn('SECRET-PID', text)
            self.assertNotIn('img-', text)
            summary = json.loads(text)
            self.assertEqual(summary['patients'], 8)
            self.assertFalse(summary['clinical_validation'])
            self.assertEqual(protocol['status'], 'registered-not-executed')


if __name__ == '__main__':
    unittest.main()
