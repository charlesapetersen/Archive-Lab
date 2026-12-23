// Server tests (Code.gs + Setup.gs) on the beta form's in-memory Drive mock.
// Run: node ops/degradation-sheet/test/run-tests.mjs
import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import vm from 'node:vm';
import assert from 'node:assert/strict';

const here = dirname(fileURLToPath(import.meta.url));
const { install } = createRequire(import.meta.url)('../../beta-intake/test/gas-mock.js');

const ctx = vm.createContext({ Buffer, console });
const mock = install(ctx);
ctx.DriveApp.getFoldersByName = (n) => mock.myDrive.getFoldersByName(n);
for (const f of ['Code.gs', 'Setup.gs']) vm.runInContext(readFileSync(join(here, '..', f), 'utf8'), ctx, { filename: f });
const plain = (v) => JSON.parse(JSON.stringify(v));

assert.throws(() => ctx.setup(), /Upload the folder/);
const folder = mock.myDrive.createFolder('ArchiveDegradationPack');
const pack = { pages: [{ code: 'p01', file: 'p01.jpg' }, { code: 'p02', file: 'p02.jpg' }] };
folder.createFile('pack.json', JSON.stringify(pack), 'application/json');
folder.createFile('p01.jpg', 'one', 'image/jpeg');
assert.throws(() => ctx.setup(), /p02.jpg is missing/);
folder.createFile('p02.jpg', 'two', 'image/jpeg');
ctx.setup();
ctx.setup();
const raters = JSON.parse(mock.store.RATERS);
const [one, two] = Object.keys(raters);
assert.equal(Object.keys(raters).length, 2, 'running setup again adds no links');

for (const p of [{}, { t: 'wrong' }, { t: '__proto__' }]) {
  assert.match(ctx.doGet({ parameter: p }).getContent(), /not working/);
}
assert.equal(ctx.doGet({ parameter: { t: one } })._vars.token, one);
assert.throws(() => ctx.getState('wrong'), /not working/);
assert.throws(() => ctx.getImage('wrong', 'p01'), /not working/);
assert.throws(() => ctx.saveRatings('wrong', {}, 0), /not working/);
assert.throws(() => ctx.getImage(one, 'pack.json'), /No such page/);
assert.equal(ctx.getImage(one, 'p01'), 'data:image/jpeg;base64,' + Buffer.from('one').toString('base64'));
assert.deepEqual(plain(ctx.getState(one).pages), ['p01', 'p02']);

const saved = ctx.saveRatings(one, { p01: { value: '5to25', note: 'stain' }, p02: { value: 'bogus' }, p99: { value: 'over25' } }, 0);
assert.equal(saved.rev, 1);
assert.deepEqual(plain(ctx.getState(one).doc.ratings), { p01: { value: '5to25', note: 'stain' } });
assert.deepEqual(plain(ctx.getState(two).doc.ratings), {}, 'a rater sees only their own answers');
assert.equal(ctx.saveRatings(one, {}, 0).conflict, true);
assert.equal(ctx.getState(one).doc.ratings.p01.value, '5to25', 'a stale save changes nothing');
assert.equal(ctx.saveRatings(one, { p02: { value: 'under5' } }, 0, true).rev, 2);

const pull = (t) => JSON.parse(ctx.doGet({ parameter: { pull: t } }).getContent());
assert.deepEqual(pull('wrong'), { ok: false });
assert.deepEqual(pull(one), { ok: false }, 'a rater link cannot pull');
const all = pull(mock.store.PULL_TOKEN);
assert.deepEqual(all.raters.map((r) => r.rater), ['Rater 1', 'Rater 2']);
assert.equal(all.raters[0].ratings.p02.value, 'under5');

mock.session.active = 'someone@else.example';
assert.throws(() => ctx.setup(), /Only the owner/);
console.log('ALL PASSED');
