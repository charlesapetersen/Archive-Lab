# First PaddleOCR reads for L132-L136 and N163-N171

Twelve frozen strata (L132, L133, L134, L135, L136, N163, N164, N165, N167,
N168, N170, N171; 274 pages, 198,612,991 image bytes) had no scored or queued
read. All pages passed image and reference hash checks. None carries a Colab
source or exposure hold.

Agent Manager queued `20261223-190222904-W52.bench-lang-script-expand-8752bf`
as `l132-l136-n163-n171-paddle-r100-20261223`: PaddleOCR-VL-1.6 at revision
`c5630abae1d940eafe0697512a0325494b02ab42`, priority 3, rank 100, T4 Standard
with L4 fallback. It uses existing Colab compute units, with no API charges.
References stay local. Pilots: `cs-wikisource-simacek-1901__p046`,
`liege-mali-arabic-epitaphs__liege-25839`, `assamese-reader-1905__as-009`.
The frozen subset manifest SHA-256 is
`beefa22ea59b9adcf1bc2ca37619e0e98f28a8d7b6d0cffbc93ae78e62fe685b`.

Keep the staged pack and
`ArchiveSuiteRehearsal/W52.bench-lang-script-expand-l132-l136-n163-n171-paddle-r100-20261223/`
for collection. After import, check the three pilots, match every reply to the
frozen manifest and score locally, counting capped, empty or failed replies.

At queue time every complete imported result already had a score (only partial
pilot pages did not), and the running and waiting jobs needed no action.
