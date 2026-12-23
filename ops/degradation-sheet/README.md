# Page-damage rating sheet

A private Google Apps Script web app in which two people independently rate 60 sample pages
(3 from each of 20 candidate sources) for damaged lettering: under 5%, 5 to 25%, over 25%, or not
sure. It feeds the Degraded & Microfilm category of ArchiveOCR-Index
([plan](../../execution-plans/archiveocr-index-v1-plan.md) §3.3). Raters see shuffled page codes, no
source names, and only their own answers.

## Owner setup (about 10 minutes)

1. In a browser signed in as **petersec@gmail.com**, upload the folder
   `~/Models/archive-suite/bench-corpus/degradation-sheet/pack/ArchiveDegradationPack` to **My Drive**
   (drag the whole folder in) and leave it unshared.
2. At <https://script.google.com> choose **New project**, name it *Page damage rating*. In **Project
   Settings** tick **Show "appsscript.json"**. Paste in this folder's `appsscript.json` and `Code.gs`, add a
   script file `Setup` with `Setup.gs`, and an HTML file `Sheet` with `Sheet.html`. Save.
3. **Deploy ▸ New deployment ▸ Web app**, *Execute as: Me*, *Who has access: Anyone*. Copy the address
   ending in `/exec` into `WEB_APP_URL` in `Setup.gs` and save.
4. Run `setup` and authorise it. The log prints one link per rater and one link for the Mac.
5. Send each rater only their own link. Store the Mac link:
   `security add-generic-password -U -s ArchiveSuite.DegradationSheet -a pull -T /usr/bin/security -w 'PASTE-LINK'`

When both have finished, tick `W52.bench-index-degradation-ratings-done`, then archive the deployment
(**Deploy ▸ Manage deployments ▸ Archive**).

## For sessions

- `build_pack.py` rebuilds the pack and `segbench-results/archiveocr-index/degradation-sheet-key.json`
  (page code to source cluster and page). Images are private and never committed.
- `pull-ratings.py` writes every rater's answers for `W52.bench-index-degradation-fold`. A page counts as
  damaged for a rater when the answer is `5to25` or `over25`; `unsure` and unrated count as no answer, so
  the third rater settles them like a disagreement (add the name to `RATER_NAMES`, run `setup` again).
- Tests: `node ops/degradation-sheet/test/run-tests.mjs` (server on mock Drive) and
  `node ops/degradation-sheet/test/sheet-test.mjs [screenshot.png]` (the real page in headless Chrome).
  Only a live deployment tests Google's own services.
