/**
 * Page-damage rating sheet (W52.bench-index-degradation-sheet-prep).
 *
 * A private web app that runs as the owner. Each rater opens `<web app URL>?t=<token>` and sees only
 * their own ratings; any other request sees no pages. Sessions read all ratings through
 * `<web app URL>?pull=<pull token>`. Owner setup is in Setup.gs.
 */

var RATING_VALUES = ['under5', '5to25', 'over25', 'unsure'];
var MAX_NOTE_CHARS = 2000;

function props_() { return PropertiesService.getScriptProperties(); }
function json_(name) { return JSON.parse(props_().getProperty(name) || '{}'); }

function raterFor_(token) {
  var all = json_('RATERS');
  var t = String(token || '');
  return Object.prototype.hasOwnProperty.call(all, t) ? all[t] : null;
}

function requireRater_(token) {
  var rater = raterFor_(token);
  if (!rater) throw new Error('This link is not working.');
  return rater;
}

function doGet(e) {
  var p = (e && e.parameter) || {};
  if (p.pull !== undefined) return pull_(p.pull);
  if (!raterFor_(p.t)) {
    return HtmlService.createHtmlOutput('<!doctype html><meta charset="utf-8"><p>This link is not working. ' +
      'Please open the link exactly as it was sent to you.</p>').setTitle('Page damage rating');
  }
  var page = HtmlService.createTemplateFromFile('Sheet');
  page.token = p.t;
  return page.evaluate().setTitle('Page damage rating')
    .addMetaTag('viewport', 'width=device-width, initial-scale=1');
}

function pull_(token) {
  var want = props_().getProperty('PULL_TOKEN');
  var out = { ok: false };
  if (want && token === want) {
    var raters = json_('RATERS');
    out = { ok: true, raters: Object.keys(raters).map(function (t) { return readDoc_(raters[t]); }) };
  }
  return ContentService.createTextOutput(JSON.stringify(out)).setMimeType(ContentService.MimeType.JSON);
}

function readDoc_(rater) {
  var id = props_().getProperty('DOC_' + rater.key);
  if (id) return JSON.parse(DriveApp.getFileById(id).getBlob().getDataAsString());
  return { schema: 'archive-degradation-ratings/1', rater: rater.name, rev: 0, savedAt: '', ratings: {} };
}

function writeDoc_(rater, doc) {
  var id = props_().getProperty('DOC_' + rater.key);
  var text = JSON.stringify(doc, null, 1);
  if (id) {
    DriveApp.getFileById(id).setContent(text);
  } else {
    var folder = DriveApp.getFolderById(props_().getProperty('RESULTS_FOLDER_ID'));
    props_().setProperty('DOC_' + rater.key, folder.createFile('ratings-' + rater.key + '.json', text, 'application/json').getId());
  }
}

function getState(token) {
  var rater = requireRater_(token);
  return { pages: Object.keys(json_('PAGES')).sort(), doc: readDoc_(rater) };
}

function getImage(token, code) {
  requireRater_(token);
  var pages = json_('PAGES');
  if (!Object.prototype.hasOwnProperty.call(pages, code)) throw new Error('No such page.');
  var bytes = DriveApp.getFileById(pages[code]).getBlob().getBytes();
  return 'data:image/jpeg;base64,' + Utilities.base64Encode(bytes);
}

/** Keeps only known pages and values. */
function cleanRatings_(ratings) {
  var pages = json_('PAGES'), out = {};
  Object.keys(ratings || {}).forEach(function (code) {
    var r = ratings[code] || {};
    if (!Object.prototype.hasOwnProperty.call(pages, code)) return;
    var value = RATING_VALUES.indexOf(r.value) >= 0 ? r.value : '';
    var note = String(r.note || '').slice(0, MAX_NOTE_CHARS);
    if (value || note) out[code] = { value: value, note: note };
  });
  return out;
}

/** Refuses a save made from an older copy (another window or computer) unless `force`. */
function saveRatings(token, ratings, baseRev, force) {
  var rater = requireRater_(token);
  var lock = LockService.getScriptLock();
  lock.waitLock(20000);
  try {
    var current = readDoc_(rater);
    if (current.rev !== baseRev && !force) return { ok: false, conflict: true, server: current };
    var doc = { schema: current.schema, rater: rater.name, rev: current.rev + 1,
      savedAt: new Date().toISOString(), ratings: cleanRatings_(ratings) };
    writeDoc_(rater, doc);
    return { ok: true, rev: doc.rev, savedAt: doc.savedAt };
  } finally {
    lock.releaseLock();
  }
}
