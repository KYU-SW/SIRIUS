import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtemp, mkdir, cp, rm, writeFile, copyFile, readFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import http from 'node:http';
import net from 'node:net';
import { once } from 'node:events';
import { spawn } from 'node:child_process';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { sealTicket, emailHash, legacyEmailHash, emailHashes, tooMany, clientIp, resetRateLimits } from '../api/_lib.js';
import verifyCode from '../api/verify-code.js';
import register from '../api/register.js';

const SECRET = 'test-only-secret-at-least-32-characters-long';

async function withAuthEnv(run, extra = {}){
  const keys = ['ENABLE_EMAIL_AUTH', 'AUTH_SECRET', 'TRUST_PROXY', 'VERCEL'];
  const before = Object.fromEntries(keys.map(k => [k, process.env[k]]));
  Object.assign(process.env, { ENABLE_EMAIL_AUTH: 'true', AUTH_SECRET: SECRET }, extra);
  for(const k of ['TRUST_PROXY', 'VERCEL']) if(!(k in extra)) delete process.env[k];
  resetRateLimits();
  try { await run(); }
  finally {
    for(const k of keys){ if(before[k] === undefined) delete process.env[k]; else process.env[k] = before[k]; }
    resetRateLimits();
  }
}
const fakeReq = (body, ip = '127.0.0.1', headers = {}) => ({ method: 'POST', body, headers, socket: { remoteAddress: ip } });
async function call(handler, req){
  const out = { code: 200, body: null };
  const res = { status(c){ out.code = c; return this; }, json(b){ out.body = b; } };
  await handler(req, res);
  return out;
}
const codeTicket = (email, code, purpose = 'login') =>
  sealTicket({ k: 'code', p: purpose, e: emailHash(email), c: code, x: Date.now() + 600000 });

test('호출 제한 주소: 프록시를 명시하지 않으면 X-Forwarded-For 를 믿지 않는다', async () => {
  await withAuthEnv(async () => {
    const req = { headers: { 'x-forwarded-for': '203.0.113.7' }, socket: { remoteAddress: '127.0.0.1' } };
    assert.equal(clientIp(req), '127.0.0.1');
    process.env.TRUST_PROXY = 'true';
    assert.equal(clientIp(req), '203.0.113.7');
  });
});

test('X-Forwarded-For 를 바꿔 보내도 인증번호 확인 호출 제한을 피할 수 없다', async () => {
  await withAuthEnv(async () => {
    const codes = [];
    for(let i = 0; i < 16; i++){
      const r = await call(verifyCode, fakeReq({}, '127.0.0.1', { 'x-forwarded-for': `198.51.100.${i}` }));
      codes.push(r.code);
    }
    assert.equal(codes.at(-1), 429);
    assert.equal(codes.filter(c => c === 429).length, 1);
  });
});

test('티켓 하나로는 다섯 번까지만 맞혀 볼 수 있다 (주소를 바꿔도 함께 센다)', async () => {
  await withAuthEnv(async () => {
    const token = codeTicket('a@example.com', 'ABCDEF');
    for(let i = 0; i < 5; i++){
      const r = await call(verifyCode, fakeReq({ purpose: 'login', email: 'a@example.com', code: 'ZZZZZZ', token }, `10.0.0.${i}`));
      assert.equal(r.body.ok, false);
      assert.equal(r.code, 200);
    }
    const blocked = await call(verifyCode, fakeReq({ purpose: 'login', email: 'a@example.com', code: 'ABCDEF', token }, '10.0.0.99'));
    assert.equal(blocked.code, 429);
    assert.equal(blocked.body.ok, false);
    // 새로 받은 티켓은 따로 셉니다
    const fresh = codeTicket('a@example.com', 'ABCDEF');
    const ok = await call(verifyCode, fakeReq({ purpose: 'login', email: 'a@example.com', code: 'ABCDEF', token: fresh }, '10.0.1.1'));
    assert.deepEqual(ok.body, { ok: true });
  });
});

