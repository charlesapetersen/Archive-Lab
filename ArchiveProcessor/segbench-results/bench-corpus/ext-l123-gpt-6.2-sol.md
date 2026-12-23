# GPT-6.2 Sol on Latin Gothic-type incunables

Exact `gpt-6.2-sol` at low effort returned text on **28/28** pages from seven
Latin incunables. Mean normalized edit similarity (NES) was **88.72%** with a
95% page-resampling interval of **87.46%–89.90%**. Mean word F1 was **62.24%**
with an interval of **59.22%–65.02%**.

## Measurement card

- **Truth.** The Badische Landesbibliothek's PAGE XML ground truth for its
  Reichenau incunables (Zenodo 11046062), 62,581 reference characters. The
  project made a first PyLaia recognition pass and then corrected it by hand under
  published guidelines (doi 10.57962/regionalia-22875).
  It keeps abbreviations unexpanded and original letter forms. The line-end hyphen
  sign is mapped to `-`; handwritten marginalia are not transcribed. No agent or
  model edited it. The owner has not checked it.
- **Selection.** Four pages per edition, taken in SHA-256 order of page number from
  pages with at least 80% of the edition's median line count. No tested route or
  ABBYY text informed the draw. The seven editions were chosen by hand from the
  deposit's catalogue records.
- **Comparison.** One reply per page with the standard panel prompt, which does not
  ask for diplomatic letter forms. The reader therefore loses marks for writing
  `s` for `ſ` and similar choices. A diagnostic that folds only `ſ`→`s` and `ꝛ`→`r`
  on both sides gives 92.29% NES and 78.54% word F1. The strict figures are the
  reported result. Scoring the saved replies twice gave identical JSON. Paid API
  spend was zero. Only the public-extension set applies; this is a new stratum.
- **Noise.** 10,000 resamples of the 28 pages (seed 0). Pages cluster within seven
  editions, so the intervals are likely too narrow. A single read leaves
  run-to-run variation unmeasured. NES ranged from 81.40% to 93.97% by page and
  from 84.89% to 91.34% by edition.
- **Scope.** The pages are in **CHURRO-DS**: the pinned audit found exact image
  matches for all 28, including one in its test split, and 48 passage matches. This
  set must not score CHURRO-trained readers, the BLB or Transkribus Reichenau
  models, Kraken Party, the PP-OCRv6 family (both list this deposit in their
  training inventories), or any other reader trained on this deposit. The wider training exposure
  of general models, this one included, is unknown.

[Score data](ext-l123-gpt-6.2-sol.json) · [Audit](l123-reichenau-churro-audit.json)
