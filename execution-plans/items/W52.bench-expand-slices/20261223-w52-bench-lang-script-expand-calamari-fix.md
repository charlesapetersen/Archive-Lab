# Coptic Calamari harness: cause found and fixed

Reproduced locally (CPU, no API charges) on the b209e pages with the pinned 5-fold ensemble.

- **Blank and dot replies:** the runner passed grayscale line crops. The OCR4all-trained ensemble expects binarised lines. Crops are now upscaled to 96 px high and Otsu-binarised. Chosen by reading the replies, with no threshold offset and no scoring against reference text.
- **Lost column on p012:** a solid 30 px dark strip at the right scan edge made every row count as ink. Mostly-dark rows and columns in the outer 10% are now blanked before segmentation. p012 gives 42 lines (41 with text).

The queued pack `mc113-coptic-all-calam-r200-20261223` (N109, N112, N116, N134; built with the old runner) was cancelled before it started. The b209e figures stay unpublished.

Resubmitted all six Coptic strata (N26, N50, N109, N112, N116, N134; 140 pages) as
`b240-coptic-calamari-binfix-20261223`, Colab job `20261223-074657682-...-f4c8d8`
(T4 with L4 fallback). To collect: score it, and check that N26/N50 improve on the b209e
figures before consolidating any of the six.
