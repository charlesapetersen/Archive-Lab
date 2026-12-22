# N105 first Colab OCR comparison

N105 adds 22 frozen examples of Greek documentary handwriting from the 3rd–7th centuries CE. The first local-scale comparison uses the existing pinned PaddleOCR-VL-1.6 checkpoint (`c5630abae1d940eafe0697512a0325494b02ab42`) on T4 Standard. The planner had one unqueued first-read stratum, and its consolidation check found no compatible queued group. The pack uses 17,041,552 image bytes and three distinct pilots selected at reference-length ranks 0, 11 and 21. It needs no paid API calls or Mac inference.

- Pack `b240-paddle-n105-20261221` is staged under the private `ArchiveSuite-Colab/packs/` directory. The staging check matched all 22 image hashes to the frozen manifest and verified the three pilot entries. The pack contains scans and runner metadata. The reference text stays local.
- Frozen selection SHA-256 is `e9899b0203cce13378962fc5a9e9a12e7f2468dc582b84e0a509075cafbcecc4`. Candidate configuration SHA-256 is `fb0e9c8f2154730af49ca777303fbd6a456445b9146e43c34f15956d4088cd14`. All 12 batch planner tests passed.
- Agent Manager accepted job `20261221-213112561-W52.bench-lang-script-expand-ecb7aa` at priority 3, rank 100, with a 5,400-second execution ceiling. Existing partial results will be uploaded on resume. Keep the staged pack and its local scoring manifest until collection.

The GPU pilot and scoring are pending. After collection, verify the pilot and full run status, score with `ext_colab_score.py` against the matching local reference hashes, and record coverage and aggregates in a measurement card before the separate generated-site rebuild. The live planner offers OvisOCR3 next for the cross-family comparison.
