# GPT-6.2 Sol on 1930 Sundanese Latin-script print (L127)

Exact `gpt-6.2-sol` at low effort returned text on **30/30 pages**.
Mean normalized edit similarity (NES) was **96.07%** and mean word F1 was
**86.16%**. Median reply time was 14.31 seconds. The four-worker
subscription run took 138.5 seconds and cost $0 in paid API spend.

## Measurement card

- **Truth.** Sundanese Wikisource contributors produced and independently validated the level-4 page bodies. Deterministic extraction keeps the visible body text and flattens styling and whitespace, 56,267 characters in all. The reference was frozen before the reader ran. No owner check.
- **Selection.** Thirty evenly spaced leaves from the 177 validated text leaves that passed fixed markup and length filters, chosen with no reader output. The pinned CHURRO-DS audit raised no overlap or duplicate gate. [Source review](../../../execution-plans/items/W52.bench-expand-slices/20261223-W52.bench-expand-strata-asia-mena-l127-volksalmanak-soenda.md).
- **Comparison.** One full page per request with the standard panel prompt. Reference text stayed local. The result covers L127 only; the 96 owner pages were not rerun. [Score data](ext-l127-gpt-6.2-sol.json).
- **Noise.** Page word F1 ranged from 78.13% to 92.24%; the lowest page NES was 83.48%. No repeat read and no paired comparator.
- **Scope.** One almanac and one scan. The cause of the gap between NES and word F1 has not been diagnosed. Tables, dotted-leader pages and footnoted pages were excluded. Pretraining exposure of general models to the public transcription is unknown.
