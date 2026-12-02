// 서버 전용 공통 모듈 — 브라우저로 내려가지 않습니다.
import crypto from 'node:crypto';

export const PURPOSES = {
  signup: '회원가입',
  login:  '로그인',
  findid: '아이디 찾기',
  findpw: '비밀번호 재설정'
};
export const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[A-Za-z]{2,}$/;
export const authEnabled = () => process.env.ENABLE_EMAIL_AUTH === 'true';
const CODE_ALPHA = 'ABCDEFGHJKMNPQRSTUVWXYZ23456789';   // 0/O/1/I/L 제외
const TTL_MS = 10 * 60 * 1000;

/* 인증번호: 영문 대문자 + 숫자 6자리, 편향 없는 난수 */
export function makeCode(n = 6){
  const out = [], max = 256 - (256 % CODE_ALPHA.length);
  while(out.length < n){
    for(const x of crypto.randomBytes(n)){
      if(x < max){ out.push(CODE_ALPHA[x % CODE_ALPHA.length]); if(out.length === n) break; }
    }
  }
  return out.join('');
}

function key(){
  const s = process.env.AUTH_SECRET;
  if(!s || s.length < 16) throw new Error('AUTH_SECRET 환경변수가 설정되지 않았습니다.');
  return crypto.createHash('sha256').update(s).digest();      // 32바이트
}
const normEmail = email => String(email).trim().toLowerCase();
/* 등록부·티켓에 들어가는 이메일 지문은 서버 비밀키(AUTH_SECRET)로 HMAC 합니다.
   등록부 파일만 새어 나가도 흔한 이메일 목록을 대입해 원래 주소를 되찾을 수 없습니다. */
export const emailHash = email =>
  crypto.createHmac('sha256', key()).update('mri/email/v2/' + normEmail(email)).digest('hex').slice(0, 32);
/* 예전 버전(키 없는 SHA-256)으로 저장된 등록부 항목과의 중복 확인에만 씁니다. 새로 저장하지 않습니다. */
export const legacyEmailHash = email =>
  crypto.createHash('sha256').update('mri/' + normEmail(email)).digest('hex').slice(0, 32);
export const emailHashes = email => [emailHash(email), legacyEmailHash(email)];

/* 티켓 = 인증번호를 서버 키로 암호화한 문자열.
   브라우저가 들고 다니지만 내용을 볼 수 없고, 위조하면 복호화가 실패합니다.
   (규모가 커지면 티켓 대신 Vercel KV 같은 저장소에 코드를 넣는 편이 좋습니다) */
export function sealTicket(payload){
  const iv = crypto.randomBytes(12);
  const c = crypto.createCipheriv('aes-256-gcm', key(), iv);
  const ct = Buffer.concat([c.update(JSON.stringify(payload), 'utf8'), c.final()]);
  return Buffer.concat([iv, c.getAuthTag(), ct]).toString('base64url');
}
export function openTicket(token){
  const raw = Buffer.from(String(token), 'base64url');
  if(raw.length < 29) throw new Error('bad token');
  const d = crypto.createDecipheriv('aes-256-gcm', key(), raw.subarray(0, 12));
  d.setAuthTag(raw.subarray(12, 28));
  return JSON.parse(Buffer.concat([d.update(raw.subarray(28)), d.final()]).toString('utf8'));
}
export const ticketTtl = () => TTL_MS;

export function sameCode(a, b){
  const x = Buffer.from(String(a)), y = Buffer.from(String(b));
  return x.length === y.length && crypto.timingSafeEqual(x, y);
}

/* 아주 단순한 호출 제한 — 인스턴스 메모리 기준이라 완벽하지 않습니다.
   실서비스에서는 Vercel KV / Upstash 같은 공용 저장소를 쓰세요. */
