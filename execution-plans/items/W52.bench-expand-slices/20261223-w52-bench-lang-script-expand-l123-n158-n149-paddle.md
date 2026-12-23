# First PaddleOCR reads for L123, N158 and N149

The next PaddleOCR batch covers 51 frozen pages. L123 contributes 28 Latin
incunable pages, N158 contributes 10 pages in Latin humanistic book hand, and
N149 contributes 13 Lower Sorbian print pages. The pack combines three first
reads on one runtime so the model loads once. The pinned PaddleOCR-VL-1.6
revision is `c5630abae1d940eafe0697512a0325494b02ab42`. Use T4 Standard with L4
fallback, priority 3 and rank 100. The batch uses existing Colab compute units
and has no API charges. The payload contains frozen page images, image
identifiers and runner files for the owner's private Colab. References stay
local for scoring.

Verified all image and reference hashes in Models and its Archive Test mirror.
The staged pack `l123-n158-n149-paddle-r100-20261223` contains 35,627,152 image
bytes. All 51 staged image hashes match the frozen manifest. Each stratum
contributes one pilot. The staged candidate matches the tracked configuration
and none of the 12 active PaddleOCR packs covers these strata. The selected
manifest SHA-256 is
`9559d07213ea5a652667f990283cae5577aca1d0e2a7c0d44f2de009484ec7cb`.

For scoring, disclose N149's Tier 2 human-edited reference. L123 and N158 use
Tier 1 references. Both Latin draws overlap CHURRO-DS. The source notes exclude
models with documented overlap, including PP-OCRv6 on L123 and HTRomance-trained
readers on N158. PaddleOCR-VL-1.6 is the distinct pinned comparator. Its exposure
to these sources is unknown. Match terminal replies to the frozen page IDs and
record pilot and output-cap behavior before publishing aggregate scores.

Agent Manager accepted job
`20261223-095413036-W52.bench-lang-script-expand-9c2419`. It was waiting for
a GPU at verification. Collect and score it locally when the job finishes.
The 13 planner and consolidation tests passed. The packer's optional local
fetch test is refused by its unattended-mode guard. This slice verified
staging directly and has no results to fetch yet.
