import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import vm from 'node:vm';

const read = f => readFileSync(new URL('../' + f, import.meta.url), 'utf8');

/* 가짜 DOM 으로 mri-report.js 를 실행합니다. 합성 데이터만 쓰고 네트워크·저장소 접근은 없습니다. */
function build(){
  const nodes = new Map(), alerts = [], loaded = [], reportFiles = [];
  const node = id => { if(!nodes.has(id)) nodes.set(id, { id, hidden:true, innerHTML:'', textContent:'', value:'', className:'', h:{}, attrs:{},
    setAttribute(k, v){ this.attrs[k] = v; }, addEventListener(ev, fn){ this.h[ev] = fn; }, focus(){}, click(){} }); return nodes.get(id); };
  node('app').hidden = false;
  class FakeReader { readAsDataURL(f){ setImmediate(() => f.bad ? this.onerror() : this.onload({ target:{ result:'data:' + f.name } })); } }
  class FakeImage { set src(v){ this._src = v; setImmediate(() => v.includes('broken') ? this.onerror() : (this.width = 400, this.height = 300, this.onload())); } get src(){ return this._src; } }
  const ctx = vm.createContext({
    $:node, S:{ acc:{ id:'synthetic' }, series:[], seriesIdx:0, report:null, analysis:null, regions:[] },
    document:{ body:{ style:{} }, createElement:() => ({ getContext:() => ({ drawImage(){} }) }) },
    FileReader:FakeReader, Image:FakeImage, alert:m => alerts.push(m), setImmediate,
    thumbOf:() => 'data:image/jpeg;base64,AAAA', loadCanvas:(c, label) => loaded.push(label),
    buildQuestions:() => ['기본 질문'], ENGINE:{ name:'데모 <엔진>' }, TextDecoder, DecompressionStream,
    FU:{ localDate:() => '2026-12-01' },
  });
  vm.runInContext('const esc = s => String(s).replace(/[&<>"]/g, c=>({"&":"&amp;","<":"&lt;",">":"&gt;","\\"":"&quot;"}[c])); let imageSeq = 0, analysisSeq = 0;', ctx);
  vm.runInContext(read('js/report-parse.js') + '\n' + read('js/mri-report.js'), ctx);
  ctx.mriReportFile = f => reportFiles.push(f.name);
  return { ctx, S:ctx.S, node, alerts, loaded, reportFiles, ev:c => vm.runInContext(c, ctx) };
}
const file = (name, type, size = 1000, extra = {}) => ({ name, type, size, ...extra });
const settle = async () => { for(let i = 0; i < 20; i++) await new Promise(r => setImmediate(r)); };

test('여러 파일: 영상은 묶음으로 열고 판독문은 판독문 칸으로, DICOM·기타 파일은 이유를 알린다', async () => {
  const t = build();
  await t.ctx.loadFiles([file('patient_kim.png', 'image/png'), file('r.pdf', 'application/pdf'), file('a.dcm', ''), file('b.zip', 'application/zip'), file('patient_kim2.jpg', 'image/jpeg')]);
  await settle();
  assert.deepEqual(t.reportFiles, ['r.pdf']);
  assert.match(t.alerts.join('\n'), /DICOM/); assert.match(t.alerts.join('\n'), /JPG·PNG 이미지만/);
  assert.equal(t.S.series.length, 2);
  assert.deepEqual(t.loaded, ['SERIES 업로드 영상 1/2']);
  const strip = t.node('seriesStrip');
  assert.equal(strip.hidden, false); assert.match(strip.innerHTML, /data-si="1"/);
  assert.doesNotMatch(strip.innerHTML + t.loaded.join(''), /patient_kim/, '파일 이름은 화면에 쓰지 않음');
  strip.h.click({ target:{ closest:() => ({ dataset:{ si:'1' } }) } });
  assert.equal(t.S.seriesIdx, 1); assert.equal(t.loaded.at(-1), 'SERIES 업로드 영상 2/2');
});

