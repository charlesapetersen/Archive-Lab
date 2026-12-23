// Drives the real Sheet.html with the real Code.gs on mock Drive in headless Chrome (nothing is drawn on
// screen). Run: node ops/degradation-sheet/test/sheet-test.mjs [screenshot.png [image.jpg]]
import { readFileSync, writeFileSync, mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { spawnSync } from 'node:child_process';

const here = dirname(fileURLToPath(import.meta.url));
const read = (p) => readFileSync(join(here, p), 'utf8');
const CHROME = process.env.CHROME_BIN || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const TOKEN = 'a'.repeat(64);
const [shot, sample] = process.argv.slice(2);
const svg = '<svg xmlns="http://www.w3.org/2000/svg" width="600" height="800"><rect width="600" height="800" fill="white"/></svg>';
const image = sample ? 'data:image/jpeg;base64,' + readFileSync(sample).toString('base64')
  : 'data:image/svg+xml;base64,' + Buffer.from(svg).toString('base64');

const bridge = `
<script>${read('../../beta-intake/test/gas-mock.js')}</script>
<script>var MOCK = installGasMock(window); localStorage.clear();</script>
<script>${read('../Code.gs')}</script>
<script>
  MOCK.store.RATERS = JSON.stringify({ ${JSON.stringify(TOKEN)}: { name: 'Rater 1', key: 'rater-1' } });
  MOCK.store.PAGES = JSON.stringify({ p01: 'x', p02: 'y' });
  MOCK.store.RESULTS_FOLDER_ID = DriveApp.createFolder('ratings').getId();
  window.getImage = function () { return ${JSON.stringify(image)}; };
  window.google = { script: { run: (function make(ok, fail) {
    return new Proxy({}, { get: function (_, name) {
      if (name === 'withSuccessHandler') return function (f) { return make(f, fail); };
      if (name === 'withFailureHandler') return function (f) { return make(ok, f); };
      return function () {
        var args = JSON.parse(JSON.stringify(Array.prototype.slice.call(arguments)));
        setTimeout(function () {
          var r;
          try { if (window.OFFLINE) throw new Error('offline'); r = window[name].apply(null, args); }
          catch (e) { return fail(e); }
          ok(JSON.parse(JSON.stringify(r)));
        }, 30);
      };
    } });
  })() } };
</script>`;

const test = `
<pre id="result">pending</pre>
<script>
(async function () {
  var lines = [], failed = 0;
  var wait = function (ms) { return new Promise(function (r) { setTimeout(r, ms); }); };
  var check = function (name, cond) { lines.push((cond ? 'ok   ' : 'FAIL ') + name); if (!cond) failed++; };
  var $ = function (id) { return document.getElementById(id); };
  var server = function () { return getState(${JSON.stringify(TOKEN)}).doc; };
  var click = function (v) { document.querySelector('[data-v="' + v + '"]').click(); };
  var note = function (t) { $('note').value = t; $('note').dispatchEvent(new Event('input')); };
  try {
    await wait(600);
    check('first page shows', /^Page 1 of 2 · 2 left/.test($('progress').textContent) && $('page').naturalWidth > 0);
    click('5to25'); await wait(200);
    check('a rating saves at once', server().ratings.p01.value === '5to25');
    check('status says saved', /^Saved to cloud at /.test($('status').textContent));
    note('5 25 ink'); await wait(300);
    check('a note waits for a pause', server().ratings.p01.note === '');
    await wait(1200);
    check('the note saves and leaves the rating', server().ratings.p01.note === '5 25 ink' && server().ratings.p01.value === '5to25');
    $('next').click(); await wait(400);
    check('next page is blank', $('note').value === '' && !document.querySelector('#choices .on'));
    window.OFFLINE = true; click('over25'); await wait(200);
    check('a failed save warns', /NOT saved/.test($('status').textContent) && !$('retry').hidden);
    window.OFFLINE = false; $('retry').click(); await wait(200);
    check('retry saves it', server().ratings.p02.value === 'over25' && /all pages rated/.test($('progress').textContent));
    saveRatings(${JSON.stringify(TOKEN)}, { p01: { value: 'under5' } }, server().rev);
    window.confirm = function () { return false; };
    click('unsure'); await wait(300);
    check('a conflict can take the saved copy', server().ratings.p01.value === 'under5' && !server().ratings.p02 && !document.querySelector('#choices .on'));
    saveRatings(${JSON.stringify(TOKEN)}, {}, server().rev);
    window.confirm = function () { return true; };
    click('unsure'); await wait(300);
    check('a conflict can keep this screen', server().ratings.p02.value === 'unsure' && server().ratings.p01.value === 'under5');
    var width = $('page').offsetWidth; $('close').click();
    check('close-up enlarges the page', $('page').offsetWidth > width);
    $('whole').click();
  } catch (e) { check('exception ' + e, false); }
  $('result').textContent = lines.join('\\n') + '\\n' + (failed ? failed + ' FAILED' : 'ALL PASSED');
})();
</script>`;

const page = bridge + read('../Sheet.html').replace('<?!= JSON.stringify(token) ?>', JSON.stringify(TOKEN));
const tmp = mkdtempSync(join(tmpdir(), 'degradation-sheet-'));
const chrome = (html, extra) => {
  writeFileSync(join(tmp, 'page.html'), html);
  return spawnSync(CHROME, ['--headless=new', '--disable-gpu', '--no-first-run', '--no-default-browser-check',
    `--user-data-dir=${join(tmp, 'profile')}`, '--window-size=1200,1300', '--virtual-time-budget=20000',
    ...extra, 'file://' + join(tmp, 'page.html')], { encoding: 'utf8', timeout: 90000 });
};
const meta = '<!doctype html><meta charset="utf-8">';
const dom = chrome(meta + page + test, ['--dump-dom']).stdout || '';
const result = (/<pre id="result">([\s\S]*?)<\/pre>/.exec(dom) || [, 'no result'])[1];
console.log(result);
if (shot) chrome(meta + page, ['--screenshot=' + shot]);
rmSync(tmp, { recursive: true, force: true });
process.exit(/ALL PASSED$/.test(result.trim()) ? 0 : 1);
