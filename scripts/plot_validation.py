"""Draw README validation charts from committed report JSONs only.

  python scripts/plot_validation.py

Writes docs/readme/internal-validation-blue.png, external-validation-blue.png, v04-vs-v10-blue.png, worst-vs-v10-blue.png and v10-internal-vs-external-blue.png (new names so GitHub does not show cached old images).
Style: the SIRIUS logo palette, sky blue #9ACFF8 -> navy #11254F. Soft sky gradient background with a sky-to-navy accent strip;
one colour per model version on that ramp, oldest lightest (v0.4) to newest darkest (v1.0 = logo navy).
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
SKY, MID, NAVY = '#9ACFF8', '#5B8FCF', '#11254F'  # logo colours
# Every version gets its own clearly different blue (sky, azure, cobalt, periwinkle, indigo, teal-blue, navy); no white or near-white bars.
# Checked with the dataviz palette validator: adjacent pairs differ by >= 15 (normal vision) and >= 15 (colour-blind simulation).
VERSION_COLOR = {'v04': '#70C8F0', 'v05': '#2E8AD8', 'v06': '#16469E', 'v07': '#7F8FEA', 'v08': '#3540B0', 'v09': '#1C86A8', 'v10': NAVY}
DARK_BARS = {'#2E8AD8', '#16469E', '#3540B0', '#1C86A8', NAVY, '#61799C', '#4D6587', '#3D5270', '#2F415C'}  # white value labels on these
BASELINE_COLORS = ('#A7BCD3', '#8FA6C2', '#7890B0', '#61799C', '#4D6587', '#3D5270', '#2F415C')  # comparison rows: slate blues, each one different
BAR_EDGE = '#11254F'
SINGLE = '#2E8AD8'
LIGHT = '#EEF3F9'  # internal rows that are neither the web model nor the selected model
INK, MUTED, TITLE, GRID, ERR = '#13233F', '#5A6B80', NAVY, '#E2EDF9', '#3E4C5E'
TARGET = '#D9693B'  # the 0.80 goal line: one warm accent so it reads against the blue bars
BG = ('#ffffff', '#F3F9FE', '#DFEDFB')  # chart background gradient (white -> pale sky)
STRIP = (SKY, MID, NAVY)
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
    """Soft sky gradient background (white top-left -> pale sky bottom-right) and a thin sky-to-navy accent strip on top, as in the logo."""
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
        rows.append((f'[v0.6 풀 fold] v0.9 후보\n+ MEN-RT 두개골 제거본만 {v09["pool"]["menrt_stripped_images"]:,}장', v09['cv']['mean_macro_f1'], v09['cv']['std_macro_f1'], VERSION_COLOR['v09']))
    if (REPORTS / 'model-selection-v10.json').exists():
        v10 = load('model-selection-v10.json')
        adopted = v10['selected'] == 'v10' or str(v10.get('selected_final', '')).startswith('v10')
        tag = '[선택됨]' if v10['selected'] == 'v10' else '[예외 채택: 기준 (a) 미달]' if adopted else '[미선택: 기준 (a) 탈락]'
        rows.append((f'[v0.6 풀 fold] v1.0 {tag}\n+ MEN-RT HD-BET 제거본 {v10["pool"]["menrt_hdbet_images"]:,}장', v10['cv']['mean_macro_f1'], v10['cv']['std_macro_f1'], VERSION_COLOR['v10'] if adopted else LIGHT))
    base = iter(BASELINE_COLORS * 2)  # 7 different slate blues; rows past 7 would repeat
    return [(label, mean, std, next(base) if color == LIGHT else color) for label, mean, std, color in rows]


def plot_internal():
    rows = internal_rows()
    fig, ax = plt.subplots(figsize=(8.8, 1.2 + 0.68 * len(rows)))
    y = list(range(len(rows)))[::-1]
    ax.set_axisbelow(True)
    ax.grid(axis='x', color=GRID, lw=0.8)
    for yi, (label, mean, std, color) in zip(y, rows):
        ax.barh(yi, mean, color=color, height=0.6, edgecolor=BAR_EDGE, linewidth=0.8,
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
    note = '이미지 단위·환자 ID 없음. 임상 성능 아님. 버전마다 다른 파란색, 회청색 막대는 비교용 방식.'
    if len(rows) > 5:
        note += '\n[확장 풀]·[v0.6 풀] 막대는 서로 다른 자료·분할에서 계산해, 같은 풀 안에서만 비교할 수 있음.'
    fig.text(0.01, 0.01, note, fontsize=8.5, color=MUTED)
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    decorate(fig)
    fig.savefig(OUT / 'internal-validation-blue.png', dpi=200)
    plt.close(fig)


LATER = ('v05', 'v06', 'v07', 'v08', 'v09', 'v10')  # later models compared on the same manifests: …-v05-result.json, …-v06-, …
VERSION_KO = {'v04': 'v0.4 (현재 웹 모델)', 'v05': 'v0.5 후보', 'v06': 'v0.6 후보', 'v07': 'v0.7 후보', 'v08': 'v0.8 후보', 'v09': 'v0.9 후보', 'v10': 'v1.0 (예외 채택)'}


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
    ax.bar(x, value, color=color, width=width, edgecolor=BAR_EDGE, linewidth=0.6, yerr=[[value - lo], [hi - value]],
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
                   title='막대 순서: 왼쪽(오래된 버전) → 오른쪽(최신), 버전마다 다른 파란색', title_fontsize=8.5,
                   loc='upper right', ncol=1 + len(shown), fontsize=9, frameon=False)
    note = ('이미지 단위 결과(환자 ID 없음)는 환자 단위가 아니며, 정확도·macro-F1 오차 막대는 부트스트랩 95% CI입니다. '
            '단일 유형 코호트는 재현율만 해석 가능하고 오탐·특이도는 알 수 없습니다. 임상 성능 아님.')
    if len(shown) > 1:
        note += f' 같은 외부 자료로 {len(shown)}개 후보를 비교했으므로 독립 검증이 아닌 예비 외부 테스트입니다.'
    if 'v08' in shown:
        note += ' v0.8–v1.0은 BraTS 2024 MEN-RT로 학습해 BraTS-MEN과 기관이 겹칠 수 있습니다.'
    fig.text(0.01, 0.01, note, fontsize=8, color=MUTED, wrap=True)
    fig.tight_layout(rect=(0, 0.06, 1, 0.95))
    decorate(fig)
    fig.savefig(OUT / 'external-validation-blue.png', dpi=200)
    plt.close(fig)
    return True


COMPARE = ('v04', 'v09', 'v10')  # at-a-glance chart: current web model, previous candidate, owner-exception candidate
COMPARE_KO = {'v04': 'v0.4 (현재 웹 모델)', 'v09': 'v0.9 후보 (이전)', 'v10': 'v1.0 (예외 채택, 웹 미적용)'}


def compare_rows():
    """(label, {version: (value, err)}) with err = (lo, hi) or None. Only from report JSONs."""
    if not (REPORTS / 'model-selection-v10.json').exists() or not (REPORTS / 'external-validation-brats-men-v10-result.json').exists():
        return None
    sel = load('model-selection.json')
    m4 = sel['models'][sel['selected_experiment']]
    c9 = load('model-selection-v09.json')['cv']
    v10 = load('model-selection-v10.json')
    c10, ex = v10['cv'], v10['exploratory_test']

    def sd(mean, std):
        return (mean, (mean - std, mean + std)) if std else (mean, None)

    rows = [('내부 교차검증\nmacro-F1 (±SD)*', {'v04': sd(m4['mean_macro_f1'], m4.get('std_macro_f1')), 'v09': sd(c9['mean_macro_f1'], c9['std_macro_f1']),
                                          'v10': sd(c10['mean_macro_f1'], c10['std_macro_f1'])}),
            ('탐색용 테스트\n정확도 (참고)', {v: (ex[v]['accuracy'], None) for v in COMPARE})]
    suffix = {'v04': '', 'v09': '-v09', 'v10': '-v10'}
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
            ax.bar(x, value, width * 0.94, color=VERSION_COLOR[v], edgecolor=BAR_EDGE, linewidth=0.6, **kw)
            top = err[1] if err else value
            ax.text(x, top + 0.02, f'{value:.3f}', ha='center', va='bottom', fontsize=7.8, color=INK, fontweight='bold', rotation=90)
    ax.set_xticks(range(len(rows)))
    ax.set_xticklabels([r[0] for r in rows], fontsize=9)
    style(ax, '')
    ax.set_ylim(0, 1.25)
    ax.axhline(0.8, color=TARGET, lw=1.0, ls=':')
    ax.text(-0.48, 0.805, '목표 0.80', ha='left', va='bottom', fontsize=8.5, color=TARGET)
    ax.set_ylabel('값 (0–1)', fontsize=10)
    ax.set_title('v0.4 (현재 웹 모델) vs v0.9 vs v1.0 (예외 채택, 웹 미적용) · 한눈에 비교', fontsize=13, loc='left', color=TITLE)
    from matplotlib.patches import Patch
    ax.legend(handles=[Patch(color=VERSION_COLOR[v], label=COMPARE_KO[v]) for v in COMPARE],
              loc='upper right', bbox_to_anchor=(1.0, 1.13), ncol=3, fontsize=9, frameon=False)
    note = ('* 내부 교차검증은 v0.4(개발 4,425장)와 v0.9·v1.0(v0.6 풀 fold + MEN-RT)의 자료·분할이 달라 v0.4와 직접 비교 불가. '
            '외부 수치는 같은 자료를 여섯 번 재사용한 예비 외부 테스트(독립 검증 아님), 오차 막대는 95% CI(부트스트랩·Wilson). '
            'v0.8–v1.0은 BraTS 2024 MEN-RT로 학습해 BraTS-MEN과 기관이 겹칠 수 있음. v1.0은 내부 기준 (a) 미달을 본 뒤 예외 채택. 임상 성능 아님.')
    fig.text(0.01, 0.01, note, fontsize=7.8, color=MUTED, wrap=True)
    fig.tight_layout(rect=(0, 0.07, 1, 1))
    decorate(fig)
    fig.savefig(OUT / 'v04-vs-v10-blue.png', dpi=200)
    plt.close(fig)
    return True


# ---- v1.0 vs the worst-performing earlier version -------------------------------------------------
SUFFIX = {'v04': '', 'v05': '-v05', 'v06': '-v06', 'v07': '-v07', 'v08': '-v08', 'v09': '-v09', 'v10': '-v10'}
PRIMARY = (('bdneuro', 'macro_f1'), ('pitnet', None), ('brats-men', None))  # the three main external metrics


def external_value(cohort, version, key=None):
    """(value, (lo, hi)) from a committed result JSON, or None when that version was not evaluated (yet)."""
    p = REPORTS / f'external-validation-{cohort}{SUFFIX[version]}-result.json'
    if not p.exists():
        return None
    r = json.loads(p.read_text(encoding='utf-8'))
    if key:
        return r['image_level'][key], tuple(r['image_level_ci'][key])
    b = r['recall_wilson_95']['patient_level'][r['single_class']]
    return b['recall'], tuple(b['wilson_95'])


def internal_value(version):
    if version == 'v04':
        sel = load('model-selection.json')
        m = sel['models'][sel['selected_experiment']]
        return m['mean_macro_f1'], m.get('std_macro_f1')
    p = REPORTS / f'model-selection-{version}.json'
    if not p.exists():
        return None
    d = load(p.name)
    cv = d['cv'].get(version, d['cv']) if isinstance(d['cv'], dict) else None
    if version == 'v05':
        cv = d['stage2_finetune']
    return cv['mean_macro_f1'], cv.get('std_macro_f1')


def worst_version():
    """Lowest mean of the three main external metrics among versions that have all three."""
    scores = {}
    for v in SUFFIX:
        vals = [external_value(c, v, k) for c, k in PRIMARY]
        if all(vals):
            scores[v] = sum(x[0] for x in vals) / len(vals)
    return min(scores, key=scores.get), scores


def worst_rows(worst):
    rows = []
    a, b = internal_value(worst), internal_value('v10')
    rows.append(('내부 교차검증\nmacro-F1*', (a[0], None) if a else None, (b[0], None) if b else None))
    for cohort, key, label in (('bdneuro', 'accuracy', 'BDNeuro\n정확도'), ('bdneuro', 'macro_f1', 'BDNeuro\nmacro-F1'),
                               ('pitnet', None, 'PitNET 축상\n뇌하수체 재현율'), ('pitnet-coronal', None, 'PitNET 관상(보조)\n뇌하수체 재현율'),
                               ('brats-men', None, 'BraTS-MEN\n수막종 재현율')):
        rows.append((label, external_value(cohort, worst, key), external_value(cohort, 'v10', key)))
    return rows



def gap_rows():
    """v1.0 internal (development-side) value vs external value for the same class, from committed JSONs."""
    sel = load('model-selection-v10.json')
    rows = [('전체 4유형 · macro-F1', sel['cv']['mean_macro_f1'], external_value('bdneuro', 'v10', 'macro_f1'),
             '내부 교차검증 (이미지)', 'BDNeuro (이미지)')]
    rows.append(('수막종 · 재현율', sel['menrt_heldout']['hdbet_patient_recall'], external_value('brats-men', 'v10'),
                 'MEN-RT 보류 환자 (3D)', 'BraTS-MEN (3D 환자)'))
    rows.append(('뇌하수체 · 재현율', sel['dev_pituitary_recall'], external_value('pitnet', 'v10'),
                 '개발 검증 이미지 (2D)', 'PitNET 축상 (3D 환자)'))
    return [(label, inner, ext[0], src_in, src_ex) for label, inner, ext, src_in, src_ex in rows if ext]


def plot_gap_v10():
    """Dumbbell: internal value (sky) -> external value (navy) per metric, gap labelled. Missing results are skipped."""
    rows = gap_rows()
    if not rows:
        return
    fig, ax = plt.subplots(figsize=(10, 3.9))
    decorate(fig)
    ys = list(range(len(rows)))[::-1]
    for y, (label, inner, ext, src_in, src_ex) in zip(ys, rows):
        ax.plot([ext, inner], [y, y], color=GRID, lw=7, solid_capstyle='round', zorder=1)
        ax.plot([ext, inner], [y, y], color=MID, lw=2, zorder=2)
        ax.scatter([inner], [y], s=130, color=VERSION_COLOR['v05'], edgecolor='white', linewidth=2, zorder=3)
        ax.scatter([ext], [y], s=130, color=NAVY, edgecolor='white', linewidth=2, zorder=3)
        ax.text(inner + 0.012, y + 0.2, f'내부 {inner:.3f}', fontsize=9, color=INK, va='bottom', ha='right')
        ax.text(ext - 0.012, y + 0.2, f'외부 {ext:.3f}', fontsize=9, color=INK, va='bottom', ha='left', fontweight='bold')
        ax.text(1.035, y, f'{round(ext, 3) - round(inner, 3):+.3f}', fontsize=11, color=TARGET if inner - ext >= 0.2 else INK,
                va='center', ha='left', fontweight='bold')
        ax.text(0.405, y - 0.32, f'{src_in} → {src_ex}', fontsize=8, color=MUTED, va='center', ha='left')
    ax.axvline(0.80, color=TARGET, lw=1.2, ls='--', zorder=0)
    ax.text(0.795, len(rows) - 0.45, '목표 0.80', color=TARGET, fontsize=8.5, ha='right', va='bottom')
    ax.set_yticks(ys)
    ax.set_yticklabels([r[0] for r in rows], fontsize=10.5)
    ax.set_xlim(0.40, 1.03)
    ax.set_ylim(-0.7, len(rows) - 0.3)
    ax.grid(axis='x', color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    for side in ('top', 'right', 'left'):
        ax.spines[side].set_visible(False)
    ax.tick_params(axis='y', length=0)
    ax.text(1.035, len(rows) - 0.45, '차이', fontsize=9, color=MUTED, ha='left', va='bottom')
    ax.set_title('v1.0 (예외 채택) 내부 vs 외부 수치', fontsize=13, loc='left', color=TITLE, pad=14)
    from matplotlib.lines import Line2D
    handles = [Line2D([], [], marker='o', ls='', markersize=9, markerfacecolor=c, markeredgecolor='white', label=t)
               for c, t in ((VERSION_COLOR['v05'], '내부 (개발 쪽 검증)'), (NAVY, '외부 (개발에 쓰지 않은 자료)'))]
    fig.legend(handles=handles, loc='upper right', bbox_to_anchor=(0.99, 0.985), ncol=2, frameon=False, fontsize=9)
    fig.text(0.01, 0.015, '내부·외부는 자료와 단위가 달라 차이는 참고용입니다. 뇌하수체 내부 값은 2D 이미지, 외부 값은 3D MRI 환자 단위입니다.',
             fontsize=8, color=MUTED)
    fig.subplots_adjust(left=0.2, right=0.9, top=0.84, bottom=0.14)
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / 'v10-internal-vs-external-blue.png', dpi=200)
    plt.close(fig)


def plot_worst_vs_v10():
    if not (REPORTS / 'model-selection-v10.json').exists():
        return None
    worst, scores = worst_version()
    rows = worst_rows(worst)
    fig, ax = plt.subplots(figsize=(12.5, 5.0))
    width = 0.36
    for i, (label, w, t) in enumerate(rows):
        for j, (v, val) in enumerate(((worst, w), ('v10', t))):
            x = i + (j - 0.5) * width
            if val is None:  # not evaluated yet: dashed outline placeholder
                ax.bar(x, 1.0, width * 0.92, color=VERSION_COLOR[v], alpha=0.35, edgecolor=BAR_EDGE, ls='--', lw=1.1)
                ax.text(x, 0.5, '결과 대기', ha='center', va='center', rotation=90, fontsize=9, color=MUTED)
                continue
            value, ci = val
            kw = {}
            if ci:
                kw = {'yerr': [[value - ci[0]], [ci[1] - value]], 'error_kw': {'ecolor': ERR, 'capsize': 2.5, 'lw': 1}}
            ax.bar(x, value, width * 0.92, color=VERSION_COLOR[v], edgecolor=BAR_EDGE, linewidth=0.6, **kw)
            top = ci[1] if ci else value
            ax.text(x, top + 0.02, f'{value:.3f}', ha='center', va='bottom', fontsize=8.5, color=INK, fontweight='bold')
        if w and t:
            d = t[0] - w[0]
            ax.text(i, 1.13, f'{d:+.3f}', ha='center', va='center', fontsize=10, fontweight='bold', color=NAVY if d >= 0 else TARGET,
                    bbox={'boxstyle': 'round,pad=0.25', 'fc': 'white', 'ec': SKY, 'lw': 0.8})
    ax.set_xticks(range(len(rows)))
    ax.set_xticklabels([r[0] for r in rows], fontsize=9)
    style(ax, '')
    ax.set_ylim(0, 1.22)
    ax.axhline(0.8, color=TARGET, lw=1.0, ls=':')
    ax.text(-0.48, 0.805, '목표 0.80', ha='left', va='bottom', fontsize=8.5, color=TARGET)
    ax.set_ylabel('값 (0–1)', fontsize=10)
    wk = worst.replace('v0', 'v0.')
    ax.set_title(f'최악 모델 {wk} vs v1.0 (예외 채택: 기준 (a) 미달) · 위 숫자 = 차이 (v1.0 - {wk})', fontsize=12.5, loc='left', color=TITLE)
    from matplotlib.patches import Patch
    ax.legend(handles=[Patch(color=VERSION_COLOR[worst], label=f'{wk} (최악 모델, 현재 웹 모델)' if worst == 'v04' else f'{wk} (최악 모델)'),
                       Patch(color=VERSION_COLOR['v10'], label='v1.0 (예외 채택, 웹 미적용)')],
              loc='upper right', bbox_to_anchor=(1.0, 1.16), ncol=2, fontsize=9, frameon=False)
    note = (f'최악 모델 = 주요 외부 지표 3개(BDNeuro macro-F1, PitNET 축상, BraTS-MEN) 평균이 가장 낮은 버전 ({wk} {scores[worst]:.3f}). '
            '* 내부 교차검증은 자료·분할이 달라 직접 비교 불가. 외부 수치는 같은 자료를 재사용한 예비 외부 테스트(독립 검증 아님), 오차 막대 95% CI. '
            'v1.0은 BraTS 2024 MEN-RT로 학습해 BraTS-MEN과 기관이 겹칠 수 있음. 임상 성능 아님.')
    fig.text(0.01, 0.01, note, fontsize=7.8, color=MUTED, wrap=True)
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    decorate(fig)
    fig.savefig(OUT / 'worst-vs-v10-blue.png', dpi=200)
    plt.close(fig)
    print(f'worst version: {worst} (mean of main external metrics: ' + ', '.join(f'{k} {v:.3f}' for k, v in sorted(scores.items())) + ')')
    for label, w, t in rows:
        fw = f'{w[0]:.3f}' if w else '–'
        ft = f'{t[0]:.3f}' if t else '대기'
        fd = f'{t[0] - w[0]:+.3f}' if (w and t) else '–'
        print(f"| {label.replace(chr(10), ' ')} | {fw} | {ft} | {fd} |")
    return worst


def main():
    setup_font()
    OUT.mkdir(parents=True, exist_ok=True)
    plot_internal()
    drew = plot_external()
    pair = plot_compare()
    plot_worst_vs_v10()
    plot_gap_v10()
    print('wrote', OUT / 'internal-validation-blue.png', OUT / 'external-validation-blue.png' if drew else '(no external results)',
          OUT / 'v04-vs-v10-blue.png' if pair else '(no v1.0 results)')


if __name__ == '__main__':
    main()