# GPT-6.2 Sol on Breton historical print (N150)

GPT-6.2 Sol at low effort returned text on **23 of 23 pages** using the standard
panel prompt. Mean normalized edit similarity was **98.23%**. Mean word F1
was **96.23%**. Median reply time was 9.07 seconds. Four workers completed
collection in 82.3 seconds through the ChatGPT subscription. Paid API
spend was $0.

## Measurement card

- **Reference.** Tier 1, independently validated ProofreadPage revisions
  in historical Breton orthography. The extraction keeps body paragraphs
  and omits the running head and folio.
- **Selection.** 23 Breton sides from one 1893 regional history. The draw
  excludes the facing French pages and pages with annotated body markup.
  The pinned comparison found no training-page matches. General-reader
  exposure to the online edition remains unknown.
  [Freeze and overlap record](../../../execution-plans/items/W52.bench-expand-slices/20261223-W52.bench-expand-strata-europe-diaspora-n150-bre-istor-breiz.md).
- **Comparison.** Each request received one 1280-pixel Commons page image.
  The reference stayed local. Two offline scoring passes produced identical
  aggregates from fingerprinted replies. [Score data](ext-n150-gpt-6.2-sol.json).
- **Variation.** Page-level normalized edit similarity ran from 97.31% to
  98.93%, and word F1 from 90.30% to 99.05%. The sample shares one imprint,
  typography, and scan lineage. Other Breton genres and print traditions
  remain unmeasured by this draw.
