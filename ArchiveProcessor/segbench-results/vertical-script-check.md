# Apple Vision's vertical-page check for Chinese, Japanese and Korean

The results through “The lower floor” describe the earlier version with three recognition passes. The
false-positive and sideways retests below record the shipped 1.0 floor, spacing limit, and dedicated Korean read.

**Verdict.** When Apple Vision reads almost nothing of a page, the app checks whether the page is set in vertical
columns, and says so. The 1.0 check caught all 40 N7 Meiji spreads but few other vertical pages: of 221 near-empty
vertical pages from seven other sources, its geometry fired on 54. The new check catches **175**. It still catches all
80 N7 readings and now all five vertical OmniDocBench pages (the 1.0 check caught two). It called no horizontal page
vertical when it shipped: the five new upright pages it called outside the vertical sets are all set in columns,
judged by eye. A later, larger run found one, a horizontal Thai page (*The lower floor*, below). A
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
page widths of detected columns.

**What it still calls wrongly.** 14 of 414 near-empty sideways readings: handwritten and printed pages in scripts
Vision cannot read upright either, so each was already a failed page and only the stated reason is wrong. Asking for
0.2 character widths of spacing gain on every page would clear two of the eight in the tuning set and lose two vertical
ones. In the later run, 13 of 190 sideways readings and one upright horizontal Thai page. A rendered page of horizontal
Korean stored sideways is also called vertical while only English is chosen: none of the three reads is in Korean.

## The lower floor: tried and not shipped (W52.proc-vertical-floor-korean, 2026-12-23)

On the pages the rule was tuned on, a floor of 1.0 looked better than 1.8. It was written down, then tried on pages not
used before. **It called five more horizontal pages vertical, so the floor stays at 1.8.** All 80 N7 readings were kept
at both.

| Pages, English default | Pages | Near-empty | Called at 1.8 (shipped) | Called at 1.0 |
|---|---|---|---|---|
| **New pages** | | | | |
| Upright pages of 84 other strata | 1,882 | 976 | **1, horizontal Thai** | **6, all horizontal Thai** |
| A sample of them stored a quarter turn off | 336 | 190 | 13 | 15 |
| Eight Japanese books in columns, NDL | 46 | 34 | 22 | 23 |
| Stratum E10, Chinese in columns | 34 | 34 | 12 | 12 |
| **Pages the rule was tuned on or confirmed on** | | | | |
| N7 (the same with Japanese named) | 40 | 40 | 40 | 40 |
| E12, E13, E18, N65, L103 | 169 | 169 | 132 | 151 |
| N9, vertical Korean print | 40 | 33 | 24 | 29 |

The gain did not carry over either: 19 more pages on the tuned sets, but one more on the 68 new near-empty vertical pages.

The six Thai pages are from one book (stratum N23, 31 pages, 30 near-empty). Each has 13 page widths of rows upright and
only 1.1 to 1.8 turned. They are called because Thai letters stand wide apart along the row, which the spacing rule
takes for columns. The turned page has 0.08 to 0.13 of the upright page's lines there; the lowest share on any vertical page
called is 0.23. A least share of about 0.2 for the spacing rule would clear all six and lose no vertical page measured
here, and might let the floor come down. That limit was read off these pages, so it needs new ones
(`W52.proc-vertical-false-rows`).

Rows: [`vertical-script-check-floor-trial.tsv`](vertical-script-check-floor-trial.tsv) (the new pages that were checked;
`under-floor` is a page called at 1.0 only).

## False-positive retest (W52.proc-vertical-false-rows, 2026-12-23)

The spacing rule requires turned lines totalling at least 0.20 times the upright lines, in addition to the
0.30 character-width spacing difference. The ordinary 1.30 line-ratio route still requires spacing to be
at least as wide upright when both frames have a measurement. After the three existing reads, the check
tries the turned page in Korean (`ko-KR`). It rejects the vertical diagnosis if that read finds more than
40 non-space characters at line confidence 0.50 or higher, the same cutoffs as the user's turned read.

The retest compares the 1.8 and 1.0 floors on the same fresh pages, with both changes in place. The Thai
pages were rendered with a longest side of 1,800 pixels.

