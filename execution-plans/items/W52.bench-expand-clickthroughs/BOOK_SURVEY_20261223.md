# Survey of the owner's 13 books (23 December 2026)

Brief for `W52.bench-expand-book-survey-paleography` and `W52.bench-expand-book-survey-languages`. The owner supplied these books and
asked that each be surveyed for anything useful, "as many cover broad areas". Several could serve many open gaps, so
survey the whole book and not only the gap that first led to it.

## Files

Copies are in `~/Library/Caches/ArchiveSuiteRehearsal/clickthroughs/_inbox-20261223-books/`, with `SHA256SUMS`. The owner's
originals are in `~/Downloads`; leave those alone. The table records file checks only. Nobody has surveyed the contents.

| Item | File | What it is |
|---|---|---|
| paleography | `cavallo-maehler-greek-bookhands.pdf` | *Greek Bookhands of the Early Byzantine Period, A.D. 300–800* (1987), 175 pp. Plates 300 dpi colour. |
| paleography | `turyn-dated-greek-italy-343pp.pdf` | Turyn, *Dated Greek Manuscripts … Libraries of Italy*, 343 pp. 200 dpi, one bit per pixel, no text layer on the pages sampled. Which volume is unconfirmed. |
| paleography | `turyn-dated-greek-346pp.pdf` | Turyn, Dumbarton Oaks Studies, 346 pp. 360 dpi. Probably the Great Britain volume (1980); confirm on the title page. |
| paleography | `lowe-cla-part8-germany.pdf` | *Codices Latini Antiquiores* VIII, Germany: Altenburg–Leipzig, 146 pp. 360 dpi. |
| paleography | `millares-tratado-440pp.pdf` | Millares Carlo, *Tratado de paleografía española*, vol. 1 by its Internet Archive id, 440 pp. Study text with figures. |
| paleography | `millares-tratado-382pp.pdf` | The same, vol. 3 by its Internet Archive id, 382 pp. Transcriptions with editorial expansions in italics, seen on one page; check for facsimiles. Vol. 2 is missing. |
| languages | `hatch-dated-syriac.pdf` | Hatch, *An Album of Dated Syriac Manuscripts* (1946), 500 pp. Plates 300–600 dpi grey; some PDF pages are halves of one image. |
| languages | `yardeni-hebrew-script.pdf` | Yardeni, *The Book of Hebrew Script*, 347 pp. 600 dpi, one bit per pixel. |
| languages | `schluessel-chaghatay.pdf` | Schluessel, *An Introduction to Chaghatay*, 287 pp. Born digital. |
| languages | `hurch-melendez-conversacion.pdf` | *Conversación en lengua huasteca*, 292 pp. Born digital with manuscript photographs, about 164 dpi on the page sampled. Existing lead `tenek-conversacion-hurch-melendez`. |
| languages | `lindstrom-big-wok.pdf` | *Big Wok: Storian blong Wol Wo Tu long Vanuatu* (Bislama, 1998), 324 pp. 360 dpi scan with OCR. |
| languages | `lee-kusaiean-dictionary.pdf` | *Kusaiean–English Dictionary*, 340 pp. 360 dpi scan with OCR. Existing lead `oceania-kusaiean-lee-1976`. |
| languages | `enochs-little-mans-family-pg37829.epub` | *Little Man's Family* (Navajo), Project Gutenberg 37829. Existing lead `americas-navajo-bia-readers`. |

## What to do with each book

1. Confirm the title, volume and edition from the title page.
2. Go through the whole book by its contents and plate lists, then look at rendered pages. For each plate or group of plates record: PDF page,
   manuscript and shelfmark, date, language, script and hand, print quality, and whether the book prints a transcription.
3. Compare that list with every open slot and language in `ArchiveOCRBench/data/bench_coverage_plan.json` (all tiers) and with the
   Index gaps in `bench_progress.py --next`. Note page types too, such as tables, marginal notes and damaged pages.
4. Decide which of these routes each promising group has:
   - **Book alone.** The book has photographs and its own born-digital text in the original script. The Huastec and Chaghatay books are the likeliest.
   - **Book plus outside text.** The book has the image; a human-checked digital text of the same manuscript page exists elsewhere.
   - **Pointer.** The plate is too small or poor, but it names a manuscript that is digitised elsewhere with a reliable transcription.
   - **Nothing useful.** Say why.
5. For the first three routes, need at least 10 pages for one slot. Compare at least one page with its text by eye before calling a lead ready.

## Rules that decide most cases

- **OCR is not a reference.** The text layers in the scanned books are OCR. A transcription printed in a scanned book does not count until a
  human-checked digital text of it is found. Do not type or correct reference text.
- **University of Hawaiʻi Press ebooks are not a reference.** The owner's ruling of 23 December 2026 (4e34c2792) withdrew N170 and L96 because their text is an
  unproofread conversion. Assume the same for the Kusaiean ebook unless evidence shows otherwise.
- Transliteration, translation and modernised spelling do not count. Scriptural text and memorised classics follow the charter's checks,
  which matters for many Greek, Latin and Syriac plates. See `../W52.bench-lang-script-expand.md`.
- These books are in copyright or unclear. Keep page images and extracted text in the private cache. Commit only page numbers, shelfmarks and findings.
- No library requests, purchases or messages to anyone. Look things up on the open web at normal pace, $0.

## What to leave behind

- One slice note per item in `../W52.bench-expand-slices/`, with a row for every plate group surveyed, including the ones ruled out, so no later session repeats the survey.
- For each usable group, a lead file here with `status: "downloaded"`, and the file copied into `clickthroughs/<lead id>/`. Set `multi_source: true` where one
  book serves several slots. Update the three existing leads above in place.
- Holds (`handed_off`) only on gaps a lead is likely to fill. Rejected sources go in `dead-ends.jsonl` with the reason.
- Run `triage_clickthroughs.py --apply --write-summary …/TRIAGE_SUMMARY.md`, and correct the entries for these books in `SHOPPING_LIST.md`.
- A Daemon Report entry (no decision) that says, book by book, what was found. Name any library request these books make unnecessary (for example 111100,
  Kusaiean) without cancelling it.
- Freezing pages is not part of these items. The regional items take the ready leads from here.
- If a book is left unfinished, keep the item open and record the last PDF page surveyed.
