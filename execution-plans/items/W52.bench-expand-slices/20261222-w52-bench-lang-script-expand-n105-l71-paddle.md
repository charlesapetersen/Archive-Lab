# PaddleOCR-VL-1.6 on Greek ostraca and Middle French manuscripts

Both Colab T4 Standard packs passed their three-page pilots. Checked all 55 staged scan hashes, saved output identities, and frozen image and reference pairs against the benchmark manifest. Both extension strata have Tier 1 ground truth.

## Recovery

- N105 came from `b240-paddle-n105-20261221`, job `20261221-213112561-W52.bench-lang-script-expand-ecb7aa`. The remote pack finished after the connection dropped. The launcher downloaded and copied the complete result before the plan release command failed on the standing item.
- L71 came from `mc72-paddle-r100-20261221`, job `20261221-212156798-W52.bench-lang-script-expand-0e77fe`. The snapshot recovered all 33 L71 pages, 1 of 30 N103 pages and 1 of 40 L72 pages. Keep those partial results for any resumption. Check coverage first and omit L71 from any repeated PaddleOCR run.

## Offline scoring

The scorer checked every frozen image and reference pair by SHA-256 and matched each saved OCR record to its image and stratum. The mean normalized edit similarity measures how closely each reply matched the frozen transcription. All 55 replies contained text and had zero recorded errors.

| Stratum | Pages | Strict similarity (95% interval) | Word F1 | Replies at the output limit |
| --- | ---: | ---: | ---: | ---: |
| [N105 Greek ostraca](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-b240-paddle-n105-20261221.md) | 22 | 4.60% (3.49%–5.68%) | 0.00% | 1 |
| [L71 Middle French handwriting](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc72-paddle-r100-20261221-l71.md) | 33 | 35.05% (26.95%–42.94%) | 15.79% | 13 |

The headline scores include capped replies. Scoring used zero additional Colab compute units and incurred no API spend. The frozen inputs, staged manifests and saved replies remain available for reproduction. N103 and L72 each still have one saved PaddleOCR reply from this batch. Check live coverage and reuse those replies if the unfinished comparisons resume.
