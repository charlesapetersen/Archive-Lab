# GPT-6.2 Sol on a neo-Latin holograph (Newton, MS Add. 4003)

Exact `gpt-6.2-sol` at low effort returned text on **20/20** pages. Mean normalized edit
similarity (NES) was **99.47%** (95% page-resampling interval **99.33%–99.60%**). Mean word F1
was **97.81%** (**97.29%–98.29%**).

## Measurement card

- **Truth.** The Newton Project's TEI (THEM00093), transcribed by John Young with coding proofed
  by Michael Hawkins, 33,794 reference characters, extracted deterministically. Original spellings
  and abbreviations are kept; deleted text, folio numbers, catchwords and notes are omitted. No
  agent or model edited it. The owner has not checked it.
- **Selection.** Twenty of 29 eligible folios in a fixed SHA-256 order. Folios with margin
  additions or under 100 words were excluded, so the draw is easier than the whole manuscript.
  No tested route or ABBYY text informed it.
- **Comparison.** One reply per page with a Latin notebook prompt that states the reference
  conventions (omit crossed-out text and folio numbers). This differs from L123, which used the
  standard panel prompt, so the two scores do not isolate print against handwriting. Paid API
  spend was zero. Only the public-extension set applies; this is a new stratum.
- **Noise.** 10,000 resamples of the 20 pages (seed 0). All pages are one hand and one work, so
  the intervals are too narrow. A single read leaves run-to-run variation unmeasured. NES ranged
  from 98.69% to 99.82% by page.
- **Scope.** The work was published in 1962 and the transcription is online. A score this high
  cannot separate reading a clear hand from recalling the text; no no-image or masked probe was
  run. The set says nothing about correspondence or register hands. The CHURRO-DS audit found no
  image, passage or held-out page match (one identifier string hit in an unrelated dictionary page).

[Score data](ext-n156-gpt-6.2-sol.json) · [Audit](n156-newton-churro-audit.json)
