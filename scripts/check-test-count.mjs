// README에 적은 JavaScript 테스트 수가 실제 `node --test` 결과와 같은지 확인합니다.
import { spawnSync } from 'node:child_process';
import { readFileSync } from 'node:fs';

const run = spawnSync(process.execPath, ['--test', '--test-reporter=tap'], { encoding: 'utf8', maxBuffer: 64 * 1024 * 1024 });
const total = Number((run.stdout.match(/^# tests (\d+)$/m) || [])[1]);
const failed = Number((run.stdout.match(/^# fail (\d+)$/m) || [])[1]);
if (!Number.isInteger(total) || run.status !== 0 || failed !== 0) {
  console.error('node --test 실행이 실패했거나 결과를 읽지 못했습니다.');
  process.exit(1);
}
const readme = readFileSync(new URL('../README.md', import.meta.url), 'utf8');
const claims = [
  ...[...readme.matchAll(/JS%20tests-(\d+)%20passed/g)].map(m => Number(m[1])),
  ...[...readme.matchAll(/JavaScript 회귀 테스트 \| \*\*(\d+)개 통과/g)].map(m => Number(m[1])),
];
const wrong = claims.filter(n => n !== total);
if (!claims.length || wrong.length) {
  console.error(`README 테스트 수(${claims.join(', ') || '없음'})가 실제 ${total}개와 다릅니다.`);
  process.exit(1);
}
console.log(`README 테스트 수 ${total}개가 실제 결과와 일치합니다.`);
