/** Owner-only setup. Choose a function in the Apps Script toolbar and press Run. */

/** One name per rater. Add a third here later only if asked, to settle disagreements. */
var RATER_NAMES = ['Rater 1', 'Rater 2'];

/** Paste the address from Deploy ▸ Manage deployments (ends in /exec), then save. */
var WEB_APP_URL = '';

var PACK_FOLDER_NAME = 'ArchiveDegradationPack';

function requireOwner_() {
  if (Session.getActiveUser().getEmail() !== Session.getEffectiveUser().getEmail()) {
    throw new Error('Only the owner can run this.');
  }
}

function newToken_() {
  return (Utilities.getUuid() + Utilities.getUuid()).replace(/-/g, '');
}

/** Finds the uploaded pack folder, records its pages and creates the private links. Safe to run again. */
function setup() {
  requireOwner_();
  var folders = DriveApp.getFoldersByName(PACK_FOLDER_NAME);
  if (!folders.hasNext()) throw new Error('Upload the folder ' + PACK_FOLDER_NAME + ' to My Drive first.');
  var folder = folders.next();
  if (folders.hasNext()) throw new Error('There are two folders called ' + PACK_FOLDER_NAME + '. Remove one.');
  var files = folder.getFiles(), byName = {};
  while (files.hasNext()) { var f = files.next(); byName[f.getName()] = f; }
  if (!byName['pack.json']) throw new Error('pack.json is missing from the folder.');
  var pages = {};
  JSON.parse(byName['pack.json'].getBlob().getDataAsString()).pages.forEach(function (p) {
    if (!byName[p.file]) throw new Error('Not all pages have uploaded yet: ' + p.file + ' is missing.');
    pages[p.code] = byName[p.file].getId();
  });
  var props = props_();
  props.setProperty('PAGES', JSON.stringify(pages));
  if (!props.getProperty('RESULTS_FOLDER_ID')) {
    props.setProperty('RESULTS_FOLDER_ID', folder.createFolder('ratings').getId());
  }
  if (!props.getProperty('PULL_TOKEN')) props.setProperty('PULL_TOKEN', newToken_());
  var raters = json_('RATERS');
  var url = WEB_APP_URL || ScriptApp.getService().getUrl();
  RATER_NAMES.forEach(function (name) {
    var token = Object.keys(raters).filter(function (t) { return raters[t].name === name; })[0];
    if (!token) {
      token = newToken_();
      raters[token] = { name: name, key: name.toLowerCase().replace(/[^a-z0-9]+/g, '-') };
    }
    Logger.log(name + ': ' + url + '?t=' + token);
  });
  props.setProperty('RATERS', JSON.stringify(raters));
  Logger.log('Pages ready: ' + Object.keys(pages).length + '. Keep the Drive folder private.');
  Logger.log('For the Mac (see README): ' + url + '?pull=' + props.getProperty('PULL_TOKEN'));
}
