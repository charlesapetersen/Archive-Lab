# The vertical Japanese and Chinese check on Apple Vision's readings (W50.rc-proc-vertical-cjk-warning, 2026-12-09; W52.proc-vertical-cjk-floor, 2026-12-23)

**Verdict.** When Apple Vision reads almost nothing of a page, the app checks whether the page is set in vertical
columns, and says so. The 1.0 check caught all 40 N7 Meiji spreads but few other vertical pages: of 221 near-empty
vertical pages from seven other sources, its geometry fired on 54. The new check catches **175**. It still catches all
80 N7 readings and now all five vertical OmniDocBench pages (the 1.0 check caught two). It called no horizontal page
vertical: the five new upright pages it called outside the vertical sets are all set in columns, judged by eye. A
page stored a quarter turn off in a script Vision cannot read is now rarely called vertical: 14 of 414 near-empty
readings, where the 1.0 geometry fired on 128.

| Pages, read under the shipped English default | Pages | Near-empty, so checked | 1.0 geometry fired | Called vertical now |
|---|---|---|---|---|
| **Vertical columns** | | | | |
| N7 Meiji spreads (also 40 of 40 with Japanese named) | 40 | 40 | 40 | **40** |
| OmniDocBench's vertical Chinese pages, the first 66 | 5 | 5 | 2 | **5** |
| Kokkaron, 1905 Japanese print | 23 | 22 | 0 | 21 |
| Stratum E12 | 32 | 32 | 9 | 24 |
| Stratum E13 | 40 | 40 | 25 | 30 |
| Stratum E18 | 40 | 40 | 5 | 28 |
| Stratum N65 | 21 | 21 | 4 | 14 |
| Stratum L103 | 36 | 36 | 0 | 36 |
| Stratum N9, vertical Korean print (confirmation set) | 37 | 30 | 11 | 22 |
| **Upright pages of every other kind** | | | | |
| The first pass's other pages, four rendered blanks included | 1,274 | 100 | 0 | 0 |
| OmniDocBench, 830 new pages | 830 | 156 | 2 | 1, a vertical Chinese page |
| XFUND forms, Japanese 199 and Chinese 50 | 249 | 4 | 0 | 1, a form printed in columns |
| 172 other strata, three pages each | 516 | 93 | 1 | 2, both vertical Korean print |
| Other strata, three more pages each (confirmation set) | 750 | 144 | 0 | 1, a page of Chinese in columns |
| **Stored a quarter turn off** | | | | |
| The first pass's near-empty pages, turned both ways | 200 | 142 | 40 | 2 |
| Other strata | 516 | 104 | 37 | 5 |
| Other strata (confirmation set) | 753 | 153 | 48 | 6 |
| OmniDocBench | 60 | 15 | 3 | 1 |

"1.0 geometry fired" counts pages over the old floor and ratio (3.0 page widths, 2 times), before that check's one
recognizer pass, so it is the most the 1.0 check could have called. With Japanese named, the vertical sets and
OmniDocBench give the same picture (rows in the files below).

Per-page rows: [`vertical-script-check.tsv`](vertical-script-check.tsv) (the first pass's pages, all of them, rerun),
[`vertical-script-check-sideways.tsv`](vertical-script-check-sideways.tsv) (those near-empty pages stored sideways) and
[`vertical-script-check-new-pages.tsv`](vertical-script-check-new-pages.tsv) (the new pages that were checked; pages of
the sealed benchmark strata are numbered, not named). Columns: set, file, Vision languages, characters kept, checked,
upright and turned line lengths, verdict, error code, milliseconds, the three reads as characters at confidence
0 / 0.5 / 0.8, and the character spacing upright and turned.

**How the check works** (`OCR/VerticalScript.swift`). It runs only when Vision's reading kept at most 40 non-space
characters.

1. *Layout.* Vision's text-region detector reads the page as it stands and turned a quarter. The long boxes (at least
   four times as wide as tall) are added up in page widths, and the distance between neighbouring characters in them
   is measured in character widths. The turned page needs at least 1.8 widths of long lines (3.0 in 1.0).
