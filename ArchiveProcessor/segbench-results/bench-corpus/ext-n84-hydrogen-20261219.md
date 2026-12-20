# Gemini 4 Hydrogen Low on Pre-0 BCE (Hellenistic / Ptolemaic documentary papyri, 310–3 BCE) Ancient Greek Documentary Greek papyrus (double document, syngraphe examartyros) (N84)

20261219 · N84 · Ancient Greek (`Grek`) · Pre-0 BCE (Hellenistic / Ptolemaic documentary papyri, 310–3 BCE) · Documentary Greek papyrus (double document, syngraphe examartyros) (32 pages)

Gemini 4 Hydrogen Low returned parseable text on **32/32** frozen N84 pages using `ocr_panel.PROMPT` (`2ab7ab03…`), scoring **5.71% strict NES** (95% CI 4.20%–7.45%, median **4.61%**, range 0.56%–22.86%), **0.53% strict word F1** (95% CI 0.19%–0.94%), **0.98% chrF**, and **100.34% CER**. [Aggregate data](ext-n84-hydrogen-20261219.json).

| Reader | Setting | With text | Strict NES (95% CI) | Word F1 (95% CI) | chrF | CER |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Gemini 4 Hydrogen (Low, Antigravity subscription)** | Panel prompt (matched to GPT-6.2 Sol), low effort | 32/32 | **5.71%** (4.20%–7.45%) | **0.53%** (0.19%–0.94%) | 0.98% | 100.34% |

## Measurement card

- **Truth and selection:** All 32 frozen N84 pages in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`selected_manifest_sha256: 1146a7a2420edd546dcadcdbf59566d73f4777b1f0eff78dba6b98a87356fd22`).
- **Reader and prompt:** Exact `gemini-4-hydrogen-low` via `agy-subscription` (`image_reads == 1` verified on all 32 receipts), using `ocr_panel.PROMPT` (`prompt_sha256: 2ab7ab039a6e42db6734ad7c7e5a168a60856d3bfb27e02f6c2bef08137aee8d`) parsed with `ocr_truth.parse_draft`.
- **Scoring and intervals:** Scored with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) under profile `extension-v1` (equal page weights). 95% intervals use 10,000 bootstrap samples (seed 52).
- **Collection and spend:** 32 OCR requests (0 cached reused, 32 new, 0 transport retries, 0 image-read retries, median 15.10s/page, 28,108 output tokens; quota checks: 2, delta: weekly -0.1%, 5h -1.0%); API spend **$0.0000**, 0 Colab CU, 0 Mac heavy lock.