test('티켓 종류를 섞어 쓸 수 없다: 가입 티켓은 인증번호 확인에, 인증번호 티켓은 가입에 쓰이지 않는다', async () => {
  await withAuthEnv(async () => {
    const mail = 'b@example.com';
    const regToken = sealTicket({ k: 'reg', e: emailHash(mail), x: Date.now() + 600000 });
    const asCode = await call(verifyCode, fakeReq({ purpose: 'login', email: mail, code: 'ABCDEF', token: regToken }));
    assert.equal(asCode.body.ok, false);
    const noKind = sealTicket({ p: 'login', e: emailHash(mail), c: 'ABCDEF', x: Date.now() + 600000 });
    assert.equal((await call(verifyCode, fakeReq({ purpose: 'login', email: mail, code: 'ABCDEF', token: noKind }))).body.ok, false);
    const asReg = await call(register, fakeReq({ id: 'tester1', regToken: codeTicket(mail, 'ABCDEF', 'signup') }));
    assert.equal(asReg.code, 400);
  });
});

test('이메일 지문은 서버 비밀키로 HMAC 해서, 키 없이는 같은 값을 만들 수 없다', async () => {
  await withAuthEnv(async () => {
    const a = emailHash(' Some@Example.com ');
    assert.equal(a, emailHash('some@example.com'));
    assert.match(a, /^[0-9a-f]{32}$/);
    assert.notEqual(a, legacyEmailHash('some@example.com'));
    assert.deepEqual(emailHashes('some@example.com'), [a, legacyEmailHash('some@example.com')]);
    process.env.AUTH_SECRET = 'another-secret-that-is-also-long-enough-123';
    assert.notEqual(emailHash('some@example.com'), a);
  });
});

test('호출 제한 기록은 키를 대량으로 만들어도 지워지지 않는다', () => {
  resetRateLimits();
  try {
    const t0 = 1_000_000;
    for(let i = 0; i < 5; i++) tooMany('victim', 5, 60000, t0);
    assert.equal(tooMany('victim', 5, 60000, t0), true);
    for(let i = 0; i < 6000; i++) tooMany('flood:' + i, 5, 60000, t0);
    // 피해자 기록은 그대로 남아 계속 제한됩니다
    assert.equal(tooMany('victim', 5, 60000, t0 + 1), true);
    // 표가 가득 차 있는 동안 새 키는 안전하게 "제한됨"
    assert.equal(tooMany('newcomer', 5, 60000, t0 + 2), true);
    // 기간이 지나면 정리되고 다시 받아 줍니다
    assert.equal(tooMany('newcomer', 5, 60000, t0 + 120000), false);
  } finally { resetRateLimits(); }
});

test('등록부: 예전 지문으로 가입된 이메일도 중복으로 막고, 새로 저장할 때는 새 지문만 쓴다', async () => {
  const work = await mkdtemp(path.join(tmpdir(), 'sirius-registry-sec-'));
  try {
    await mkdir(path.join(work, 'api'));
    await mkdir(path.join(work, 'data'));
    await writeFile(path.join(work, 'package.json'), '{"type":"module"}');
    const mod = path.join(work, 'api', '_store.js');
    await copyFile(new URL('../api/_store.js', import.meta.url), mod);
    const store = await import(pathToFileURL(mod).href);
    const file = path.join(work, 'data', 'registry.json');
    await writeFile(file, JSON.stringify({ users: [{ id: 'OldUser', emailHash: 'legacy-hash' }] }));
    assert.equal(store.emailTaken(['new-hash', 'legacy-hash']), true);
    assert.equal(store.reserve('Another', ['new-hash', 'legacy-hash']).reason, 'EMAIL_TAKEN');
    assert.deepEqual(store.reserve('Fresh', ['fresh-new', 'fresh-legacy']), { ok: true });
    const saved = JSON.parse(await readFile(file, 'utf8')).users.at(-1);
    assert.equal(saved.emailHash, 'fresh-new');
    assert.equal(JSON.stringify(saved).includes('fresh-legacy'), false);
  } finally { await rm(work, { recursive: true, force: true }); }
});

