# N182 Old Nubian manuscript, Coptic Calamari

Colab job `75e68c` finished on a Tesla T4 with 17 of 17 page replies, zero errors and zero token-cap hits. The runner recorded 24.163 seconds of load time and 1,419.67 seconds of wall time. It used the CopticScriptorium/OCR Calamari line ensemble pinned to `05fc2691f3cf3e889b630bc63e3a5c24ced63a42`. The runner imported the replies locally under `artifacts/n182-coptic-calamari-r200-20261224b`.

The staged pack matches all 17 frozen N182 image hashes and its batch manifest matches the frozen rows. N182 uses independently published scholarly ground truth (Tier 1). The Coptic reader is a cross-language comparison on Old Nubian and is paired with the existing [PaddleOCR-VL-1.6 result](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc129-paddle-r100-auto-20261224.md) on the same draw.

Offline scoring is pending the Mac's shared work lock. Use `ext_colab_score.py n182-coptic-calamari-r200-20261224b --candidate coptic-all-calamari` with `--calamari-pack` set to the existing staged pack and `--gpu T4`. The inputs and replies are already local.
