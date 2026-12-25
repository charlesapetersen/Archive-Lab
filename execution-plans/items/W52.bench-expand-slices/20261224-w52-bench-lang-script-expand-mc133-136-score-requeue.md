# 2026-12-24: Score mc133, mc135, mc139, N223/N224 Indic and part of mc136; requeue QARI

Offline scoring, `$0`. Standing item stays open. Cards are `ext-<pack>.md` in `segbench-results/bench-corpus/`.

- PaddleOCR-VL-1.6 `mc133` (8 strata, 173p), `mc135` (8, 195p), `mc139` (8, 176p); Indic-OCR `N223`/`N224` (28p).
- QARI `mc136` (job `5a5c85`) hit the 7,200 s runner limit: `L142`, `N176`, `N193`, `N199` (54p) were complete and are scored as a partial pack.
- QARI `mc138` (job `52e046`) failed its pilot 2/3: an `N151` page hit the 8,192-token cap. Added an `N151` pilot hold.
- Queued `mc141` (`7616fe`: `N201`, `N205`, `N206`, 80p) and `mc142` (`0868d4`: `N154`, `N159`, `N161`, `N171`, `N217`, `L155`, 119p), both `r200`, runner limit 14,400 s.
