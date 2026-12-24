# 2026-12-24: score `mc129-paddle-r100-auto-20261224`; rebuild the N182 Calamari pack

Scored 161 verified PaddleOCR-VL-1.6 replies (job `4a1dd7`), 3 capped, $0. Strict NES: L140 33.56%, L143 97.04%
(Tier 2), L144 92.29%, L145 89.60% (Tier 2), N174 60.18% (Tier 2), N176 37.38%, N182 8.25%.
[Card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc129-paddle-r100-auto-20261224.md).

`bf377a` (N182 `coptic-all-calamari`) failed with a Hugging Face 401 because the pack was built as the default
`vllm-ocr-ext`, so the vLLM runner looked for the GitHub-only model on Hugging Face. `ext_colab_batch.py build`
now refuses a Calamari, Honkoku, Surya or PEFT candidate with the wrong `--pack-type` (22 tests pass). Rebuilt
as `n182-coptic-calamari-r200-20261224b` (17 pages) and queued job `75e68c` (`p3 r200`). Unscored.

`autoqueue --apply` queued nothing: 120 pages (N194–N198) are waiting for more pages or age.
ArchiveOCRBench build and 116 tests pass; the published copy is behind.
