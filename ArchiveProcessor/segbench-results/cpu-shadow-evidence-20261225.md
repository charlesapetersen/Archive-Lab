# CPU geometry/text shadow evidence ahead of VLM segmentation and note linking

**W52.proc-local-cpu-shadow-evidence (LOCAL_MODEL_INTEGRATION.md Slice D) · 2026-12-25**

## Disposition — shadow wiring shipped; automatic gating retained OFF

Per `LOCAL_MODEL_INTEGRATION.md` Slice D (*"Retain the current rules where the measured automation bar is
unmet"*), this slice wires cached CPU geometry/text shadow evidence into the segmentation and printed-note
queues in **shadow-only mode** (`WindowSegmenter.shadowGatingEnabled = false`, `plan_2d_tiles(prune_empty_tiles=False)`,
no unmeasured CPU line substitution in `PDFGenerator`):

1. **What is wired and active in shadow mode:**
   - `CPUPageGeometry` / `CPUPageGeometryCache` (`ProcessorCore` + `ArchiveProcessor`): captures ordered
     normalized line geometry from `IndraTinyClient` and `VisionClient` keyed by
     `PageVisionCache.FileIdentity` + rotation.
   - `SegmentationShadowEvidence` + `WindowSegmenter` + `OCRProcessor+WindowSegmentation`: attaches cached
     CPU geometry to `PageInput.shadowGeometry`, computes per-gap continuation shadow evidence (consecutive
     margin folios, matching normalized running header, mid-sentence body continuation) and window deferral
     schedules, and logs `SegmentationShadowEvidence.Telemetry` after each segmentation run while running
     all windows unconditionally by default (`shadowGatingEnabled = false`).
   - `PrintedNoteLinkShadowRouter` (`ProcessorCore`) + opt-in `plan_2d_tiles(prune_empty_tiles=True)`
     (`note_link_vlm_common.py`): models target-gated page routing + empty-tile CPU line-box pruning for
     offline/benchmark evaluation without altering existing frozen packs or app PDF output.

2. **Why automatic gating stays OFF on current evidence:**
   - On the sealed 3-box segmentation shelf (`box-01`–`box-03`, 216 pages), all 8/8 deferred overlapping
     windows were promoted back by the safety gate (`skipped_shadow_windows = 0`), so deferral saved zero
     windows on the sealed shelf; the only 2/75 windows saved (17.45 s) were all-fixed windows beside
     confirmed box/folder labels. Enabling automatic deferral without held-out evidence of skipped deferred
     windows (and without persisting planned-window sets across resume) would risk dropping a document start
     or breaking resume/progress accounting.
   - On the untouched 7-book endnote panel (`1,745` pages), existing `W52.proc-note-link-def-and-router`
     target gating already accounts for 3,591 of 3,617 tiles saved vs whole-book VLM (3,361.47 s); empty-tile
     CPU line-box pruning adds only **26 tiles (0.14% of target-gated tiles, 26.38 s)** on top of target
     gating. Substituting unmeasured Indra Tiny / fast-Vision lines into `PDFGenerator` was explicitly
     withheld so output PDFs remain deterministic and unchanged.

## Offline held-out replay

Evaluated via `ArchiveProcessor/scripts/segbench/cpu_shadow_evidence_eval.py`
([aggregate JSON](cpu-shadow-evidence-20261225.json)) using the Python plain-text parity implementation of
the pre-registered rules (cached Vision/Indra box geometry is exercised in Swift unit tests in
`CPUPageGeometryShadowTests`).

### 1. Sealed 3-box segmentation shelf (`box-01`–`box-03`, 216 pages)

Independent reference: ChatGPT + Gemini cloud consensus (`W46.seg-general-eval-ship`).

| Split | Windows (base → gated) | Fixed skipped | Shadow skipped | Wall time (s) | Proposals identical | Raw exact | Missed starts | False splits | Checks |
|---|---:|---:|---:|---:|---|---:|---:|---:|---:|
| **Sealed shelf (3 boxes, 216p)** | 75 → **73** | 2 | 0 (8/8 promoted) | 1,258.92 → **1,241.47** (−17.45 s) | **Yes** | 92.93% → **92.93%** | 4 → **4** | 0 → **0** | 139 → **139** |
| Dev context (`box-04`–`box-05`, 144p) | 50 → **48** | 0 | 2 (4/6 promoted) | 905.70 → **877.76** (−27.94 s) | No (−6 checks) | 47.79% → **47.79%** | 1 → **1** | 3 → **3** | 119 → **113** |

### 2. Untouched 7-book printed-note-link panel (`untouched-2026-12-20`, 1,745 pages, 105 frozen refs)

Independent reference: frozen blind endnote links across 6 endnote books + 1 no-notes control
(`W52.proc-note-link-def-and-router`).

| Arm | VLM tiles | Incremental saved vs prior arm | VLM inference (s) | Exact (/105) | Wrong | Duplicates | Control FP | Pruned tiles w/ markers |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Whole-book VLM (`all`) | 22,351 | — | 22,327.29 | 51 | 3 | 0 | 0 | — |
| Existing target-gated VLM (`targets`) | 18,760 | −3,591 vs `all` (−16.07%) | 18,965.82 (−3,361.47 s) | 51 | 3 | 0 | 0 | — |
| **Opt-in CPU empty-tile prune** | **18,734** | **−26 vs `targets` (−0.14%)** | **18,939.44 (−26.38 s)** | **51** | **3** | **0** | **0** | **0 / 26** |

Zero markers were lost on any of the 26 pruned empty tiles (`0/26` on the untouched 7-book panel; `0/62`
on the 8-book development panel).

## Rollback & boundaries

- All automatic gating defaults to OFF (`WindowSegmenter.shadowGatingEnabled = false`,
  `plan_2d_tiles(prune_empty_tiles=False)`).
- No source archival files, output PDFs, or resume manifests are altered.