const hits = new Map();
const MAX_KEYS = 5000;
/* 예전에는 키가 5000개를 넘으면 기록을 전부 지웠습니다. 그러면 키를 대량으로 만들어
   다른 사람(공격 대상)의 제한 기록까지 지울 수 있었습니다.
   이제는 기간이 지난 기록만 정리하고, 그래도 가득 차 있으면 새 키를 "제한됨"으로 처리합니다
   (안전한 쪽으로 실패 — 이미 쌓인 기록은 절대 지우지 않습니다). */
function pruneExpired(now){
  for(const [k, v] of hits) if(!v.times.some(t => now - t < v.windowMs)) hits.delete(k);
}
export function tooMany(ip, limit, windowMs, now = Date.now()){
  let entry = hits.get(ip);
  if(!entry){
    if(hits.size >= MAX_KEYS) pruneExpired(now);
    if(hits.size >= MAX_KEYS) return true;
    entry = { times: [], windowMs };
    hits.set(ip, entry);
  }
  entry.windowMs = Math.max(entry.windowMs, windowMs);
  entry.times = entry.times.filter(t => now - t < windowMs);
  entry.times.push(now);
  if(entry.times.length > limit + 1) entry.times = entry.times.slice(-(limit + 1));   // 메모리가 끝없이 늘지 않게
  return entry.times.length > limit;
}
export const resetRateLimits = () => hits.clear();   // 테스트 전용

/* 호출 제한에 쓰는 주소.
   X-Forwarded-For 는 누구나 마음대로 적어 보낼 수 있으므로, 앞단 프록시(Vercel 등)가
   있다고 명시한 경우(VERCEL 또는 TRUST_PROXY=true)에만 믿습니다.
   로컬 서버(node server.js)에서는 실제 연결 주소를 씁니다. */
export function clientIp(req){
  const trustProxy = Boolean(process.env.VERCEL) || process.env.TRUST_PROXY === 'true';
  if(trustProxy){
    const fwd = String(req.headers?.['x-forwarded-for'] || '').split(',')[0].trim();
    if(fwd) return fwd.slice(0, 64);
  }
  return req.socket?.remoteAddress || 'unknown';
}

/* 티켓 하나로 인증번호를 맞혀 볼 수 있는 횟수 — 주소를 바꿔 가며 대입하는 것을 막습니다 */
export const ticketId = token =>
  crypto.createHash('sha256').update(String(token)).digest('hex').slice(0, 24);

/* 메일 발송 — Resend REST API (외부 패키지 없이 fetch만 사용) */
/* 메일 설정이 되어 있는지 — Gmail 또는 Resend 중 하나면 됩니다 */
export const mailConfigured = () =>
  authEnabled() && Boolean((process.env.GMAIL_USER && process.env.GMAIL_APP_PASSWORD) ||
          (process.env.RESEND_API_KEY && process.env.MAIL_FROM));

function buildMessage(code, purpose){
  const what = PURPOSES[purpose] || '본인 확인';
  return {
    subject: `[뇌 MRI 읽어주기] 인증번호 ${code}`,
    text: `${what} 인증번호: ${code}\n10분 안에 입력해 주세요.`,
    html: `
  <div style="font-family:-apple-system,'Malgun Gothic',sans-serif;max-width:480px;margin:0 auto;padding:28px 24px;color:#151A1E">
    <div style="font-weight:700;font-size:17px;margin-bottom:6px">뇌 MRI 읽어주기</div>
    <div style="color:#56626A;font-size:14px;margin-bottom:20px">${what} 인증번호입니다.</div>
    <div style="font-family:ui-monospace,Consolas,monospace;font-size:30px;letter-spacing:.32em;
                font-weight:600;background:#F1F3F4;border-radius:10px;padding:18px;text-align:center">${code}</div>
    <div style="color:#56626A;font-size:13px;margin-top:20px;line-height:1.7">
      10분 안에 입력해 주세요.<br>
      본인이 요청하지 않았다면 이 메일을 무시하셔도 됩니다.
    </div>
    <div style="color:#87939B;font-size:11px;margin-top:22px;border-top:1px solid #D6DCDF;padding-top:12px">
      이 서비스는 의료 진단을 제공하지 않습니다. 학습·이해를 돕는 도구입니다.
    </div>
  </div>`
  };
}
const fail = code => { const e = new Error(code); e.code = code; return e; };

