# GPT-6.2 Sol on early Venetian Italian print (L117)

Exact `gpt-6.2-sol` at low effort returned text on **20/20 pages**. Mean normalized edit similarity (NES) was **98.19%** and mean word F1 was **92.71%**. Median reply time was 11.53 seconds. Four workers collected the 20 replies in 70.7 seconds with $0 in paid API spend.

## Measurement card

- **Truth.** Gregory Lindahl’s published raw transcription was proofread twice against the original. The frozen reference uses 589 nonblank lines and 32,570 characters. It retains published page headings, spelling, line breaks and printed hyphens. Coverage of catchwords and signature marks follows the edition. No scored reader drafted or revised the reference. [Editorial method](https://www.pbm.com/~lindahl/articles/copying.html)
- **Selection.** Twenty consecutive Book I pages, printed pages 15–34, from one 1600 Venetian imprint. The selection used page links and prose coverage before any model read. The frozen draw’s overlap audit found no known training-page matches. Wider pretraining exposure is unknown. [Freeze and audit](../../../execution-plans/items/W52.bench-expand-slices/20261223-W52.bench-expand-depth-l117-caroso.md)
- **Comparison.** A single complete page image went to the standard panel prompt for each request. Reference text stayed local. This result covers the L117 extension draw only. [Score data](ext-l117-gpt-6.2-sol.json)
- **Noise.** Page NES ranged from 96.24% to 99.18% and page word F1 from 80.90% to 97.28%. Two offline scores reproduced identical JSON from the same fingerprinted receipts. A second reading run and paired reader comparison remain unmeasured.
- **Scope.** The pages share one volume, type and digitization lineage. The reported performance applies to the historical Italian prose of this witness.
