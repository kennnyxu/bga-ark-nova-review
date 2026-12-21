import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const repoRoot = path.resolve(__dirname, '..');

/* 1. Verify built install.html exists and both bookmarklet javascript: URIs decode & compile as single lines */
const installHtml = fs.readFileSync(path.join(repoRoot, 'bookmarklets', 'install.html'), 'utf8');
const matches = [...installHtml.matchAll(/href="(javascript:[^"]+)"/g)];
assert.equal(matches.length, 2, `Expected 2 bookmarklet javascript: URIs in install.html, got ${matches.length}`);

for (const [idx, m] of matches.entries()) {
  const encoded = m[1].slice('javascript:'.length);
  const decoded = decodeURIComponent(encoded);
  assert.ok(!/[\r\n]/.test(decoded), `Bookmarklet #${idx + 1} contains newline characters`);
  new Function(decoded);
}
console.log('[PASS] 1. Both compiled single-line bookmarklet URIs decode and parse cleanly');

/* 2. Extract classifyRow logic from archive_losses.js and test /gamestats + /player formats */
const archiveSrc = fs.readFileSync(path.join(repoRoot, 'bookmarklets', 'src', 'archive_losses.js'), 'utf8');
const fnEscape = archiveSrc.match(/function escapeRegExp[\s\S]*?\n  \}/)?.[0];
const fnClassify = archiveSrc.match(/function classifyRow[\s\S]*?\n  \}/)?.[0];
assert.ok(fnEscape && fnClassify, 'Could not extract classifyRow from archive_losses.js');
const classifyRow = new Function(`${fnEscape}\n${fnClassify}\nreturn classifyRow;`)();

const player = 'demo-player42';
const cases = [
  /* /player activity feed formats */
  ['Ark Nova: 1st - xie13 - 119 2nd - demo-player42 - 45', true, '2'],
  ['Ark Nova: 1st - demo-player42 - 125 2nd - 1528545930 - 98', false, '1'],
  ['Ark Nova: 1st - Fantasy Peach - 126 2nd - demo-player42 - 110', true, '2'],
  ['Ark Nova: Loser - demo-player42 - -4 2 days ago', true, 'Solo负'],
  ['Ark Nova: Winner - demo-player42 - 17 2 days ago', false, 'Solo胜'],
  /* /gamestats table-row formats (whitespace/tab flattened) */
  ['Ark Nova #964384434 1st ChampUser 150 2nd demo-player42 111 -12 ELO', true, '2'],
  ['Ark Nova #964384435 1st demo-player42 132 2nd OtherUser 98 +15 ELO', false, '1'],
  ['Ark Nova #964384436 demo-player42 (3rd) ChampUser (1st)', true, '3'],
  ['Ark Nova #964384437 1st demo-player42 -12', true, 'Solo负'],
  ['Ark Nova #964384438 1st demo-player42 17', false, '1'],
];

for (const [row, expLoss, hint] of cases) {
  const res = classifyRow(row, player);
  assert.equal(res.isLoss, expLoss, `Wrong isLoss for "${row}": got ${JSON.stringify(res)}`);
  assert.ok(res.reason.includes(hint), `Expected reason "${res.reason}" to include "${hint}" for "${row}"`);
}
console.log(`[PASS] 2. Dual-layout classifyRow passed all ${cases.length} /gamestats & /player cases`);

/* 3. Extract pickClosestBelow helper and verify spatial anchor selection */
const fnPick = archiveSrc.match(/function pickClosestBelow[\s\S]*?\n  \}/)?.[0];
assert.ok(fnPick, 'Could not extract pickClosestBelow from archive_losses.js');
const pickClosestBelow = new Function(`${fnPick}\nreturn pickClosestBelow;`)();

const makeEl = (id, top) => ({ id, getBoundingClientRect: () => ({ top, bottom: top + 20, width: 100, height: 20 }) });
const lastGameRect = { bottom: 600 };
const candidates = [
  makeEl('top_unrelated_seemore', 120),
  makeEl('real_table_seemore', 640),
  makeEl('footer_seemore', 1100),
];
const picked = pickClosestBelow(candidates, lastGameRect, -80);
assert.equal(picked.id, 'real_table_seemore', `Expected real_table_seemore, got ${picked?.id}`);
console.log('[PASS] 3. Spatial anchor pickClosestBelow selected real_table_seemore and ignored unrelated top/footer buttons');

/* 4. Verify pickClosestBelow returns null at bottom (never falls back to buttons above or >600px away) */
const onlyFarOrAbove = [
  makeEl('above_button', 120),
  makeEl('far_footer_button', 1500),
];
const nonePicked = pickClosestBelow(onlyFarOrAbove, lastGameRect, -80);
assert.equal(nonePicked, null, `Expected null when no button is within [-80, 600], got ${nonePicked?.id}`);
console.log('[PASS] 4. pickClosestBelow returned null at bottom instead of clicking unrelated buttons');