/* ── 보내기 ───────────────────────────────────────────────
   GMAIL_USER + GMAIL_APP_PASSWORD 가 있으면 Gmail로 (누구에게나 발송 가능)
   없으면 RESEND_API_KEY + MAIL_FROM 으로 Resend 사용
   ───────────────────────────────────────────────────────── */
export async function sendMail(to, code, purpose){
  if(process.env.ENABLE_EMAIL_AUTH !== 'true') throw fail('MAIL_DISABLED');
  const msg = buildMessage(code, purpose);
  if(process.env.GMAIL_USER && process.env.GMAIL_APP_PASSWORD) return sendViaGmail(to, msg);
  if(process.env.RESEND_API_KEY && process.env.MAIL_FROM)      return sendViaResend(to, msg);
  throw fail('NO_MAIL_CONFIG');
}

async function sendViaGmail(to, {subject, html, text}){
  let nodemailer;
  try{ nodemailer = (await import('nodemailer')).default; }
  catch(e){ throw fail('NODEMAILER_MISSING'); }

  const user = process.env.GMAIL_USER.trim();
  const pass = process.env.GMAIL_APP_PASSWORD.replace(/\s+/g, '');   // 앱 비밀번호는 띄어쓰기로 보여 줍니다
  // 기본은 Gmail. 네이버 등 다른 메일을 쓰려면 SMTP_HOST / SMTP_PORT 를 .env.local 에 넣으세요.
  const transport = nodemailer.createTransport(
    process.env.SMTP_HOST
      ? { host: process.env.SMTP_HOST,
          port: Number(process.env.SMTP_PORT) || 587,
          secure: String(process.env.SMTP_SECURE || '') === 'true',
          requireTLS: true,
          disableFileAccess: true, disableUrlAccess: true,
          auth: { user, pass } }
      : { service: 'gmail', requireTLS: true, disableFileAccess: true, disableUrlAccess: true, auth: { user, pass } }
  );
  try{
    await transport.sendMail({ from: `뇌 MRI 읽어주기 <${user}>`, to, subject, html, text });
  }catch(e){
    console.error('gmail send failed');
    if(e.responseCode === 535 || /Username and Password not accepted|BadCredentials|Invalid login/i.test(e.message || ''))
      throw fail('GMAIL_AUTH');
    if(e.responseCode === 550 || /Daily user sending (limit|quota) exceeded/i.test(e.message || ''))
      throw fail('GMAIL_LIMIT');
    throw fail('MAIL_FAILED');
  }
}

async function sendViaResend(to, {subject, html, text}){
  const r = await fetch('https://api.resend.com/emails', {
    method: 'POST',
    headers: { Authorization: `Bearer ${process.env.RESEND_API_KEY}`, 'Content-Type': 'application/json' },
    body: JSON.stringify({ from: process.env.MAIL_FROM, to: [to], subject, html, text })
  });
  if(r.ok) return;
  const body = await r.text().catch(() => '');
  console.error('resend failed', r.status);

  // 도메인 인증 전 테스트 발신 주소(onboarding@resend.dev)는
  // Resend 계정 본인 이메일로만 보낼 수 있습니다.
  if(r.status === 403 && /only send testing emails/i.test(body)) throw fail('TEST_MODE_RECIPIENT');
  if(r.status === 401 || r.status === 403)                       throw fail('BAD_API_KEY');
  throw fail('MAIL_FAILED');
}

export function readBody(req){
  let body = req.body;
  if(typeof body === 'string'){
    try{ body = JSON.parse(body); }catch(e){ return {}; }
  }
  return body && typeof body === 'object' && !Array.isArray(body) ? body : {};
}
