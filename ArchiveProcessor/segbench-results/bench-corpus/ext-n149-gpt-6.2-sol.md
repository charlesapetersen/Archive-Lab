# GPT-6.2 Sol on Lower Sorbian Fraktur print (N149)

GPT-6.2 Sol at low effort returned text on **13/13 pages** using the standard
panel prompt. Mean normalized edit similarity (NES) was **93.94%** and
mean word F1 was **72.67%**. Median reply time was
22.74 seconds. Four workers collected the replies in
103.4 seconds through the ChatGPT subscription. Paid API spend was $0.

## Measurement card

- **Truth.** Tier 2, independently published human transcription in the
  original spelling. The Sorbian Institute documents professional
  transcription and a usual double-keying process. The title has no
  specific review record, so the reference can carry transcription noise.
  The adapter extracts the pinned edition by printed page number without
  changing its spelling or punctuation.
- **Selection.** Thirteen consecutive body pages from one 1891 Fraktur
  imprint, selected by page labels and the edition's body boundaries
  before OCR. Pinned comparisons found no training-page match. Opaque
  general-model pretraining exposure remains unknown.
  [Freeze and audit](../../../execution-plans/items/W52.bench-expand-slices/20261223-W52.bench-expand-strata-europe-diaspora-n149-dsb-jordan.md).
- **Comparison.** The standard panel prompt received one full, unbranded
  original JPEG per request. The reference stayed local. The reference
  covers body text and headings, so reader output can include page
  furniture outside that convention. [Score data](ext-n149-gpt-6.2-sol.json).
- **Noise.** Page NES ranged from 92.14% to 96.77%, and page
  word F1 from 63.91% to 85.00%. Two offline scores from the
  same fingerprinted replies reproduced identical JSON. A second reading
  run and a paired-reader comparison remain unmeasured.
- **Scope.** The pages share an edition, typeface and digitization lineage.
  The result measures this Lower Sorbian witness.
