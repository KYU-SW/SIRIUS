import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { deflateSync } from 'node:zlib';
import vm from 'node:vm';

const SRC = readFileSync(new URL('../js/report-parse.js', import.meta.url), 'utf8');
const ctx = vm.createContext({ TextDecoder, DecompressionStream });
vm.runInContext(SRC + ';globalThis.RP = RP;', ctx);
const RP = ctx.RP;
const J = x => JSON.parse(JSON.stringify(x));
const parse = (t, today = '2026-12-01') => J(RP.parse(t, today));
const pick = r => ({ loc:r.loc, side:r.side, size:r.size, date:r.date, trend:r.trend });

/* 모든 판독문은 시험용으로 지어낸 합성 문장입니다(실제 환자 자료 아님) */
test('영문 판독문: 위치·쪽·크기(cm→mm, 가장 긴 지름)·검사일·변화 표현을 찾고 결론 문장을 우선한다', () => {
  const r = parse(`Exam date: 2025-03-14
Patient DOB: 1968.05.02
Findings: There is a 2.3 x 1.8 x 2.0 cm extra-axial enhancing mass along the Rt. sphenoid wing, previously 2.1 cm.
No midline shift. Slice thickness 5 mm.
Impression: Rt. medial sphenoid wing meningioma, slightly increased in size.`);
  assert.deepEqual(pick(r), { loc:'sellar', side:'right', size:23, date:'2025-03-14', trend:'up' });
  assert.equal(r.prevSize, 21);
  assert.equal(r.found, 4);
  assert.match(r.why.loc, /Impression/);
});

test('한글 판독문: 년월일 표기, mm, "큰 변화 없음", 이전 검사 날짜는 검사일로 고르지 않는다', () => {
  const r = parse(`검사일: 2024년 11월 3일
소견: 좌측 소뇌교각부에 약 18 mm 크기의 경막외 종괴가 있으며 수막종으로 생각됨. 이전 검사(2023.11.02)와 비교하여 큰 변화 없음.
결론: Lt. CPA meningioma, 1.8 cm, stable.`);
  assert.deepEqual(pick(r), { loc:'cpa', side:'left', size:18, date:'2024-11-03', trend:'same' });
});

test('위치별 표현을 경과 관찰 위치 목록 id 로 옮긴다', () => {
  const cases = {
    'Right cavernous sinus meningioma 15 mm.':'cavernous',
    'Planum sphenoidale meningioma 2 cm.':'sellar',
    '후각구 수막종 3.2 cm':'olfactory',
    'Left parasagittal meningioma 25mm':'parasagittal',
    'Falcine meningioma 9 mm':'parasagittal',
    'Rt. frontal convexity meningioma 12 mm':'convexity',
    '우측 대뇌 볼록면 수막종 12 mm':'convexity',
    'Lt. cerebellopontine angle mass 18 mm':'cpa',
    'Petroclival meningioma 30 mm':'cpa',
  };
  for(const [t, id] of Object.entries(cases)) assert.equal(parse(t).loc, id, t);
});

test('쪽: midline shift 는 쪽으로 치지 않고, 위치 표현에 가장 가까운 쪽을 고른다', () => {
  let r = parse('Convexity meningioma left frontal 3.1cm. Midline shift 4 mm to the right.');
  assert.equal(r.side, 'left'); assert.equal(r.size, 31, '편위 4 mm 는 크기가 아님');
  r = parse('Small falcine meningioma at midline, 9mm, unchanged.');
  assert.equal(r.side, 'mid'); assert.equal(r.size, 9);
  r = parse('Right frontal lobe is normal. Left CPA meningioma 2 cm.');
  assert.equal(r.side, 'left');
  r = parse('Meningioma 2 cm. Bilateral mastoid effusion.');
  assert.equal(r.side, null, '양측 표현만 있으면 쪽을 정하지 않음');
});

test('크기: 절편 두께·범위 밖 숫자는 건너뛰고, 크기가 없으면 null', () => {
  assert.equal(parse('Slice thickness 5 mm. Rt. CPA meningioma.').size, null);
  assert.equal(parse('CPA meningioma, 2.5×2.1 cm').size, 25);
  assert.equal(parse('CPA meningioma, 18.5 mm').size, 18.5);
  assert.equal(parse('CPA meningioma, 18,5 mm').size, 18.5, '소수점 쉼표');
  assert.equal(parse('CPA meningioma 300 mm').size, null, '150 mm 초과는 받지 않음');
  assert.equal(parse('CPA meningioma 2.3 cm x 1.9 cm').size, 23, '지름마다 단위가 붙은 경우');
});

