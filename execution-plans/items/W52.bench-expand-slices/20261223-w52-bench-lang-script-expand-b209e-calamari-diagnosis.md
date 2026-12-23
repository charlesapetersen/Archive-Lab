# Coptic Calamari run failed its harness check, and two reads queued

Colab job `20261222-193207500-W52.bench-lang-script-expand-c11637` (pack `b209e-calamari-fix-20261221`, 63 pages) completed, but its output is **not a measured result** and is not published. The scorer returned strict NES 4.79% on N26 (38 of 40 pages with text) and 0.62% on N50 (23 of 23), with Word F1 at or below 0.26%.

Two things were seen:

- The projection segmenter lost a whole column on `coptic-scriptorium__p012`: a shadow at the page edge produced one box 1600 px tall in place of the right-hand column. Pattern for a fix: ignore the scan border before taking row and column projections, and reject or re-split a box far taller than the page's median line.
- On `coptic-scriptorium__p003` the 57 line boxes look right, yet the replies are mostly single letters and dots. The cause is **not yet found**. Candidates to test on a few saved crops: line height (about 22 px at this page size), the checkpoint's expected preprocessing, and ensemble voting.

Next step for Calamari: run `calamari-predict` on a handful of saved crops and get readable lines before any further full pack. `ext_colab_score.py --calamari-pack` can now score this result layout; rescoring mc123 changed no figure.

Two packs were submitted in the same session and are still to be collected:

- `20261223-073056322-W52.bench-lang-script-expand-3a32f1`: PaddleOCR-VL-1.6, pack `l113-n148-paddle-r100-20261223` (L113, L116, L119, L122, N148; 60 pages).
- `20261223-073056382-W52.bench-lang-script-expand-d169d2`: Qari, pack `n146-qari-r200-20261223` (N146; 11 pages).

No API charges. The standing item stays open.
