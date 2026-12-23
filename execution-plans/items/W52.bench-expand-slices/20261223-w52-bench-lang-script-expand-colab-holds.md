# Enforce two existing Colab benchmark holds

The Colab planner kept recommending two selections that earlier slices had
excluded. L124 (19 Kaytetye pages) stays on the Mac while Nyingarn cloud
processing permission is unconfirmed. The N162 comparison with Qari v0.3 2B
waits for a check of the model's exposure to the edition and Geniza text
mirrors. N162 remains eligible for its scheduled PaddleOCR comparison.
See the [L124 staging record](20261223-w52-bench-lang-script-expand-l117-n159-paddle-qari.md)
and [N162 exposure hold](20261223-w52-bench-lang-script-expand-n161-qari.md).

The planner prints both holds and keeps both strata in coverage totals.
The pack builder rejects the held selections before looking up or staging
images, including when it rebuilds a pack for consolidation. The scratch test
checks a mixed-stratum selection and verifies that neither rejected build
creates a staging directory.

All 15 planner tests passed. The live plan kept all 276 strata in coverage
and left out both held selections. The earlier 89-page PaddleOCR pack had
already been consolidated into mc124 and scored. This slice made no uploads
or inference calls.
