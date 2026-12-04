"""Draw README validation charts from committed report JSONs only.

  python scripts/plot_validation.py

Writes docs/readme/internal-validation.png and docs/readme/external-validation.png.
No metric value is written in this file: every number comes from reports/*.json,
and an external cohort is drawn only when its result JSON exists.
"""
import glob
import json
import os
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager

ROOT = Path(__file__).resolve().parent.parent
REPORTS = ROOT / 'reports'
OUT = ROOT / 'docs' / 'readme'
SLOTS = ['#257de0', '#f47230', '#00b894', '#f2a600']
ACTIVE, OTHER, INK, MUTED = '#257de0', '#9c9c9c', '#222222', '#666666'
CLASS_KO = {'glioma_tumor': '신경교종', 'meningioma_tumor': '수막종', 'pituitary_tumor': '뇌하수체', 'no_tumor': '정상'}


def setup_font():
    for name in ('Malgun Gothic', 'AppleGothic', 'NanumGothic', 'Noto Sans CJK KR'):
        if any(f.name == name for f in font_manager.fontManager.ttflist):
            plt.rcParams['font.family'] = name
            break
    plt.rcParams['axes.unicode_minus'] = False
    plt.rcParams['savefig.facecolor'] = 'white'


def load(name):
    return json.loads((REPORTS / name).read_text(encoding='utf-8'))


def internal_rows():
    selection = load('model-selection.json')
    active = selection['selected_experiment']
    labels = {
        'run-004-grouped': 'HOG + SVM',
        'run-005-grouped-transfer': 'MobileNet V3 Small (고정 특징)',
        'run-006-finetune': 'MobileNet V3 Small (미세조정)',
        'run-007-efficientnet': 'EfficientNet-B0 (고정 특징)\n[현재 모델]',
    }
    rows = []
    for key, label in labels.items():
        m = selection['models'][key]
        rows.append((label, m['mean_macro_f1'], m.get('std_macro_f1'), key == active))
    sirius = load('sirius-grouped-cross-validation.json')
    rows.append(('SiriusNet 자체 CNN (후보, 미적용)', sirius['mean_macro_f1'], sirius.get('std_macro_f1'), False))
    if (REPORTS / 'model-selection-v05.json').exists():
        v05 = load('model-selection-v05.json')
        r0 = max((v for k, v in v05['stage1_frozen_features'].items() if k.startswith('R0')), key=lambda v: v['mean_macro_f1'])
        n = v05['pool_total']
        rows.append((f'[확장 풀 {n:,}장] v0.4 방식 (R0)', r0['mean_macro_f1'], r0['std_macro_f1'], False))
        s2 = v05['stage2_finetune']
        rows.append((f'[확장 풀 {n:,}장] v0.5 후보\nEfficientNet-B0 미세조정', s2['mean_macro_f1'], s2['std_macro_f1'], False))
    if (REPORTS / 'model-selection-v06.json').exists():
        v06 = load('model-selection-v06.json')
        n = v06['pool_total']
        rows.append((f'[v0.6 풀 {n:,}장] v0.5 방식 재학습\n(같은 fold)', v06['cv']['v05']['mean_macro_f1'], v06['cv']['v05']['std_macro_f1'], False))
        rows.append((f'[v0.6 풀 {n:,}장] v0.6 후보\nEfficientNet-B0 미세조정', v06['cv']['v06']['mean_macro_f1'], v06['cv']['v06']['std_macro_f1'], False))
    if (REPORTS / 'model-selection-v07.json').exists():
        v07 = load('model-selection-v07.json')
        rows.append((f'[v0.6 풀 fold] v0.7 후보\n+ 두개골 제거본 {v07["stripped_copies"]:,}장', v07['cv']['v07']['mean_macro_f1'], v07['cv']['v07']['std_macro_f1'], False))
    return rows


