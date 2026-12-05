'use strict';
/* ═══════════════════════════════════════════════════════════
   K. MRI 참고 보기 — 여러 장 영상 · 판독문 함께 보기
   ───────────────────────────────────────────────────────────
   · 영상 여러 장(최대 12장)을 한 번에 올리고 아래 띠에서 골라 봅니다. 분석은 고른 한 장씩 합니다.
   · 판독문(PDF·.txt·붙여 넣은 글)은 RP 가 이 브라우저 안에서만 읽습니다. S.report 에는 읽어 낸 값만 두고
     원문은 두지 않으며, 저장·전송하지 않습니다. 로그아웃하면 영상 묶음과 함께 지웁니다.
   · 판독문 값과 이 웹의 영상 참고 표시는 나란히 보여 줄 뿐 합치거나 판정하지 않습니다. 판독문이 기준입니다.
   ═══════════════════════════════════════════════════════════ */
const MAX_SERIES = 12;
const MAX_IMAGE = 25 * 1024 * 1024;
let reportSeq = 0;

const RP_LOC_KO = { sellar:'안장결절 · 접형골 날개 안쪽', cavernous:'해면정맥동', olfactory:'후각구 · 전두 기저부', parasagittal:'시상동 옆 · 대뇌낫', convexity:'대뇌 볼록면', cpa:'소뇌교각 · 후두개와' };
const RP_SIDE_KO = { right:'오른쪽 (Rt.)', left:'왼쪽 (Lt.)', mid:'가운데 (midline)' };
const RP_TREND_KO = { up:'커졌다는 표현', down:'작아졌다는 표현', same:'변화가 없다는 표현' };

/* ── 영상 여러 장 ── */
function fileKind(file){
  const name = String(file && file.name || '').toLowerCase(), type = String(file && file.type || '').toLowerCase();
  if(/\.dcm$|\.dicom$/.test(name) || type === 'application/dicom') return 'dicom';
  if(type.startsWith('image/')) return 'image';
  if(typeof RP !== 'undefined'){ const k = RP.kindOf(file); if(k === 'pdf' || k === 'text') return 'report'; }
  return 'other';
}
function decodeImage(file){
  return new Promise(resolve => {
    const fr = new FileReader();
    fr.onerror = () => resolve(null);
    fr.onload = e => {
      const im = new Image();
      im.onerror = () => resolve(null);
      im.onload = () => {
        const c = document.createElement('canvas');
        const m = Math.min(1, 900/Math.max(im.width, im.height));
        c.width = Math.max(1, Math.round(im.width*m)); c.height = Math.max(1, Math.round(im.height*m));
        c.getContext('2d').drawImage(im, 0, 0, c.width, c.height);
        resolve(c);
      };
      im.src = e.target.result;
    };
    fr.readAsDataURL(file);
  });
}
/** 고른·끌어다 놓은 파일들: 영상은 묶음으로 열고, 판독문(PDF·.txt)은 판독문 칸으로 보냅니다 */
async function loadFiles(list){
  const files = [...(list || [])];
  if(!files.length) return;
  const by = { image:[], report:[], dicom:[], other:[] };
  for(const f of files) by[fileKind(f)].push(f);
  const notes = [];
  if(by.report.length) mriReportFile(by.report[0]);
  if(by.report.length > 1) notes.push('판독문은 한 번에 하나만 읽습니다. 첫 번째 파일만 읽었습니다.');
  if(by.dicom.length) notes.push('DICOM(.dcm) 파일은 아직 열 수 없습니다. 병원 뷰어나 CD 프로그램에서 JPG·PNG로 저장해 올려 주세요.');
  if(by.other.length) notes.push('MRI 영상은 JPG·PNG 이미지만, 판독문은 PDF·글(.txt)만 열 수 있습니다.');
  let imgs = by.image.filter(f => f.size <= MAX_IMAGE);
  if(imgs.length < by.image.length) notes.push('25MB를 넘는 이미지는 건너뛰었습니다.');
  if(imgs.length > MAX_SERIES){ notes.push(`영상은 한 번에 ${MAX_SERIES}장까지 엽니다. 앞의 ${MAX_SERIES}장만 열었습니다.`); imgs = imgs.slice(0, MAX_SERIES); }
  if(notes.length) alert(notes.join('\n'));
  if(!imgs.length) return;
  const seq = ++imageSeq;
  analysisSeq++;
  document.body.style.cursor = 'progress';
  const canvases = [];
  for(const f of imgs){
    const c = await decodeImage(f);
    if(seq !== imageSeq || $('app').hidden){ document.body.style.cursor = ''; return; }   // 그 사이 다른 영상을 열었거나 로그아웃
    if(c) canvases.push(c);
  }
  document.body.style.cursor = '';
  if(!canvases.length){ alert('이미지를 읽을 수 없습니다. JPG 또는 PNG 파일인지 확인해 주세요.'); return; }
  if(canvases.length < imgs.length) alert(`${imgs.length - canvases.length}장은 읽지 못해 빼고 열었습니다.`);
  S.series = canvases.map((c, i) => ({ canvas:c, thumb:thumbOf(c, 96), label:`SERIES 업로드 영상 ${i+1}/${canvases.length}` }));   // 파일명은 환자 식별정보일 수 있어 쓰지 않음
  showSeries(0);
}
function showSeries(i){
  const it = S.series[i]; if(!it) return;
  S.seriesIdx = i;
  loadCanvas(it.canvas, it.label);
  renderSeriesStrip();
}
function clearSeries(){ S.series = []; S.seriesIdx = 0; renderSeriesStrip(); }
function renderSeriesStrip(){
  const el = $('seriesStrip'); if(!el) return;
  const list = S.series || [];
  el.hidden = list.length < 2;
  el.innerHTML = list.length < 2 ? '' : `<span class="tiny">올린 영상 ${list.length}장 · 눌러서 바꿔 보기</span><div class="series-row">${list.map((s, i) =>
    `<button class="series-th" data-si="${i}" aria-label="영상 ${i+1}" aria-current="${i === S.seriesIdx}"><img src="${s.thumb}" alt=""><span>${i+1}</span></button>`).join('')}</div>`;
}

