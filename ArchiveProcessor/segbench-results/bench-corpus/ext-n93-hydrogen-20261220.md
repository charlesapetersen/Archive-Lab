# Gemini 4 Hydrogen Low on 3rd–1st century BCE (Hellenistic/Ptolemaic documentary Greek ostraca) Greek (Ancient) Documentary Greek ostracon (P. 507: Abgabenquittung für Weizen und Gerste) (N93)

20261220 · N93 · Greek (Ancient) (`Grek`) · 3rd–1st century BCE (Hellenistic/Ptolemaic documentary Greek ostraca) · Documentary Greek ostracon (P. 507: Abgabenquittung für Weizen und Gerste) (40 pages)

Gemini 4 Hydrogen Low returned parseable text on **40/40** frozen N93 pages using `ocr_panel.PROMPT` (`2ab7ab03…`), scoring **8.06% strict NES** (95% CI 7.71%–8.36%, median **8.10%**, range 4.00%–9.36%), **0.41% strict word F1** (95% CI 0.00%–1.03%), **0.31% chrF**, and **159.22% CER**. [Aggregate data](ext-n93-hydrogen-20261220.json).

| Reader | Setting | With text | Strict NES (95% CI) | Word F1 (95% CI) | chrF | CER |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Gemini 4 Hydrogen (Low, Antigravity subscription)** | Panel prompt (matched to GPT-6.2 Sol), low effort | 40/40 | **8.06%** (7.71%–8.36%) | **0.41%** (0.00%–1.03%) | 0.31% | 159.22% |

## Measurement card

- **Truth and selection:** All 40 frozen N93 pages in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`selected_manifest_sha256: 96e6021035654a5a85ca987b6de253cf591c447d7f08982db780c85050c67d83`).
- **Reader and prompt:** Exact `gemini-4-hydrogen-low` via `agy-subscription` (`image_reads == 1` verified on all 40 receipts), using `ocr_panel.PROMPT` (`prompt_sha256: 2ab7ab039a6e42db6734ad7c7e5a168a60856d3bfb27e02f6c2bef08137aee8d`) parsed with `ocr_truth.parse_draft`.
- **Scoring and intervals:** Scored with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) under profile `extension-v1` (equal page weights). 95% intervals use 10,000 bootstrap samples (seed 52).
- **Collection and spend:** 40 OCR requests (0 cached reused, 40 new, 0 transport retries, 0 image-read retries, median 17.48s/page, 19,784 output tokens; quota checks: 2, delta: weekly -0.1%, 5h -1.2%); API spend **$0.0000**, 0 Colab CU, 0 Mac heavy lock.