/* ── 실제 서버를 띄워서 확인 ─────────────────────────────── */
async function freePort(){
  const s = net.createServer(); s.listen(0, '127.0.0.1'); await once(s, 'listening');
  const p = s.address().port; await new Promise(r => s.close(r)); return p;
}
async function startServer(env){
  const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
  const dir = await mkdtemp(path.join(tmpdir(), 'sirius-sec-'));
  for(const f of ['server.js', 'package.json', 'index.html', 'css', 'js', 'api']) await cp(path.join(root, f), path.join(dir, f), { recursive: true });
  await writeFile(path.join(dir, '.env.local'), `GMAIL_USER=\nGMAIL_APP_PASSWORD=\nRESEND_API_KEY=\nAUTH_SECRET=${SECRET}\n`);
  const port = await freePort();
  const child = spawn(process.execPath, ['server.js'], {
    cwd: dir, stdio: ['ignore', 'pipe', 'pipe'],
    env: { ...process.env, PORT: String(port), NO_OPEN: '1', GMAIL_USER: '', GMAIL_APP_PASSWORD: '', RESEND_API_KEY: '', ENABLE_EMAIL_AUTH: '', ...env }
  });
  let logs = ''; child.stdout.on('data', d => { logs += d; }); child.stderr.on('data', d => { logs += d; });
  const base = `http://127.0.0.1:${port}`;
  for(let i = 0; i < 100; i++){
    try { if((await fetch(base + '/api/health')).ok) break; } catch {}
    await new Promise(r => setTimeout(r, 50));
  }
  const stop = async () => {
    if(child.exitCode === null){ const e = once(child, 'exit'); child.kill(); await e; }
    await rm(dir, { recursive: true, force: true });
  };
  return { base, stop, logs: () => logs };
}

test('서버: 추가 보안 헤더와 API 요청 형식(POST·JSON) 강제', async () => {
  const s = await startServer({ ENABLE_EMAIL_AUTH: 'true' });
  try {
    const page = await fetch(s.base);
    assert.equal(page.status, 200, s.logs());
    assert.equal(page.headers.get('Cross-Origin-Opener-Policy'), 'same-origin');
    assert.equal(page.headers.get('Cross-Origin-Resource-Policy'), 'same-origin');
    assert.equal(page.headers.get('X-Permitted-Cross-Domain-Policies'), 'none');
    const pp = page.headers.get('Permissions-Policy');
    for(const f of ['camera=()', 'microphone=()', 'geolocation=()', 'payment=()', 'fullscreen=(self)']) assert.ok(pp.includes(f), f);
    assert.equal((await fetch(s.base + '/api/check-id')).status, 405);
    assert.equal((await fetch(s.base + '/api/check-id', { method: 'POST', headers: { 'Content-Type': 'text/plain' }, body: '{"id":"abcd"}' })).status, 415);
    const form = await fetch(s.base + '/api/check-id', { method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded' }, body: 'id=abcd' });
    assert.equal(form.status, 415);
    const ok = await fetch(s.base + '/api/check-id', { method: 'POST', headers: { 'Content-Type': 'application/json; charset=utf-8' }, body: '{"id":"abcd"}' });
    assert.equal(ok.status, 200);
    assert.equal(typeof (await ok.json()).available, 'boolean');
  } finally { await s.stop(); }
});

test('서버: 분석 서버의 잘리거나 JSON이 아닌 응답은 화면으로 넘기지 않는다', async () => {
  let reply = 'not json';
  const ml = http.createServer((req, res) => { req.resume(); req.on('end', () => { res.writeHead(200, { 'Content-Type': 'application/json' }); res.end(reply); }); });
  ml.listen(0, '127.0.0.1'); await once(ml, 'listening');
  const s = await startServer({ ML_PORT: String(ml.address().port) });
  try {
    const post = () => fetch(s.base + '/api/analyze', { method: 'POST', headers: { 'Content-Type': 'image/png' }, body: 'x' });
    assert.equal((await post()).status, 502);
    reply = '[1,2,3]';
    assert.equal((await post()).status, 502);
    reply = JSON.stringify({ pad: 'x'.repeat(1024 * 1024 + 10) });
    assert.equal((await post()).status, 502);
    reply = JSON.stringify({ probs: [1, 0, 0, 0], regions: [], model: 'fake' });
    const good = await post();
    assert.equal(good.status, 200);
    assert.equal((await good.json()).model, 'fake');
  } finally { await s.stop(); await new Promise(r => ml.close(r)); }
});
