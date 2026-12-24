# Hold N163 on QARI-OCR and requeue N171 · 2026-12-24

Job `ba21ea` (`n163-n171-qari-r200-20261223`) exited `rc=1`: the pilot answered 2/3 pages, because
`liege-mali-arabic-epitaphs__liege-25806` (N163) ran to the 8,192-token cap, so no full run followed.

- Added `('N163', 'qari-ocr-v03-2b')` to `SPECIALIST_PILOT_HOLDS`.
- Requeued N171 alone (13 pages) as `n171-qari-r200-20261224`, job `98a93f` (`p3 r200`). Unscored.