2. *Columns or rows.* Either the turned page has 1.3 times the upright page's lines (2 in 1.0) and its characters are
   spaced no wider down the columns than along the rows, or, whatever the lengths, they are spaced at least 0.3
   character widths wider along the rows. In vertical print the characters of a column nearly touch and the gap
   between columns is wider. The detector takes many open pages of columns for rows, but the spacing shows it. Where
   too few characters can be measured, the length ratio decides.
3. *Three reads that must also stay near-empty* (at most 40 characters). The turned page in the user's languages, in
   lines Vision is at least half sure of, as in 1.0. The page as shown in Chinese and Japanese, at the same
   confidence: horizontal Chinese and Japanese read there, vertical columns do not. The page as shown in Arabic at any
   confidence: sideways Arabic, Hebrew and Greek pages give text there.

A page with Vision's few characters keeps them, and gets a read-poorly flag that sorts it first. A page with none gets
the message in place of `Apple Vision found no text`. The check adds two detector passes on near-empty pages and three
recognizer passes (one in 1.0) where the layout fires. On the vertical sets a called page took a median of 1.5
seconds in all, including the test's own repeats of every one of those passes, so the app's cost is below that.

**What it still misses.** 46 of the 221 near-empty vertical pages outside N7 and OmniDocBench. Most have under 1.8
page widths of detected columns. On the pages the rule was tuned on, a floor of 1.0 would catch 19 more, still with no
horizontal page called and four more sideways ones; that is not shipped, because it has not been tried on pages it was
not chosen from (`W52.proc-vertical-floor-korean`).

**What it still calls wrongly.** 14 of 414 near-empty sideways readings: handwritten and printed pages in scripts
Vision cannot read upright either, so each was already a failed page and only the stated reason is wrong. Asking for
0.2 character widths of spacing gain on every page would clear two of the eight in the tuning set and lose two vertical
ones. Vertical Korean print is called "vertical Japanese or Chinese", as it was in 1.0; the wording is queued with
the floor.

## Measurement card

- **Truth.** Verticality, not text. N7, Kokkaron, E12, E13, E18, N65, L103 and N9 are sources set in columns; a page
  among them with no columns on it (a plate, a cover) counts as a miss. Every page called vertical outside those sets
  and outside the sideways copies was judged by eye by this session. Upright pages the check did not call were not all
  looked at, so a vertical page missed among them is not counted. Nothing was scored against a transcription.
- **Selection.** The first pass's pages were used to set the floor, the ratio and the reads, which were written down
  before the new pages were read. The spacing rule and its two thresholds were then tuned on the near-empty new pages,
  so the rows above not marked as the confirmation set flatter it. The confirmation set (three unused pages of each
  other stratum, the same pages turned a quarter, and the 37 unused N9 pages) was read once, after the thresholds were
  written down. No OCR route or ABBYY text chose any page.
- **Comparison.** The shipped `VisionClient` and `VerticalScript`, compiled from the app's sources into
  `scripts/segbench/vertical_script_check.swift`, under the shipped default (`en-US`, accurate), and with Japanese
  named on N7, OmniDocBench, XFUND and the Japanese and Chinese strata. macOS 27.2, under the heavy lock.
- **Noise.** Vision and its detector are deterministic on one image and setting. False alarms on near-empty upright
  pages that are not set in columns: 0 of 143 in the confirmation set (95% upper bound about 2.1%) and 0 of 249 in the
  other new pages. Sideways: 6 of 153 in the confirmation set (3.9%, 95% interval about 1.5% to 8.3%). N9: 22 of 30
  (73%, about 54% to 88%).
- **Scope.** It does not measure the readers the message names, or vertical pages of which Vision reads more than 40
  characters (they are not checked). Pages from one source are alike, so the counts say more about sources than about
  pages.

Reproduce: `python3 ops/autonomous/heavy-run.py run -- ArchiveProcessor/scripts/segbench/vertical_script_check.sh
OUT.tsv [LIST]`, then `python3 ArchiveProcessor/scripts/segbench/vertical_script_report.py OUT.tsv`. The functional test
on rendered pages is `ArchiveProcessor/scripts/test-vertical-script.sh`. API spend was $0.
