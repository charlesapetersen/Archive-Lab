# PaddleOCR-VL-1.6 on Coptic pottery letters

Staged `n109-paddle-r100-20261222` for the first PaddleOCR-VL-1.6 read of N109. The draw contains 25 seventh- and eighth-century Coptic letters written on pottery from Western Thebes. The [freeze record](20261222-W52.bench-expand-strata-ancient-gurna-stage.md) identifies the scholarly edition, documents the matching original-script references and records the sealed copies. This run would add a compact generalist comparison for documentary handwriting on pottery.

Verified all 25 staged image hashes, 25 local reference hashes, and the exact frozen rows. The staged manifest includes only the page identifiers, scan paths, image hashes and stratum. The reference text stays local. Pilots cover a short reference (`co-021`), the median length (`co-069`) and a longer reference (`co-123`).

| Pack detail | Verified value |
| --- | --- |
| Scan payload | 4,646,920 bytes |
| PaddleOCR-VL-1.6 revision | `c5630abae1d940eafe0697512a0325494b02ab42` |
| Candidate configuration SHA-256 | `fb0e9c8f2154730af49ca777303fbd6a456445b9146e43c34f15956d4088cd14` |
| Selected frozen manifest SHA-256 | `b72e4e46c87998171c8cbd0fa6e2253937c6930dd7bc0e1f31ca9b143c0c7a42` |

The Colab lane showed one running and 51 queued jobs, so this pack is ready for a compatible rank-100 T4 Standard batch once capacity allows. Recheck the planner for overlapping page and reader coverage before submitting. GPU pilots, collection and scoring remain pending. Staging used zero Colab compute units and incurred no API spend.

Keep the private staged pack and its matching `ArchiveSuiteRehearsal/W52.bench-lang-script-expand-n109-paddle-r100-20261222` directory. The 12 batch-planner tests, the 30 offline Colab CLI tests and the pack bundling test passed. The pack suite's fetch test was refused by the unattended guard.