def plot_internal():
    rows = internal_rows()
    fig, ax = plt.subplots(figsize=(8.8, 1.2 + 0.68 * len(rows)))
    y = list(range(len(rows)))[::-1]
    for yi, (label, mean, std, active) in zip(y, rows):
        ax.barh(yi, mean, color=ACTIVE if active else OTHER, height=0.6,
                xerr=std, error_kw={'ecolor': INK, 'capsize': 3, 'lw': 1})
        ax.text(mean - (std or 0) - 0.015, yi, f'{mean:.3f}', va='center', ha='right', fontsize=10,
                color='white', fontweight='bold')
    ax.set_yticks(y)
    ax.set_yticklabels([r[0] for r in rows], fontsize=10)
    ax.set_xlim(0, 1.08)
    ax.set_xticks([0, 0.2, 0.4, 0.6, 0.8, 1.0])
    ax.axvline(1.0, color=MUTED, lw=0.8, ls='--')
    ax.set_xlabel('평균 macro-F1 (5 fold, 오차 막대 = 표준편차)', fontsize=10)
    ax.set_title('내부 검증 (그룹 5분할 교차검증) · Macro-F1', fontsize=13, loc='left', color=INK)
    for side in ('top', 'right'):
        ax.spines[side].set_visible(False)
    note = '이미지 단위·환자 ID 없음. 임상 성능 아님.'
    if len(rows) > 5:
        note += ' [확장 풀]·[v0.6 풀] 막대는 서로 다른 자료·분할에서 계산해, 같은 풀 안에서만 비교할 수 있음.'
    fig.text(0.01, 0.01, note, fontsize=8.5, color=MUTED)
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(OUT / 'internal-validation.png', dpi=200)
    plt.close(fig)


LATER = ('v05', 'v06', 'v07')  # later models compared on the same manifests: …-v05-result.json, …-v06-, …-v07-
VERSION_ALPHA = {'v04': 0.25, 'v05': 0.5, 'v06': 0.75, 'v07': 1.0}
VERSION_KO = {'v04': 'v0.4 (현재 모델)', 'v05': 'v0.5 후보', 'v06': 'v0.6 후보', 'v07': 'v0.7 후보'}


def external_results():
    """Pair each v0.4 result with its later-model counterparts (…-v05-result.json, …-v06-result.json) when they exist."""
    image_level, patient_level = [], []
    for path in sorted(glob.glob(str(REPORTS / 'external-validation-*-result.json'))):
        if any(path.endswith(f'-{v}-result.json') for v in LATER):
            continue
        r = json.loads(Path(path).read_text(encoding='utf-8'))
        r['_later'] = []
        for v in LATER:
            p = Path(path[:-len('-result.json')] + f'-{v}-result.json')
            if p.exists():
                r['_later'].append((v, json.loads(p.read_text(encoding='utf-8'))))
        if r.get('unit_of_analysis', '').startswith('IMAGE-LEVEL'):
            image_level.append(r)
        elif r.get('single_class'):
            patient_level.append(r)
    # primary analyses first, pre-registered secondary analyses (marked 보조) last
    patient_level.sort(key=lambda r: ('보조' in r.get('short_name', ''), r.get('short_name', '')))
    return image_level, patient_level


def one_bar(ax, x, value, ci, color, width, alpha=1.0, small=False):
    lo, hi = ci
    ax.bar(x, value, color=color, alpha=alpha, width=width, yerr=[[value - lo], [hi - value]],
           error_kw={'ecolor': INK, 'capsize': 3, 'lw': 1})
    size = 8 if small else 9.5
    if lo > 0.12:
        ax.text(x, lo - 0.03, f'{value:.3f}', ha='center', va='top', fontsize=size, color='white' if alpha == 1 else INK, fontweight='bold')
    else:
        ax.text(x, hi + 0.025, f'{value:.3f}', ha='center', fontsize=size, color=INK)


def bar(ax, x, series, color, label_n):
    """series = [(version, value, ci), ...]: one bar per model version, older versions lighter."""
    k = len(series)
    if k == 1:
        one_bar(ax, x, series[0][1], series[0][2], color, 0.62)
    else:
        width = 0.8 / k
        for i, (v, value, ci) in enumerate(series):
            one_bar(ax, x - 0.4 + width * (i + 0.5), value, ci, color, width * 0.92, alpha=VERSION_ALPHA[v], small=True)
    ax.text(x, -0.13, label_n, ha='center', va='top', fontsize=8, color=MUTED, transform=ax.get_xaxis_transform())


def style(ax, title):
    ax.set_ylim(0, 1.12)
    ax.set_yticks([0, 0.2, 0.4, 0.6, 0.8, 1.0])
    ax.axhline(1.0, color=MUTED, lw=0.8, ls='--')
    ax.set_title(title, fontsize=10.5, loc='left', color=INK)
    for side in ('top', 'right'):
        ax.spines[side].set_visible(False)


