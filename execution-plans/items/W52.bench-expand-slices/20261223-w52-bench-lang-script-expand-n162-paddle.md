# First PaddleOCR read for N162

The pack covers all 15 frozen rectos of medieval Arabic correspondence
from Lower Nubia. It gives this Tier 1 reference stratum its first
PaddleOCR-VL-1.6 comparison at revision
`c5630abae1d940eafe0697512a0325494b02ab42`. The Colab planner found no
other eligible first-read PaddleOCR stratum to pair with N162. L124
remains local under its source access terms. Use priority 3, rank 100,
on T4 Standard with L4 fallback. The warm queue can reuse setup. The
run uses existing compute units and costs zero dollars in API charges.

Verified all 30 image and reference hashes in both preserved input
copies. The staged pack `n162-nubian-arabic-paddle-r100-20261223`
contains 4,418,541 image bytes, the pinned candidate and runner files.
Reference transcriptions stay local. The frozen subset manifest digest
is `61f71e68b7e186e380d880b24b2f70934f0bfde60c2fecd16413353e97e02594`.
The three distinct pilot images span short, median and long references.

After import, verify the pilot outcomes and the identity of all 15
terminal replies before scoring. Count empty, capped or failed replies
in the strict score. Keep the verified input copies and staged pack
available for reproduction and collection.

Agent Manager accepted job
`20261223-122829041-W52.bench-lang-script-expand-737b85`. All 13 batch
planner tests passed, and the staged manifest, candidate and image hashes
matched the frozen inputs. Scores are pending.
