# Two-column Notes and per-essay Notes

**W52.note-link-endnote-layouts · 2026-12-24 · Matcher change, diagnostic replay on saved evidence.** The matcher
now reads Notes sections printed in two columns, and books or journal issues where each essay or chapter ends
with its own Notes. On the sealed 8-book panel it adds 7 exact links with Vision's markers (79 to 86 of 307) and
7 with the local model's (126 to 133). All of the gain is in two books. Wrong links stay at 1, and no
exact link was lost. No fresh book has been scored, and no book known to have two-column Notes has been scored
against references, so the two-column case rests on unit tests.

## What changed

- A page with a narrow gutter between its columns is split when at least five rows share one gutter near the
  middle of the page. Off-centre tables and short tables stay one column.
- A centred "Notes" or "Chapter 2" heading over two columns divides the page into bands, each read left column
  then right. A page number level with the heading no longer hides it.
- Each essay's Notes section links only to the body since the previous section. Headings such as "Notes to
  Chapter 3", notes that begin part-way down a page or a column, and running "Notes" headers on the
  following page are handled.
- Essay titles can come from running headers that alternate between left and right pages. Odd printed page
  numbers identify the right-hand pages.
- A per-essay reading that produces no links no longer replaces a Notes section at the back that does.

## Sealed panel by book

Exact links, old matcher then new, on the same saved evidence. "Gated" is the local model run only on pages with
a note waiting for a marker.

| Book | References | Vision old | Vision new | Local model old | Local model new | Gated old | Gated new |
|---|---:|---:|---:|---:|---:|---:|---:|
| Per-essay journal (fresh-bm-2) | 30 | 9 | 15 | 16 | 22 | 14 | 22 |
| Backmatter book (fresh-bm-1) | 43 | 18 | 19 | 33 | 34 | 33 | 34 |
| Backmatter book (fresh-bm-3) | 54 | 43 | 43 | 54 | 54 | 54 | 54 |
| Facing-page book (fresh-2up-1) | 54 | 6 | 6 | 12 | 12 | 10 | 10 |
| Symbol notes, three books | 126 | 3 | 3 | 11 | 11 | 7 | 7 |
| No-notes control | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| All books | 307 | 79 | 86 | 126 | 133 | 118 | 127 |

Each arm has 1 wrong link before and after, 0 duplicates and 0 links on the control book's scored pages.

## Whole books

Across the 121 distinct evidence files saved by earlier note-link work, 94 give identical links. No marker that
kept its link changed target page. Links outside the scored pages are not checked against references:

- The per-essay journal rises from 111 to 137 links with Vision, and 150 to 184 with the local model.
- fresh-bm-1 rises from 223 to 259 and 385 to 426.
- One further book rises from 265 to 291.

A sample of the added links in five evidence files was read against the note text, and none looked wrong.
The facing-page book loses one link in each of its evidence files that changed, and fresh-bm-1 loses one with the
local model. The likely causes, inferred from the page contents and not traced, are a misread stray "1" that now
falls in the left column, and a number the new matcher links as 7 where the old one had 9.

The inherited draft of this change took more than 8 minutes on the facing-page book, because it repeated
the heading test at every candidate gutter. The final version takes 7 to 8 seconds there.

## Review

A Gemini review found four faults in the draft. Each was reproduced by a failing test, then fixed: a stray
"Notes" heading suppressing the real section, a page number hiding a centred heading, tables read as columns, and
essay titles taken from the wrong side of the spread. The panel figures were the same before and after those fixes.

## Measurement card

**Truth.** The sealed panel's frozen references (dual-model pixel consensus); not checked by the owner here.
**Selection.** Diagnostic: earlier matcher work was tuned on these books, and this change was developed while
looking at them. **Comparison.** Same saved evidence, scorer and arms; only the matcher binary differs, and no
model was run. **Noise.** The replay is deterministic, so there is no rerun spread; the gain comes from two books and
gives no interval for other books. **Scope.** Links in saved evidence, not a run of the app. It does not show the
accuracy to expect on an unseen edited volume, or on any two-column Notes section
(`W52.note-link-endnote-layouts-fresh`).
