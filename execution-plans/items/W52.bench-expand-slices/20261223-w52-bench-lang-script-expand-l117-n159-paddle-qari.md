# PaddleOCR and Qari reads for seven frozen extension strata

PaddleOCR-VL-1.6 measures five strata spanning Renaissance Italian print
(L117, 20 pages), Arabic naskh (N153, 26), Newton's Latin holograph (N156,
20), Arabic parchment (N159, 20), and Sundanese almanac print (L127, 30).
Qari v0.3 2B measures Arabic naskh and parchment (N153 and N159) and two
Persian naskh strata (N151, 13 pages and N154, 10) as an Arabic-script
transfer comparison. Qari's complete training membership is unknown, so
the OpenITI results retain their exposure caveats.

Use one pack per reader and three distinct pilot strata per pack. T4
Standard serves PaddleOCR at rank 100 and T4 High-RAM serves Qari at
rank 200, both priority 3 with L4 fallback. Qari uses the existing
pinned 2800-pixel configuration. The 69-page Qari pack already occupies
373 MB of the 450 MB pack budget. The two runs use existing Colab compute
units, with a recorded account balance of 2,261.19 CU before staging
and zero paid API spend. Private reference texts are used only for local
verification and scoring.

All selected image and reference hashes were verified in the private
Models store and its Archive Test mirror. The initial local staging also
contained 19 L124 Kaytetye pages. Nyingarn limits third-party access, so
the initial pack was moved out of the Colab packs directory before
submission and L124 was excluded from the replacement. Keep L124 on a
local machine for future OCR until permission for cloud processing is
established. [Nyingarn access conditions](https://nyingarn.net/terms-and-conditions/)

| Pack | Pages | Image bytes | Selected manifest SHA-256 | Agent Manager job |
| --- | ---: | ---: | --- | --- |
| `l117-n159-paddle-r100-20261223b` | 116 | 115,514,771 | `9e6756fb4c9474daac471dcc2c68c1fe53fd84829cf07a1eb1ee5f53fbff4dfb` | `20261223-094438612-W52.bench-lang-script-expand-fd7d20` |
| `n151-n159-qari-r200-20261223` | 69 | 373,005,779 | `9f2678fe9a540cd3a2f2342481044e35cac82767ad27eaf3444503c6538beb20` | `20261223-094445523-W52.bench-lang-script-expand-eb75b8` |

The staged images, page IDs, candidate files and three pilot rows per pack
match the frozen inputs and pinned configurations. The private Drive
destination was verified. The live queue had no matching reader–stratum
pairs before submission. After submission both jobs were queued with the
expected rank and fallback. The consolidation dry run found no eligible
merges. No model ran in this session.

When the jobs finish, verify the pilot results, match terminal replies
against the frozen identities, and score locally. Carry the Tier 2
reference and exposure caveats through to any result for which they apply.
