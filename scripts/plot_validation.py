"""Draw README validation charts from committed report JSONs only.

  python scripts/plot_validation.py

Writes docs/readme/internal-validation.png, docs/readme/external-validation.png and docs/readme/v04-vs-v09.png.
Style: soft blue gradient background with a navy accent strip. Colours: one blue per model version, oldest lightest (v0.4 #c6dbef) to newest darkest (v0.9 #08306b).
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
VERSION_COLOR = {'v04': '#c6dbef', 'v05': '#9ecae1', 'v06': '#6baed6', 'v07': '#3182bd', 'v08': '#08519c', 'v09': '#08306b'}
DARK_BARS = {'#3182bd', '#08519c', '#08306b'}  # white value labels on these
SINGLE = '#3182bd'
LIGHT = '#eef1f4'  # internal rows that are neither the web model nor the selected model
INK, MUTED, TITLE, GRID, ERR = '#1b2a3a', '#5b6b7b', '#0b3d91', '#e3edf7', '#4a4a4a'
BG = ('#ffffff', '#f3f8fd', '#e1edf9')  # chart background gradient
STRIP = ('#0b3d91', '#3182bd', '#9ecae1')
CLASS_KO = {'glioma_tumor': '신경교종', 'meningioma_tumor': '수막종', 'pituitary_tumor': '뇌하수체', 'no_tumor': '정상'}


def setup_font():
    for name in ('Malgun Gothic', 'AppleGothic', 'NanumGothic', 'Noto Sans CJK KR'):
        if any(f.name == name for f in font_manager.fontManager.ttflist):
            plt.rcParams['font.family'] = name
            break
    plt.rcParams['axes.unicode_minus'] = False
    plt.rcParams['savefig.facecolor'] = 'white'
    plt.rcParams['axes.edgecolor'] = MUTED
    plt.rcParams['text.color'] = INK
    plt.rcParams['axes.labelcolor'] = INK
    plt.rcParams['xtick.color'] = INK
    plt.rcParams['ytick.color'] = INK
    plt.rcParams['axes.facecolor'] = 'none'


def decorate(fig):
    """Soft blue gradient background (white top-left -> pale blue bottom-right) and a thin navy-to-blue accent strip on top."""
    import numpy as np
    from matplotlib.colors import LinearSegmentedColormap
    xx, yy = np.meshgrid(np.linspace(0, 1, 256), np.linspace(0, 1, 256))
    bg = fig.add_axes((0, 0, 1, 1), zorder=-10)
    bg.imshow(0.6 * xx + 0.4 * yy, cmap=LinearSegmentedColormap.from_list('bg', BG), aspect='auto', extent=(0, 1, 0, 1), origin='upper')
    bg.axis('off')
    strip = fig.add_axes((0, 0.985, 1, 0.015), zorder=-9)
    strip.imshow(np.linspace(0, 1, 256)[None, :], cmap=LinearSegmentedColormap.from_list('strip', STRIP), aspect='auto')
    strip.axis('off')


def load(name):
    return json.loads((REPORTS / name).read_text(encoding='utf-8'))


def internal_rows():
    selection = load('model-selection.json')
    active = selection['selected_experiment']
    labels = {
        'run-004-grouped': 'HOG + SVM',
        'run-005-grouped-transfer': 'MobileNet V3 Small (고정 특징)',
        'run-006-finetune': 'MobileNet V3 Small (미세조정)',
        'run-007-efficientnet': 'EfficientNet-B0 (고정 특징)\n[현재 웹 모델 v0.4]',
    }
    # row = (label, mean, std, color)
    rows = []
    for key, label in labels.items():
        m = selection['models'][key]
        rows.append((label, m['mean_macro_f1'], m.get('std_macro_f1'), VERSION_COLOR['v04'] if key == active else LIGHT))
    sirius = load('sirius-grouped-cross-validation.json')
    rows.append(('SiriusNet 자체 CNN (후보, 미적용)', sirius['mean_macro_f1'], sirius.get('std_macro_f1'), LIGHT))
    if (REPORTS / 'model-selection-v05.json').exists():
        v05 = load('model-selection-v05.json')
        r0 = max((v for k, v in v05['stage1_frozen_features'].items() if k.startswith('R0')), key=lambda v: v['mean_macro_f1'])
        n = v05['pool_total']
        rows.append((f'[확장 풀 {n:,}장] v0.4 방식 (R0)', r0['mean_macro_f1'], r0['std_macro_f1'], LIGHT))
        s2 = v05['stage2_finetune']
        rows.append((f'[확장 풀 {n:,}장] v0.5 후보\nEfficientNet-B0 미세조정', s2['mean_macro_f1'], s2['std_macro_f1'], VERSION_COLOR['v05']))
    if (REPORTS / 'model-selection-v06.json').exists():
        v06 = load('model-selection-v06.json')
        n = v06['pool_total']
        rows.append((f'[v0.6 풀 {n:,}장] v0.5 방식 재학습\n(같은 fold)', v06['cv']['v05']['mean_macro_f1'], v06['cv']['v05']['std_macro_f1'], LIGHT))
        rows.append((f'[v0.6 풀 {n:,}장] v0.6 후보\nEfficientNet-B0 미세조정', v06['cv']['v06']['mean_macro_f1'], v06['cv']['v06']['std_macro_f1'], VERSION_COLOR['v06']))
    if (REPORTS / 'model-selection-v07.json').exists():
        v07 = load('model-selection-v07.json')
        rows.append((f'[v0.6 풀 fold] v0.7 후보\n+ 두개골 제거본 {v07["stripped_copies"]:,}장', v07['cv']['v07']['mean_macro_f1'], v07['cv']['v07']['std_macro_f1'], VERSION_COLOR['v07']))
    if (REPORTS / 'model-selection-v08.json').exists():
        v08 = load('model-selection-v08.json')
        rows.append((f'[v0.6 풀 fold] v0.8 후보\n+ MEN-RT 수막종 {v08["pool"]["menrt_images"]:,}장', v08['cv']['v08']['mean_macro_f1'], v08['cv']['v08']['std_macro_f1'], VERSION_COLOR['v08']))
    if (REPORTS / 'model-selection-v09.json').exists():
        v09 = load('model-selection-v09.json')
        rows.append((f'[v0.6 풀 fold] v0.9 후보 [선택됨]\n+ MEN-RT 두개골 제거본만 {v09["pool"]["menrt_stripped_images"]:,}장', v09['cv']['mean_macro_f1'], v09['cv']['std_macro_f1'], VERSION_COLOR['v09']))
    if (REPORTS / 'model-selection-v10.json').exists():
        v10 = load('model-selection-v10.json')
        tag = '[선택됨]' if v10['selected'] == 'v10' else '[미선택: 기준 (a) 탈락]'
        rows.append((f'[v0.6 풀 fold] v1.0 후보 {tag}\n+ MEN-RT HD-BET 제거본 {v10["pool"]["menrt_hdbet_images"]:,}장', v10['cv']['mean_macro_f1'], v10['cv']['std_macro_f1'], LIGHT if v10['selected'] != 'v10' else VERSION_COLOR['v09']))
    return rows


def plot_internal():
    rows = internal_rows()
    fig, ax = plt.subplots(figsize=(8.8, 1.2 + 0.68 * len(rows)))
    y = list(range(len(rows)))[::-1]
    ax.set_axisbelow(True)
    ax.grid(axis='x', color=GRID, lw=0.8)
    for yi, (label, mean, std, color) in zip(y, rows):
        ax.barh(yi, mean, color=color, height=0.6, edgecolor=TITLE if color != LIGHT else 'none', linewidth=1.2 if color != LIGHT else 0,
                xerr=std, error_kw={'ecolor': ERR, 'capsize': 3, 'lw': 1})
        ax.text(mean - (std or 0) - 0.015, yi, f'{mean:.3f}', va='center', ha='right', fontsize=10,
                color='white' if color in DARK_BARS else INK, fontweight='bold')
    ax.set_yticks(y)
    ax.set_yticklabels([r[0] for r in rows], fontsize=10)
    ax.set_xlim(0, 1.08)
    ax.set_xticks([0, 0.2, 0.4, 0.6, 0.8, 1.0])
    ax.axvline(1.0, color=MUTED, lw=0.8, ls='--')
    ax.set_xlabel('평균 macro-F1 (5 fold, 오차 막대 = 표준편차)', fontsize=10)
    ax.set_title('내부 검증 (그룹 5분할 교차검증) · Macro-F1', fontsize=13, loc='left', color=TITLE)
    for side in ('top', 'right'):
        ax.spines[side].set_visible(False)
    note = '이미지 단위·환자 ID 없음. 임상 성능 아님. 색이 진할수록 최신 버전.'
    if len(rows) > 5:
        note += ' [확장 풀]·[v0.6 풀] 막대는 서로 다른 자료·분할에서 계산해, 같은 풀 안에서만 비교할 수 있음.'
    fig.text(0.01, 0.01, note, fontsize=8.5, color=MUTED)
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    decorate(fig)
    fig.savefig(OUT / 'internal-validation.png', dpi=200)
    plt.close(fig)


LATER = ('v05', 'v06', 'v07', 'v08', 'v09')  # later models compared on the same manifests: …-v05-result.json, …-v06-, …
VERSION_KO = {'v04': 'v0.4 (현재 웹 모델)', 'v05': 'v0.5 후보', 'v06': 'v0.6 후보', 'v07': 'v0.7 후보', 'v08': 'v0.8 후보', 'v09': 'v0.9 후보 (선택됨)'}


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


def one_bar(ax, x, value, ci, color, width, small=False, rotate=False):
    lo, hi = ci
    ax.bar(x, value, color=color, width=width, yerr=[[value - lo], [hi - value]],
           error_kw={'ecolor': ERR, 'capsize': 2 if small else 3, 'lw': 1})
    size = 7 if rotate else 8 if small else 9.5
    inside = lo > (0.3 if rotate else 0.12)
    if inside:
        ax.text(x, lo - 0.02, f'{value:.3f}', ha='center', va='top', fontsize=size, rotation=90 if rotate else 0,
                color='white' if color in DARK_BARS else INK, fontweight='bold')
    else:
        ax.text(x, hi + 0.02, f'{value:.3f}', ha='center', va='bottom', fontsize=size, rotation=90 if rotate else 0, color=INK)


def bar(ax, x, series, label_n):
    """series = [(version, value, ci), ...]: one bar per model version, coloured by version (oldest lightest)."""
    k = len(series)
    if k == 1:
        one_bar(ax, x, series[0][1], series[0][2], SINGLE, 0.62)
    else:
        width = 0.84 / k
        for i, (v, value, ci) in enumerate(series):
            one_bar(ax, x - 0.42 + width * (i + 0.5), value, ci, VERSION_COLOR[v], width * 0.92, small=True, rotate=k >= 4)
    ax.text(x, -0.13, label_n, ha='center', va='top', fontsize=8, color=MUTED, transform=ax.get_xaxis_transform())


def style(ax, title):
    ax.set_ylim(0, 1.15)
    ax.set_yticks([0, 0.2, 0.4, 0.6, 0.8, 1.0])
    ax.set_axisbelow(True)
    ax.grid(axis='y', color=GRID, lw=0.8)
    ax.axhline(1.0, color=MUTED, lw=0.8, ls='--')
    ax.set_title(title, fontsize=10.5, loc='left', color=TITLE)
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
                bar(ax, i, [(v, r['image_level'][key], r['image_level_ci'][key]) for v, r in versions], f'n={n:,}장')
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
                bar(ax, i, series, f"n={block[c]['n']:,}장")
            ax.set_xticks(range(len(names)))
            ax.set_xticklabels([CLASS_KO[c] for c in names], fontsize=9.5)
            style(ax, f"{data['short_name']} 유형별 재현율\n(이미지 단위, Wilson 95% CI)")
        else:
            for i, r in enumerate(data):
                c = r['single_class']
                b = r['recall_wilson_95']['patient_level'][c]
                series = [(v, x['recall_wilson_95']['patient_level'][c]['recall'], x['recall_wilson_95']['patient_level'][c]['wilson_95'])
                          for v, x in [('v04', r)] + r['_later']]
                bar(ax, i, series, f"n={b['n']}명")
            ax.set_xticks(range(len(data)))
            ax.set_xticklabels([r['short_name'] for r in data], fontsize=9)
            style(ax, '단일 유형 코호트\n환자 단위 재현율 (Wilson 95% CI)')
    axes[0].set_ylabel('값 (0–1)', fontsize=10)
    fig.suptitle('예비 외부 테스트 (모델 고정, 개발에 쓰지 않은 공개 자료 · 재사용)', fontsize=13, x=0.01, ha='left', color=TITLE)
    shown = sorted({v for r in image_level + patient_level for v, _ in r['_later']})
    if shown:
        from matplotlib.patches import Patch
        fig.legend(handles=[Patch(color=VERSION_COLOR[v], label=VERSION_KO[v]) for v in ['v04'] + shown],
                   title='막대 순서: 왼쪽(연함, 오래된 버전) → 오른쪽(진함, 최신)', title_fontsize=8.5,
                   loc='upper right', ncol=1 + len(shown), fontsize=9, frameon=False)
    note = ('이미지 단위 결과(환자 ID 없음)는 환자 단위가 아니며, 정확도·macro-F1 오차 막대는 부트스트랩 95% CI입니다. '
            '단일 유형 코호트는 재현율만 해석 가능하고 오탐·특이도는 알 수 없습니다. 임상 성능 아님.')
    if len(shown) > 1:
        note += f' 같은 외부 자료로 {len(shown)}개 후보를 비교했으므로 독립 검증이 아닌 예비 외부 테스트입니다.'
    if 'v08' in shown:
        note += ' v0.8·v0.9는 BraTS 2024 MEN-RT로 학습해 BraTS-MEN과 기관이 겹칠 수 있습니다.'
    fig.text(0.01, 0.01, note, fontsize=8, color=MUTED, wrap=True)
    fig.tight_layout(rect=(0, 0.06, 1, 0.95))
    decorate(fig)
    fig.savefig(OUT / 'external-validation.png', dpi=200)
    plt.close(fig)
    return True


COMPARE = ('v04', 'v08', 'v09')  # at-a-glance chart: current web model, previous candidate, selected candidate
COMPARE_KO = {'v04': 'v0.4 (현재 웹 모델)', 'v08': 'v0.8 후보 (이전)', 'v09': 'v0.9 후보 (선택됨, 미적용)'}


def compare_rows():
    """(label, {version: (value, err)}) with err = (lo, hi) or None. Only from report JSONs."""
    if not (REPORTS / 'model-selection-v09.json').exists() or not (REPORTS / 'external-validation-brats-men-v09-result.json').exists():
        return None
    sel = load('model-selection.json')
    m4 = sel['models'][sel['selected_experiment']]
    c8 = load('model-selection-v08.json')['cv']['v08']
    v09 = load('model-selection-v09.json')
    c9, ex = v09['cv'], v09['exploratory_test']

    def sd(mean, std):
        return (mean, (mean - std, mean + std)) if std else (mean, None)

    rows = [('내부 교차검증\nmacro-F1 (±SD)*', {'v04': sd(m4['mean_macro_f1'], m4.get('std_macro_f1')), 'v08': sd(c8['mean_macro_f1'], c8['std_macro_f1']),
                                          'v09': sd(c9['mean_macro_f1'], c9['std_macro_f1'])}),
            ('탐색용 테스트\n정확도 (참고)', {v: (ex[v]['accuracy'], None) for v in COMPARE})]
    suffix = {'v04': '', 'v08': '-v08', 'v09': '-v09'}
    bd = {v: load(f'external-validation-bdneuro{suffix[v]}-result.json') for v in COMPARE}
    for key, name in (('accuracy', '정확도'), ('macro_f1', 'macro-F1')):
        rows.append((f'BDNeuro\n{name}', {v: (bd[v]['image_level'][key], tuple(bd[v]['image_level_ci'][key])) for v in COMPARE}))
    for cohort, name in (('pitnet', 'PitNET 축상\n뇌하수체 재현율'), ('pitnet-coronal', 'PitNET 관상(보조)\n뇌하수체 재현율'), ('brats-men', 'BraTS-MEN\n수막종 재현율')):
        vals = {}
        for v in COMPARE:
            r = load(f'external-validation-{cohort}{suffix[v]}-result.json')
            b = r['recall_wilson_95']['patient_level'][r['single_class']]
            vals[v] = (b['recall'], tuple(b['wilson_95']))
        rows.append((name, vals))
    return rows


def plot_compare():
    rows = compare_rows()
    if not rows:
        return False
    fig, ax = plt.subplots(figsize=(13.5, 5.0))
    width = 0.27
    for i, (label, vals) in enumerate(rows):
        for j, v in enumerate(COMPARE):
            value, err = vals[v]
            x = i + (j - 1) * width
            kw = {}
            if err:
                kw = {'yerr': [[value - err[0]], [err[1] - value]], 'error_kw': {'ecolor': ERR, 'capsize': 2.5, 'lw': 1}}
            ax.bar(x, value, width * 0.94, color=VERSION_COLOR[v], **kw)
            top = err[1] if err else value
            ax.text(x, top + 0.02, f'{value:.3f}', ha='center', va='bottom', fontsize=7.8, color=INK, fontweight='bold', rotation=90)
    ax.set_xticks(range(len(rows)))
    ax.set_xticklabels([r[0] for r in rows], fontsize=9)
    style(ax, '')
    ax.set_ylim(0, 1.25)
    ax.axhline(0.8, color='#c0392b', lw=0.9, ls=':')
    ax.text(-0.48, 0.805, '목표 0.80', ha='left', va='bottom', fontsize=8.5, color='#c0392b')
    ax.set_ylabel('값 (0–1)', fontsize=10)
    ax.set_title('v0.4 (현재 웹 모델) vs v0.8 vs v0.9 (선택된 후보, 웹 미적용) · 한눈에 비교', fontsize=13, loc='left', color=TITLE)
    from matplotlib.patches import Patch
    ax.legend(handles=[Patch(color=VERSION_COLOR[v], label=COMPARE_KO[v]) for v in COMPARE],
              loc='upper right', bbox_to_anchor=(1.0, 1.13), ncol=3, fontsize=9, frameon=False)
    note = ('* 내부 교차검증은 v0.4(개발 4,425장)와 v0.8·v0.9(v0.6 풀 fold + MEN-RT)의 자료·분할이 달라 v0.4와 직접 비교 불가. '
            '외부 수치는 같은 자료를 다섯 번 재사용한 예비 외부 테스트(독립 검증 아님), 오차 막대는 95% CI(부트스트랩·Wilson). '
            'v0.8·v0.9는 BraTS 2024 MEN-RT로 학습해 BraTS-MEN과 기관이 겹칠 수 있음. 임상 성능 아님.')
    fig.text(0.01, 0.01, note, fontsize=7.8, color=MUTED, wrap=True)
    fig.tight_layout(rect=(0, 0.07, 1, 1))
    decorate(fig)
    fig.savefig(OUT / 'v04-vs-v09.png', dpi=200)
    plt.close(fig)
    return True


def main():
    setup_font()
    OUT.mkdir(parents=True, exist_ok=True)
    plot_internal()
    drew = plot_external()
    pair = plot_compare()
    print('wrote', OUT / 'internal-validation.png', OUT / 'external-validation.png' if drew else '(no external results)',
          OUT / 'v04-vs-v09.png' if pair else '(no v0.9 results)')


if __name__ == '__main__':
    main()