/* 5. Verify findExistingHitOnPage incremental stop helper */
const fnHit = archiveSrc.match(/function findExistingHitOnPage[\s\S]*?\n  \}/)?.[0];
assert.ok(fnHit, 'Could not extract findExistingHitOnPage from archive_losses.js');
const findExistingHitOnPage = new Function(`${fnHit}\nreturn findExistingHitOnPage;`)();
const sampleItems = [{ tid: '9001' }, { tid: '9002' }, { tid: '9003' }];
assert.equal(findExistingHitOnPage(sampleItems, new Set(['9002', '8888'])), '9002');
assert.equal(findExistingHitOnPage(sampleItems, new Set(['7777'])), null);
assert.equal(findExistingHitOnPage(sampleItems, new Set()), null);
console.log('[PASS] 5. findExistingHitOnPage detects existing local table IDs accurately');

/* 6. Verify isCompleteLogText rejects 870B empty shells and accepts real complete logs */
const fnComplete = archiveSrc.match(/function isCompleteLogText[\s\S]*?\n  \}/)?.[0];
assert.ok(fnComplete, 'Could not extract isCompleteLogText from archive_losses.js');
const isCompleteLogText = new Function(`${fnComplete}\nreturn isCompleteLogText;`)();
const emptyShell = 'Replay Ark Nova #964384434\nChoose your point of view:\nGame log\nThinking time evolution\nDisplay thinking time in logs';
const realLog = 'Replay Ark Nova #964384434\nGame log\nMove 1 : 10:00:00 AM\nDemo plays Science Institute\nEnd of game\n';
assert.equal(isCompleteLogText(emptyShell, ''), false, 'Must reject static empty shell without Move lines');
assert.equal(isCompleteLogText(realLog, realLog), false, 'Must reject duplicate prevText');
assert.equal(isCompleteLogText(realLog, ''), true, 'Must accept complete log with Move and End of game');
console.log('[PASS] 6. isCompleteLogText rejects empty shells and accepts real completed logs');

/* 7. Verify evaluatePaginationStep 4-layer stop protection */
const fnEvalStep = archiveSrc.match(/function evaluatePaginationStep[\s\S]*?\n  \}/)?.[0];
assert.ok(fnEvalStep, 'Could not extract evaluatePaginationStep from archive_losses.js');
const evaluatePaginationStep = new Function(`${fnEvalStep}\nreturn evaluatePaginationStep;`)();
assert.deepEqual(evaluatePaginationStep(43, 43, 43, 43, 0, true, true), { action: 'stop_bottom', noArkStreak: 0 });
assert.deepEqual(evaluatePaginationStep(40, 43, 40, 43, 0, true, false), { action: 'stop_last_partial', noArkStreak: 0 });
assert.deepEqual(evaluatePaginationStep(10, 20, 10, 20, 0, true, false), { action: 'continue', noArkStreak: 0 });
assert.deepEqual(evaluatePaginationStep(20, 20, 5, 5, 0, false, false), { action: 'stop_bottom', noArkStreak: 0 });
assert.deepEqual(evaluatePaginationStep(20, 30, 5, 8, 3, true, false), { action: 'continue', noArkStreak: 0 });
let streak = 0;
for (let i = 1; i <= 4; i++) {
  const step = evaluatePaginationStep(20, 30, 5, 5, streak, true, false);
  assert.equal(step.action, 'continue');
  streak = step.noArkStreak;
  assert.equal(streak, i);
}
assert.deepEqual(evaluatePaginationStep(20, 30, 5, 5, streak, true, false), { action: 'stop_no_arknova', noArkStreak: 5 });
console.log('[PASS] 7. evaluatePaginationStep handles No more results toast, partial last page, bottom, and 5 non-Ark-Nova pages');

/* 8. Verify structured /gamestats .simple-score-entry classifier */
const fnScoreEntries = archiveSrc.match(/function classifyScoreEntries[\s\S]*?\n  \}/)?.[0];
assert.ok(fnScoreEntries, 'Could not extract classifyScoreEntries from archive_losses.js');
const classifyScoreEntries = new Function(`${fnScoreEntries}\nreturn classifyScoreEntries;`)();
assert.deepEqual(
  classifyScoreEntries([{ rank: '1st', name: 'xie13', score: '119' }, { rank: '2nd', name: 'demo', score: '45' }], 'demo'),
  { isLoss: true, reason: '第2名 (45分)' }
);
assert.deepEqual(
  classifyScoreEntries([{ rank: '1st', name: 'demo', score: '125' }, { rank: '2nd', name: 'other', score: '108' }], 'demo'),
  { isLoss: false, reason: '第1名 (125分)' }
);
assert.deepEqual(
  classifyScoreEntries([{ rank: 'Loser', name: 'demo', score: '-4' }], 'demo'),
  { isLoss: true, reason: 'Solo负 (-4分)' }
);
assert.deepEqual(
  classifyScoreEntries([{ rank: '1st', name: 'demo', score: '-12' }], 'demo'),
  { isLoss: true, reason: 'Solo负 (-12分)' }
);
assert.deepEqual(
  classifyScoreEntries([{ rank: 'Winner', name: 'demo', score: '17' }], 'demo'),
  { isLoss: false, reason: 'Solo胜 (17分)' }
);
console.log('[PASS] 8. classifyScoreEntries passed all 5 real /gamestats DOM cases');