test('검사일: 생년월일·미래 날짜는 고르지 않고, 이름표가 없으면 가장 최근 날짜', () => {
  assert.equal(parse('생년월일 1980-01-02\nCPA meningioma 2 cm\n2025.07.01 판독').date, '2025-07-01');
  assert.equal(parse('CPA meningioma 2 cm. Report 2027-01-01', '2026-12-01').date, null);
  assert.equal(parse('MRI brain 20250102\nCPA meningioma 2 cm').date, '2025-01-02');
  assert.equal(parse('Study date: 2025/3/4  Reported: 2025/3/6\nCPA meningioma 2 cm').date, '2025-03-04');
  assert.equal(parse('CPA meningioma 2 cm 2025-02-30').date, null, '없는 날짜');
});

test('읽을 거리가 없거나 너무 짧은 글은 오류를 돌려준다(값을 지어내지 않음)', () => {
  assert.equal(parse('hello world nothing here').ok, false);
  assert.equal(parse('짧음').ok, false);
  assert.equal(J(RP.parse(null)).ok, false);
  const long = 'x '.repeat(100000) + 'CPA meningioma 2 cm';
  assert.equal(parse(long).ok, false, '앞 6만 자만 봄');
});

/* ── PDF ── */
const enc = s => Buffer.from(s, 'latin1');
function buildPdf(objects){                    // [{ num, dict, stream?:Buffer }]
  const parts = [enc('%PDF-1.7\n')];
  for(const o of objects){
    if(o.stream) parts.push(enc(`${o.num} 0 obj\n${o.dict.replace('LEN', o.stream.length)}\nstream\n`), o.stream, enc('\nendstream\nendobj\n'));
    else parts.push(enc(`${o.num} 0 obj\n${o.dict}\nendobj\n`));
  }
  parts.push(enc('trailer\n<< /Root 1 0 R >>\n%%EOF'));
  return new Uint8Array(Buffer.concat(parts));
}
const hex4 = s => [...s].map(c => c.codePointAt(0).toString(16).padStart(4, '0')).join('');

test('PDF: 압축된 객체 스트림 안의 글꼴·ToUnicode(한글 CID) 를 따라 글을 꺼낸다', async () => {
  const line1 = '결론: 좌측 소뇌교각 수막종', line2 = '18 mm, 검사일 2024-11-03';
  const chars = [...new Set([...line1 + line2])];
  const code = c => (chars.indexOf(c) + 1).toString(16).padStart(4, '0');
  const cmap = `/CIDInit /ProcSet findresource begin\nbegincmap\n1 begincodespacerange\n<0000> <FFFF>\nendcodespacerange\n${chars.length} beginbfchar\n${chars.map(c => `<${code(c)}> <${hex4(c)}>`).join('\n')}\nendbfchar\nendcmap`;
  const content = `BT /F1 12 Tf 1 0 0 1 50 700 Tm <${[...line1].map(code).join('')}> Tj ET\nBT /F1 12 Tf 1 0 0 1 50 680 Tm [<${[...line2.slice(0, 2)].map(code).join('')}> -50 <${[...line2.slice(2)].map(code).join('')}>] TJ ET`;
  const o5 = '<< /Type /Font /Subtype /Type0 /BaseFont /X /ToUnicode 7 0 R >>';
  const o6 = '<< /Type /Page /Resources << /Font << /F1 5 0 R >> >> /Contents 8 0 R >>';
  const head = `5 0 6 ${o5.length + 1} `;
  const stm = deflateSync(enc(head + o5 + ' ' + o6));
  const pdf = buildPdf([
    { num:1, dict:'<< /Type /Catalog /Pages 2 0 R >>' },
    { num:3, dict:`<< /Type /ObjStm /N 2 /First ${head.length} /Length LEN /Filter /FlateDecode >>`, stream:stm },
    { num:7, dict:'<< /Length LEN /Filter /FlateDecode >>', stream:deflateSync(Buffer.from(cmap, 'latin1')) },
    { num:8, dict:'<< /Length LEN /Filter /FlateDecode >>', stream:deflateSync(Buffer.from(content, 'latin1')) },
  ]);
  const r = J(await RP.pdfText(pdf));
  assert.equal(r.ok, true, r.error);
  assert.equal(r.text, `${line1}\n${line2}`);
  assert.deepEqual(pick(parse(r.text)), { loc:'cpa', side:'left', size:18, date:'2024-11-03', trend:null });
});

