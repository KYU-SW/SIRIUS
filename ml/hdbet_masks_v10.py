"""v1.0 stage A: HD-BET (v2.0.1, MIC-DKFZ, Apache-2.0; weights Zenodo 14445620 release_v1.5.0, CC BY 4.0) brain masks for
BraTS 2024 MEN-RT T1c, CPU. Runs in a separate venv (C:/neuro/.venv-hdbet) so the training environment is untouched.

Same patients and timepoint as ml/restrip_v08_menrt.py (lowest timepoint per patient; 0402 replaced by the fix zip).
Writes <out>/masks/<pid>.nii.gz (binary brain mask in the input image space) and <out>/hdbet_log.json. Resumable.

  C:/neuro/.venv-hdbet/Scripts/python.exe ml/hdbet_masks_v10.py --zip <training zip> --fix-zip <0402 zip> --params C:/neuro/.tools/hd-bet/params --out C:/neuro/datasets/v10 [--limit 3]
"""
import argparse
import gzip
import io
import json
import os
import re
import shutil
import tempfile
import time
import zipfile
from pathlib import Path

PAT = re.compile(r'(BraTS-MEN-RT-(\d+)-(\d+))[-_](t1c|gtv)\.nii(\.gz)?$')


def members_of(path):
    z = zipfile.ZipFile(path)
    out = {}
    for n in z.namelist():
        m = PAT.search(n)
        if m:
            out[(m.group(1), m.group(4))] = (z, n)
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--zip', type=Path, required=True)
    p.add_argument('--fix-zip', type=Path)
    p.add_argument('--params', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--limit', type=int, default=0)
    p.add_argument('--batch', type=int, default=10)
    args = p.parse_args()
    import torch
    os.environ['nnUNet_compile'] = 'F'
    from nnunetv2.inference.predict_from_raw_data import nnUNetPredictor

    members = members_of(args.zip)
    if args.fix_zip:
        members.update(members_of(args.fix_zip))
    cases = {}
    for (case, kind) in members:
        cases.setdefault(case.split('-')[3], set()).add(case)
    jobs = sorted((pid, min(cs, key=lambda c: int(c.split('-')[4]))) for pid, cs in cases.items())
    if args.limit:
        jobs = jobs[:args.limit]
    masks = args.out / 'masks'
    masks.mkdir(parents=True, exist_ok=True)
    todo = [(pid, case) for pid, case in jobs if not (masks / f'{pid}.nii.gz').exists()]
    print(f'{len(jobs)} patients, {len(todo)} to do', flush=True)

    torch.set_num_threads(os.cpu_count())
    predictor = nnUNetPredictor(tile_step_size=0.5, use_gaussian=True, use_mirroring=False, perform_everything_on_device=True,
                                device=torch.device('cpu'), verbose=False, verbose_preprocessing=False)
    predictor.initialize_from_trained_model_folder(str(args.params), 'all')
    log_path = args.out / 'hdbet_log.json'
    log = json.loads(log_path.read_text()) if log_path.exists() else {}
    for b in range(0, len(todo), args.batch):
        chunk = todo[b:b + args.batch]
        tmp = Path(tempfile.mkdtemp(prefix='hdbet_', dir=str(args.out)))
        try:
            ins, outs = [], []
            for pid, case in chunk:
                z, n = members[(case, 't1c')]
                data = z.read(n)
                if not n.endswith('.gz'):
                    data = gzip.compress(data)
                f = tmp / f'{pid}_0000.nii.gz'
                f.write_bytes(data)
                ins.append([str(f)])
                outs.append(str(tmp / f'{pid}'))
            t0 = time.time()
            predictor.predict_from_files(ins, outs, save_probabilities=False, overwrite=True, num_processes_preprocessing=2,
                                         num_processes_segmentation_export=2, folder_with_segs_from_prev_stage=None, num_parts=1, part_id=0)
            dt = time.time() - t0
            for pid, case in chunk:
                shutil.move(str(tmp / f'{pid}.nii.gz'), str(masks / f'{pid}.nii.gz'))
                log[pid] = {'case': case, 'seconds_per_patient_batch_mean': round(dt / len(chunk), 1)}
            log_path.write_text(json.dumps(log, indent=1))
            print(f'{min(b + args.batch, len(todo))}/{len(todo)} done, {dt / len(chunk):.0f} s/patient', flush=True)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__':
    main()
