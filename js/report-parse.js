'use strict';
/* ═══════════════════════════════════════════════════════════
   R. 판독문 읽기 — 핵심 규칙 (DOM·저장소·네트워크 없음)
   ───────────────────────────────────────────────────────────
   · 붙여 넣은 글, .txt, 글자가 들어 있는 PDF 에서 종양 위치·치우친 쪽·크기(mm)·검사일·크기 변화 표현을 찾습니다.
   · 모든 처리는 이 브라우저 안에서만 합니다. 판독문 원문은 어디에도 저장하거나 보내지 않으며,
     사용자가 확인한 값(목록에서 고른 위치·쪽, 숫자, 날짜)만 경과 관찰 기록에 들어갑니다.
   · 찾은 값은 "제안"입니다. 화면에서 사용자가 판독문과 대조해 고친 뒤에만 저장합니다.
   · 사진·스캔본 판독문은 글자 인식(OCR)을 하지 않습니다. 글을 복사해 붙여 넣도록 안내합니다.
   ═══════════════════════════════════════════════════════════ */
const RP = (() => {
  const MAX_TEXT = 60000;                 // 판독문 한 건으로 충분한 길이. 넘으면 앞부분만 봅니다
  const MAX_FILE = 5 * 1024 * 1024;       // 판독문 파일 최대 5MB
  const MAX_PDF_STREAMS = 400;            // 비정상 PDF 가 브라우저를 오래 붙잡지 않도록

  /* 종양 위치 — 경과 관찰 화면의 위치 목록(FU.LOCS id)과 같은 값만 돌려줍니다. 앞에 있을수록 구체적인 표현 */
  const LOC_RULES = Object.freeze([
    { id:'cavernous',    re:/cavernous\s+sinus|parasellar|해면\s*정맥동|해면\s*静脈洞/i },
    { id:'sellar',       re:/tuberculum\s+sellae|planum\s+sphenoidale|(?:supra)?sellar|anterior\s+clinoid|(?:medial\s+)?sphenoid(?:al)?\s+wing|clinoidal|optic\s+(?:nerve\s+)?sheath|안장\s*결절|안장\s*위|터키\s*안장|접형골\s*(?:날개|익)|전상돌기|시신경\s*초/i },
    { id:'olfactory',    re:/olfactory\s+groove|cribriform|(?:anterior\s+)?(?:skull|cranial)\s+base|frontal\s+base|subfrontal|후각\s*(?:구|고랑)|전두\s*(?:기저|저부)|사판/i },
    { id:'parasagittal', re:/parasagittal|para-sagittal|falx|falcine|(?:superior\s+)?sagittal\s+sinus|\bSSS\b|시상\s*(?:동|정맥동)\s*(?:옆|주위|주변)?|상시상\s*정맥동|대뇌\s*낫|겸부/i },
    { id:'cpa',          re:/cerebellopontine|\bCPA\b|\bCP\s+angle|posterior\s+(?:cranial\s+)?fossa|petroclival|petrous|tentori(?:um|al)|foramen\s+magnum|소뇌\s*교각|후두\s*개와|추체\s*사대|천막/i },
    { id:'convexity',    re:/convexity|convexial|볼록면|원개부|궁륭부|대뇌\s*표면/i },
  ]);
  /* 쪽 표기: Rt./Lt./right/left/우측/좌측/오른쪽/왼쪽, 가운데: midline/정중앙 */
  const SIDE_RE = /\b(?:rt|lt)\b\.?|\b(?:right|left)\b|\bmid-?line\b|\bbilateral\b|우측|좌측|오른쪽|왼쪽|정중(?:앙|선)?|양측/gi;
  function sideOf(word){
    const w = word.toLowerCase().replace(/[.\s-]/g, '');
    if(w === 'rt' || w === 'right' || w === '우측' || w === '오른쪽') return 'right';
    if(w === 'lt' || w === 'left' || w === '좌측' || w === '왼쪽') return 'left';
    if(w === 'midline' || w.startsWith('정중')) return 'mid';
    return 'bilateral';
  }
  const TUMOR_RE = /meningioma|mass|tumou?r|lesion|nodule|enhancing|extra-?axial|수막종|종양|종괴|병변|결절|조영/i;
  const SKIP_SIZE_RE = /shift|slice|thickness|section|interval|gap|fov|matrix|절편|두께|간격|편위|이동/i;
  const PREV_RE = /previous(?:ly)?|prior|before|last\s+(?:study|exam)|이전|과거|지난|전\s*검사|비교\s*(?:검사|영상)/i;
  const MEAS_RE = /(\d{1,3}(?:[.,]\d{1,2})?)(?:\s*(mm|cm|밀리|센티)\b)?(?:\s*[x×*]\s*(\d{1,3}(?:[.,]\d{1,2})?)(?:\s*(mm|cm|밀리|센티)\b)?)?(?:\s*[x×*]\s*(\d{1,3}(?:[.,]\d{1,2})?))?\s*(mm|cm|밀리미터|센티미터|밀리|센티|㎜|㎝)/gi;
  const TREND_RULES = Object.freeze([
    { id:'up',   re:/increas(?:e|ed|ing)|enlarg(?:e|ed|ing|ement)|grow(?:n|th|ing)|progress(?:ion|ed|ive)|interval\s+(?:increase|growth)|커(?:졌|짐|진)|증가|증대|진행/i },
    { id:'down', re:/decreas(?:e|ed|ing)|shrink|shrunk|reduc(?:ed|tion)|regress(?:ion|ed)|smaller|작아(?:졌|짐|진)|감소|축소|퇴행/i },
    { id:'same', re:/no\s+(?:significant\s+|interval\s+)?(?:change|interval\s+change|growth)|unchanged|stable|similar|not\s+changed|변화\s*(?:가\s*)?없|큰\s*변화\s*없|비슷|안정|동일/i },
  ]);
  const TREND_KO = Object.freeze({ up:'커졌다는 표현', down:'작아졌다는 표현', same:'변화가 없다는 표현' });
  const BIRTH_RE = /birth|dob|생년|생일|나이|age/i;
  const EXAM_DATE_RE = /exam(?:ination)?\s*date|study\s*date|date\s*of\s*(?:exam|study|scan)|scan\s*date|검사\s*일|촬영\s*일|시행\s*일|검사\s*일자|촬영\s*일자/i;

  const pad = n => String(n).padStart(2, '0');
  function isDate(s){
    if(typeof s !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(s)) return false;
    const [y, m, d] = s.split('-').map(Number);
    const t = new Date(Date.UTC(y, m - 1, d));
    return y >= 2000 && y <= 2100 && t.getUTCFullYear() === y && t.getUTCMonth() === m - 1 && t.getUTCDate() === d;
  }
  const num = s => parseFloat(String(s).replace(',', '.'));
  const toMm = (v, unit) => /^(cm|센티|센티미터|㎝)$/i.test(unit || '') ? v * 10 : v;
  const round1 = v => Math.round(v * 10) / 10;

  /** 판독문을 문장 단위로 나눕니다(줄바꿈·마침표·번호 목록). 숫자 사이 마침표(2.3 cm, Rt. CPA)는 자르지 않습니다. */
  function sentences(text){
    text = text.replace(/([^.:;)\]\n])[ \t]*\n(?=[a-z(])/g, '$1 ');   // PDF 줄바꿈으로 끊긴 영문 문장(다음 줄이 소문자로 시작)은 이어 붙임
    return text.split(/\n+|(?<=[^\d\s(rRlL][a-z가-힣)])\.\s+(?=[A-Z가-힣0-9])|(?<=[다요음함됨])\.\s*/).map(s => s.trim()).filter(Boolean);
  }
  function clip(s, at, len){
    const a = Math.max(0, at - 18), b = Math.min(s.length, at + len + 18);
    return (a > 0 ? '…' : '') + s.slice(a, b).replace(/\s+/g, ' ').trim() + (b < s.length ? '…' : '');
  }

  function findLoc(sents){
    // 결론(Impression/Conclusion/결론/소견) 문장을 먼저 봅니다
    for(const rule of LOC_RULES){
      for(const s of sents){
        const m = rule.re.exec(s);
        if(m) return { id:rule.id, sent:s, at:m.index, len:m[0].length };
      }
    }
    return null;
  }
  function findSide(sents, loc){
    const near = (s, at) => {
      let best = null;
      for(const m of s.matchAll(SIDE_RE)){
        const side = sideOf(m[0]);
        if(side === 'bilateral') continue;
        if(/shift|편위|이동/i.test(s.slice(Math.max(0, m.index - 20), m.index + 25))) continue;   // midline shift 는 쪽이 아님
        const d = at === null ? m.index : Math.abs(m.index - at) + (m.index > at ? 8 : 0);     // 앞에 붙은 표기를 조금 더 믿음
        if(!best || d < best.d) best = { side, d, at:m.index, len:m[0].length, sent:s };
      }
      return best;
    };
    if(loc){ const b = near(loc.sent, loc.at); if(b && b.d <= 60) return b; }
    // 위치 문장에 없으면 종양 표현이 있는 문장에서, 그래도 없으면 판독문 전체에서 쪽이 하나로만 나올 때만
    for(const s of sents){ if(TUMOR_RE.test(s)){ const b = near(s, null); if(b) return b; } }
    const all = new Map();
    for(const s of sents) for(const m of s.matchAll(SIDE_RE)){
      const side = sideOf(m[0]);
      if(side !== 'bilateral' && !/shift|편위|이동/i.test(s.slice(Math.max(0, m.index - 20), m.index + 25)) && !all.has(side)) all.set(side, { side, at:m.index, len:m[0].length, sent:s });
    }
    return all.size === 1 ? [...all.values()][0] : null;
  }
  function measures(s){
    const out = [];
    for(const m of s.matchAll(MEAS_RE)){
      const unit = m[6];
      const dims = [m[1], m[3], m[5]].filter(Boolean).map(v => toMm(num(v), m[2] && !m[3] ? m[2] : unit));
      // "2.3 cm x 1.8 cm" 처럼 단위가 각각 붙은 경우
      if(m[3] && m[2]) dims[0] = toMm(num(m[1]), m[2]);
      if(m[3] && m[4]) dims[1] = toMm(num(m[3]), m[4]);
      const max = Math.max(...dims);
      out.push({ mm:round1(max), at:m.index, len:m[0].length, raw:m[0] });
    }
    return out;
  }
  function findSize(sents, loc){
    const pick = (s, opts) => {
      for(const m of measures(s)){
        if(m.mm < 1 || m.mm > 150) continue;
        const before = s.slice(Math.max(0, m.at - 28), m.at);
        if(SKIP_SIZE_RE.test(before + m.raw)) continue;
        if(!opts.prev && PREV_RE.test(before)) continue;
        if(opts.prev && !PREV_RE.test(before)) continue;
        return { mm:m.mm, at:m.at, len:m.len, sent:s };
      }
      return null;
    };
    const order = loc ? [loc.sent, ...sents.filter(s => s !== loc.sent)] : sents;
    let cur = null, prev = null;
    // PDF 는 문장 중간에서 줄이 바뀌는 일이 많아, 종양 문장에 크기가 없으면 바로 다음 줄까지 이어서 봅니다
    const withNext = s => { const i = sents.indexOf(s); return i >= 0 && i + 1 < sents.length ? s + ' ' + sents[i + 1] : s; };
    for(const s of order){ if(!cur && (s === (loc && loc.sent) || TUMOR_RE.test(s) || /size|크기|measur|직경|지름/i.test(s))) cur = pick(s, { prev:false }) || pick(withNext(s), { prev:false }); }
    for(const s of order){ if(!prev) prev = pick(s, { prev:true }) || pick(withNext(s), { prev:true }); }
    return { cur, prev };
  }
  /** 날짜 표기: 2025-03-14 · 2025.03.14 · 2025/3/14 · 2025년 3월 14일 · 20250314 */
  function datesIn(s){
    const out = [];
    const re = /(20\d{2})\s*(?:[-./]\s*|년\s*)(\d{1,2})\s*(?:[-./]\s*|월\s*)(\d{1,2})\s*일?|(?<!\d)(20\d{2})(\d{2})(\d{2})(?!\d)/g;
    for(const m of s.matchAll(re)){
      const v = m[1] ? `${m[1]}-${pad(m[2])}-${pad(m[3])}` : `${m[4]}-${m[5]}-${m[6]}`;
      if(isDate(v)) out.push({ v, at:m.index, len:m[0].length });
    }
    // 영문 판독지: 01/15/2025 (월/일/연, 앞 숫자가 12보다 크면 일/월/연) · Jan 15, 2025 · 15 Jan 2025 · 15-Jan-2025
    for(const m of s.matchAll(/(?<![\d./-])(\d{1,2})[./-](\d{1,2})[./-](20\d{2})(?![\d./-])/g)){
      let a = +m[1], b = +m[2]; if(a > 12){ [a, b] = [b, a]; }
      const v = `${m[3]}-${pad(a)}-${pad(b)}`;
      if(isDate(v)) out.push({ v, at:m.index, len:m[0].length });
    }
    const MON = { jan:1, feb:2, mar:3, apr:4, may:5, jun:6, jul:7, aug:8, sep:9, oct:10, nov:11, dec:12 };
    for(const m of s.matchAll(/\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+(\d{1,2}),?\s+(20\d{2})\b|\b(\d{1,2})[\s-]+(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?[\s-]+(20\d{2})\b/gi)){
      const v = m[1] ? `${m[3]}-${pad(MON[m[1].toLowerCase()])}-${pad(m[2])}` : `${m[6]}-${pad(MON[m[5].toLowerCase()])}-${pad(m[4])}`;
      if(isDate(v)) out.push({ v, at:m.index, len:m[0].length });
    }
    out.sort((x, y) => x.at - y.at);
    return out;
  }
  function findDate(lines, today){
    const ok = d => !today || d.v <= today;
    // 1) "검사일/촬영일/Exam date" 이름표가 붙은 날짜
    for(const l of lines){
      const lab = EXAM_DATE_RE.exec(l); if(!lab) continue;
      const d = datesIn(l).find(x => x.at >= lab.index && ok(x));
      if(d) return { ...d, sent:l, labelled:true };
    }
    // 2) 생년월일·비교 검사 줄을 뺀 날짜 가운데 가장 최근(보고서 작성일과 같거나 조금 앞)
    let best = null;
    for(const l of lines){
      if(BIRTH_RE.test(l)) continue;
      for(const d of datesIn(l)){
        if(!ok(d)) continue;
        if(PREV_RE.test(l.slice(Math.max(0, d.at - 30), d.at))) continue;
        if(!best || d.v > best.v) best = { ...d, sent:l, labelled:false };
      }
    }
    return best;
  }
  function findTrend(sents){
    for(const s of sents){
      if(!TUMOR_RE.test(s) && !/size|크기|compar|비교|prior|previous|이전/i.test(s)) continue;   // "Stable compared with previous MRI." 처럼 따로 쓴 문장도 봄
      for(const t of TREND_RULES){
        const m = t.re.exec(s);
        if(m) return { id:t.id, at:m.index, len:m[0].length, sent:s };
      }
    }
    return null;
  }

  /**
   * 판독문 글에서 값을 찾습니다. today(YYYY-MM-DD)를 주면 그 뒤 날짜는 검사일로 고르지 않습니다.
   * 돌려주는 값: { ok, loc, side, size, prevSize, date, trend, why:{필드: 근거 조각}, found:찾은 항목 수, error }
   * 근거 조각은 화면 확인용으로만 쓰며 저장하지 않습니다.
   */
  function parse(raw, today){
    if(typeof raw !== 'string') return { ok:false, error:'판독문 내용을 읽지 못했습니다.' };
    let text = raw.slice(0, MAX_TEXT).replace(/\r\n?/g, '\n').replace(/[   ]/g, ' ').replace(/[​-‍﻿]/g, '');
    text = text.replace(/[ \t]+/g, ' ');
    if(text.replace(/\s/g, '').length < 8) return { ok:false, error:'판독문 글이 너무 짧습니다. 판독문 전체를 붙여 넣어 주세요.' };
    const lines = text.split('\n').map(s => s.trim()).filter(Boolean);
    let sents = sentences(text);
    // 결론 부분(Impression·Conclusion·결론·판독 소견)이 있으면 그 문장을 앞에 둡니다 — 같은 값이 여러 번 나오면 결론을 믿습니다
    const concl = text.search(/impression|conclusion|결\s*론|최종\s*판독|진단\s*소견/i);
    if(concl >= 0){
      const tail = sentences(text.slice(concl));
      sents = [...tail, ...sents.filter(s => !tail.includes(s))];
    }
    const loc = findLoc(sents);
    const side = findSide(sents, loc);
    const { cur, prev } = findSize(sents, loc);
    const date = findDate(lines, today);
    const trend = findTrend(sents);
    const why = {};
    if(loc) why.loc = clip(loc.sent, loc.at, loc.len);
    if(side) why.side = clip(side.sent, side.at, side.len);
    if(cur) why.size = clip(cur.sent, cur.at, cur.len);
    if(date) why.date = clip(date.sent, date.at, date.len);
    if(trend) why.trend = clip(trend.sent, trend.at, trend.len);
    const out = {
      ok:true,
      loc: loc ? loc.id : null,
      side: side ? side.side : null,
      size: cur ? cur.mm : null,
      prevSize: prev && cur && prev.mm !== cur.mm ? prev.mm : null,
      date: date ? date.v : null,
      trend: trend ? trend.id : null,
      why,
    };
    out.found = ['loc', 'side', 'size', 'date'].filter(k => out[k] !== null).length;
    if(!out.found) return { ok:false, error:'판독문에서 위치·쪽·크기·검사일을 찾지 못했습니다. 판독문 원문(특히 결론 부분)을 그대로 붙여 넣었는지 확인해 주세요.' };
    return out;
  }

  /* ── PDF 에서 글자 꺼내기 (암호 없는 일반 PDF, 브라우저 내장 압축 해제만 사용) ── */
  const latin1 = u8 => { let s = ''; for(let i = 0; i < u8.length; i += 8192) s += String.fromCharCode.apply(null, u8.subarray(i, i + 8192)); return s; };
  async function inflate(u8){
    if(typeof DecompressionStream === 'undefined') throw new Error('nodecomp');
    const ds = new DecompressionStream('deflate');
    const w = ds.writable.getWriter();
    w.write(u8).catch(() => {}); w.close().catch(() => {});
    const chunks = []; let n = 0;
    const r = ds.readable.getReader();
    try{
      for(;;){
        const { done, value } = await r.read();
        if(done) break;
        chunks.push(value); n += value.length;
        if(n > 20 * 1024 * 1024) throw new Error('toolarge');
      }
    }catch(e){ if(!n || e.message === 'toolarge') throw e; }   // 끝부분 손상은 읽은 데까지 씁니다
    const out = new Uint8Array(n); let o = 0;
    for(const c of chunks){ out.set(c, o); o += c.length; }
    return out;
  }
  /** PDF 문자열 (…) 의 이스케이프를 풉니다. 결과는 바이트 문자열(0~255) */
  function litString(s, i){
    let depth = 1, out = '';
    for(i++; i < s.length; i++){
      const c = s[i];
      if(c === '\\'){
        const n = s[++i];
        if(n === 'n') out += '\n'; else if(n === 'r') out += '\r'; else if(n === 't') out += '\t';
        else if(n === 'b') out += '\b'; else if(n === 'f') out += '\f';
        else if(n >= '0' && n <= '7'){ let o = n; while(o.length < 3 && s[i + 1] >= '0' && s[i + 1] <= '7') o += s[++i]; out += String.fromCharCode(parseInt(o, 8) & 255); }
        else if(n === '\r'){ if(s[i + 1] === '\n') i++; }
        else if(n !== '\n') out += n;
      }else if(c === '('){ depth++; out += c; }
      else if(c === ')'){ if(--depth === 0) return { v:out, end:i + 1 }; out += c; }
      else out += c;
    }
    return { v:out, end:i };
  }
  function hexString(s, i){
    const e = s.indexOf('>', i);
    let h = s.slice(i + 1, e < 0 ? s.length : e).replace(/[^0-9a-f]/gi, '');
    if(h.length % 2) h += '0';
    let out = '';
    for(let k = 0; k < h.length; k += 2) out += String.fromCharCode(parseInt(h.substr(k, 2), 16));
    return { v:out, end:e < 0 ? s.length : e + 1 };
  }
  const hexToStr = h => { let s = ''; for(let k = 0; k + 4 <= h.length; k += 4) s += String.fromCharCode(parseInt(h.substr(k, 4), 16)); if(h.length % 4 === 2) s += String.fromCharCode(parseInt(h.slice(-2), 16)); return s; };
  /** ToUnicode CMap → { bytes:코드 길이, map:Map(코드 바이트 문자열 → 유니코드) } */
  function parseCMap(src){
    const map = new Map(); let bytes = 1;
    const cs = /<([0-9a-f]+)>\s*<([0-9a-f]+)>\s*endcodespacerange/i.exec(src) || /begincodespacerange\s*<([0-9a-f]+)>/i.exec(src);
    if(cs) bytes = Math.max(1, Math.round(cs[1].length / 2));
    const key = h => { let k = ''; for(let i = 0; i < h.length; i += 2) k += String.fromCharCode(parseInt(h.substr(i, 2), 16)); return k; };
    for(const blk of src.matchAll(/beginbfchar([\s\S]*?)endbfchar/g)){
      for(const m of blk[1].matchAll(/<([0-9a-f]+)>\s*<([0-9a-f]*)>/gi)) map.set(key(m[1]), hexToStr(m[2]));
    }
    for(const blk of src.matchAll(/beginbfrange([\s\S]*?)endbfrange/g)){
      for(const m of blk[1].matchAll(/<([0-9a-f]+)>\s*<([0-9a-f]+)>\s*(<[0-9a-f]+>|\[[^\]]*\])/gi)){
        const lo = parseInt(m[1], 16), hi = parseInt(m[2], 16), w = m[1].length;
        if(hi - lo > 65535 || hi < lo) continue;
        if(m[3][0] === '['){
          const arr = [...m[3].matchAll(/<([0-9a-f]+)>/gi)].map(x => x[1]);
          for(let c = lo; c <= hi && c - lo < arr.length; c++) map.set(key(c.toString(16).padStart(w, '0')), hexToStr(arr[c - lo]));
        }else{
          const base = m[3].slice(1, -1), head = base.slice(0, -4), last = parseInt(base.slice(-4), 16);
          for(let c = lo; c <= hi; c++) map.set(key(c.toString(16).padStart(w, '0')), hexToStr(head + (last + c - lo).toString(16).padStart(4, '0')));
        }
      }
    }
    return { bytes, map };
  }
  /* WinAnsi 로 인코딩된 단순 글꼴(영문 판독문)의 128~159 구간 */
  const WIN = { 0x91:'‘', 0x92:'’', 0x93:'“', 0x94:'”', 0x95:'•', 0x96:'–', 0x97:'—', 0xd7:'×' };
  function decodeWith(cm, bytes){
    if(!cm){ let o = ''; for(const ch of bytes){ const c = ch.charCodeAt(0); o += WIN[c] || ch; } return o; }
    let o = '';
    for(let i = 0; i < bytes.length;){
      let hit = false;
      for(let n = cm.bytes; n >= 1; n--){
        const k = bytes.substr(i, n), v = cm.map.get(k);
        if(v !== undefined){ o += v; i += n; hit = true; break; }
      }
      if(!hit) i += cm.bytes;
    }
    return o;
  }
  /* 글자 폭 어림값(글꼴 폭 표를 읽지 않음): 한글·한자 1, 공백 0.28, 나머지 0.5 글자 크기 */
  const glyphW = str => { let w = 0; for(const ch of str) w += ch === ' ' ? 0.28 : /[\u1100-\u11ff\u3000-\u9fff\uac00-\ud7af\uff00-\uffef]/.test(ch) ? 1 : 0.5; return w; };
  /** 내용 스트림에서 글자 그리기 연산(Tj·TJ·'·")을 따라가며 글 조각과 위치를 모읍니다 */
  function showText(content, fonts){
    const runs = [];
    let cm = null, fs = 10, tl = 0, i = 0, stack = [];
    let tm = [1, 0, 0, 1, 0, 0], lm = tm.slice();
    const n = content.length;
    const nums = k => { const v = stack.filter(x => x.num !== undefined).slice(-k).map(x => x.num); while(v.length < k) v.unshift(0); return v; };
    const move = (tx, ty) => { lm = [lm[0], lm[1], lm[2], lm[3], lm[4] + tx * lm[0] + ty * lm[2], lm[5] + tx * lm[1] + ty * lm[3]]; tm = lm.slice(); };
    const size = () => Math.abs(fs * (tm[3] || tm[0] || 1)) || 1;
    const emit = bytes => {
      const s = decodeWith(cm, bytes); if(!s) return;
      runs.push({ x:tm[4], y:tm[5], s, size:size() });
      tm[4] += glyphW(s) * fs * (tm[0] || 1);
    };
    while(i < n){
      const c = content[i];
      if(c === '('){ const r = litString(content, i); stack.push({ s:r.v }); i = r.end; continue; }
      if(c === '<' && content[i + 1] !== '<'){ const r = hexString(content, i); stack.push({ s:r.v }); i = r.end; continue; }
      if(c === '['){ stack.push({ arr:true }); i++; continue; }
      if(c === ']'){
        const items = []; while(stack.length && !stack[stack.length - 1].arr) items.unshift(stack.pop());
        stack.pop(); stack.push({ list:items }); i++; continue;
      }
      if(c === '%'){ while(i < n && content[i] !== '\n' && content[i] !== '\r') i++; continue; }
      if(/\s/.test(c)){ i++; continue; }
      if(c === '/'){ let j = i + 1; while(j < n && !/[\s()<>\[\]/%{}]/.test(content[j])) j++; stack.push({ name:content.slice(i + 1, j) }); i = j; continue; }
      let j = i; while(j < n && !/[\s()<>\[\]/%]/.test(content[j])) j++;
      if(j === i){ i++; continue; }
      const tok = content.slice(i, j); i = j;
      if(/^[-+]?(?:\d+\.?\d*|\.\d+)$/.test(tok)){ stack.push({ num:parseFloat(tok) }); continue; }
      if(tok === 'BT'){ tm = [1, 0, 0, 1, 0, 0]; lm = tm.slice(); }
      else if(tok === 'Tf'){ const nm = stack.filter(x => x.name).pop(); cm = nm ? (fonts.get(nm.name) || null) : null; fs = nums(1)[0] || fs; }
      else if(tok === 'TL'){ tl = nums(1)[0]; }
      else if(tok === 'Td'){ const [tx, ty] = nums(2); move(tx, ty); }
      else if(tok === 'TD'){ const [tx, ty] = nums(2); tl = -ty; move(tx, ty); }
      else if(tok === 'Tm'){ const v = nums(6); tm = v.slice(); lm = v.slice(); }
      else if(tok === 'T*'){ move(0, -tl); }
      else if(tok === 'Tj'){ const s = stack.filter(x => x.s !== undefined).pop(); if(s) emit(s.s); }
      else if(tok === "'" || tok === '"'){ move(0, -tl); const s = stack.filter(x => x.s !== undefined).pop(); if(s) emit(s.s); }
      else if(tok === 'TJ'){
        const l = stack.filter(x => x.list).pop();
        if(l) for(const it of l.list){ if(it.s !== undefined) emit(it.s); else if(it.num !== undefined) tm[4] -= it.num / 1000 * fs * (tm[0] || 1); }
      }
      if(/^[A-Za-z'"*]+$/.test(tok)) stack = [];
      if(stack.length > 4000) stack = [];
    }
    return runs;
  }
  /** 글 조각을 줄(같은 높이)로 묶고, 줄 안에서는 왼쪽부터 이어 붙입니다. 조각 사이가 벌어져 있으면 띄어 씁니다 */
  function layout(runs){
    const lines = [];
    for(const r of runs){
      let line = lines.find(l => Math.abs(l.y - r.y) < Math.max(l.size, r.size) * 0.5);
      if(!line){ line = { y:r.y, size:r.size, runs:[] }; lines.push(line); }
      line.runs.push(r);
    }
    return lines.map(l => {
      const rs = l.runs.slice().sort((a, b) => a.x - b.x);
      let out = '', end = null;
      for(const r of rs){
        if(end !== null && r.x - end > r.size * 0.25 && !/\s$/.test(out) && !/^\s/.test(r.s)) out += ' ';
        out += r.s; end = r.x + glyphW(r.s) * r.size;
      }
      return out.replace(/\s+/g, ' ').trim();
    }).filter(Boolean).join('\n');
  }
  /**
   * PDF 바이트(Uint8Array)에서 글을 꺼냅니다. 암호가 걸린 PDF·그림으로만 된 PDF 는 { ok:false, error } 를 돌려줍니다.
   */
  async function pdfText(u8){
    const s = latin1(u8);
    if(!s.startsWith('%PDF')) return { ok:false, error:'PDF 파일이 아니거나 손상되었습니다.' };
    if(/\/Encrypt\s/.test(s)) return { ok:false, error:'암호가 걸린 PDF 는 읽을 수 없습니다. 판독문 글을 복사해 붙여 넣어 주세요.' };
    // 1) 모든 객체와 스트림을 모읍니다(압축된 객체 스트림 /ObjStm 안의 객체 포함)
    const objs = new Map(), streams = [];
    const objRe = /(\d+)\s+(\d+)\s+obj\b/g;
    let m, count = 0;
    while((m = objRe.exec(s))){
      const start = objRe.lastIndex;
      const endObj = s.indexOf('endobj', start);
      const streamAt = s.indexOf('stream', start);
      let dict = s.slice(start, endObj < 0 ? s.length : endObj), data = null;
      if(streamAt >= 0 && (endObj < 0 || streamAt < endObj)){
        dict = s.slice(start, streamAt);
        let b = streamAt + 6; if(s[b] === '\r') b++; if(s[b] === '\n') b++;
        const lenM = /\/Length\s+(\d+)(?!\s+\d+\s+R)/.exec(dict);
        let e = lenM ? b + +lenM[1] : -1;
        if(e < 0 || s.slice(e, e + 30).indexOf('endstream') < 0) e = s.indexOf('endstream', b);
        if(e < 0) break;
        data = u8.subarray(b, e);
        objRe.lastIndex = e;
        if(++count > MAX_PDF_STREAMS) break;
      }
      objs.set(+m[1], { dict, data });
    }
    const body = async o => {
      if(!o || !o.data) return '';
      if(o.text !== undefined) return o.text;
      let d = o.data;
      if(/\/Filter\s*(?:\[\s*)?\/FlateDecode/.test(o.dict)){ try{ d = await inflate(d); }catch(e){ d = null; } }
      else if(/\/Filter/.test(o.dict)) d = null;                // 그림 압축(DCT 등)은 글이 아님
      o.text = d ? latin1(d) : '';
      return o.text;
    };
    for(const [, o] of [...objs]){
      if(!/\/Type\s*\/ObjStm/.test(o.dict)) continue;
      const t = await body(o);
      const first = +((/\/First\s+(\d+)/.exec(o.dict) || [])[1] || 0), nn = +((/\/N\s+(\d+)/.exec(o.dict) || [])[1] || 0);
      const head = t.slice(0, first).trim().split(/\s+/).map(Number);
      for(let k = 0; k < nn && k * 2 + 1 < head.length; k++){
        const num = head[k * 2], off = first + head[k * 2 + 1], next = k + 1 < nn ? first + head[k * 2 + 3] : t.length;
        if(!objs.has(num)) objs.set(num, { dict:t.slice(off, next), data:null });
      }
    }
    // 2) 글꼴 이름(/F1 등) → ToUnicode CMap
    const fontCm = new Map();
    for(const [num, o] of objs){
      const tu = /\/ToUnicode\s+(\d+)\s+\d+\s+R/.exec(o.dict);
      if(tu && /\/Font\b/.test(o.dict)){ const t = await body(objs.get(+tu[1])); if(t) fontCm.set(num, parseCMap(t)); }
    }
    const fonts = new Map();
    const addFonts = src => { for(const f of src.matchAll(/\/([^\s/<>\[\]()]+)\s+(\d+)\s+\d+\s+R/g)) if(fontCm.has(+f[2]) && !fonts.has(f[1])) fonts.set(f[1], fontCm.get(+f[2])); };
    for(const [, o] of objs){
      const fd = /\/Font\s*<<([\s\S]*?)>>/.exec(o.dict); if(fd) addFonts(fd[1]);
      const fr = /\/Font\s+(\d+)\s+\d+\s+R/.exec(o.dict); if(fr && objs.get(+fr[1])) addFonts(objs.get(+fr[1]).dict);
    }
    // 3) 페이지 순서대로 내용 스트림을 읽습니다(찾지 못하면 글자 연산이 있는 스트림 전부)
    const contentIds = [];
    for(const [, o] of objs){
      if(!/\/Type\s*\/Page\b/.test(o.dict)) continue;
      const c = /\/Contents\s*(\[[^\]]*\]|\d+\s+\d+\s+R)/.exec(o.dict); if(!c) continue;
      for(const r of c[1].matchAll(/(\d+)\s+\d+\s+R/g)){
        const tgt = objs.get(+r[1]);
        if(tgt && !tgt.data){ for(const rr of tgt.dict.matchAll(/(\d+)\s+\d+\s+R/g)) contentIds.push(+rr[1]); }   // 내용 배열을 가리키는 간접 객체
        else contentIds.push(+r[1]);
      }
    }
    let text = '';
    const ids = contentIds.length ? contentIds : [...objs.keys()];
    for(const id of ids){
      const o = objs.get(id); if(!o || !o.data || /\/Type\s*\/(?:ObjStm|XRef|XObject)|\/Subtype\s*\/Image|\/Length1/.test(o.dict)) continue;
      const t = await body(o);
      if(!/\bT[Jj]\b|\bTf\b/.test(t) || /begincmap/.test(t)) continue;
      text += layout(showText(t, fonts)) + '\n';
      if(text.length > MAX_TEXT) break;
    }
    text = text.replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f]/g, '').replace(/[ \t]+\n/g, '\n').replace(/\n{3,}/g, '\n\n').trim();
    if(text.replace(/\s/g, '').length < 8) return { ok:false, error:'이 PDF 에서는 글자를 꺼내지 못했습니다(사진·스캔본이거나 특수 글꼴일 수 있습니다). 판독문 글을 복사해 붙여 넣어 주세요.' };
    return { ok:true, text };
  }

  /** 글 파일의 인코딩: UTF-8 로 읽어 깨진 글자가 많으면 한국어 윈도 인코딩(EUC-KR/CP949)으로 다시 읽습니다 */
  function decodeText(u8){
    let t = '';
    try{ t = new TextDecoder('utf-8').decode(u8); }catch(e){ t = ''; }
    const bad = (t.match(/�/g) || []).length;
    if(bad > 2 && bad > t.length / 200){
      try{ const k = new TextDecoder('euc-kr').decode(u8); if((k.match(/�/g) || []).length < bad) t = k; }catch(e){}
    }
    return t;
  }
  /** 파일 종류: 'pdf' | 'text' | 'image' | 'other' (확장자와 형식 둘 다 봅니다) */
  function kindOf(file){
    const name = String(file && file.name || '').toLowerCase(), type = String(file && file.type || '').toLowerCase();
    if(type === 'application/pdf' || name.endsWith('.pdf')) return 'pdf';
    if(type.startsWith('text/') || /\.(txt|text|csv)$/.test(name)) return 'text';
    if(type.startsWith('image/') || /\.(png|jpe?g|gif|bmp|webp|heic|tiff?)$/.test(name)) return 'image';
    return 'other';
  }
  /** 파일 → { ok, text } 또는 { ok:false, error }. 파일 이름은 환자 정보일 수 있어 쓰지 않습니다 */
  async function readFile(file){
    if(!file) return { ok:false, error:'파일을 고르지 않았습니다.' };
    const kind = kindOf(file);
    if(kind === 'image') return { ok:false, error:'사진으로 된 판독문은 글자를 읽을 수 없습니다. 판독문 글을 복사해 아래 칸에 붙여 넣어 주세요. (MRI 영상이라면 ‘MRI 영상’ 칸에 올려 주세요.)' };
    if(kind === 'other') return { ok:false, error:'판독문은 PDF 또는 글(.txt) 파일만 읽을 수 있습니다. 한글(.hwp)·워드 파일은 내용을 복사해 붙여 넣어 주세요.' };
    if(file.size > MAX_FILE) return { ok:false, error:'판독문 파일은 5MB 이하만 읽을 수 있습니다.' };
    let u8;
    try{ u8 = new Uint8Array(await file.arrayBuffer()); }catch(e){ return { ok:false, error:'파일을 읽지 못했습니다.' }; }
    if(kind === 'pdf'){
      try{ return await pdfText(u8); }catch(e){ return { ok:false, error:'이 PDF 를 읽지 못했습니다. 판독문 글을 복사해 붙여 넣어 주세요.' }; }
    }
    const text = decodeText(u8);
    return text.trim() ? { ok:true, text } : { ok:false, error:'파일이 비어 있습니다.' };
  }

  return Object.freeze({ MAX_TEXT, MAX_FILE, LOC_RULES, TREND_KO, parse, pdfText, readFile, kindOf, decodeText, parseCMap, showText, layout, isDate });
})();
if(typeof module !== 'undefined' && module.exports) module.exports = RP;
