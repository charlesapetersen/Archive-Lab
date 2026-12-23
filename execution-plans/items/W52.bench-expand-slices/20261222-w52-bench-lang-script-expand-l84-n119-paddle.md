# First PaddleOCR comparison for L84 and N119

L84 (20 pages) and N119 (23 pages) were ready in the frozen extension manifest and had no completed or in-flight core reader at preflight. The finished-result audit found no complete, unscored independent strata in the local Colab snapshots.

## Size and necessity

The 43 new pages need a first laptop-scale comparison. Adding them to the waiting 162-page PaddleOCR batch puts 205 pages in one runtime and saves a second model load. The pack uses the existing PaddleOCR-VL-1.6 pin and settings. It keeps the L80 middle-length pilot and adds one middle-length pilot from each new stratum. The pinned settings require at least one of the three pilots to return uncapped text before the full pack runs.

Similar PaddleOCR batches took roughly 2–7 seconds per page on T4. Allow 10–35 minutes including cold start, or about 0.2–0.8 compute units on T4 Standard (0.5–1.6 on L4 at the same elapsed time). This uses the existing Colab subscription, with $0 API spend. Reference transcriptions stay local for scoring.

## Verified pack and queue

- Pack `mc96b-paddle-r100-20261222` contains 205 images (143,133,770 bytes) across L78, L79, L80, L82, L83, N117, L84 and N119.
- Local preflight checked all 205 image and reference pairs against the frozen manifest. The Colab runner's own offline validator checked all 205 staged images. The staged pack preserves all 162 prior manifest entries and the pinned reader settings byte for byte. It contains the three pilot records and no reference text files.
- Manifest SHA-256 `d435c04d5ee8410040d4878d76bbd69ca61a56c2d0d470b0c1a6dc3ee6e01ce2`. Candidates SHA-256 `fb0e9c8f2154730af49ca777303fbd6a456445b9146e43c34f15956d4088cd14`.
- Agent Manager atomically replaced waiting job `20261222-210757678-W52.bench-lang-script-expand-36751f` with `20261222-214037295-W52.bench-lang-script-expand-9b1d1b` at priority 3, rank 100, T4 Standard with L4 fallback. The old job is recorded as consolidated and the replacement was verified queued.
- The private staged pack and its selected manifest are retained for run and scoring. After the GPU job returns, collect the results and score complete strata against the local frozen references. The pilot and scores are pending.
