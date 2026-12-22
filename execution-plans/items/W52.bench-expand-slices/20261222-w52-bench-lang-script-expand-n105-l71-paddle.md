# PaddleOCR-VL-1.6 on Greek ostraca and Middle French manuscripts

Both Colab T4 Standard packs passed their three-page pilots. Checked all 55 staged scan hashes, saved output identities, and frozen image and reference pairs against the benchmark manifest. Both extension strata have Tier 1 ground truth.

## Recovery

- N105 came from `b240-paddle-n105-20261221`, job `20261221-213112561-W52.bench-lang-script-expand-ecb7aa`. The remote pack finished after the connection dropped. The launcher downloaded and copied the complete result before the plan release command failed on the standing item.
- L71 came from `mc72-paddle-r100-20261221`, job `20261221-212156798-W52.bench-lang-script-expand-0e77fe`. The snapshot recovered all 33 L71 pages, 1 of 30 N103 pages and 1 of 40 L72 pages. Keep those partial results for any resumption. Check coverage first and omit L71 from any repeated PaddleOCR run.

The staged packs and local snapshots were retained for reproduction. Offline verification used zero new Colab compute units and incurred no API spend. Score the complete N105 pack and the L71-only subset of the mc72 manifest with `ext_colab_score.py` before adding either result to the site. The standing item remains open.