/* ── 판독문 ── */
function mriReportSay(msg, ok){
  const el = $('rpState'); if(!el) return;
  el.hidden = !msg; el.className = ok ? 'okmsg' : 'err'; el.setAttribute('role', ok ? 'status' : 'alert'); el.textContent = msg || '';
}
function mriReportUse(text){
  const r = RP.parse(text, typeof FU !== 'undefined' ? FU.localDate() : '');
  if(!r.ok){ S.report = null; mriReportSay(r.error, false); renderReportCard(); return; }
  S.report = r;
  const t = $('rpText'); if(t) t.value = '';                     // 값만 남기고 원문 칸은 비움
  const box = $('rpPasteBox'); if(box) box.hidden = true;
  mriReportSay(`판독문에서 ${r.found}개 항목을 찾았습니다. 원문은 저장하지 않습니다.`, true);
  renderReportCard(); refreshQuestions();
}
/* 분석 결과가 이미 있으면 질문 목록만 다시 만듭니다(저장 버튼 상태 등 다른 화면 상태는 건드리지 않음) */
function refreshQuestions(){
  if(!S.analysis || typeof buildQuestions !== 'function') return;
  $('questions').innerHTML = buildQuestions(S.analysis, S.regions, S.compared).concat(reportQuestions()).map(q=>`<li>${esc(q)}</li>`).join('');
}
async function mriReportFile(file){
  if(typeof RP === 'undefined') return mriReportSay('판독문 읽기 기능을 불러오지 못했습니다. 새로고침해 주세요.', false);
  const seq = ++reportSeq, acc = S.acc;
  mriReportSay('판독문 파일을 읽는 중…', true);
  const r = await RP.readFile(file);
  if(seq !== reportSeq || S.acc !== acc || $('app').hidden) return;
  if(!r.ok){ mriReportSay(r.error, false); return; }
  mriReportUse(r.text);
}
function mriReportReset(){
  reportSeq++; S.report = null;
  const t = $('rpText'); if(t) t.value = '';
  const box = $('rpPasteBox'); if(box) box.hidden = true;
  const f = $('rpFileIn'); if(f) f.value = '';
  mriReportSay('', true);
  renderReportCard(); refreshQuestions();
}
function reportValuesHtml(p){
  const row = (k, v, w) => `<dt>${k}</dt><dd>${v ? esc(v) : '<span class="tiny">찾지 못함</span>'}${w ? `<span class="rp-why">“${esc(w)}”</span>` : ''}</dd>`;
  const why = p.why || {};
  return `<dl class="rp-vals">
    ${row('위치', RP_LOC_KO[p.loc], why.loc)}
    ${row('치우친 쪽', RP_SIDE_KO[p.side], why.side)}
    ${row('크기', p.size ? `${p.size} mm${p.prevSize ? ` (이전 ${p.prevSize} mm)` : ''}` : '', why.size)}
    ${row('검사일', p.date, why.date)}
    ${p.trend ? row('크기 변화', RP_TREND_KO[p.trend], why.trend) : ''}
  </dl>`;
}
/* 영상 참고 표시(데모 엔진만 좌우를 압니다)와 판독문의 쪽을 나란히 적습니다. 판정하지 않습니다 */
function sideNote(p){
  const r = S.regions && S.regions[0];
  if(!p.side || !r || !r.side) return '';
  const img = r.side === '우측' ? 'right' : r.side === '좌측' ? 'left' : null;
  if(!img || p.side === 'mid') return '';
  return p.side === img
    ? `<p class="tiny">판독문의 쪽(${esc(RP_SIDE_KO[p.side])})과 영상 참고 표시가 가장 뚜렷한 쪽(${esc(r.side)})이 같습니다. 같은 쪽이라도 같은 병변이라는 뜻은 아닙니다.</p>`
    : `<p class="tiny">판독문의 쪽(${esc(RP_SIDE_KO[p.side])})과 영상 참고 표시가 가장 뚜렷한 쪽(${esc(r.side)})이 다릅니다. 영상 참고 표시는 진단이 아니므로 <b>판독문을 기준</b>으로 보세요.</p>`;
}
function renderReportCard(){
  const el = $('rpCard'); if(!el) return;
  const p = S.report;
  if(!p){ el.hidden = true; el.innerHTML = ''; return; }
  const a = S.analysis, R = S.regions || [];
  const mri = !a ? '아직 분석한 영상이 없습니다.'
    : R.length ? `${R[0].name}${R.length > 1 ? ` 외 ${R.length-1}곳` : ''} (${typeof ENGINE !== 'undefined' ? ENGINE.name : ''})`
    : '뚜렷한 표시 없음';
  el.hidden = false;
  el.innerHTML = `<div class="ttl"><span class="mk">✎</span> 판독문과 함께 보기</div>
    <div class="rp-cols">
      <div><div class="rp-h">판독문에서 읽은 값 <span class="tiny">(의사가 쓴 판독문 기준)</span></div>${reportValuesHtml(p)}</div>
      <div><div class="rp-h">이 웹의 영상 참고 표시</div><p>${esc(mri)}</p>${sideNote(p)}<p class="tiny">영상 참고 표시는 진단이 아니며 판독문을 대신하지 않습니다.</p></div>
    </div>
    <div class="rp-act"><button class="btn sm primary" data-rp="followup">경과 관찰 기록에 반영하기</button><button class="btn sm ghost" data-rp="clear">판독문 지우기</button></div>`;
  const st = $('rpSummary'); if(st){ st.hidden = false; st.innerHTML = reportValuesHtml(p) + '<div class="rp-act"><button class="btn sm primary" data-rp="followup">경과 관찰 기록에 반영하기</button><button class="btn sm ghost" data-rp="clear">판독문 지우기</button></div>'; }
}
/** 판독문 값으로 진료 질문을 덧붙입니다(값이 있을 때만) */
function reportQuestions(){
  const p = S.report; if(!p) return [];
  const q = [];
  if(p.trend === 'up') q.push('판독문에 종양이 커졌다고 적혀 있습니다. 치료 계획이나 다음 MRI 간격이 바뀌어야 하나요?');
  if(p.size) q.push(`판독문의 크기(${p.size} mm)는 어느 방향으로 잰 값인가요? 지난 검사와 같은 방법으로 비교한 건가요?`);
  if(p.loc) q.push(`종양이 ${RP_LOC_KO[p.loc]} 위치에 있을 때 집에서 특히 살펴볼 증상은 무엇인가요?`);
  return q;
}

/* ── 이벤트 연결 ── */
(function wireMriReport(){
  const on = (id, ev, fn) => { const el = $(id); if(el) el.addEventListener(ev, fn); };
  on('rpPickBtn', 'click', () => $('rpFileIn').click());
  on('rpFileIn', 'change', e => { const f = e.target.files[0]; if(f) mriReportFile(f); e.target.value = ''; });
  on('rpPasteBtn', 'click', () => { const b = $('rpPasteBox'); b.hidden = !b.hidden; if(!b.hidden) $('rpText').focus(); });
  on('rpReadBtn', 'click', () => { if(typeof RP !== 'undefined') mriReportUse($('rpText').value); });
  on('seriesStrip', 'click', e => { const b = e.target.closest('[data-si]'); if(b) showSeries(+b.dataset.si); });
  const act = e => {
    const b = e.target.closest('[data-rp]'); if(!b) return;
    if(b.dataset.rp === 'clear') return mriReportReset();
    if(b.dataset.rp === 'followup' && S.report && typeof followupOpenReport === 'function' && followupOpenReport(S.report)) go('followup');
  };
  on('rpCard', 'click', act);
  on('rpSummary', 'click', act);
})();
