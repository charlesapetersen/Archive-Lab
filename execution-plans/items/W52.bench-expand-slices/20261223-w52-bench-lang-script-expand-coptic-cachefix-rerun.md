# Coptic Calamari rerun after checkpoint cache isolation

Restage the six frozen Coptic strata from the interrupted run as
`b240-coptic-calamari-cachefix-20261223`. The draw is 140 pages (75,355,077 image
bytes) across N26, N50, N109, N112, N116 and N134. Keep the pinned Coptic ensemble
and the same three pilot pages. The pilot gate checks the patched checkpoint
conversion before the rest of the draw proceeds. All six strata share one pack
to amortize runtime startup. References stay local for scoring. Use T4 Standard
with L4 fallback at specialist rank 200. The queued run uses existing Colab
compute units and no paid OCR API.

All 11 Calamari runner tests passed, including the cold and reused cache
regression that exercises the failure from the previous run.

Verified all 140 staged image hashes against the byte-identical remote manifest
from the previous pack. The three pilot rows and candidate configuration also
match byte for byte. The staged runner matches the patched source in
`a1c60c4e6`. Agent Manager accepted job
`20261223-081403228-W52.bench-lang-script-expand-c44173`.

When it completes, collect the imported replies and require all three pilots to
pass. Match terminal replies to the frozen manifest, score locally, and compare
N26 and N50 with the earlier harness diagnostic (4.79% and 0.62% strict NES).
Record any remaining segmentation or checkpoint errors before releasing scores.