def plot_external():
    image_level, patient_level = external_results()
    panels = []
    for r in image_level:
        panels.append(('image', r))
        panels.append(('recall', r))
    if patient_level:
        panels.append(('patient', patient_level))
    if not panels:
        return False
    widths = [2 if kind == 'image' else 4 if kind == 'recall' else max(1.6, len(data)) for kind, data in panels]
    fig, axes = plt.subplots(1, len(panels), figsize=(3.1 + 1.35 * sum(widths), 4.9),
                             gridspec_kw={'width_ratios': widths})
    axes = list(axes) if len(panels) > 1 else [axes]
    for ax, (kind, data) in zip(axes, panels):
        if kind == 'image':
            n = data['image_level']['n']
            versions = [('v04', data)] + data['_later']
            for i, key in enumerate(('accuracy', 'macro_f1')):
                bar(ax, i, [(v, r['image_level'][key], r['image_level_ci'][key]) for v, r in versions], SLOTS[i], f'n={n:,}장')
            ax.set_xticks([0, 1])
            ax.set_xticklabels(['정확도', 'macro-F1'], fontsize=9.5)
            style(ax, f"{data['short_name']}\n이미지 단위 (4유형)")
        elif kind == 'recall':
            versions = [('v04', data)] + data['_later']
            block = data['recall_wilson_95']['image_level']
            names = [c for c in CLASS_KO if c in block]
            for i, c in enumerate(names):
                series = [(v, r['recall_wilson_95']['image_level'][c]['recall'], r['recall_wilson_95']['image_level'][c]['wilson_95'])
                          for v, r in versions]
                bar(ax, i, series, SLOTS[i], f"n={block[c]['n']:,}장")
            ax.set_xticks(range(len(names)))
            ax.set_xticklabels([CLASS_KO[c] for c in names], fontsize=9.5)
            style(ax, f"{data['short_name']} 유형별 재현율\n(이미지 단위, Wilson 95% CI)")
        else:
            for i, r in enumerate(data):
                c = r['single_class']
                b = r['recall_wilson_95']['patient_level'][c]
                series = [(v, x['recall_wilson_95']['patient_level'][c]['recall'], x['recall_wilson_95']['patient_level'][c]['wilson_95'])
                          for v, x in [('v04', r)] + r['_later']]
                bar(ax, i, series, SLOTS[i % len(SLOTS)], f"n={b['n']}명")
            ax.set_xticks(range(len(data)))
            ax.set_xticklabels([r['short_name'] for r in data], fontsize=9)
            style(ax, '단일 유형 코호트\n환자 단위 재현율 (Wilson 95% CI)')
    axes[0].set_ylabel('값 (0–1)', fontsize=10)
    fig.suptitle('외부 검증 (모델 고정, 개발에 쓰지 않은 공개 자료)', fontsize=13, x=0.01, ha='left', color=INK)
    shown = sorted({v for r in image_level + patient_level for v, _ in r['_later']})
    if shown:
        from matplotlib.patches import Patch
        fig.legend(handles=[Patch(color=MUTED, alpha=VERSION_ALPHA[v], label=VERSION_KO[v]) for v in ['v04'] + shown],
                   title='막대 순서: 왼쪽(연함) → 오른쪽(진함)', title_fontsize=8.5,
                   loc='upper right', ncol=1 + len(shown), fontsize=9, frameon=False)
    note = ('이미지 단위 결과(환자 ID 없음)는 환자 단위가 아니며, 정확도·macro-F1 오차 막대는 부트스트랩 95% CI입니다. '
            '단일 유형 코호트는 재현율만 해석 가능하고 오탐·특이도는 알 수 없습니다. 임상 성능 아님.')
    if len(shown) > 1:
        note += ' 같은 외부 자료로 여러 모델을 비교했으므로 독립 검증이 아닌 예비 외부 테스트입니다.'
    fig.text(0.01, 0.01, note, fontsize=8, color=MUTED, wrap=True)
    fig.tight_layout(rect=(0, 0.06, 1, 0.95))
    fig.savefig(OUT / 'external-validation.png', dpi=200)
    plt.close(fig)
    return True


def main():
    setup_font()
    OUT.mkdir(parents=True, exist_ok=True)
    plot_internal()
    drew = plot_external()
    print('wrote', OUT / 'internal-validation.png', OUT / 'external-validation.png' if drew else '(no external results)')


if __name__ == '__main__':
    main()
