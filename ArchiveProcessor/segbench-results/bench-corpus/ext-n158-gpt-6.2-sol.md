# GPT-6.2 Sol on a Latin humanistic book hand (BnF NAL 632)

Exact `gpt-6.2-sol` at low effort returned text on **10/10** pages. Mean normalized edit
similarity (NES) was **84.81%** (95% page-resampling interval **83.25%–86.28%**). Mean word F1
was **50.06%** (**46.93%–53.01%**).

Much of the distance is in how abbreviation marks are encoded. A diagnostic that removes
combining marks and private-use signs from both texts gives **91.44%** character similarity;
keeping only plain lower-case letters and spaces gives **93.57%**. These diagnostics use their
own similarity calculation (**83.72%** with marks kept) and are not leaderboard scores.

## Measurement card

- **Truth.** HTRomance medieval Latin graphematic ALTO (commit `fe25eb9f`), transcribed by
  Anthony Glaise under project supervision (Clérice, Boschetti, Fischer) with the published
  CREMMA guidelines; 8,342 reference characters, main-column lines extracted deterministically.
  Abbreviations stay unexpanded, including private-use MUFI signs. No per-page review record is
  published. No agent or model edited it. The owner has not checked it.
- **Selection.** Ten consecutive pages, ff. 36r–40v. No tested route or ABBYY text informed it.
- **Comparison.** One reply per page with a Latin humanistic-hand prompt that asks for
  abbreviations as written. The prompt does not specify which Unicode characters to use for the
  marks, so a visually correct mark can count as an error. Paid API spend was zero. Only the
  public-extension set applies; this is a new stratum.
- **Noise.** 10,000 resamples of the 10 pages (seed 0). One manuscript and one hand, so the
  intervals are too narrow. A single read leaves run-to-run variation unmeasured. NES ranged
  from 80.69% to 87.86% by page.
- **Scope.** A formal humanistic minuscule, not chancery italic or a documentary hand. The work
  is online in full from other sources, so recall may help. CHURRO-DS holds all ten images in its
  training split: models trained on it, or on HTRomance, are excluded.

[Score data](ext-n158-gpt-6.2-sol.json) · [Audit](n158-churro-audit.json)