- PDF pages 21 through 561 at steps of 45 from [Announcements, Acts, and Decrees From the Reign of Rama VI](https://commons.wikimedia.org/wiki/File:%E0%B8%81%E0%B8%A1_%E0%B8%A3_%E0%B9%96_-_%E0%B9%92%E0%B9%94%E0%B9%96%E0%B9%90.pdf).
- PDF pages 21 through 261 at steps of 20 from the [Royal Chronicle of the Kingdom of Rattanakosin: First Reign](https://commons.wikimedia.org/wiki/File:%E0%B8%9E%E0%B8%87%E0%B8%A8%E0%B8%B2%E0%B8%A7%E0%B8%94%E0%B8%B2%E0%B8%A3%E0%B9%8C_%E0%B8%81%E0%B8%A3%E0%B8%B8%E0%B8%87%E0%B8%A3%E0%B8%B1%E0%B8%95%E0%B8%99%E0%B9%82%E0%B8%81%E0%B8%AA%E0%B8%B4%E0%B8%99%E0%B8%97%E0%B8%A3%E0%B9%8C_%E0%B8%A3%E0%B8%B1%E0%B8%8A%E0%B8%81%E0%B8%B2%E0%B8%A5%E0%B8%97%E0%B8%B5%E0%B9%88_%E0%B9%91_-_%E0%B9%92%E0%B9%94%E0%B9%94%E0%B9%94.pdf).

The seven previously unused Burmese interior leaves are the gaps in N24's existing draw between PDF pages 4 and 50.
Fresh supplementary pages are every other image, starting with the first sorted filename, in L134, L135,
N165 and N167. The original 40 N7 spreads use both English and Japanese settings. The 40 N9 pages use English.
The 23 additional N7 spreads also use both language settings. The counts measure page-layout warnings from
local Vision on macOS 27.2.1. API spend was $0.

At 1.8, the new check cleared all 36 near-empty N23 readings, including the six Thai pages called at either
floor in the earlier run. It also cleared all 22 near-empty readings from the two fresh Thai books,
all five from the unused N24 leaves, and all 61 from the replayed Burmese and Khmer sets. It retained all
80 original N7 readings and the 24 of 33 near-empty N9 readings called at 1.8 before this change. The
headless smoke test exercises the restored sideways horizontal Korean fixture under English and a genuine
vertical Korean fixture under English and Japanese.

In the paired run, both floors cleared every sampled upright horizontal page. The 1.0 floor warned on five
more vertical Korean pages from N9. All five had between 1.36 and 1.71 page widths of turned lines. The flag
counts on the additional N7 spreads and E10 held steady. The additional spreads were the fresh vertical
check, so the gain was observed in the N9 replay. Vision's retained character count varied on one Assamese
page, which stayed above the eligibility limit, and one Khmer leaf, which crossed it. The Khmer leaf had 0.57
page widths of detected turned lines at 1.0 and received no warning.

| Set | Readings | Eligible | Warned at 1.8 | Warned at 1.0 |
|---|---:|---:|---:|---:|
| Original N7, English and Japanese | 80 | 80 | 80 | 80 |
| Additional N7, English and Japanese | 46 | 42 | 41 | 41 |
| N9 vertical Korean | 40 | 33 | 24 | 29 |
| E10 vertical Chinese | 40 | 40 | 13 | 13 |
| N23 original Thai book | 37 | 36 | 0 | 0 |
| Two fresh Thai books | 26 | 22 | 0 | 0 |
| N24 and N94 replay, Burmese and Khmer | 80 | 61 at 1.8, 62 at 1.0 | 0 | 0 |
| Fresh Burmese leaves | 7 | 5 | 0 | 0 |
| Fresh supplementary pages | 42 | 1 | 0 | 0 |

The 1.0 floor ships with the new spacing limit and Korean read. The fresh horizontal sample covers 28
eligible readings from 75 pages. The earlier sideways results describe the prior version.
*Pass 28 scope note (2026-12-24):* `02cbd7a35` committed no per-page TSV for this paired run, and the fresh vertical recall gain of the `1.0` floor over `1.8` remains unconfirmed (`+0` on the additional N7 spreads and E10; the `+5` gain came on replayed N9), while replay and sideways retests show no demonstrated harm (`0/28` fresh horizontal, `1/221` extra sideways call below `1.8`).

## Sideways retest at the shipped 1.0 floor (W49.proc-s424-verify, 2026-12-24)

Retested sideways pages under the shipped `VisionClient` and `VerticalScript` (`minimumTurnedLines = 1.0`,
`minimumSpacingRatio = 0.2`, four recognition reads including `ko-KR`, `en-US` default, macOS 27.2, $0 API spend).
Each image was EXIF-transposed and rotated 90° or 270° clockwise with no EXIF orientation tag, as a scanner writes a
page fed sideways.

| Sideways set (English default) | Readings | Near-empty | Called vertical (1.0 floor) | Of which turned lines < 1.8 |
|---|---:|---:|---:|---:|
| First-pass near-empty non-vertical pages, turned both ways | 192 | 130 | 6 (4.6%) | 1 (`pub-btp`, 1.60) |
| 45 non-vertical extension strata, 3 pages each, turned 90°/270° | 135 | 91 | 4 (4.4%) | 0 |
| **Combined** | **327** | **221** | **10 (4.5%)** | **1 (0.5%)** |

The four rendered blank controls stayed clear. The 10 sideways readings flagged as vertical kept 0 to 19 characters.
Nine measured 2.04 to 35.19 page widths of turned lines and would also pass a 1.8 floor with the current checks.
The remaining reading measured 1.60. In the [per-reading results](vertical-script-check-sideways-retest.tsv), `NA`
marks fields the report left blank. The three slash-separated counts give characters at confidence floors of 0,
0.5, and 0.8.

## Measurement card (earlier three-read check)

- **Truth.** Verticality, not text. N7, Kokkaron, E12, E13, E18, N65, L103 and N9 are sources set in columns; a page
  among them with no columns on it (a plate, a cover) counts as a miss. Every page called vertical outside those sets
  and outside the sideways copies was judged by eye by this session. Upright pages the check did not call were not all
  looked at, so a vertical page missed among them is not counted. Nothing was scored against a transcription.
- **Selection.** The first pass's pages were used to set the floor, the ratio and the reads, which were written down
  before the new pages were read. The spacing rule and its two thresholds were then tuned on the near-empty new pages,
  so the rows above not marked as the confirmation set flatter it. The confirmation set (three unused pages of each
  other stratum, the same pages turned a quarter, and the 37 unused N9 pages) was read once, after the thresholds were
  written down. No OCR route or ABBYY text chose any page.
  The floor trial's new pages: every page not used before in the strata that had given a near-empty page or were new, a
  random sample of up to four a stratum turned a quarter, the unused E10 pages, and a fixed-step draw of NDL
  book numbers (46 of 96 images could be downloaded). The floor of 1.0 was written down before any was read. The six upright pages called were
  all judged by eye; the NDL pages were looked at on a contact sheet, and all but two (photographs,
  a chart) are columns.
- **Comparison.** The shipped `VisionClient` and `VerticalScript`, compiled from the app's sources into
  `scripts/segbench/vertical_script_check.swift`, under the shipped default (`en-US`, accurate), and with Japanese
  named on N7, OmniDocBench, XFUND and the Japanese and Chinese strata. macOS 27.2, under the heavy lock.
- **Noise.** Vision and its detector are deterministic on one image and setting. False alarms on near-empty upright
  pages that are not set in columns: 0 of 143 in the confirmation set (95% upper bound about 2.1%) and 0 of 249 in the
  other new pages. Sideways: 6 of 153 in the confirmation set (3.9%, 95% interval about 1.5% to 8.3%). N9: 22 of 30
  (73%, about 54% to 88%).
  Floor trial, upright pages not in columns: 1 of 976 at 1.8 and 6 of 976 at 1.0, all from one book, so the rate
  depends on whether such a book is in the draw.
- **Scope.** It does not measure the readers the message names, or vertical pages of which Vision reads more than 40
  characters (they are not checked). Pages from one source are alike, so the counts say more about sources than about
  pages.

Reproduce: `python3 ops/autonomous/heavy-run.py run -- ArchiveProcessor/scripts/segbench/vertical_script_check.sh
OUT.tsv [LIST]`, then `python3 ArchiveProcessor/scripts/segbench/vertical_script_report.py OUT.tsv`. The functional test
on rendered pages is `ArchiveProcessor/scripts/test-vertical-script.sh`. API spend was $0.
