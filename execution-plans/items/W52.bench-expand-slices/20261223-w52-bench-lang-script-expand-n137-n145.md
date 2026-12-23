# First Colab reads for N137, N138, N140 and N145

PaddleOCR-VL-1.6 on the 66 frozen pages fills the remaining gaps for this reader. The draw covers Ancient Greek stone inscriptions (N137, 14 pages), Latvian administrative handwriting (N138, 24), Old Georgian stone inscriptions (N140, 10), and Tibetan newspaper microfilm (N145, 18). BDRC Tibetan OCR on the same 18 Tibetan pages adds a script-specialist comparison. Use the pinned configurations, T4 Standard with L4 fallback for PaddleOCR-VL-1.6, and L4 for BDRC Tibetan OCR. Packs contain 117,797,834 and 60,963,966 image bytes, respectively. Both are within the 450 MB ceiling. These are first reads on exact frozen draws, with $0 API spend and the standing Colab compute-unit reserve.

The offline preflight matched all 66 image and reference hashes in both the private Models store and its Archive Test copy. Keep references local. The previous completed jobs already have measurement cards.

The staged payload check matched all 84 image entries to the frozen manifests, verified both pinned reader configurations and all six pilot selections, and found zero reference files. The 66-page PaddleOCR pack was combined with the waiting 90-page L108–L111 pack. All 156 manifest entries and image hashes, plus the pinned reader configuration, matched the two original packs. Agent Manager reported both resulting jobs queued.

| Pack | Rank | Job |
| --- | ---: | --- |
| `mc122-paddle-r100-20261223` | 100 | `20261223-050857755-W52.bench-lang-script-expand-0dce85` |
| `n145-bdrc-r200-20261223` | 200 | `20261223-050843455-W52.bench-lang-script-expand-c27c7b` |

The live plan showed no remaining unqueued reads on the Colab lane or compatible waiting packs to consolidate. The next pass can score each completed draw from the private Colab replies. Other reader comparisons follow the existing Sherlock cadence.
