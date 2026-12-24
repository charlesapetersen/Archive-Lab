# GPT-6.2 Sol on nineteenth-century Italian correspondence (L116)

Exact `gpt-6.2-sol` at low effort returned text on all **10 pages**. Mean normalized edit similarity (NES) was **89.34%**, and mean word F1 was **89.29%**. Page NES ranged from 74.23% to 97.35%.

## Measurement card

- **Draw.** Ten full sides from eight Italian letters by Vincenzo Bellini, written in 1819–1834. This is a one-writer case study. The era, handwriting and choice of complete, linked pages limit how far the result can generalize. [Freeze and audit](../../../execution-plans/items/W52.bench-expand-slices/20261223-W52.bench-expand-depth-l116-bellini.md)
- **Reference.** The frozen draw uses 217 lines and 8,519 characters from the 2023 CNR scholarly edition, based on Graziella Seminara’s critical text. The diplomatic convention preserves the editor’s readings of visible authorial additions and deletions. The pinned CHURRO-DS overlap audit found no matches. Wider pretraining exposure is unknown. [Editorial method](https://bellinicorrespondence.cnr.it/scelte-editoriali/)
- **Comparison.** One subscription response per page with the standard panel prompt. The prompt asks for all text on the sheet. The reference targets the edition’s linked transcription, so extraneous markings on the page can contribute to disagreements. Median response time was 12.35 seconds, and the parallel collection finished in 48 seconds. Two offline scores from the same pinned receipts produced byte-identical JSON. Paid API spend was $0. [Score data](ext-l116-gpt-6.2-sol.json)
