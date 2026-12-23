# GPT-6.2 Sol on 1977 Javanese Latin-script print (L118)

Exact `gpt-6.2-sol` at low effort returned text on **13/13 pages**.
Mean normalized edit similarity (NES) was **95.47%** and mean word F1 was
**92.48%**. Median reply time was 10.42 seconds. The four-worker
subscription run took 51.1 seconds and cost $0 in paid API spend.

## Measurement card

- **Truth.** Wikisumber contributors produced and independently validated the level-4 page bodies. The deterministic extraction retains visible list markers, glosses and folios inside the source body, and flattens styling and whitespace. It contains 17,368 reference characters in the edition's original Latin script. The scored reader received images only after the reference was frozen. This slice uses upstream human validation without an owner reference check.
- **Selection.** The selection used index status and source markup before any reader ran. Thirteen leaves represent one 1977 Jakarta imprint. The pinned CHURRO-DS audit found zero matching images or passages. [Source and overlap audit](../../../execution-plans/items/W52.bench-expand-slices/20261223-W52.bench-expand-strata-asia-mena-l118-negesi-wacan.md).
- **Comparison.** The reader received one full page per request with the standard panel prompt. Reference text stayed local. The result covers L118 only. [Score data](ext-l118-gpt-6.2-sol.json).
- **Noise.** Page NES ranged from 91.93% to 96.81%, and word F1 from 89.86% to 93.99%. Two offline scores reproduced identical aggregate JSON from the 13 saved receipts. A repeat read and paired comparator remain unmeasured.
- **Scope.** The pages share one imprint and digitization lineage. The result applies to this example of late twentieth-century Javanese instructional print.