test('PDF: 압축 없는 영문(단순 글꼴) PDF 와 괄호 문자열 이스케이프를 읽는다', async () => {
  const content = 'BT /F1 11 Tf 72 720 Td (Impression: Rt. CPA meningioma \\(1.8 cm\\), stable.) Tj 0 -14 Td (Exam date: 2025-01-02) Tj ET';
  const pdf = buildPdf([
    { num:1, dict:'<< /Type /Catalog /Pages 2 0 R >>' },
    { num:4, dict:'<< /Type /Page /Contents 5 0 R >>' },
    { num:5, dict:'<< /Length LEN >>', stream:enc(content) },
  ]);
  const r = J(await RP.pdfText(pdf));
  assert.equal(r.ok, true, r.error);
  assert.equal(r.text, 'Impression: Rt. CPA meningioma (1.8 cm), stable.\nExam date: 2025-01-02');
});

test('PDF: 암호·그림뿐인 PDF·PDF 가 아닌 파일은 이유와 함께 거절한다', async () => {
  let r = J(await RP.pdfText(buildPdf([{ num:1, dict:'<< /Encrypt 9 0 R >>' }])));
  assert.equal(r.ok, false); assert.match(r.error, /암호/);
  r = J(await RP.pdfText(buildPdf([{ num:4, dict:'<< /Type /Page /Contents 5 0 R >>' }, { num:5, dict:'<< /Length LEN >>', stream:enc('q 100 0 0 100 0 0 cm /Im1 Do Q') }])));
  assert.equal(r.ok, false); assert.match(r.error, /글자를 꺼내지 못했습니다/);
  r = J(await RP.pdfText(new Uint8Array(enc('hello'))));
  assert.equal(r.ok, false);
  r = J(await RP.pdfText(buildPdf([{ num:5, dict:'<< /Length LEN /Filter /FlateDecode >>', stream:enc('not zlib at all') }])));
  assert.equal(r.ok, false, '손상된 압축 스트림에서도 멈추지 않음');
});

/* ── 파일 ── */
const fakeFile = (name, type, bytes) => ({ name, type, size:bytes.length, arrayBuffer:async () => bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.length) });

test('파일: 사진·한글(.hwp)·5MB 초과는 거절하고, EUC-KR 글 파일도 읽는다', async () => {
  let r = J(await RP.readFile(fakeFile('a.jpg', 'image/jpeg', new Uint8Array(10))));
  assert.equal(r.ok, false); assert.match(r.error, /사진으로 된 판독문/);
  r = J(await RP.readFile(fakeFile('a.hwp', '', new Uint8Array(10))));
  assert.equal(r.ok, false); assert.match(r.error, /PDF 또는 글/);
  r = J(await RP.readFile({ name:'a.txt', type:'text/plain', size:6 * 1024 * 1024, arrayBuffer:async () => new ArrayBuffer(0) }));
  assert.equal(r.ok, false); assert.match(r.error, /5MB/);
  const euc = Buffer.from('b0e1b7d03a20c1c2c3f82043504120bcf6b8b7c1be203138206d6d2c20b0cbbbe7c0cf20323032342d31312d3033', 'hex');
  r = J(await RP.readFile(fakeFile('r.txt', 'text/plain', new Uint8Array(euc))));
  assert.equal(r.ok, true); assert.equal(r.text, '결론: 좌측 CPA 수막종 18 mm, 검사일 2024-11-03');
  r = J(await RP.readFile(fakeFile('r.txt', 'text/plain', new Uint8Array(Buffer.from('Impression: Lt. CPA meningioma 2 cm')))));
  assert.equal(r.ok, true);
  assert.equal(RP.kindOf({ name:'X.PDF', type:'' }), 'pdf');
});

