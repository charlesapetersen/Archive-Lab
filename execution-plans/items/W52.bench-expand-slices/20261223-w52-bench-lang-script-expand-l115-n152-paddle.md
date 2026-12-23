# First PaddleOCR reads for L115, N147, L121 and N152

Use one pack for the four frozen strata awaiting a first PaddleOCR-VL-1.6 read.
It contains 89 pages: Spanish refugee letters (L115, 27), Yiddish print
(N147, 40), Nukuoro print (L121, 12) and Ogham inscriptions (N152, 10).
The 50,118,570-byte image payload uses a pinned PaddleOCR-VL-1.6 revision
(`c5630abae1d940eafe0697512a0325494b02ab42`). Run on T4 Standard with L4
fallback at priority 3, rank 100. The run uses existing Colab compute units
and incurs $0 API spend. The references stay local.

Verified all 89 frozen image and reference pairs in both the private Models
store and its Archive Test mirror. Verified every staged image hash,
the exact page identifiers, three distinct pilots from three strata and
the pinned candidate configuration. The existing 895-page benchmark was
outside this draw. The frozen selection SHA-256 is
`37c82451f8788e5536bac1bbc8e2ed6bd64f7512b6c2fc7068739c665ed77237`.

Automatic approval review rejected the queue submission because it required
explicit chat authorization for these scans and the private Colab destination.
No job was created. Keep the staged pack `l115-n152-paddle-r100-20261223` and its
local selected manifest. After approval, check for newer scores and duplicate
jobs before queueing. Collect the pilot and terminal results, match them to
the frozen page identities, and score the four strata locally.

## 2026-12-23 — Queued

The 2026-12-23 walkthrough settled that standing permissions cover this pack, so the authorization block above
is closed. Job `20261223-093337411-W52.bench-lang-script-expand-cfa009` (rank 100) was found queued. Verified
all 89 staged image hashes against the pack list and the frozen extension manifest. Scores are pending; collect
and score as described above. Do not queue the pack again.

## 2026-12-23 — Consolidated

Agent Manager moved these pages into [mc124](20261223-w52-bench-lang-script-expand-mc124-paddle.md).
Collect scores from the replacement job ending `36d410`.