test('여러 장: 12장을 넘거나 25MB를 넘거나 깨진 이미지는 빼고 알린다', async () => {
  const t = build();
  const many = Array.from({ length:14 }, (_, i) => file(`m${i}.png`, 'image/png'));
  many[0] = file('huge.png', 'image/png', 30 * 1024 * 1024);
  many[1] = file('broken.png', 'image/png');
  await t.ctx.loadFiles(many); await settle();
  assert.match(t.alerts.join('\n'), /25MB/); assert.match(t.alerts.join('\n'), /12장까지/); assert.match(t.alerts.join('\n'), /1장은 읽지 못해/);
  assert.equal(t.S.series.length, 11);
  const one = build();
  await one.ctx.loadFiles([file('x.png', 'image/png')]); await settle();
  assert.equal(one.S.series.length, 1); assert.equal(one.node('seriesStrip').hidden, true, '한 장이면 띠를 숨김');
});

test('여러 장: 읽는 도중 로그아웃하거나 다른 영상을 열면 늦게 끝난 묶음을 버린다', async () => {
  const t = build();
  const p = t.ctx.loadFiles([file('a.png', 'image/png'), file('b.png', 'image/png')]);
  t.node('app').hidden = true;
  await p; await settle();
  assert.equal(t.S.series.length, 0); assert.equal(t.loaded.length, 0);
  const u = build();
  const first = u.ctx.loadFiles([file('a.png', 'image/png'), file('b.png', 'image/png')]);
  const second = u.ctx.loadFiles([file('c.png', 'image/png')]);
  await Promise.all([first, second]); await settle();
  assert.equal(u.S.series.length, 1); assert.deepEqual(u.loaded, ['SERIES 업로드 영상 1/1']);
});

test('판독문 붙여 넣기: 값만 남기고 원문 칸을 비우며, 결과 화면에 판독문 값과 영상 참고 표시를 나란히 보인다', () => {
  const t = build();
  t.S.analysis = { kind:'demo' }; t.S.regions = [{ name:'좌측 측두엽 <b>', side:'좌측' }];
  t.node('rpText').value = 'Impression: Rt. CPA meningioma, 1.8 cm, increased. Exam date 2025-01-02';
  t.node('rpReadBtn').h.click();
  assert.equal(t.node('rpText').value, '');
  assert.equal(t.S.report.side, 'right'); assert.equal(t.S.report.size, 18);
  const card = t.node('rpCard');
  assert.equal(card.hidden, false);
  assert.match(card.innerHTML, /소뇌교각/); assert.match(card.innerHTML, /18 mm/);
  assert.match(card.innerHTML, /좌측 측두엽 &lt;b&gt;/); assert.match(card.innerHTML, /데모 &lt;엔진&gt;/);
  assert.match(card.innerHTML, /\(좌측\)이 다릅니다[\s\S]*판독문을 기준/);
  assert.match(card.innerHTML, /진단이 아니며/);
  assert.match(t.node('questions').innerHTML, /기본 질문[\s\S]*커졌다고[\s\S]*18 mm/);
  assert.ok(Object.values(t.S.report.why).every(w => w.length <= 90), '근거는 확인용 짧은 조각만 메모리에 둠(원문 전체 아님)');
});

test('판독문: 못 읽은 글은 오류만, 지우기는 값·안내·카드를 모두 비운다', () => {
  const t = build();
  t.node('rpText').value = '메모';
  t.node('rpReadBtn').h.click();
  assert.equal(t.S.report, null); assert.equal(t.node('rpState').className, 'err');
  t.node('rpText').value = 'Lt. CPA meningioma 2 cm';
  t.node('rpReadBtn').h.click();
  assert.ok(t.S.report);
  t.ctx.mriReportReset();
  assert.equal(t.S.report, null); assert.equal(t.node('rpCard').hidden, true); assert.equal(t.node('rpState').hidden, true);
});

test('앱 연결: 여러 파일 선택·끌어다 놓기·로그아웃 정리가 연결되어 있다', () => {
  const app = read('js/app.js'), html = read('index.html');
  assert.match(app, /loadFiles\(e\.target\.files\)/); assert.match(app, /loadFiles\(e\.dataTransfer\.files\)/);
  assert.match(app, /function logout\(\)[\s\S]*S\.series = \[\][\s\S]*S\.report = null[\s\S]*mriReportReset\(\)/);
  assert.match(html, /id="fileIn"[^>]*multiple/);
  const order = ['js/render.js', 'js/report-parse.js', 'js/followup-ui.js', 'js/mri-report.js', 'js/app.js'].map(f => html.indexOf(`<script src="${f}">`));
  assert.ok(order.every(i => i > 0) && order.every((v, i) => !i || v > order[i - 1]), '스크립트 순서');
});