test('판독문 모듈: 네트워크·브라우저 저장소·eval·HTML 조작이 없다', () => {
  for(const f of ['js/report-parse.js', 'js/mri-report.js']){
    const src = readFileSync(new URL('../' + f, import.meta.url), 'utf8');
    assert.doesNotMatch(src, /fetch\(|XMLHttpRequest|sendBeacon|WebSocket|localStorage|sessionStorage|indexedDB|eval\(|new Function|document\.write|insertAdjacentHTML|\son[a-z]+=["']/, f);
    assert.doesNotMatch(src, /\bhttps?:\/\//, f);
  }
  assert.doesNotMatch(SRC, /innerHTML|document\./, '읽기 모듈은 DOM 을 만지지 않음');
});

/* 병원 판독지처럼 꾸민 합성 판독문 5종(머리말·생년월일·비교검사·절편 두께·편위·영문 날짜 포함) */
const REAL = {
 "r1": "영상의학과 판독 결과지\n등록번호: 00000000   성명: 합성환자   성별/나이: F/56   생년월일: 1969-04-12\n검사명: MRI Brain (Gd enhanced)\n검사일시: 2025-09-18 14:22    판독일시: 2025-09-19 09:10\n비교검사: Brain MRI 2025-03-10\n\n[Findings]\nAn extra-axial, dural-based homogeneously enhancing mass is noted at the left\ncerebellopontine angle, measuring about 2.1 x 1.7 x 1.9 cm (previously 1.9 x 1.6 cm).\nDural tail sign (+). Mild compression of left middle cerebellar peduncle.\nNo hydrocephalus. No midline shift.\nSlice thickness: 3 mm.\n\n[Conclusion]\n1. Left CPA meningioma, slightly increased in size compared with prior study.\n2. No other remarkable finding.\n\n판독의: 합성의사 / 영상의학과 전문의\n",
 "r2": "판독소견\n검사일자 : 2024.06.03\n검사명 : Brain MRI (조영증강)\n\n소견:\n우측 전두부 원개부(convexity)에 경막에 붙은 약 14 mm 크기의 균일하게 조영증강되는 종괴가 관찰됨.\n주변 부종은 뚜렷하지 않음. 정중선 편위 없음.\n이전 검사(2023.06.01)와 비교하여 크기 변화 없음.\n\n결론:\nRt. frontal convexity meningioma, 1.4 cm, no interval change.\n",
 "r3": "EXAM: MRI BRAIN WITH AND WITHOUT CONTRAST\nDATE OF EXAM: 01/15/2025\nCLINICAL HISTORY: Follow-up meningioma.\nCOMPARISON: 07/12/2024.\nFINDINGS: There is a 28 mm enhancing extra-axial mass arising from the planum sphenoidale / tuberculum sellae, at midline, abutting the optic chiasm. Previously measured 26 mm.\nIMPRESSION: Tuberculum sellae meningioma at midline, slightly enlarged (28 mm, previously 26 mm). Recommend follow-up MRI.\n",
 "r4": "결과보고\n검사일: 2025년 2월 7일\n뇌 MRI 상 대뇌겸 좌측에 붙은 parasagittal meningioma 가 있으며 크기는 32×25mm 로 측정됨. 상시상정맥동 침범 의심.\n결론) 좌측 시상동 옆 수막종, 3.2 cm, 이전보다 커짐.\n",
 "r5": "검사일 2025-11-02\nRt. cavernous sinus meningioma, encasing the right ICA, about 18 mm. Stable compared with previous MRI (2025-05-01).\n"
};
const REAL_EXP = {"r1": ["cpa", "left", 21, 19, "2025-09-18", "up"], "r2": ["convexity", "right", 14, null, "2024-06-03", "same"], "r3": ["sellar", "mid", 28, 26, "2025-01-15", "up"], "r4": ["parasagittal", "left", 32, null, "2025-02-07", "up"], "r5": ["cavernous", "right", 18, null, "2025-11-02", "same"]};
test('병원 판독지 형식 5종: 위치·쪽·크기·이전 크기·검사일·변화를 모두 맞게 읽는다', () => {
  for(const [k, txt] of Object.entries(REAL)){
    const r = parse(txt, '2026-12-11');
    assert.deepEqual([r.loc, r.side, r.size, r.prevSize, r.date, r.trend], REAL_EXP[k], k);
  }
});

test('PDF 줄바꿈으로 끊긴 영문 문장(단위·Stable 이 다음 줄)도 이어 읽고, 영문 날짜 표기를 읽는다', () => {
  let r = parse('Lt. CPA mass measuring 2.1 x 1.7 cm (previously 1.9 x 1.6\ncm).\nIt is meningioma.');
  assert.equal(r.size, 21); assert.equal(r.prevSize, 19);
  r = parse('Rt. cavernous sinus meningioma about 18 mm. Stable\ncompared with previous MRI.');
  assert.equal(r.trend, 'same');
  assert.equal(parse('DATE OF EXAM: 01/15/2025\nCPA meningioma 2 cm').date, '2025-01-15');
  assert.equal(parse('Exam date: 25/03/2025\nCPA meningioma 2 cm').date, '2025-03-25');
  assert.equal(parse('Exam date: Mar 4, 2025\nCPA meningioma 2 cm').date, '2025-03-04');
  assert.equal(parse('Exam date: 4-Mar-2025\nCPA meningioma 2 cm').date, '2025-03-04');
});
