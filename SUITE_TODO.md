# Archive Suite — working to-do queue

The **near-term** to-do queue for both apps (see root `CLAUDE.md` §Docs & backlog convention). Long-term
ideas live in each app's `POTENTIAL_FEATURES.md`; detailed in-flight plans live in `execution-plans/`
(indexed below, deleted when shipped). Full-codebase review: the paced method in `REVIEW.md`. Unattended /
autonomous runs: `ops/autonomous/README.md` (durable plan → self-resume daemon), which drains this queue one
bounded item per fresh session.

**This file holds only OPEN items.** Completed work moves to [`SUITE_TODO_DONE.md`](SUITE_TODO_DONE.md) —
2026-08-01, when 47 open items were buried among 160 done ones in a single 3,580-line file. When you finish an
item, **move its whole entry there** rather than ticking it in place; the completion note and its commit still
belong in the same commit as the code, exactly as before. **That file is append-only (since 2026-10-08,
`W35.done-union`):** add the entry at its END, naming its section on the header line (`· §<section>`) and closing
with its own `  <!-- /<TAG> -->` line, and never edit an entry already there — `.gitattributes` gives it
`merge=union`, which is safe only for appends. The rule and the reason are in that file's header.
⚠️ Two scripts read the archive and will mis-report if it is renamed or moved without them:
`ops/autonomous/next-queue-item.sh` (a `(blocked-on: …)` prerequisite archived there must still resolve as
done, or its dependents block forever) and `ops/autonomous/check-tracker-sync.sh` (which treats live + archive
as one logical tracker — comparing only this file made the drift it exists to catch invisible).
Paths repo-root-relative; Reader source = `ArchiveReader/macOS/Sources/ArchiveReader/`,
Processor source = `ArchiveProcessor/macOS/Sources/ArchiveProcessor/`.

Legend — effort S/M/L · risk low/med/high · **needs:** none | gui (drive app at runtime) | owner
(account/manual) | corpus-write (safety-sensitive).

## ⭐ PRIORITY ORDER lives in the plan, not in this file's section order (reset 2026-08-16)

**The section order below carries NO priority meaning.** Work order is the `### TIER 0…6` blocks under
`## WORK QUEUE` in `.maintenance/AUTONOMOUS_PLAN.md`, which is also what `next-queue-item.sh` reads
top-to-bottom. This file stays the tracker of record for *detail*; the plan holds the *order*. One place
each, so they cannot drift.

**Why it was reset (owner, 2026-08-16).** Three superseded schemes had stacked up here and every one of them
had decayed: the `P0`/`P1`/`P2` buckets (2026-07-09), the `⭐ TOP PRIORITY — pre-flight for a 2-week
unattended run` banner (2026-07-16), and `Wave 23 — TOP OF THE DRAIN` (2026-07-29). Nine headings held zero
items and zero prose; the ⭐ banner was empty while pointing at nothing; Wave 23's "drains first" outlived its
own condition, which this repo's `CLAUDE.md` records as MET on 2026-08-01. Meanwhile the plan's queue had the
**newest and highest-consequence items last**, because they were appended: a session would have worked six LOW
Wave-23 follow-ups before reaching `W30.dr-walkthrough-anchor`, the one open item that can permanently lose a
decision the owner is owed. The dead headings are deleted; the ones that still carry a completion record are
left alone.

**The premise it was set on:** no app in the Suite is in use until all of this work is done, and all four
eventual uses are in scope (bulk OCR · Notes + Zotero · Reader triage · phone capture). So no use case ranks
the work; irreversibility, honest gates and verification leverage do. The reasoning is written out in full at
the head of the plan's `## WORK QUEUE` — read it there before re-ordering anything.

## Processor build/test gate follow-up (found 2026-08-12)


## Autonomous daemon — handoff integrity (2026-08-13)


## Autonomous daemon — document budgets (owner, 2026-08-12)

## 🎯 Project focus & ON-HOLD areas (owner, 2026-07-09)

**Focus now:** the **wired (USB) + wireless (LAN/Wi-Fi) phone↔Mac transmission** path and the **Android**
companion — plus the core Mac pipeline (OCR/tag/PDF/finalize) and the Reader, which continue as normal.

**ON HOLD — maintain-only** (mirror shared-contract changes so they don't rot, but **no new feature
development, and NOT a code-review or bug-fix target**; keep them compiling):
- **iOS companion** — `ArchiveProcessor/ArchiveCaptureiOS/`. Parked 2026-07-18, **revived by W40.i1
  (2026-10-21)**: it builds again and the health gate builds it (`ios-build`, generic simulator destination,
  no simulator runtime needed). Its revival work is W40.i2-i5 (parity with Android, the E2E, the borrowed
  phone); until those land, the maintain-only rule above still applies to it.
- **Cloud (Google Drive) relay transport** — Mac `Net/{DriveObjectStore,DriveClient,DriveAuth}.swift` + the
  `FileRelayReceiver`/`RelayObjectStore` cloud path (incl. the offline `FileRelay` stand-in); both companions'
  `DriveRelayTransport`/`DriveAuth`/`DriveClient`. The `RelayObjectFormat` wire contract stays frozen — only
  mirror it if a focused change forces it.

*Maintain-only* means: if a protocol/SPEC change on the focus path (LAN/USB, Android) requires it, mirror the
minimum into iOS/cloud so they still build — but don't invest effort or reviews there. **Code reviews + fixes
concentrate on:** LAN transport (`Net/CaptureServer.swift`, `CaptureReceiver`, non-Drive `Net/`), USB
(`Net/USBBridge.swift`), the **Android** app (`ArchiveCapture/`), and the Mac pipeline + Reader.

## Active execution plans (`execution-plans/`)
- `items/<TAG>.md` — per-item progress notes (checkpoints, session notes, saved-draft branches), one file per
  open item, deleted when it ships; the item's entry here carries only a `Notes:` pointer (W35.item-notes).
- Every active top-level plan here carries a `<!-- plan-manifest -->` (child tags + `closeout:`) and is linked below;
  runbooks and decision records say `<!-- plan-status: reference -->`. `check-plan-sync.sh` checks it and
  plan-edit.py Gate 5 refuses a closeout while a child is unfinished (W52.ops-plan-completeness-guard).
- `benchmark-corpus/` — **SHIPPED 2026-10 (W43, Archive Processor's OCR bench)**: kept for runtime `btp-datasets.tsv` and stratum reference (`00-plan.md`).
- `processing-review/` — **REVIEW DONE 2026-11-06 (W46, Archive Processor)**: `13-stage-rules/` and `measure-reviews/` stay as live reference for `W46.measure-review` and Settings route generation.
- `integration/` — **SHIPPED (W42.int, the suite)**: Mac stages done; only post-1.0 `W42.int-s7-standalone` remains.
- `containers/` — **SHIPPED (W47, all three apps)**: core container work done; `00-plan.md` kept as reference for 2.0 `W47.item-fields-inference`.
- `segmentation/` — **SHIPPED (W36, Archive Processor)**: kept for metric/label reference cited by `segbench/` scripts.
- `verification-phase/` — **APPROVED 2026-10-04 (W40, all three apps + both companions)**: the phase after the
  build queue — honest gates, the iPhone companion revived, feature ledgers that replace checkboxes as the
  measure of done, end-to-end rehearsals on copies of real material, tool-based bug finders, the owner's guided
  sessions, then a release candidate. `00-owner-plan.md` (owner-facing) + `01-daemon-plan.md` (daemon detail).
- `v1-release-readiness.md` — **APPROVED 2026-11-28 (`W50.rc`, updated 2026-12-02)**: release-readiness
  plan for Archive Suite **1.0.0** — Apple Developer Program notarization + TestFlight, signed Android Release APK,
  Gemini 3.8 Flash subscription benchmarks (`W46.model-sweep-owner-gemini`), clean-VM Release DMG smoke test,
  cross-family pre-RC review and ledger reconciliation, doc/onboarding sync, Closed Beta (`1.0.0-beta.1` → `1.0.0-rc.N`)
  with 3–5 historians, then Public `1.0.0`. Items in §"Archive Suite 1.0 release readiness — W50.rc".
- `v1-tier2-hardening.md` — **APPROVED 2026-12-06 (`W50.rc2`, Tier 2 pre-1.0 hardening)**: three additive pillars
  running in parallel with owner `1.0.0-beta.1` dogfooding and gating `W40.h4` via `W50.rc2-tier2-signoff` —
  (A) paced cross-family S1/S2 code audit across unreviewed/non-delta subsystems (any two distinct families among Claude,
  Codex, and Gemini) + closing the pending non-Codex `W50.rc-reverify` sign-off, (B) pilot-first off-screen Tart VM
  model-driven exploratory runs ("AI dogfooding"), and (C) completing the deferred scripted `W50.rc-reverify` matrix &
  5 broken ledger rows. Upgradeable to Tier 3 later.
- `devonthink-import.md` — **PLANNING (Archive Notes; HIGH-risk, Tier-2 + reconciliation gate)**: import the
  owner's personal **DEVONthink 3** database (`~/Desktop/Scholarship/1000 Research Database.dtBase2`, ~7.5 GB,
  internal "Meritocracy Project", ~40k rtf/rtfd/txt notes+excerpts; + `Photo Database.dtBase2` for cross-DB photo
  links) into Archive Notes, losslessly. 3-stage offline pipeline (JXA extract →
  frozen JSON manifest → pure transform → materialize a **fresh** store) + a stop-on-flag verification gate.
  Owner decisions locked (2026-07-17): text notes+excerpts incl. embedded images; archival `file://` →
  durable `archivereader://` Reader links; **primary + additional dates**; pointer-notes → a **Related-notes**
  section. Net-new Notes work: multi-date model (per-date timeline index rows) + Related-notes. Correctness
  core = replicants (shared `uuid` → memberships) vs near-duplicates (different `uuid` → date consolidation),
  and the link-conversion contract (nothing survives as `file://`/`zotero://`/`x-devonthink-item://`; only
  internet URLs stay `://`). See §9 open decisions + §8 owner prerequisites (a Reader root over Archival Photos).
- ~~`bench-expand-goals-plan.md`~~ — **SHIPPED 2026-12-20 (`W52.bench-goals-close`); plan deleted** per the "delete a shipped plan" convention — `git log -p -- execution-plans/bench-expand-goals-plan.md` for the text.
- `colab-dec27-finetune-plan.md` — **ACTIVE (updated 2026-12-17 for Colab 20x plan, 2,000 CU expiring 2027-01-15)**: fine-tuning & open-weight GPU execution plan (`1A` note-link 4B v3, `1B` definition reader 4B, `1C` segmenter probes/pilots, `1D` archive closeout, `2A`/`2B`/`2C` open-weight sweeps). Early stages (`M0`, `P0`, `1A-diag`, `1A-data`, `1A-0`, `1B-gate`, `1C-1` Arm A) are done; `1A-1`/`1B-0`/`1B-1` run under `W52.note-link-colab-1a1-and-1b`. All remaining finite stages (`1A-2/4`, `1A-3`, `1A-eval`, `1B-2/3`, `1C-2`, `1C-3`, `2C-1/2`) are explicitly queued below and gated by the parent closeout item **`W52.colab-dec27-archive-close`**. Contains a `<!-- plan-manifest -->` block at the top; protected by a **`350 CU` reserve floor** against standing breadth sweeps.
- `archiveocr-index-v1-plan.md` — **APPROVED 2026-12-22 (`W52.bench-condensed-index`, reviewed by Astra 6.3 & twice by Opus 5.6)**: condensed, ECI-compatible AI capability benchmark (`ArchiveOCR-Index v1.0`), **all work in 1.0 (zero `W50.v2-release` gate)**, built from `ArchiveOCRBench`'s Tier-1 extension inventory without altering the historian atlas or coverage plan. Stages P1 (`481ddaaa4`) and P2 (`a7ce1985f`) are complete; P3 (`W52.bench-index-tables-pilot`) is active; Stages `I01–I18` decompose parity checks, guards, cluster audit, `bench_progress.py` shortfall view, table prompt, Tables scale-up, gap-fill, out-of-repo private validation (`PV-01`..`PV-12` + denylist guard), non-blocking Apps Script human-audit prep/fold pairs (one owner gate per item), Public Dev Harness, freeze (`W52.bench-strata-plan-complete`), Sherlock/Colab/final evals (`$25–$50` est. API budget, Stanford Gateway + late-stage/EOW subscriptions), and closeout `W52.bench-condensed-index` (`<!-- plan-manifest -->` enforced by `check-plan-sync.sh` and Gate 5).
- `colab-corpus-conversion.md` — **TWO-PHASE PLAN (Phase 1 DONE; Phase 2 APPROVED 2026-12-16 for Stages 1–3, with Sherlock Duo handoff & hard owner pause gate BEFORE Stage 4 PDF assembly)**:
  - **Phase 1 (`W49.colab-corpus-convert`, DONE):** Converted 13,791 `Unread`+`P10` + label pairs onto `/Volumes/Archive Test/Phase 1 Archival Photos` with baseline saved in `test-corpus-baseline.json`.
  - **Phase 2 (`W49.colab-corpus-convert-full`, APPROVED 2026-12-16 for Stages 1–3):** Full ~135k corpus conversion (main corpus + §8 + `/Volumes/Archive Test/CP /To Process : Cold Storage Backup`; Sherlock-first `Qwen3.6-35B-A3B` + `Qwen3.5-9B`, Colab 20x fallback; persistent frontier priority queue for non-urgent `$0` kind-matched subscription upgrades; Whisper on 12 Oral Histories + 17 Jerry Brown WAV masters + 15 Stewart Brand recordings; frontier free-route segmentation + 4-bucket metadata + AI subject tagging on Cold Storage & untagged §8 `JPEGS/`; 734/734 >20-page review locked; `pairs.tsv` `Re-OCRed` dedup; `Vision + PP-LCNet` rotation; OneDrive-safe cleanup + `path-renames.json`; **hard owner pause gate before Stage 4 PDF assembly**; fast batched local assembly), followed by internal-HD swap and `W49.notes-devonthink-import`.
- ~~`despotlight.md`~~ — **SHIPPED (Reader + Processor, Wave 26); plan deleted 2026-08-12 (`W26.plandelete`)**
  per the "delete a shipped plan" convention — `git log -p -- execution-plans/despotlight.md` for the text.
  Removed **all** reliance on Spotlight (`NSMetadataQuery`/`kMDItem*`/`mdfind`) per the owner directive
  2026-08-04 (*"Spotlight is fundamentally unreliable on macOS"*), after a live incident where a dead
  Data-volume Spotlight index made the Reader report *"No Read/Unread-tagged PDFs were found"* over 1,849
  correctly-tagged files. What shipped: an owned read-only `CorpusWalker` in ArchiveCore as the Reader's
  Release discovery path (replacing ~80 lines of `PendingWrite` Spotlight-lag masking, with honest `.failed`
  vs `.emptyButReadable` states); `CorpusWatcher` (FSEvents — **verified** to report xattr-only tag writes) +
  a `LibraryIndex` SQLite warm start; and the Processor's tag vocabulary, the fixture scripts' `mdimport`/
  `mdfind` polling, and the docs. Measured read-only on the real corpus: **123,028 files / 102,478 PDFs walked
  in 10.15 s single-threaded**, which is why it was safe. The plan's **declined designs** survive in
  `SUITE_TODO_DONE.md` §"Wave 26 — DECLINED DESIGNS"; the completion audit is `./ops/despotlight-audit.sh`.
  The final follow-up, `W26.oracle-fu1`, shipped 2026-08-19; the completion record is under **Wave 26** in
  `SUITE_TODO_DONE.md`.
- ~~`archive-notes/09-gap-closure.md`~~ — **SHIPPED 2026-10-11, plan deleted (W9.e4)** (Archive Notes post-ship
  reconciliation, Phases A–E). Its deferrals and deviations moved to `archive-notes/00-overview.md` §17, which
  remains the retained interface contract; completion records are under §W9 in `SUITE_TODO_DONE.md`.
- ~~`autonomous-2wk-hardening.md`~~ — **SHIPPED 2026-07-16/17** (all 12 workstreams; see the DONE rollup above
  + `ops/autonomous/README.md` for the mechanisms, and `ops/autonomous/tests/prove-*.sh` for the proofs). Plan
  deleted per the "delete a shipped plan" convention — git history keeps the detailed Progress log.
- ~~`openai-chatgpt-provider.md`~~ — **SHIPPED (Processor, W13.oai-1/2/3)**: OpenAI/ChatGPT as a first-class
  provider — (1) native `LLMProvider.openai` (model list + param-family adapter + onboarding/validation/cost,
  routed through the reused `OpenAICompatibleClient`) and (2) a one-click **OpenAI gateway preset**. All
  daemon-buildable sub-tasks landed (build-verified, additive + opt-in, default provider unchanged); the
  live-key OCR smoke + OpenAI Batch API (Phase 4) remain the **keyed/owner tail** (see the keyed-tail note in
  Wave 13 + Daemon Report). **Plan deleted on ship** (git history keeps it).
- ~~`local-agent-cli-provider.md`~~ — **SHIPPED (Processor, W13.cli-1…4)**: drive OCR/tagging through a locally
  installed, subscription-authenticated CLI (**Claude Code + Gemini CLI + OpenAI Codex CLI**, first-class) with no
  API key — additive `localAgent` config sibling to the gateway (`localAgent > gateway > direct` selection),
  validator + guided wizard + subscription cost pane + full pipeline wiring, all gated unattended at $0 via a
  committed fake-CLI harness. **Plan deleted on ship** (git history keeps it); the real-CLI live smoke +
  gemini/codex install remain the keyed/owner tail (see **Provider expansion (Wave 13)** + Daemon Report).
- ~~`archive-notes/` (00a, 01–08)~~ — **SHIPPED** (NEW APP: Archive Notes, W0–W8). The per-wave plans were
  **deleted on ship** (git history keeps them). `execution-plans/archive-notes/00-overview.md` is **RETAINED** as
  the authoritative interface contract (§2 locked decisions, §5 front-matter schema, **§16 Interface Contract**
  cited by `ArchiveNotes/CLAUDE.md`). **Kept permanently** per owner decision (2026-07-29): neither folded into
  `ArchiveNotes/CLAUDE.md` nor promoted to `SPEC/`, and exempt from the delete-a-shipped-plan convention (stale
  cleanup pointer removed 2026-12-17).
- ~~`index-parallelization.md`~~ — **SHIPPED** (parallel+batched index build + bm25 ranked search +
  search-during-index refresh). Plan deleted.
- ~~`index-pruning.md`~~ — **SHIPPED** (gated content-index pruning). Plan deleted.
- ~~`decades-date-facet.md`~~ — **SHIPPED** (decade date facet). Plan deleted.
- ~~`reader-smart-folders-scoped.md`~~ — **SHIPPED** (smart folders as scoped root). Plan deleted.
- ~~`reader-gui-test-harness.md`~~ — **SHIPPED** (W7.1–W7.5). XCUITest target, accessibilityIdentifiers,
  DEBUG-gated fixture-root override, `make-gui-fixture.sh`, initial test suite (navigation, tag cloud,
  viewer, preview, filter, sort, degrade). Plan deleted.

## Owner-reported bugs (2026-08-02) — follow-ons

## Wave 26 — de-Spotlight the suite (owner directive 2026-08-04) — plan DELETED (`W26.plandelete`)

Every Wave 26 item has shipped. The wave's background (the 2026-08-04 incident, the measurements behind the
design, the `getxattr`-not-`access` probe rule, the cloud-storage `setiopolicy_np` per-thread requirement, the
§7a stress-pass notes and the per-item ship notes) moved verbatim on 2026-10-21 (`doc-fix`) to
`SUITE_TODO_DONE.md` §"Wave 26 — background, moved from SUITE_TODO.md". Still open there for the owner, not
decided: whether `IOPOL_SCOPE_PROCESS` should also stop `PDFTextExtractor`/`ContentIndexer` downloading
dataless files.

## Known-issues work — Wave 23 (Codex full-suite review; owner-commissioned 2026-07-29)

All 34 findings of the owner-commissioned Codex review (2026-07-29, baseline `bfcb38e`) and the page-reveal
follow-up are in `SUITE_TODO_DONE.md`. ⛔ Do NOT restore a "drains first" marker without a fresh owner decision (he kept the
review pause). ⛔ Do NOT re-promote the candidates Codex refuted or deliberately did not re-report, and do not
re-mine the prior-art branch `wt/codex-processor-bugfixes-20360712`. The section's background (source, routing,
refuted list, prior-art audit) moved verbatim to `SUITE_TODO_DONE.md` §"History moved from SUITE_TODO.md (doc-fix, 2026-11-25)".

### HIGH — all five daemon-AUTHORIZED per item ([`OWNER_AUTHORIZATIONS.md`](OWNER_AUTHORIZATIONS.md)); Tier-2, scratch copies only

### MEDIUM

### LOW

## Provider expansion — Wave 13 (Processor; daemon-buildable) — queued 2026-07-16
The two proposed provider plans, now **elaborated with a "Daemon build plan"** each so a fresh autonomous session
can build them: each sub-task below is **unattended, $0, no key, no GUI** (build clean + fake-CLI/unit tests +
self-review), with the live-key verification split out to a **keyed/owner tail** (below) that is flagged to
Daemon Report, NOT skipped. Do top-to-bottom, one bounded sub-task per session. **OpenAI first (Tier-1, smaller,
reuses the existing OpenAI-format client), then CLI (Tier-2).** New provider changes stay **additive + opt-in** —
never flip the default provider until the keyed live test passes. Legend as above.
*(Both of those plans have since shipped; a third group — **Apple Vision**, owner-queued 2026-08-07 — was
appended at the end of this wave and is the only one with no keyed tail at all.)*

**OpenAI / ChatGPT provider** (plan `openai-chatgpt-provider.md` shipped + deleted W13.oai-1/2/3; Tier-1;
SHARED HOTSPOT = the persisted `LLMProvider` enum, append-only):
**Local Agent CLI provider** (plan `execution-plans/local-agent-cli-provider.md` SHIPPED + deleted at W13.cli-4;
Tier-2; fake-CLI harness made the whole gate unattended-satisfiable at $0 — the daemon-buildable code half
W13.cli-1…4 is COMPLETE; only the keyed/owner tail below remains):
**Keyed / owner tail (NOT daemon-buildable — do not attempt unattended):**
> The *visual* half of these (does the wizard / Settings row / cost pane look right) is now dischargeable in a
> GUI-on / Daemon-Report session via the live sighted loop (`ops/gui/capture-window.sh` + `cliclick` → read the
> shot); only the *live-key / account* halves stay genuinely owner-gated. Don't park a pure visual check on the
> owner as "GUI blocked."
- **⏸️ ON HOLD (owner 2026-07-16) — OpenAI live 2-image OCR smoke** through gateway + native `.openai` (needs an
  OpenAI key). Come back to it. _(Model-ID + pricing `// VERIFY` placeholders are RESOLVED — `openaiModels` is now
  the current GPT-5 generation (gpt-5-nano/-mini/5.4-mini/5.4/5.5) priced per the owner-provided SoCOCRbench
  source; the live-key smoke remains the final ID confirmation, but nothing is blocked on it: the provider is
  additive + opt-in.)_
- [ ] **W13.cli Phase 0 — install `gemini` + `codex` CLIs and confirm entitlements (owner).** (lane: ops) (uses: light) Was buried in a
  prose note with no checkbox, so nothing ever tracked it (owner asked for it to be a real item, 2026-07-16).
  ⏸ **PARKED by the owner 2026-08-13** — *"Park the gemini and codex CLI for now."* Neither CLI is installed on
  the machine (`command -v gemini` / `codex` → nothing; `claude` is at `~/.local/bin/claude`). **Nothing is
  blocked by this**: the fake-CLI harness already covers the whole Local Agent code path at $0, `claude` is
  Phase-0-validated, and the only thing waiting is the final "shipped" stamp on `W13.cli-1…4` plus the
  `gemini`/`codex` invocation details, which stay `VERIFY` placeholders. Do NOT install them, do not chase the
  entitlement spike, and do not re-raise this — un-park it only if the owner asks.
  Install both CLIs, sign in with the enterprise/Edu accounts, and confirm each is entitled to run OCR. Gates the
  real-CLI live OCR smoke for W13.cli-1…4 (the `claude` path additionally can't run inside a Claude Code session —
  nested-session guard). The fake-CLI harness already covers the code path at $0, so this gates only final
  "shipped". | S | low | owner
- Later phases (not now): OpenAI Batch API (Phase 4) + CLI persistent-`stream-json` perf (Phase 4). Land the
  build-verified code first; these gate final "shipped".

**Apple Vision (on-device) OCR backend** — owner-queued 2026-08-07. The FOURTH backend beside direct API /
gateway / Local Agent CLI, and the only one that is **free, offline, key-free and unmetered**: macOS's own
Vision text recognition, either in-process (`VNRecognizeTextRequest`) or via the installed **`mac-ocr`** CLI
(`/opt/homebrew/bin/mac-ocr`). ⚠️ **Prior art to read FIRST: `~/Claude/vision-reader-gui`** — a shipped
SwiftUI front end for exactly this CLI. Take its *recognition* plumbing (`Sources/Runner.swift`: binary
discovery for a Finder-launched app with a bare `PATH`, memoised `locateTool`, per-file invocation for real
progress, the argument list Vision actually accepts; `README.md`: measured throughput ≈3× at the
performance-core count, `--fast` ≈2.6× faster for ~1.7% CER, `--pdf-dpi` barely matters on clean scans).
**Do NOT take its output half** — that app writes a searchable-PDF text layer (`SearchableWriter`/`JBIG2`);
this app's output format is unchanged, the 2-page image+text PDF of `SPEC/tag-format.md`.

## Known-issues work — Wave 14 (cross-app; owner-requested 2026-07-16)
Actionable open items pulled from the three `KNOWN_ISSUES.md` + the Processor streaming-residuals review, ordered
by value. **Android straggler is first (HIGH).** Each notes what's daemon-buildable vs. the keyed/GUI verify tail.
Legend as above.
**Parked — explicitly NOT a Wave-14 work item:** Processor cloud/relay **post-finalize reclassify → duplicate
output** (A11, MED, Drive-milestone) lives entirely in the **Google-Drive relay path**, which is **ON HOLD /
maintain-only** (see §Project focus). Leave parked until the Drive milestone is un-held; do not build it unattended.

## Known-issues work — Wave 15 (shared tag writer; owner-reviewed 2026-07-18)
Promoted from `ArchiveProcessor/KNOWN_ISSUES.md` → "lossless Finder-tag undo must preserve duplicate
occurrences" [MED · shared contract], **bundled with** `ArchiveNotes/KNOWN_ISSUES.md` → the W8-S2 latent
concurrent-write race. Both land on the same `ArchiveCore.CoordinatedTagWriter` choke-point, so the shared
serialization/reconcile layer gets built once instead of paying the shared-Core Tier-2 tax twice.

**Owner review 2026-07-18 settled three questions — do not re-litigate:**
1. **Scope** = bundle the two items (this wave).
2. **Restore semantics** = **occurrence-only**: undo restores the correct *count* of each token; position/order
   is **not** guaranteed (macOS reorders on write and the SPEC already compares as a multiset, so exact-order
   restoration is unobservable and buys nothing).
3. **No persisted undo ledger** — undo stays in-memory/session-scoped, so `TagDelta` needs **no**
   `Codable`/versioning. The CLAUDE.md §12 audit ledger stays unbuilt; it is a separate future item.

**Verified during the review (established facts, don't re-derive):** macOS **does** persist duplicate tag
strings — a scratch probe round-tripped `["A","A","B"]` through both `setResourceValue(.tagNamesKey)` and raw
`setxattr`, so this is a real on-disk state, not theoretical. Forward writes are **already** duplicate-lossless
(untouched tokens kept verbatim + multiset verify) and **color-label undo is already exact**
(`.restoreLabel(Int?)` is a single `Int?` — no multiplicity problem, out of scope). Only the **inverse/undo**
loses occurrences, and closing it needs **both** fixes below: the inverse is computed by `Set` subtraction
(`TagWrite.swift:191-196`) **and** the apply path refuses to re-add an already-present token
(`TagWriter.swift:52`) — fixing either one alone still loses the duplicate.

All five are **Tier-2** (shared audited tag writer) and must **build + test all three apps** (Reader +
Processor + Notes) per the shared-Core rule. All are daemon-buildable ($0, no key, no GUI, no hardware) and
verified on **scratch copies only — never the corpus**. Legend as above.
**Explicitly NOT in Wave 15:** the persisted/versioned undo **audit ledger** (Reader `CLAUDE.md` Safety
Protocol §12 — documented but never built; undo is an in-memory `NavigationModel.undoStack` today). Owner
decision 2026-07-18: undo stays in-memory. A durable ledger is a separate future item and must not be
coupled to this bug.

## Known-issues work — Wave 16 (Processor: LAN credential · run config · paid-batch; owner-reviewed 2026-07-18)
Promoted from three deferred `ArchiveProcessor/KNOWN_ISSUES.md` entries after a code-grounded review. **Two of
the three entries were materially over-stated** — the review's main output was deflation plus a few genuinely
unmet slices. Severities corrected in KNOWN_ISSUES; the scope decisions below are the owner's and are final.

### #6 LAN channel — crypto redesign CLOSED (accepted risk); credential hardening promoted
**Owner decision 2026-07-18: do NOT build the TLS/AEAD redesign.** Rationale, recorded so it isn't reopened:
the payload is photographs of **public archival records the owner intends to publish**, so confidentiality is
near-worthless; the integrity loss is bounded by the Recovery Core Directive (idempotent `(group,seq)`,
originals retained in the visible backup folder, deletions via Trash not `rm`); and it needs a targeted
adversary co-located in the same reading room. Encrypting the transport would change the wire contract on
**all three platforms**, needs a physical iPhone + the `ap_test36` emulator E2E gate, and buys little. **Closed
permanently — do not re-promote LANSEC-5/6/7 (secure transport, companion mirroring, packet-capture harness).**

**But two things ARE promoted**, because they are cheap, Mac-only, and need no wire-contract change:
### #4 process-global processing settings — consolidation, not greenfield
**Corrected severity: HIGH → MEDIUM-LOW.** The headline scenario (a Process Files run mutating an in-flight
Live Capture's settings) is **already impossible** — Live Capture reads and writes zero globals. Two things the
entry claims as missing already exist: `MacOSTagger.stampUnread` is **gone** (it stopped being
`nonisolated(unsafe)` at `5b58da8`, stopped being read by production at W16.cfg4, and was deleted outright by
W16.cfg6-fu on 2026-08-01 — it was never the data race the entry assumed), and `PendingRunRuntimeConfig` is
**already** the versioned, manifest-persisted,
structurally-validated run config the entry asks for. **Owner decision 2026-07-18: extend
`SessionProcessingConfig` to be the single run config** (it already carries 5 of the 6 values) and have
`PendingRunRuntimeConfig` wrap it — **do NOT introduce a third type.**

The residual that justified doing this at all: the env-gated headless test drivers mutated these globals directly.
If a driver ran — **or its `defer` restore was skipped by a crash** — alongside real work, output got the wrong
embedded-image size, wrong column count, or a missing/extra `Unread` tag. That was non-zero **precisely because
the daemon runs smoke tests unattended.** All Tier-2 (file-writing/tag paths); Processor has no unit target, so
verify via the headless drivers + `scripts/test-smoke.sh` on scratch fixtures.

✅ **FULLY CLOSED 2026-08-01 by W16.cfg6 + W16.cfg6-fu.** The six run-config statics went at cfg6 and the last
ambient tagging global, `MacOSTagger.stampUnread`, went at cfg6-fu — so the driver-leak scenario above is not
merely unlikely, it is unrepresentable: **no driver pokes any global**, because none is left to poke. (The
header's mention of `MultiPageReOCRTestDriver` poking `pdfImageMB`/`textColumns` went stale at W16.cfg2, which
migrated it to injection.) The one item still open in this area is the owner-gated concurrent-runs/TSan stress
driver below — it needs live keys or an approved stub OCR backend, and is NOT queued.
- **Deferred (needs owner sign-off, NOT queued):** the concurrent-runs + Thread-Sanitizer stress driver
  (verification-plan items 1/2/4). It needs either live API keys for a genuine concurrent OCR run or an
  **owner-approved stub OCR backend**, and the mutate-Settings-mid-run steps need GUI. Revisit if the stub
  backend is ever approved.

### #5 paid-batch — downgraded to LOW; refactor dropped, tests promoted
**Corrected: MEDIUM architecture/safety → LOW maintainability/test-coverage**, retitled *"typed BatchProvider
refactor + provider contract fixtures."* **Three of the entry's four headline risks are already closed and
regression-tested** (persist-before-next-irreversible-action `+Pipeline.swift:593-613`; partial submission as a
first-class journaled state `OCRProcessor.swift:298` + `+Pipeline.swift:408`; cancel-retains-journal-until-confirmed
`+Pipeline.swift:1466-1470`), and the legacy migration decoder already shipped. The comma-joined Gemini `batchId`
still exists but is now a **derived, no-comma-validated, provably-lossless mirror** — the ordered
`submittedChunkIds` array is the source of truth. **Owner decision 2026-07-18: do NOT build the full
`BatchProvider` protocol rewrite** — it would touch the only code path that spends real money in order to remove
risks that are already gone. Revisit only when OpenAI batch (Phase 4) is actually built.
## Known-issues work — Wave 17 (Live Capture durability; owner-reviewed 2026-07-18)
⛔ **CLOSED by owner decision 2026-07-18 — do NOT re-promote any of these:** the shared
**`RecoverableArtifactTransaction` engine**; the bundled **Recovery screen** (Validate/Retry/Export/**Abandon**); the
**companion-persisted photo UUID** wire migration; and the **conflict/reconciliation UI**. The guarantees are delivered
by other means, consolidation would raise risk, Finder is the recovery surface, and `Abandon` would add a destructive
affordance. The promoted units (`W3.cap-r1`, `-r2`, `-r6`) have shipped. The full review, its five reasons and the
finding that drove it moved verbatim to `SUITE_TODO_DONE.md` §"History moved from SUITE_TODO.md (doc-fix, 2026-11-25)".

## Wave 19 — Notes date-mirror + Quality facet (MERGES/replaces Priority) (owner-reviewed 2026-07-18)
Owner decision from the wishlist review, refined: (a) Notes mirrors its front-matter **date** into Finder tags
(reuse the existing Year/Month/Day/Decade facets — **no** SPEC change); (b) **no author** tags; (c) a **single
rating facet, `Q1`/`Q2`/`Q3`**, that **MERGES WITH + REPLACES the Priority facet** — they were redundant
("how important is this document"). Owner-locked contract: 0–3 scale, **Unrated writes NO tag** (so the wire
only carries `Q1`/`Q2`/`Q3`); `Q3` is highest. Priority is **retired** from public app surfaces and the
phone↔Mac protocol: both companions and the Mac exchange only Q tokens, omitting the field for Unrated.
There is no P alias, migration, or backward-compatibility path. Human-set everywhere, never LLM-emitted:
Notes (front-matter), Reader (edit), Processor's interactive tagging, and the phone companions.
Shared-contract (Tier-2) — SPEC first, then the shared parser, then each app + companions; every code item must
**build + test all three apps**, scratch-only. **This wave REPLACES existing priority UI/plumbing — merge, don't
add a second control alongside.**

## W21 — GUI lane generalization + small hygiene (owner-reviewed 2026-07-28)
**Complete.** W21.vmgui-a…d (one per-app VM table, corpus-free fixtures, Notes and Processor lanes; the gate
rotates one app per run) are in [`SUITE_TODO_DONE.md`](SUITE_TODO_DONE.md).

## Archive Notes — DEVONthink import (owner, 2026-07-17; queued for 2.0, 2026-11-30)

The owner promoted this import from 2.0 into **1.1** on December 5, 2026 (after the 136-item sample pass),
sequenced right after the full 102k corpus conversion (`W49.colab-corpus-convert-full`) and the 1.1 Archive Notes
prerequisites (`W52.notes-multi-date`, `W52.notes-related-notes`, `W52.notes-chip-vertical-padding`). His August 1 condition still applies:
*“We don't want to do that until we're happy with the basic structure of Notes as an app.”* The owner
confirms that condition through `W49.notes-devonthink-ready`. Retain the full import plan as an exception to
the normal plan cleanup convention.

- [ ] **W49.notes-devonthink-import — Migrate the personal DEVONthink databases into Archive Notes [L · Tier-2]** (lane: notes) (uses: build) (blocked-on: W49.colab-corpus-convert-full, W52.notes-multi-date, W52.notes-related-notes, W52.notes-chip-vertical-padding) (needs: owner) — **Owner, 2026-12-09:** the owner confirmed that Archive Notes' basic structure is settled (`W49.notes-devonthink-ready` answered) but does not want the full import yet. Held until he says to start; it still follows the full corpus conversion. — **Promoted to 1.1 (owner, 2026-12-05; unblocked from `W50.v2-release`):** runs after the full 102k corpus conversion (`W49.colab-corpus-convert-full`), the 1.1 Notes prerequisites, and `W49.notes-devonthink-ready`. Build on the verified converter saved in `ArchiveNotes/tools/devonthink-import/devonthink_to_notes.py` and the 2026-12-05 owner decisions in `execution-plans/devonthink-import.md` §§13–14 (skip Trash, keep user numbered tags, map `10 Good`→2★ / `12 Best`→3★, in-place chips, resolve `Photo Database.dtBase2` links to standard `archivereader://` corpus links without importing `Photo Database.dtBase2` as notes, repair spaced `x- devonthink-item://` links and split-spacing OCR, **and merge/carry forward 100% of notes, excerpts, folders, tags, and `archivereader://` links created in Archive Notes during the Phase 1 `Unread`+`P10` test period**, deduplicating against `W49.notes-devonthink-tag-seed` tags) to run the full offline extraction, transformation, combined library build and reconciliation on copies of both databases (~40,000 notes and excerpts + test-period Notes work). [Import plan](execution-plans/devonthink-import.md).

## Owner GUI-pass follow-ups — 2026-07-16 (from the interactive Reader + Processor GUI review)
Surfaced during the owner's live GUI pass. Each is scoped + daemon-buildable unless flagged owner-decision/Tier-2. Legend as above.
### Owner dispositions — Daemon-Report sweep, 2026-07-16
Owner went through the owner-only queue. Recorded here so none of it gets re-surfaced as an open ask:
- **Environment: TCC grants (Accessibility / Screen Recording / Automation) are SET, verified live.** Sessions can
  drive + screenshot the GUI themselves — see `AGENTS.md` → *GUI verification*. The Processor's Keychain
  "Always Allow" is **seeded**, so its GUI launches unattended. ⚠️ **THIS SENTENCE WAS WRONG, and stayed wrong
  for a month — corrected 2026-08-13.** `W21.seed` was worked that day and the login-Keychain prompt **did**
  appear, so the Processor was never actually seeded when this was written. It is seeded NOW. Left in place
  rather than rewritten because it is a dated record of what was believed. **Stop deferring visual checks to the owner as
  "GUI blocked"** — that claim was stale and cost the owner a lot of pointless eyeballing.
## Archive Notes — NEW APP (SHIPPED W0–W8, 2026-07; `execution-plans/archive-notes/00-overview.md` retained)
Owner-specced third Suite app; foundational decisions locked (D1–D10, `00-overview.md §2`). **All waves shipped;
the per-wave plans (`00a`, `01`–`08`) were deleted on ship** (git history + the W0–W8 `[x]` records below are the
account); only `00-overview.md` is retained as the authoritative interface contract. DevonThink informs **only**
the 3-pane browsing shell — everything else (note appearance, link/provenance UI, replication semantics) is
purpose-built for the historian's provenance-first workflow. **R13d removed the former `ArchiveSuite`
marker/exclusion feature; no later convergence work remains for it.** **Confirmed (owner):** the FULL
**ArchiveCore extraction + Reader/Processor migration is W0 — done FIRST** (`00a`), before any Notes-specific work.
### W9 gap-closure — CLOSED 2026-10-11 (W9.e4)

Every Phase A–E item has shipped and `execution-plans/archive-notes/09-gap-closure.md` is deleted; the
completion records are under §W9 in `SUITE_TODO_DONE.md`, and the plan's out-of-scope and deviation lists now
live in `execution-plans/archive-notes/00-overview.md` §17. ⛔ Do not re-file A4 (R13d removed the
`ArchiveSuite` marker on purpose). New Notes gaps are filed as their own items, not under W9.

## Colab month — general segmentation and local document processing (owner, 2026-11-29)

- [ ] **W46.seg-owner-rc-collections — Process several large unseen collections on the 1.0 RC with cloud segmentation to build reusable ground truth for local 2B evaluation and upgrades [S · owner]** (lane: processor,segbench) (uses: light) (blocked-on: W40.h3, W50.v2-release) (needs: owner) — **Owner, 2026-12-09:** moved behind the 2.0 gate. The beta uses model-agreed provisional truth (`W46.seg-general-eval-ship`); these owner-reviewed collection runs remain the human-checked follow-up and feed `W46.seg-general-eval-human-recheck`. — **Owner, 2026-12-06:** replaces the multi-student segmentation packet study (`W46.seg-general-eval-student-handoff` retired; do not send `~/Downloads/document-review-297dcc9042f4863004a677a2.zip` to students). After cutting the 1.0 RC (`W40.h3`), process **4–6 varied unseen collections** (not in the training or screen boxes: aim for correspondence/typed docs, magazines/newsletters/clippings to test `c3`, and at least one handwritten or messy box) through Archive Processor using a **strong cloud segmenter** (e.g., Gemini, ChatGPT, or Claude — independent of both local 2B models) under the normal `c3` article-within-issue rule, completing the blind Flagged Boundary review and skimming the output to fix any obvious splits or merges. **Before starting, designate 2–3 varied collections as a permanent untouched test shelf** (never used for future model training) and the remaining collections as the **upgrade/training pool**. Keep each output folder's `.archivesuite/corrections/gaps-*.json` and the untouched source photo folders intact, then pass back the source/output paths and test-shelf split to unblock `W46.seg-general-eval-ship`. Checklist: `execution-plans/items/W46.seg-general-eval-ship.md`.


- [ ] **W46.seg-general-label-expand — Extend targeted local segmenter training from upgrade-pool corrections where it pays off** (lane: segbench-seg) (uses: light) (blocked-on: W46.seg-general-gap-pilot, W46.seg-general-eval-ship, W46.seg-owner-rc-collections) — Use the upgrade-pool `.archivesuite/corrections/gaps-*.json` records and confirmed local-2B hard-negative disagreements from `W46.seg-owner-rc-collections` / `W46.seg-general-eval-ship` (keeping the 2–3 test-shelf collections permanently sealed out of training) to measure remaining failure modes and whether further incremental fine-tuning pays off on development boxes and the sealed test shelf. Only propose a separate student labeling batch if real upgrade-pool corrections leave a quantified gap worth paying for; otherwise train from the upgrade pool or close with the measured stopping point.


## Document processing review — W46 (owner, 2026-10-20)

The owner paused processing work for a review of the whole approach: `execution-plans/processing-review/00-plan.md`.
The plan's HOLD QUEUE gate `W46.review-done` now holds every segmentation, OCR, dating, layout, text-layer, model and
sweep item: W41.seg-label-clean-fu1, W41.app-local-seg-publish, W43.seg-date-public, W44.reocr-plan, -spec,
-processor and -reader, W43.sweep, W43.farmshare-ocr-more, W43.open-sweep-more, W43.general-sweep-farmshare,
W43.inkling-farmshare, W43.ppocrv6-farmshare, W43.app-guide-refresh, W42.c41-newspaper-scans, W40.d1, W40.d3 and
W40.d4. The Vision OCR integration (W42.int-s1 to s7, not yet filed) also waits on it. The gate replaces the earlier
parking behind W43.sweep-owner-ok, which would have released all of them with the paid sweep. The Processor UI and
bug items (W40.a5, i1-i3, i5, b3, b4, d2, d5, e8, e12, g3) no longer wait on W42.int-done, so the engine can run
them; d2 and g3 still wait on d1. The review files its own work queue in its Phase 4, then the gate is approved.

**Phase 3, the experiments, filed 2026-10-21 (owner: "File Phase 3 items").** 74 items in the audit's rank order
(`execution-plans/processing-review/10-gap-audit.md` §5), after three cluster-infrastructure items that come first.
None waits on `W46.review-done`, which is approved only in Phase 4. Where an item has free arms and a gateway arm,
it is split: `<id>` runs the free arms (open models, the Claude and ChatGPT plan routes) and `<id>-paid` runs the
Stanford gateway arm after it, behind `W46.gateway-models-ok`; each paid item keeps the $3 rule except
`W46.seg-window-modality-paid` (owner-approved, cap $8.00). An owner judgement pass is split the same way: the item
that builds the sheet, a HOLD QUEUE gate that waits on it (so it is not asked before the sheet exists, and the
preparing session judges the timing), then a `-score` or `-lock` item. A `(cluster: farmshare|sherlock)` marker
names an item that needs a cluster; it is not a uses value, because `worker-state.py` and the Agent Manager refuse
unknown ones. Every cluster item waits on `W46.cluster-waves`. Owner gates in the plan's HOLD QUEUE:
`W46.gateway-models-ok`, `W46.sherlock-ok`, `W46.box-ok`, `W46.truth-bias-owner-ok`, `W46.date-cases-owner-ok`,
`W46.mixed-def-owner-ok`, `W46.seg-boxes-named-ok`, `W46.seg-boxes-owner-ok`, `W46.seg-boxes-overlap-ok`, `W46.fix-marks-set-draft-owner-ok`, `W46.marks-core-owner-ok`,
`W46.rta-gold-ok`, `W46.macos27-ok`, `W46.date-audit-owner-ok`, `W46.seg-truth-owner-ok`, `W46.ocr-hands-owner-ok`,
`W46.place-lines-owner-ok` (the last three filed by the 2026-10-30 measurement audit, `execution-plans/processing-review/11-measurement-audit.md`),
`W46.date-undated-owner-ok` (filed by the standing measurement review's first note, `execution-plans/processing-review/measure-reviews/2026-10-31.md`),
`W46.pairs-redecide-owner-ok` (the solver's tie rule for readers, filed by pass 13, `execution-plans/processing-review/measure-reviews/2026-11-11-2.md`; answered 2026-11-11: floor only).

- [ ] **`W46.measure-review` — the standing measurement review: read the new results, refute-check, rework the queue, re-arm [M · standing]** (lane: segbench) (uses: light) (effort: xhigh) (blocked-on: W46.measure-review-due) — Owner, 2026-10-30; **updated 2026-12-02 (Neon review, Decision 3):** require cross-family refute-checking (never the same model family checking its own findings) and scope queue findings to defects that could change an app route, setting, or recommendation; keep below `TIER RC` so it does not preempt 1.0 release work. Standing, never ticked. `ops/agent/measure-review.py` (the upkeep hook) ticks `W46.measure-review-due` in `## RECURRING` after 12 items finish with a result, not counting the review's own corrections (owner, 2026-11-11); the session follows `ops/autonomous/README.md` §"The measurement review", then `measure-review.py done <sha>` and `plan-edit.sh rearm W46.measure-review-due`. Why: `execution-plans/processing-review/11-measurement-audit.md`.
  Latest pass: [pass 27, 2026-12-23](execution-plans/processing-review/measure-reviews/2026-12-23.md), through 573a3d4a6. Twelve completed result items, offline Gemma cross-family review, three new corrections and evidence conditions on seven open items.
- [ ] **`W46.seg-seed47-ab-owner-collections` — Run shipped-c1 and seed-47 side by side on the large collections the owner processes over the next two weeks, then bring the default choice back [S]** (lane: segbench-seg) (uses: light) (needs: owner) — **Owner, 2026-12-16 (after the seed-47 blind check):** "Couldn't we A/B test these as I process some large collections in the next couple of weeks." The blind check (`W46.seg-seed47-blind-check`, closed; result in `ArchiveProcessor/segbench-results/seg-general-eval-ship.md`, "Owner blind check") left the two arms level on the gaps the owner ruled, one false split each, while seed-47 (`c1a8e5ad…312ef9`, the c3 challenger of `W46.seg-general-eval-ship`) flags about 34 fewer gaps per 100 pages. Keep the app's default at shipped-c1 and change no app source (Closed Beta freeze). As the owner finishes each collection, run both arms offline at their frozen thresholds over the same photos with the existing segbench harness, and score each against the owner's final grouping (the saved output after the Flagged Boundary review, plus `.archivesuite/corrections/gaps-*.json`). Report per collection: missed starts, false splits, and review flags per 100 pages. Say plainly that the owner's review was steered by shipped-c1's flags, so a seed-47 error at a gap shipped-c1 did not flag is checked only where the owner fixed it; list those gaps for a short blind look rather than counting them as settled. Do not use these collections for training until the owner designates test-shelf and upgrade-pool collections (`W46.seg-owner-rc-collections` rule). Then put the default choice (keep shipped-c1, or file wiring seed-47 into `LocalSegmenter` with the 18 GB Mac check) to the owner with the per-collection table. Held for the owner: the session needs to know which collections were processed and where they are.
  Measurement review pass 24 (2026-12-17), finding 11: when the per-collection table is written, add the owner-corrected shelf figures beside the originals in `seg-general-eval-ship.md` lines 65–67 and 74–78 (the box-03 40/41 and 22/23 rulings make shipped-c1's false splits 1 and its missed starts 3, and seed-47 gains on both) as bounds, since 5 of the 12 checked gaps were ruled unsure, and correct lines 34–36 ("understates both arms").













- [ ] **W46.ocr-cells-l4-more — more forms-L4 pages with cell truth, then the cell reading beyond the 3-page bank [M]** (lane: segbench-ocr) (uses: light,paid) (cluster: colab) (blocked-on: W50.v2-release) — Split from W46.ocr-family-coverage, 2026-11-17. The only L4 cell truth is the frozen bank's 3 register pages (27 fields; whole 17, table 20, cell 12 of 27, `segbench-results/bench-corpus/regions-cells-20361025.md`). Draw about 20 more L4 ledger/form pages from the 895 at random, draft per-cell truth through the gateway with two readers not under test (2026-10-30: no session reads pages as data), have an assigned reader rule the disagreements on a portable sheet built to the 2026-11-05 sheet rules and **`docs/STUDENT_HANDOFF_STANDARD.md`** (explicit ledger/ditto/blank/crossed-out rules, worked examples, zero jargon, offline verification), freeze a second bank with `regions_cells.py` (relax its one-capability-page check), then read whole/table/cell on Colab (default; Sherlock `PREP_ONLY` fallback) with Qwen3.6 27B and the best reader from the completed `W46.ocr-family-coverage` sweep. The $7 rule applies to the drafting. Progress: `execution-plans/items/W46.ocr-cells-l4-more.md`. **Behind nice-to-have (owner, 2026-11-18); moved to 2.0 (`W50.v2-release`, owner, 2026-11-24):** the cell sheet was declined, not answered; the owner does not know the forms material well enough to rule it (needs an assigned/domain reader before resuming). Drafts ($0.27) and the sheet stay in the bench cache and ~/Downloads/cells-l4-sheet-20261118/.



**Phase 4 done, 2026-11-06 (owner-started Fable session; `execution-plans/processing-review/13-stage-rules/`).** Reconciled with the settings design: its output is
the rule table, one short rule note per stage and the solver's profile test cases, not per-profile decision notes (the
plan's §"Phase 4", rewritten). Twelve notes drafted and verified against every measurement-review pass; the owner's
eleven calls in `14-owner-calls.md` §1 (the settings document beside the output; a "stays on the Mac" switch and no
quality floor; a skipped interview is free on this Mac; Vision for typed and printed pages with the handwriting download
offered; the cascade a route like any other; straighten on, no dewarp or shading; the cluster kit with the continuation
and the handwriting fine-tune ship; no $2.60 personal-key run; second-role dates in the sidecar and the evidence form;
the provisional name rules move to the entity feature; entities on cloud routes always and on the Mac when names rank,
no export yet); the session's picks in §2. `W46.review-done` approved the same day. Filed: the settings build (its own
section above W47), the integration stages (§"Vision OCR's engine"), the app changes and useful-now measurements below,
and the nice-to-have items (§"Nice-to-have, end of project"). Not filed, with the reason: plan-route bench arms
(`seg-locked-plans`, `ocr-plan-chatgpt`; barred by the plan-routes rule, root CLAUDE.md 2026-10-21 and 2026-10-30), a
clippings box (SC0122 is the review's clippings box), the encoding test (already run, `enh-dewarp.md`), the entity
export (POTENTIAL_FEATURES until a user asks). The 16 items the gate held are kept as they stand; `W43.app-guide-refresh`
now takes the rule table as its source.





- [ ] **W46.seg-check-context-time — Time the wider flagged-boundary sheet with the owner [S · Tier-2]** (lane: processor-ocr) (uses: build) (blocked-on: W46.seg-check-context, W46.seg-check-context-time-owner-ok, W50.v2-release) — **Owner, 2026-12-09:** not needed to move forward; a nice-to-have kept behind the 2.0 gate. `SettingsSolver.checkSeconds` keeps its current figure. — Owner timing session, after the context strip ships. The existing 3.2 s/gap (92 gaps) was measured on the two-page sheet and is not a measurement of this wider view. Run `ArchiveProcessor/scripts/time-flagged-checks.sh` interactively at the owner's normal pace ($0, cached images, no model or key); it rebuilds a pair-only pack with up to three images either side and orientations, retains old logs, and prints the gate-approval command when Done. The owner answers the gaps and adds notes; after he approves the gate with the run path, the engine scores the new log, states practice/repeated-material limits, records the new result and adjusts `SettingsSolver.checkSeconds` only to the measured figure. Do not repeat the old pair-only timing pack or run a human session unattended. Measurement review pass 15 (P15-7): also score wrong and unsure answers and achieved exactness on known truth, apart from ideal/perfect-correction after-checking figures; seconds alone do not measure achieved accuracy.






- [ ] **`W46.post-read-flag-readers` — a read-poorly flag for the readers other than Apple Vision [M]** (lane: processor,segbench) (uses: light) (blocked-on: W46.capture-warning) — W46.post-read-quality-flag (2026-11-18) shipped the flag for Vision's own readings only: disagreement with Vision ranks the other readers' errors on plain photographs (LightOnOCR 82% caught at 5% false alarms, cross-validated) but a cut fitted there flags 21% of Gemini's good readings of damaged images, and no Swift route returns token log-probabilities. Fit a per-reader rule on real captures (W46.capture-warning) with the open readers' ladder readings beside them (not on the Mac; run on Colab by default), or have the local routes return log-probabilities; same 5% ceiling, same report (`post_read_flag.py`). **Since then (measurement review pass 17):** W47.wh-read-flag-readers (2026-11-19) shipped a per-reader cut for 14 readers fitted on the 96 plain photographs (Gemini 3.7 Flash also on the ladder's 480 defect images); what remains here is fitting and checking them on real captures.









## The settings layer — W46.settings (owner, 2026-11-04; filed by Phase 4, 2026-11-06)

Owner, 2026-11-04: the processing review's output is a way for users to choose their settings, not the owner's
defaults. The design (`execution-plans/processing-review/12-settings-design.md`, the owner's six calls in its §1) is
two interviews, a limits-first sheet with the range view one tab away, three live-inheriting layers with every value's
source shown, and defaults only behind the interviews. Phase 4 (2026-11-06) wrote the rules it applies as one short
note per stage in `execution-plans/processing-review/13-stage-rules/` (the schema in `00-index.md`, the owner's calls in `14-owner-calls.md`, the solver's test cases
in `13-profile-tests.md`), and files its build here. These items replace the integration plan's stages 4 (the measured
table and the router) and 6 (plan this batch), which are not filed. The order is the dependency order: the table first,
since the solver, the sheet and the stage rules all read it.

Every `W46.settings-*` item has shipped; their entries are in `SUITE_TODO_DONE.md`.

### Archive Processor — pipeline simplification, unification & architecture (owner, 2026-11-24)

- [ ] **W49.proc-arch-review — Standing delta architecture and anti-drift review for Processor [S-M · standing]** (lane: processor) (uses: light) (blocked-on: W49.proc-arch-review-due) — Owner, 2026-11-24; **updated 2026-12-02 (Neon review, Decision 3) & 2026-12-05 (streamlined rule):** standing delta-only review on top-range models (`GPT-6.2 Astra`, `Fable`, or `Neon`). On **routine 12-commit cadence passes**, **alternate** model families (Claude one pass, Codex/Gemini the next) and rely on **failing-test-first** lean two-step verify items as the mechanical refute check (no cross-family ping-pong on routine passes). Keep full **two-family pairing** (cross-family refute-check + independent second-eyes hunt) at **major milestones and pre-RC gates** (`1.0 RC`, `1.1 RC`). **No unqueued candidates in `old/` (owner, 2026-12-05):** write every pending bug candidate directly into `verification/SUSPECTS.md` (which Agent Manager tracks automatically) or queue a concrete `W49.proc-arch-review-refute-<date>` item in `SUITE_TODO.md` + `.maintenance/AUTONOMOUS_PLAN.md` in the same commit (`check-tracker-sync.sh` enforces this). Triggered automatically via `ops/agent/arch-review.py` in `upkeep.sh` every 12 Processor source commits and at milestone gates. Reviews only commits since last review SHA against 5 failure classes: (1) multi-path drift across fresh/resume/batch/Live Capture, (2) uncoordinated local-model subprocesses or >10 GB memory regressions, (3) additive-only UI bolted beside legacy controls or default-surface clutter violating `CLAUDE.md` §"Progressive disclosure" (owner, 2026-12-04), (4) new inline `#if DEBUG` `*TestDriver.swift` files in the app target, (5) silent failure swallowing. Files focused follow-ups, runs `ops/agent/arch-review.py done <SHA>`, and rearms `W49.proc-arch-review-due`. **Last reviewed: `a086c873a` (2026-12-23, Claude Fable 5.1).** Covered the 12 Processor source commits after `423d76d49` (all 5 S-403..S-414 verification fixes, the `W52.proc-local-compact-managed-ocr` opt-in Indic print checkpoint, `W46.p27-gemini-effort-evidence`, `W46.p27-advisor-material-evidence`, and the three vertical-page commits `W52.proc-vertical-cjk-floor`, `W52.proc-vertical-floor-korean`, `W52.proc-vertical-false-rows`). S-415–S-425 record 11 suspects grouped into 5 verification items (`W49.proc-s415-verify`, `W49.proc-s418-verify`, `W49.proc-s420-verify`, `W49.proc-s423-verify`, `W49.proc-s424-verify`, routed with `(agent: !claude)` so another family independently reproduces and fixes them). All five architecture/lint guards passed; zero new Swift files and zero new test drivers entered the app target; no app source changed. Next routine pass starts after `a086c873a` (Codex or Gemini turn under family alternation). [2026-12-23 record](old/W49.proc-arch-review-20261223-a086c873a.md) · [2026-12-22 record](old/W49.proc-arch-review-20261222-423d76d49.md) · [2026-12-20 record](old/W49.proc-arch-review-20261220-d6d0e9ff9.md) · [2026-12-19 second record](old/W49.proc-arch-review-20261219-0ecd25512.md) · [2026-12-19 record](old/W49.proc-arch-review-20261219-c600af448.md) · [2026-12-18 record](old/W49.proc-arch-review-20261218-4fe0a3660.md) · [2026-12-16 record](old/W49.proc-arch-review-20261216-9c7df2ba3.md) · [2026-12-13 record](old/W49.proc-arch-review-20261213-7929f1177.md) · [2026-12-10 second record](old/W49.proc-arch-review-20261210-58fa8f5c7.md) · [2026-12-10 record](old/W49.proc-arch-review-20261210-72f7c0b2a.md) · [2026-12-08 record](old/W49.proc-arch-review-20261208-a315ac36d.md) · [2026-12-06 delta record](old/W49.proc-arch-review-20261206-4f0cb1b61.md) · [2026-12-06 record](old/W49.proc-arch-review-20261206.md) · [2026-12-04 record](old/W49.proc-arch-review-20261204.md) · [2026-12-02 record](old/W49.proc-arch-review-20261202.md) · [2026-11-30 record](old/W49.proc-arch-review-20261130.md).
- [ ] **W49.proc-s415-verify — Give the historical-Hebrew-handwriting setting its shared label, gate its toggle and Gemini Medium on Hebrew, and align its layer inheritance with run records [S · S1]** (lane: suite) (uses: build,vm) (agent: !claude) — Verify [S-415](verification/SUSPECTS.md#s-415--the-new-historicalhebrewhandwriting-setting-has-no-shared-label-so-reader-and-notes-show-the-raw-key-in-every-run-record), [S-416](verification/SUSPECTS.md#s-416--the-historical-hebrew-handwriting-toggle-is-shown-to-every-user-and-alone-forces-gemini-medium-with-no-hebrew-in-the-profile), [S-417](verification/SUSPECTS.md#s-417--the-hebrew-handwriting-answer-is-read-from-the-edited-layer-only-while-every-other-writing-answer-is-inherited-so-the-run-record-and-the-routing-disagree): failing test first on unpatched code (`ArchiveProcessor/scripts/test-settings-layers.sh`'s two vocabulary checks; a `QuickStartTests` case for an English printed profile with the box ticked), then fix in the same session: add `historicalHebrewHandwriting` to `CollectionSettingsVocabulary.labels` in ArchiveCore and build and test the Reader, Processor and Notes bundles (shared-Core rule); show the toggle only when Hebrew is among the chosen scripts or languages and require Hebrew in the profile for `WritingProfile.geminiEffort` to return Medium; make `CollectionInterviewAnswers.init(resolver:)` and `SettingsResolver.resolveAll` agree about inheritance. Try in the VM (Setup Step 1 with and without Hebrew). Raised 2026-12-23 by `W49.proc-arch-review` (Claude Fable 5.1), [record](old/W49.proc-arch-review-20261223-a086c873a.md).
- [ ] **W49.proc-s418-verify — Hand Rotate & re-run's turn to Indra Tiny and managed readers, estimate Indra Tiny runs with the full-batch formula, count Scanned PDFs pages Indra Tiny read as empty, and keep the first error on local fallback [S-M · S2]** (lane: processor-ocr) (uses: build,vm) (agent: !claude) — Verify [S-418](verification/SUSPECTS.md#s-418--rotate--re-run-reads-the-original-photo-so-indra-tiny-and-managed-readers-never-get-the-users-chosen-turn), [S-419](verification/SUSPECTS.md#s-419--process-files-and-settings-estimate-an-indra-tiny-run-at-reading-time-only-about-fifteen-times-too-short), [S-422](verification/SUSPECTS.md#s-422--scanned-pdfs-with-indra-tiny-marks-every-page-without-printed-latin-text-as-an-empty-success-with-no-count), [S-425](verification/SUSPECTS.md#s-425--in-an-indra-tiny-run-a-failed-local-read-is-overwritten-by-indra-tinys-own-no-printed-latin-text-failure): failing test first on unpatched code (a `RotationRuleTestDriver` case calling `retryOne(index:rotation:)` on a 90° copy with rotation mode `.off`; a two-page handwritten or Cyrillic PDF through `ScannedPDFEngine` with the Indra Tiny route), then fix in the same session: pass the user's turn into `performOCRCall` as the prepared verdict; estimate Indra Tiny with the shared full-batch formula at one worker and one per-page figure, confirmed against a measured real batch of 50+ photos (tried-in-app rule); report or ink-test empty Indra Tiny pages in Scanned PDFs; keep the first error when the fallback also returns no text. Raised 2026-12-23 by `W49.proc-arch-review` (Claude Fable 5.1), [record](old/W49.proc-arch-review-20261223-a086c873a.md).
- [ ] **W49.proc-s420-verify — Show CHURRO-3B's wait for the reading stage, free or explain the held install slot, name conversion failures, and measure the 8-bit conversion's peak memory on an 18 GB profile [S · S2]** (lane: processor-ocr) (uses: build) (agent: !claude) — Verify [S-420](verification/SUSPECTS.md#s-420--a-churro-3b-install-holds-the-single-install-slot-while-it-waits-for-a-reading-stage-shows-downloading-99-throughout-and-names-conversion-failures-as-connection-problems), [S-421](verification/SUSPECTS.md#s-421--the-churro-3b-8-bit-conversions-peak-memory-is-unmeasured-and-untracked-on-the-1618-gb-macs-it-is-offered-to): failing test first on unpatched code (the S-411 contract fixture with CHURRO then Gemma queued while a stage is held: Gemma never starts and no `.waiting` step arrives), then fix in the same session: send `.waiting` naming the reading run, let non-quantized installs proceed or state why the slot is held, and give conversion/validation/cleanup failures their own message; record the conversion subprocess's lifetime peak memory with the real weights ($0, 7.5 GB download, 12.2 GB staging, under the heavy lock) on this 18 GB Mac against the 10 GB ceiling and write the figure beside the model's `peakGB`. Raised 2026-12-23 by `W49.proc-arch-review` (Claude Fable 5.1), [record](old/W49.proc-arch-review-20261223-a086c873a.md).
- [ ] **W49.proc-s423-verify — Collapse the manual-specialist opt-ins behind one plain-language disclosure, label emem Indic as not measured, and point subscription and API users to Settings › Models only [S · S3]** (lane: processor-views) (uses: build,vm) (agent: !claude) — Verify [S-423](verification/SUSPECTS.md#s-423--the-third-manual-specialist-checkbox-puts-model-named-opt-ins-on-default-surfaces-labels-emem-indic-unavailable-and-sends-subscription-and-api-users-to-a-step-4-that-offers-no-download): off-screen Tart renders first on unpatched code (Settings › Models and the Fast/Free step on an 18 GB profile with nothing installed; Settings › Advanced with emem Indic offered; Step 1 with Kurrent handwriting after choosing API keys, then Step 4), then fix in the same session per `CLAUDE.md` §Progressive disclosure: one collapsed "Specialist readers for particular material" disclosure in plain archival terms with model IDs in the `?` help, "Not measured" for an unmeasured quality figure, and an availability note that names Step 4 only for the Apple Vision and Local AI choices. Raised 2026-12-23 by `W49.proc-arch-review` (Claude Fable 5.1), [record](old/W49.proc-arch-review-20261223-a086c873a.md).
- [ ] **W49.proc-s424-verify — Make the vertical-page advice fit Korean pages and keep the widened vertical check out of runs that discard its verdict [S · S3]** (lane: processor-ocr) (uses: build) (agent: !claude) — Verify [S-424](verification/SUSPECTS.md#s-424--the-vertical-page-advice-still-names-meiji-print-readers-for-korean-pages-and-the-widened-check-can-cost-near-empty-pages-up-to-four-extra-vision-reads-in-runs-that-discard-the-verdict): failing test first on unpatched code (count Vision requests per page for a cloud run with page-kind routing over sideways near-empty pages; render the failure hint for a Korean page), then fix in the same session: advice worded for all three scripts without "Meiji", the classifier path skipping the vertical check when the run's reader is not Apple Vision, and a sideways retest at the shipped thresholds recorded in `segbench-results/vertical-script-check.md`. Raised 2026-12-23 by `W49.proc-arch-review` (Claude Fable 5.1), [record](old/W49.proc-arch-review-20261223-a086c873a.md).















## Archival containers — W47 (owner, 2026-10-21)

Repository, place, collection title, collection number, accession, series, container, folder and folder title for
every item, worked out from label photos (Route A) or a labelled folder tree (Route B), and corrected in one place,
the Reader. Every field is optional. The owner's corpus is one test case, not the design target: the owner asked
that the two common routes work for any user. The assessment, the measured corpus figures, the field list with its
Zotero mapping and the design are in `execution-plans/containers/00-plan.md`. Approved and filed 2026-10-21 (owner:
"file as drafted", with Accession and Series as fields and the two routes). This reverses the 2026-07-15 ruling
that removed the Box > Folder > Document hierarchy as out of scope. Owner gates in the plan's HOLD QUEUE:
`W47.ct-truth-owner-ok`, `W47.ct-truth-revise-owner-ok` (the second label sheet), `W47.ct-truth-final-owner-ok` (the third, short label sheet), `W47.ct-design-ok` (blocked-on: W47.ct-read, W47.ct-read-paid: the paid arm's figures go into the same review, 2026-11-06) (blocked-on: W46.p12-wording: ct-read.md's recommendations corrected before the review reads them, measurement review pass 12, P12-4), `W47.item-fields-owner-ok`. No app code is written before `W47.ct-design-ok`.


## The withheld features — the owner's calls of 2026-11-19 (W47.wh)

The owner answered the withheld-features sheet on 2026-11-19 (`execution-plans/processing-review/13-stage-rules/14-owner-calls.md` call 15; the entries are `16-withheld-review.md`). One item for each feature he released, and one for the work each "ask again later" waits on, except where an open item already is that work (W46.enh-power-run for glare, W46.capture-warning for the retake warning, both behind nice-to-have at his word). The eight he kept withheld need no work.


## Processor local OCR setup


## Known limits are queued, accepted or asked (owner, 2026-11-19)

Owner, 2026-11-19 walkthrough: the Luna label cost sat in ArchiveProcessor/KNOWN_ISSUES.md with no item, found only
because the owner asked. "It's important to not just let problems like this accumulate." The rule is in CLAUDE.md,
"Definition of done": every KNOWN_ISSUES bullet carries a disposition, `(queued: TAG)`, `(accepted: reason)` or
`(asked: GATE)`.

- [ ] **`W49.colab-corpus-convert-full` — Phase 2 full ~102k+ corpus conversion onto the 2 TB external HD with lossless carry-forward of Phase 1 Reader & Notes work [L · Tier-2]** (lane: colab) (uses: light,build,long-clock) (cluster: sherlock) (needs: owner) — **Held 2026-12-23 for the owner's Colab run of the Stage 3 metadata notebook; the steps are in the Daemon Report and the item notes. The rest of Stage 3 continues as `W49.colab-corpus-stage3-rest`, and Stage 4 needs both.** **APPROVED 2026-12-16 for Stages 1–3 (released to Agent Manager; `PREP_ONLY` for Sherlock + hard owner pause gate BEFORE Stage 4 PDF assembly; full locked spec in [`execution-plans/colab-corpus-conversion.md`](execution-plans/colab-corpus-conversion.md) §9):** Read originals read-only from `/Volumes/Archive Test/CP /Corpus backup Dec 16/` (verify against `corpus-manifest-2026-12-16.tsv`; Stage 5 OneDrive backup already done). **Try Sherlock first** (DTN tarball upload + one Slurm array job, Colab 20x fallback) running **`Qwen3.6-35B-A3B` (primary) + `Qwen3.5-9B` (checker)** across the full corpus including re-reading all 13,791 Phase 1 files (preserving 100% of Reader root GUID, `document UUID` / `file UUID` / XMP `identity`, and every user edit from `test-corpus-baseline.json`). Persist a **difficulty-ranked frontier priority queue** (`frontier-queue.jsonl`) for non-urgent, **`$0` subscriptions-only** kind-matched frontier upgrades as spare capacity allows (within 1.0 pt of top provider per kind: `Gemini Helium` all kinds [owner-96 pilot 2026-12-18: 97.47% overall tie vs Hydrogen 97.49%, handwritten 95.39% vs 94.82%, +0.57 pts, p=0.036]; `GPT-6.2 Sol` handwritten; `Claude Sonnet 5.6` typewritten; zero paid routes). Run **full 4-bucket metadata** (still zero subject tagging on main corpus) via strongest free frontier route (probe Colab CPU `google.colab.ai` for Helium first, then Hydrogen, then Gemini 3.8 Flash, `$0` subscriptions backstop; Buckets 1–2 first). Include §8 + Cold Storage (`01 Unprocessed`, `03.5 RG 165`, `03 Unconverted`, `05 Final Tagging`, and `0 Jerry Brown Recordings WAV` — owner confirmed `01 Unprocessed` included in Phase 2, 2026-12-18; `Electronic News` excluded; `Apple Videos` held for Phase 3): convert 4,368 loose JPEGs (+ JP2/PNG) inline; copy 30 audio files + ~140 misc docs inline and **Whisper-transcribe all 30 audio files + 19 Jerry Brown WAV originals + run metadata**; convert ~3,830 partly-converted originals, ~7,200 unmatched collections, 2 unique HEICs, 23 TIFs, ~354 unique `JPEGS/` PDFs, and Cold Storage `01`/`03.5`/`03`/`05` into **`New Conversions To Review/`**; skip ~12,650 exact SHA-256 duplicates (auto-merging extra tags from 20 tagged `original1.` copies); leave matched JPEGs read-only; strip `.pdf` from the 38 `.pdf`-named folders (pages separate), rename 2 space-named files, sanitize 5 OneDrive-unsafe names, and emit **`path-renames.json`** so `W49.notes-devonthink-import` resolves every `Photo Database.dtBase2` link cleanly. **ALL DESIGN DECISIONS LOCKED 2026-12-16 (remains HELD `(needs: owner)` until owner explicitly says to start Stages 1–3; PLUS hard owner pause gate BEFORE Stage 4 PDF assembly so owner can first update Processor output & Reader display):** Includes full `/Volumes/Archive Test/CP /To Process : Cold Storage Backup` (28,297 files, 82.68 GB: `01 Unprocessed`, `05 Final Tagging`, `03 Unconverted`, `03.5 RG 165`, `0 Jerry Brown Recordings WAV` mapped 1-to-1 with main-corpus MP3s); frontier free-route segmentation + 4-bucket metadata + AI subject tagging (`origin: "model"`, unchecked) on both Cold Storage and the ~11k untagged §8 `JPEGS/` + 522 unique `Re-OCRed` pages (`New Conversions To Review/`); completed 734/734 >20-page tag-run review (`530` single / `204` frontier-split; `.maintenance/w49-long-runs-review.json`) for logical-segment document-level metadata on the main ~91k corpus (1-to-1 PDFs, zero AI subject tagging); drop 5,556 `Re-OCRed` `pairs.tsv` duplicates; `Vision + PP-LCNet` rotation (`$0` frontier fallback); fast batched Stage 4 local assembly (persistent Release `ArchiveProcessor` workers + batched `verapdf`, ~10–18 h overnight) once Stage 4 gate is lifted. Progress: `execution-plans/items/W49.colab-corpus-convert-full.md`.
  **Owner, 2026-12-23 walkthrough:** (1) **Stage 3 metadata route: the owner runs a Colab notebook** (`google.colab.ai`, his signed-in browser). A session writes the notebook (resumable, restarts cleanly after a disconnect), re-exports `stage3/colab-metadata-pack/` from the current queue (21,149 entries; the existing pack covers 18,778 and predates the rebuild), tests what can be tested without his browser, then holds the item for him with exact steps and a small first batch whose results are checked before the full run. The Gemini subscription route keeps working until the notebook is ready. (2) **Copied folders (about 7,239 new-material pages): convert one copy.** Before Stage 4, compare each pair as pictures (names and text alone are not enough); keep the larger image, list each skipped file with its kept counterpart in the manifest, and convert both where the comparison fails. No original is deleted. (3) Sending staged page images to Claude Sonnet through the subscription is already permitted (owner, 2026-12-13, `~/Claude/CLAUDE.md`). The hard owner pause before Stage 4 is unchanged.
- [ ] **W49.colab-corpus-stage3-rest — Finish the Stage 3 work that does not need the owner: segmentation, the second metadata pack, copied pages [L]** (lane: colab) (uses: light,long-clock) — Split from `W49.colab-corpus-convert-full` on 2026-12-23 while that item waits for the owner's Colab run. About 13,000 segmentation windows are left (long runs in the main corpus, then the new-material folders), at about 4 a minute; then metadata for the documents they produce. Subscriptions and Colab only, originals read-only, and no Stage 4: its hard owner pause stands and it needs both items finished. Steps: `execution-plans/items/W49.colab-corpus-stage3-rest.md`.
- [ ] **W49.storage-spotlight — Decide and verify optional Spotlight publishing [M · Tier-2]** (lane: suite) (uses: build) (blocked-on: W49.storage-notes-zotero, W49.storage-spotlight-owner-ok, W50.v3-release) — **Owner, 2026-12-21:** moved to 3.0 gate (`W50.v3-release`; was `W50.v2-release`, deferred 2026-11-27 walkthrough). Ask about publishing defaults and archive privacy before changing behavior. Verify any approved backfill, rebuild, cleanup and result opening (Spotlight On vs. Off; Finder-tag writing/mirroring was dropped in `W49.storage-finder-drop-mirror`). [Design](execution-plans/storage-simplify.md).


## Archive Processor — automatic segmentation (owner, 2026-10-05; before the W40 freeze)

The owner's original goal for the project, last tried in spring 2026 with a per-page method that "never got near
usability". Plan: `execution-plans/segmentation/00-plan.md` (Part 1 for the owner, Part 2 the detail). A bake-off
on the owner's five ground-truth boxes, scored by the share of pages that land in an exactly right document, then
the owner's decision, then a build only if the result is usable. The Processor ledger and journeys
(`W40.b3`, `W40.d1`-`d4`) wait on `W36.seg-decision`; `W40.a1` no longer does (2026-10-07). Items marked
OWNER sit in the plan's HOLD QUEUE.


The build, from `04-options-build.md` Part 2, has shipped: every `W36.seg-opt-*` item is in `SUITE_TODO_DONE.md`.

## Archive Processor — transcription and segmentation bake-off on OpenRouter (owner, 2026-10-11)

A socOCRbench-style bake-off on our own documents. No transcription bake-off has ever been run for Archive Processor,
and segmentation's local runs stopped at 12B. The owner's three questions, which W41.report must answer in plain terms:
1. **Users with more memory.** What the app should offer users whose Macs have more memory than ours (which local
   models, at what quantisation, for which kinds of page, at what speed), for 18, 32, 48 and 64 GB. Not a question
   about buying a Mac for this project (owner, 2026-10-11: set aside).
2. **The paid hierarchy.** For typical US archival documents, the recommended order of paid models, and whether it
   changes by kind of page: printed, typewritten, handwritten, mixed; period; forms and tables; the quality and
   resolution of the photograph; the size of the original.
3. **Segmentation.** The best approach, and whether cheaper models than Gemini or Claude segment well enough.
4. **The bulk route on FarmShare.** The owner holds more than 100,000 archival photos and about as many scanned
   newspaper pages, so paying per page, or spending a subscription on them, is a real cost. FarmShare (Stanford's
   free shared Linux cluster for coursework and unsponsored research; GPU nodes with four NVIDIA L40S each, 48 GB per
   card) could run open-weight models on all of it for nothing. Which model is best there, at the precision
   FarmShare would run it, how many pages an hour it reads, and what the whole corpus would take, set beside the
   cost per 1,000 pages of the best paid route and of the subscription route.

The API is OpenRouter: one key, Keychain service `com.archiveprocessor.app`, account `OpenRouter` (added by the owner
2026-10-11); it reaches the open-weight models and the cloud leaders alike (prices checked 2026-10-11 on
openrouter.ai/api/v1/models). Zero Data Retention is OFF by the owner's choice (2026-10-11: the images are not secret), so every listed model is reachable. OpenRouter routes each call to one of several providers, which serve open models at different precisions (bf16, fp8, fp4): pin one provider per model for a whole run and record the provider and precision in every row, or two rows of one model are not comparable. Never write to the real corpus: sample pages are COPIED to scratch. Money: each item
states its cost before calling and stops at its cap; the $3 rule (root CLAUDE.md, "Spending money") applies to each
item in total, and any item whose measured estimate passes it asks the owner first.

## Reader ↔ Processor — flag poor OCR and read it again with a better reader (owner, 2026-10-16)

The owner wants a reader of the archive to be able to say "this file's transcription is not good enough" and get it
read again by a better model, picked from a ranked list. The ranking depends on the kind of document, and it changes if
the user corrects the kind, for example from typewritten to handwritten. He called it an important integration between
the two apps, outlined the features, and left the design to us.

All four items shipped (W44.reocr-plan, -spec, -processor, -reader; `SUITE_TODO_DONE.md`); the contract and its design
record are `SPEC/improve-ocr.md`. One follow-up remains:


## Archive Processor — a broader benchmark corpus and the pre-release model sweep (owner, 2026-10-16)

The owner asked for two things. The first is a model sweep and more benchmarking near the end of the queue, so
that the models the app recommends are current at release. The second is a rethought benchmark corpus with more
documents, more kinds of document, more periods and more scripts, not only his own boxes. The app is built for other
researchers, and their documents will not look like his. The 96 adjudicated truth pages are all from his US archival
photographs. ArchiveOCRBench's model choices have come from the owner's four bake-off questions, not from any
leaderboard.

**What an interactive session found on 2026-10-16.** It checked the open-model chart at
`dashboard.interconnects.ai/extra#aa-open-models`, which is the Artificial Analysis Intelligence Index snapshot of
2026-10-15 with 27 models. Only two of them have been run here. Qwen3.8 27B ran on FarmShare and scored 93.10 NES,
against 95.25 for Qwen3.6 27B. GLM-5.3 Flash has been measured for segmentation only, and its OCR has never been
measured. Fourteen of the 27 take images on OpenRouter, eleven are text-only and cannot read a page, and two are not
on OpenRouter (Qwen3.8-Flash-Next and Nex-N2-Pro). That index measures text reasoning, so it is the wrong screen for
OCR. socOCRbench (`noahdasanaike.github.io/posts/sococrbench.html`, last updated 2026-07-31) is closer to our
material, but it ranks Qwen3.6 27B near its bottom (about 0.44 NES), while that model is our best open reader. An
outside table can suggest candidates, but only our own pilot can rank them.

**Order.** The corpus comes first and can start now, because research, licences and any owner adjudication take the
longest, and the sweep needs the corpus. The sweep runs last, after the integration of Vision OCR's engine and the
segmentation work, so that it sees the newest releases. It still runs before the release candidate, because its
results change the app's catalogue and model guide, and `W40.h2` has to verify that code at HEAD. `W40.h2` therefore
waits on `W43.app-guide-refresh`.

## Vision OCR's engine — newspaper rows fused across columns, moved from Vision OCR (owner, 2026-10-16)

The owner called Vision OCR's queue done on 2026-10-16 and moved its last open item here, to be worked on the engine
after it moves into this repository (`execution-plans/integration/00-plan.md`, Stage 1). Its full record, with the
measurements and what was tried, stays in `~/Claude/vision-ocr`: `ops/autonomous/QUEUE.md` (entry
`c41-newspaper-scans`) and `BUGS.md` C41 and C39. The files it names under `$STATE` are in
`~/.local/state/visionocr-autonomous/`.

**The integration stages, filed by Phase 4 (2026-11-06).** `execution-plans/integration/00-plan.md` (approved 2026-10-14)
is built as the items below: stages 1, 2, 3, 5 and 7 as the plan writes them, with the rules Phase 4 decided folded
into stages 3 and 5; stages 4 and 6 are replaced by §"The settings layer — W46.settings (owner, 2026-11-04; filed by Phase 4, 2026-11-06)". `W42.int-done` (the plan's HOLD QUEUE dependency
marker for the Processor's W40 items) now waits on `W42.int-s7`.






- [ ] **`W42.int-s7-standalone` — Vision OCR's own retirement: the notice and link, the updater shutdown and the final release [S · owner]** (lane: suite) (uses: build) (blocked-on: W40.h4) (needs: owner) — split from W42.int-s7 by the owner, 2026-11-17: leave Vision OCR's GitHub pages, releases and updater as they are until the replacement (Archive Processor) is complete and released. Then an interactive cross-project session does the work in `execution-plans/items/W42.int-s7-standalone.md` (the notice and link, and the updater shutdown) in ~/Claude/vision-ocr and the owner cuts the release. There is nothing to import or reuse: Archive Suite treats Vision OCR users as new users. No engine session writes the vision-ocr repository or anything public for Vision OCR.


## Autonomous daemon — use both subscriptions (owner, 2026-10-04)

Owner, 2026-10-05: one session at a time leaves the Claude five-hour window unused, because sessions spend most
of their time in builds, tests and the VM; "the point of running multiple sessions would be to actually use the
full usage window". Made the daemon's next work, ahead of everything else in the queue. Replaces the single
W35.lanes item of 2026-10-04. Research (worktrees, lock-file claims, pace-aware slot sizing, per-lane pauses,
staggered starts, the subscription policy) and the design are in the plan.

**Efficiency plan, rounds 3-4 (queued 2026-10-07).** Owner, 2026-10-07: lock less, and make more independent
items that several workers can run at once. Plan and evidence: `~/Claude/Agent Manager/EFFICIENCY-PLAN.md` and
the three `analysis/*-2026-10-07.md` files beside it. Rounds 1-2 are built; item 14 (`W35.warm-dd`) shipped in `SUITE_TODO_DONE.md`.
## W40 — verification phase: prove the Suite works (owner-approved 2026-10-04)

The next work once the build queue above is exhausted. Plans: `execution-plans/verification-phase/00-owner-plan.md`
(the owner's version, with the open decisions) and `01-daemon-plan.md` (method, phase rules and item detail).
Order lives in the plan's `### TIER 7` block. The owner approved it on 2026-10-04 (the three owner gates are in `SUITE_TODO_DONE.md` §W40), so
`W40.a1` waits only on the owner's approval and the gate-relevant items (see the note below). Items marked OWNER sit in the plan's HOLD QUEUE and are
never auto-picked; an `-owner-ok` line ticked `DECLINED` sends its dependant to the fallback in rule 11 of the
daemon plan. Reproduced bugs this phase finds are filed here as `W40.fix-<slug>` with a severity (rule 8).

**Archive Processor's items wait for the integration (owner, 2026-10-14).** Vision OCR's engine is to be brought into
Archive Processor (plan: `execution-plans/integration/00-plan.md`), so Archive Processor is verified once, on the
integrated app. Its items (a5, b3, b4, d1-d5, e8, e12, g3, i1-i5) are `(blocked-on: W42.int-done)`, a HOLD QUEUE gate
ticked when the integration is built. Reader, Notes and the suite-wide checks carry on. Knock-on waits through their
existing edges: b5 (on b3), d11 and e4 (on d1), and h2. c1 is not held, because Notes' d9 needs it. The suite-wide
checks that run now (e1-e3, e5-e7, e13) also cover today's Archive Processor; its part of them is re-run at h2.

**Order loosened 2026-10-07 (owner: "Start the independent parts now").** The edges that encoded the feature
freeze rather than a real order are gone: `W40.a1` no longer waits on `W36.seg-decision`, `W24.cal1`,
`W22.mixed-batch-fu2` or `W12.dedup-fu1`; `W40.b0`, `d6`, `e5`, `f1` and `f2` wait on nothing; `e1`, `e6` and `e7` wait
on `a1` rather than `a3`. The freeze is now per area: only an app's ledger and journeys wait for that app's
unfinished features — Processor `b3` and `d1`-`d4` on `W36.seg-decision`, the Reader and Notes ledgers `b1`/`b2` on
`W24.cal1` (their journeys follow through `b1`/`b2`). Rule 7 of the daemon plan says the same.

- [ ] **`W40.i4` — real-iPhone pass on the owner's phone (Part B on TestFlight Beta 1) — OWNER** (lane: processor-capture) (uses: light) (blocked-on: W40.i5, W40.i5-usb, W40.h3). Owner, 2026-10-29: Part A (cable) ran 2026-10-31 (`iphone-1-returned.md`), fixes shipped 2026-11-01. **Owner, 2026-12-02 (Neon review, Decision 4):** fold Part B (Wi-Fi + Drive relay) directly into `1.0.0-beta.1` TestFlight dogfooding after `W40.h3` (blocks `W40.h4`, not `W40.h3`, so Part B is tested once on the real TestFlight build instead of on a 7-day dev build). Detail: `execution-plans/verification-phase/01-daemon-plan.md` and `execution-plans/v1-release-readiness.md`.

- [ ] **`W40.h4` — owner acceptance pass with the ledgers & Closed Beta → Public 1.0.0 — OWNER** (lane: suite) (uses: light) (blocked-on: W40.h3, W40.i4, W50.rc-proc-vertical-cjk-warning, W50.rc-branding-trademark-icons, W50.rc2-tier2-signoff, W50.rc3-signoff, W50.beta2-cut). Detail: `execution-plans/verification-phase/01-daemon-plan.md`, `00-owner-plan.md` §Decisions, `execution-plans/v1-release-readiness.md`, and `execution-plans/v1-tier2-hardening.md` (owner acceptance with reconciled ledgers, Tier 2 hardening sign-off, iPhone Part B on TestFlight, 3–5 historian Closed Beta `1.0.0-beta.1` → `1.0.0-rc.N`, pre-release trademark/naming/icon sign-off `W50.rc-branding-trademark-icons`, zero open S1/S2, then Public `1.0.0`).
- [ ] **`W40.token-fix` — the token pass's fix session: read the report, fix what it found, re-arm [M · Tier-2 · standing]** (lane: ops) (uses: light) (blocked-on: W40.token-fix-due) — Standing item, never ticked (W40.token-pass, owner 2026-10-28). The weekly pass (`ops/agent/token-audit.py`, run by the upkeep hook) ticks `W40.token-fix-due` in the plan's `## RECURRING` section when an always-loaded file is over its budget or a session figure is 10% or more worse than the last pass; that makes this item runnable. The session reads `$AGENT_STATE/token-audit/latest.md` and fixes what it can in one session: a guide trimmed by hand, with every rule listed before and after and an adversarial reviewer checking that list (a rule may move but never disappear); prompt steps the engine overrides removed; a noisy script given a summary on stdout and its full output in a log; a hook that dumps a large file narrowed. Anything larger than one session is filed as its own item. It re-measures (`token-audit.py sizes` for the files; the next pass measures the sessions) and records the before and after figures in a dated `W40.token-fix-YYYYMMDD` entry appended to `SUITE_TODO_DONE.md`, in the same commit as the fix; the commit subject names `W40.token-fix` standing alone, e.g. `W40.token-fix (2026-11-05)`, because the engine counts progress only by the bare tag. Then, after the push, `ops/autonomous/plan-edit.sh "/Users/cp1/Claude/Archive Suite/.maintenance/AUTONOMOUS_PLAN.md" rearm W40.token-fix-due '<sha>: <result>'`, which makes this item wait again (the next pass reports a gate left ticked). ⛔ Never `complete` it (plan-edit.py refuses) and never move this entry: the plan and this file both keep it open, which is what keeps check-tracker-sync.sh and check-todo-stubs.sh passing.

### Android Live Capture walkthrough follow-ups (2026-11-30)





## Archive Suite 1.0 release readiness — W50.rc (owner, 2026-11-28)

Owner decisions locked 2026-11-28 (plan: `execution-plans/v1-release-readiness.md`): (1) enroll in the Apple Developer Program for Developer ID signing + Apple notarization of the macOS DMG and TestFlight distribution of the iPhone companion; (2) ship both phone companions (signed Android Release APK + iPhone TestFlight) in the first release; (3) run a 3–5 historian Closed Beta (`1.0.0-beta.1` → `1.0.0-rc.N`) after owner dogfooding before Public `1.0.0`; (4) start the public version line at **`1.0.0`** (with a clean, non-destructive plan for the withdrawn historical `suite-v1.0.0`–`suite-v1.2.0` tags). Independent prep items (`W50.rc-known-issues-audit` through `W50.rc-onboarding-sample`) can run now; convergence items (`W50.rc-docs-sync`, `W50.rc-clean-vm-smoke`, `W50.rc-older-macos-smoke`, `W50.rc-reverify`, `W50.rc-release-kit`) wait on the finite 1.0/Dec-1/1.1 code items.

### Deep-dive audit fixes (2026-12-02 — CLI/MCP, Migration Kit, Manual Review, Reader, Notes, ArchiveCore)

Confirmed source-verified defects from the 2026-12-02 deep-dive audits (lean 2-step verify+fix: write a failing regression test on unpatched code and fix in the same session):


### Tier 2 pre-1.0 hardening sprint — W50.rc2 (owner, 2026-12-06)

Owner-approved balanced hardening across three additive pillars (plan: `execution-plans/v1-tier2-hardening.md`; `$0` marginal API spend via subscriptions; strict S1/S2 bar — log S3 polish for 1.1; every confirmed suspect queued in `verification/SUSPECTS.md` + lean 2-step failing-test-first verify+fix in the same commit; upgradeable to Tier 3 later):


- [ ] **`W50.rc-student-dogfood` — Cold-install fresh-user student dogfooding pass on the 1.0 RC DMG & phone companion [S · owner]** (lane: docs,suite) (uses: light) (blocked-on: W40.h3) (needs: owner) — **Owner, 2026-12-04:** plan `S1` as a post-RC step once `W40.h3` cuts the notarized `1.0.0-beta.1` / RC DMG + signed Android APK + TestFlight build. Owner hands the self-contained, zero-jargon cold-install student dogfooding guide & fill-in-the-blank feedback log (drafted in `W50.rc-release-kit` to **`docs/STUDENT_HANDOFF_STANDARD.md`**) and RC builds to a history/humanities student worker (~6–8 hrs) to install cold using only `docs/QUICK_START.md`, run one real coursework mini-collection end-to-end (Capture → Processor → Reader → Notes → Zotero), and return a structured friction/bug/confusing-UI log. Triage every reported finding into `W40.fix-*` / `W50.rc-docs-sync` before Public `1.0.0` (`W40.h4`). Plan: `execution-plans/v1-release-readiness.md`.


### Closed Beta operations and the 1.1 fold-in — W50.beta (owner, 2026-12-09)

Owner calls of 2026-12-09 (interactive planning session). **The 1.1 label is dropped:** the former-1.1 app items (`W52.proc-note-link-def-and-router`, the two newspaper read-poorly flags, `W46.layout-photo-newspapers`, `W46.seg-general-eval-ship`) start now in rough form and land in beta candidates as they finish, with their evidence kept in the bench records and not surfaced to users; human-checked versions follow behind the 2.0 gate. During the Closed Beta only fixes and those named items change app code (`W50.beta-freeze-guard`). Beta reports arrive through a private Drive form (`W50.beta-intake-app`, `W50.beta-triage`). Everything in the apps specific to the owner's old corpus is retired now (`W49.corpus-legacy-retire`); Phase 1 of the corpus conversion finishes and he tests with it, and Phase 2 stays behind its gate. **Owner, 2026-12-09 walkthrough:** `W49.colab-corpus-convert` and `W49.colab-corpus-convert-full` are on the freeze's named list, so their sessions may change the Processor-side conversion tool; Phase 2 still needs its own gate. The local note-linking model ships as an optional download if it clears its bars. Notes' structure is confirmed settled; the DEVONthink import is held. The three ChatGPT-subscription benchmarks are released from the 2.0 gate for spare Codex time. Section headings elsewhere in this file that still say "1.1" predate this call.

- [ ] **`W50.beta-triage` — Reproduce each beta report and file it [S per report · standing]** (lane: suite) (uses: build,vm) (blocked-on: W50.beta-intake-app) — **Owner, 2026-12-09:** pull new reports from the intake form, match each against `verification/SUSPECTS.md` and the KNOWN_ISSUES files, reproduce it in the off-screen VM on scratch data, file a suspect with its severity and queue the usual verify item, and draft a reply to the tester for the owner to send (sessions never send messages). An S1/S2 report, a fault that needs the tester's own hardware or files, and an intended-behaviour question go to the Daemon Report. Never ask a tester for unpublished scans.

Beta 2 completed on 2026-12-14. [`W50.beta2-cut` \[x\]](verification/evidence/core/W50.beta2-cut.md) and [`W50.beta-rc-regression` \[x\]](verification/evidence/beta/W50.beta-rc-regression-beta2.md) are recorded in [the completed tracker](SUITE_TODO_DONE.md).
Beta 2 follow-up [`W50.beta2-dmg-no-agent-tools` \[x\]](SUITE_TODO_DONE.md) moved Agent Tools to an optional download beside the DMG; Processor dogfooding batch (`W50.beta2-proc-stop-dismiss-flicker`, `W50.beta2-proc-rotation-review-default`, `W50.beta2-proc-advisor-wizard`, `W50.beta2-proc-onboarding-and-sidebar`, `W50.beta2-proc-dogfood-build`) completed on 2026-12-14 in [the completed tracker](SUITE_TODO_DONE.md).

Beta 2 follow-up `W50.beta2-proc-wizard-copy-and-global-picker` [x], `W50.beta2-proc-interactive-vm-copy-audit` [x], `W50.beta2-proc-dogfood-build-r2` [x], and `W50.beta2-proc-cli-detect-verify` [x] shipped on 2026-12-14 in [the completed tracker](SUITE_TODO_DONE.md).

Processor's $0 Best accuracy fix, `W50.beta2-proc-solver-free-local-best` [x], is recorded in [the completed tracker](SUITE_TODO_DONE.md).

Beta 2 follow-up `W50.beta2-proc-measure-unreadable-jpegs` [x] shipped on 2026-12-14 in [the completed tracker](SUITE_TODO_DONE.md) (this commit).

Processor’s facing-page controls, `W50.beta2-proc-facing-settings` [x], and local model storage, `W50.beta2-proc-local-models-per-gb` [x], are recorded in [the completed tracker](SUITE_TODO_DONE.md).

Processor Round 4 test build `5522`, `W50.beta2-proc-dogfood-build-r3` [x], is recorded in [the completed tracker](SUITE_TODO_DONE.md).

Processor’s Setup Wizard now starts confirmed local downloads and Process Files shows their progress. `W50.beta2-proc-wizard-downloads-and-progress` [x] is recorded in [the completed tracker](SUITE_TODO_DONE.md).

Processor now offers Dating independently of subject tagging. `W50.beta2-proc-split-dating-from-tagging` [x] is recorded in [the completed tracker](SUITE_TODO_DONE.md).
Processor detects box and folder photos before review on local-model runs and continues after flagged boundaries by default. `W50.beta2-proc-local-box-folder-and-pipeline-flow` [x] is recorded in [the completed tracker](SUITE_TODO_DONE.md).
Processor’s Manual Tagging Review opens in its own window. `W50.beta2-proc-manual-tagging-overhaul` [x] is recorded in [the completed tracker](SUITE_TODO_DONE.md).
Processor Round 5 test build `5542`, `W50.beta2-proc-dogfood-build-r4` [x], is recorded in [the completed tracker](SUITE_TODO_DONE.md) (this commit).

Round 5 Setup Wizard flow and live estimates, `W50.beta2-proc-r5-wizard-flow-and-live-strip` [x], are recorded in the [completed tracker](SUITE_TODO_DONE.md) (this commit).

Round 5 rotation pre-apply and review-sheet keys, `W50.beta2-proc-r5-rotation-and-review-keys` [x], are recorded in the [completed tracker](SUITE_TODO_DONE.md) (this commit).

Processor’s Round 5 Settings reorganization, `W50.beta2-proc-r5-settings-reorg` [x], is recorded in the [completed tracker](SUITE_TODO_DONE.md) (this commit).

Round 5 progress bars and Skip Stage, `W50.beta2-proc-r5-progress-and-skip-stage` [x], is recorded in the [completed tracker](SUITE_TODO_DONE.md) (this commit).

Round 5 local performance and memory audit, `W50.beta2-proc-r5-perf-memory-audit` [x], is recorded in the [completed tracker](SUITE_TODO_DONE.md) (this commit).

Round 6 signed local Release `ArchiveProcessor.app` build (`1.0.0-beta.2`, build `5566`, git `87afba829`), `W50.beta2-proc-dogfood-build-r5` [x], is recorded in the [completed tracker](SUITE_TODO_DONE.md) (this commit).
Round 7 signed local Release `ArchiveProcessor.app` build (`1.0.0-beta.2`, build `5738`, git `65f581ee0`), `W50.beta2-proc-dogfood-build-r6` [x], is recorded in the [completed tracker](SUITE_TODO_DONE.md) (this commit).
- [ ] **`W50.beta2-proc-dogfood-build-r7` — Build the signed local Release `ArchiveProcessor.app` for the owner's Round 8 dogfood pass [S]** (lane: processor) (uses: build) (blocked-on: W50.beta2-proc-r7-combined-app-check, W50.beta2-proc-dogfood-build-r7-start) — **Owner, 2026-12-23 (decisions pass):** "Build at 9pm tonight." The start gate opens at 21:00 on 2026-12-23. Build, sign, audit and stage it in `~/Downloads` as `W50.beta2-proc-dogfood-build-r6` did (`SUITE_TODO_DONE.md`), with a README listing what changed since build 5738, what the check could not cover, and that printed-note linking is left out of this round. If Processor source changed after the checked commit, build the checked commit or try the later changes first. The owner's session starts from `ArchiveProcessor/scripts/dogfood-fresh-start.sh`. Post a (needs you) Daemon Report entry with the path when it is staged.

#### Beta 3 Processor hardening mini-round — W50.beta3-h (owner, 2026-12-19)

Owner-authorized Option 1 focused hardening over the post-Beta-2 Archive Processor & `VisionOCRKit` churn (~17k new lines: Scanned PDFs mode, unified Setup Wizard reading plans & effort routing, 4-turn Box & Folder detection, Indra Tiny tie-breaker, `agy` Gemini route, Helium/Hydrogen routing, review windows). Scoped strictly to Processor + `VisionOCRKit` + Beta 3 docs/DMG (Reader, Notes, ArchiveCore, CLI, and phone companions had negligible/zero changes since Beta 2); `$0` marginal API spend via subscriptions; strict S1/S2 bar; exempt from the July paced-review pause like `W50.rc2`/`W50.rc3`. All items shipped (see [completed tracker](SUITE_TODO_DONE.md)).

## P2 — Reader features (no network; local build/test)
**→ Reader P2 is COMPLETE** (non-standard-PDF cluster · tag near-duplicate finder · document-viewer bugs · dup-filename; side-by-side dropped).

## Owner-requested batch (2026-07-09) — Processor output + Reader UX/viewer
Captured verbatim from the owner; file hints are from the Reader/Processor Implementation Maps (verify
at implementation). Not yet scoped into execution plans — the **decades** item likely warrants one
(cross-app + SPEC). Legend as above (S/M/L · risk · needs).

### Archive Processor
### Capture companions (Android + iOS) — owner decisions 2026-07-15
### Archive Reader — layout & panels
### Archive Reader — tag cloud & filters
### Archive Reader — dates & decades (CROSS-APP + shared SPEC)
### Archive Reader — search
### Archive Reader — sort & smart folders
### Archive Reader — viewer & preview
## Deferred from the 2026-07-09/10 autonomous run → queued for next autonomous run
Correctness bugs from that run's review shipped (`848c9d2`, `f866a0f`, `14118c0`); the items below were
consciously deferred (perf-only / LOW / GUI infra / new idea). All armed in `.maintenance/AUTONOMOUS_PLAN.md`
as **Waves 7–10** for the next daemon run (relaunch the daemon to start it — `ops/autonomous/README.md`).
## P2 — Processor (KI#3 done; rest bucketed by how it can be verified)

**Done:**
**Heads-down doable now (macOS, build-verifiable, NOT phone-gated):**
**Live-session / phone-gated (drive Live Capture — ideally a paired phone — to verify; do interactively, like the viewer bugs):**
> Drive-relay cloud transport: integrated 2026-07-07; the record moved to `SUITE_TODO_DONE.md` §"History moved from SUITE_TODO.md (doc-fix, 2026-11-20)".

## Excluded (not "now": need cost / owner accounts)
- Processor Tier-1 `test-smoke.sh` / Tier-2 `test-tier2.sh` (real OCR → keys + API cost); Reader cloud-drive support; Reader creation-date-mirror (would write metadata onto the real corpus).
- ~~Processor App-Store / Play submission (Phase 4)~~ — **DROPPED (owner 2026-07-16: "we're not doing this any
  time soon").** Off the list entirely; don't re-surface it as an owner action item.

> WS11 paced re-review findings for Processor Capture/ and Net/ (2026-07-18): all closed; the record moved to `SUITE_TODO_DONE.md` §"History moved from SUITE_TODO.md (doc-fix, 2026-11-25)".

## Owner ideas — deferred, NOT for the daemon queue (do not start unprompted)
Design-level ideas the owner wants recorded but explicitly de-prioritised. An autonomous session must
**skip** these: they need the owner's scoping before any code is written. They are kept in
[`FUTURE_FEATURES.md`](FUTURE_FEATURES.md) (from 2026-10-11).

### ⛔ DECLINED — settled, do NOT re-raise in Daemon Report
- **`W49.proc-chatgpt-real-signin` — CLOSED / ACCEPTED AS FAKE-TESTED by the owner 2026-12-05:** On 2026-11-28 the owner tested Sign in with ChatGPT with his Stanford account and hit the workspace block (*"Your organization restricts access to this open-source app"*), after which `W40.fix-processor-codex-cli-segmentation` and `W40.fix-processor-chatgpt-settings-clarity` shipped the **Through Codex CLI** route (2026-11-29). Free personal ChatGPT accounts are ineligible for `chatgpt.tokens.use.direct` token sharing, so they cannot run a real segmentation window. Accepted in `ArchiveProcessor/KNOWN_ISSUES.md` (§W36.seg-opt-siwc) as fake-tested until a personal Plus/Pro account is available. ⛔ Do not re-file or re-hold unless the owner supplies a personal Plus/Pro account.
- **`W46.mixed-route-paid` — RETIRED by the owner 2026-11-05, not run:** Gemini 3.7 Flash drafted 20 of the 35 mark texts verbatim, so its marks arm would be scored mostly on its own text (measurement review pass 10, P10-3), and its region and body arms have no truth on these pages. The Sherlock open readers of W46.mixed-route (GLM-OCR, Qwen3.6-27B), which drafted nothing, settle the mixed-page route.
- **`W46.marks-detect-paid` — RETIRED by the owner 2026-11-05, not run:** Gemini 3.7 Flash drafted the owner core's mark boxes, so it cannot be ranked on them (measurement review pass 9, P9-10), and the gateway serves no 3.8. The public detectors' failure is measured (W46.marks-detect: YOLO11m 8-17 of 45), and W46.mixed-route, whose readers drafted nothing, decides the marks route. ⛔ Do not re-file unless the gateway serves a Gemini that is not the drafter's model.
- **`W46.layout-order-train` — RETIRED 2026-11-04, not run:** free ordering arms already reach tau 0.95 on the owner pages (W46.layout-order-marks), so a trained orderer changes no step. ⛔ Do not re-file unless a new material fails the free arms.
- **The twelve nice-to-have items behind `W46.nice-to-have` — RETIRED by the owner 2026-11-04, not run:** "Let's get rid of the items behind the gate." The DocRes arms (`W46.enh-ocr-input-ppocr`, `-marks-docres`), the remaining open readers (`W46.ocr-new-open-rest`, `-gold`), the capture ladder's remainder (`W46.capture-ladder-sherlock`, `-rest`), `W46.truth-jpeg-rest`, `W46.ocr-postcorrect-paid`, `W46.ent-robust-paid`, `W46.seg-context-paid`, `W46.seg-openpss` and `-paid`. Each was measured as changing no pick or default; records in `SUITE_TODO_DONE.md`. ⛔ Do not re-file them as review work. Four others were promoted the same day instead (efae556a).
- **The full re-run of the window method with the owner's cues (`W36.seg-window2`) — SKIPPED by the owner
  2026-10-05:** "Use only the one box so we have one small comparison. Let's skip the larger re-run." The
  one-box comparison replaced it: the cues prompt through Claude Sonnet 5.5, Claude Opus 5.5, Codex
  gpt-6.1-sol (low) and Gemini 3.8 Flash (low) on Deaver all scored 96.5% pages in an exact document, each
  with the same single false split at page 57, which is also window v1's only error there
  (`segbench-results/cues-models-Deaver.md`, `scripts/segbench/method_window_cues.py`). ⛔ Do not queue the
  three-box Claude re-run again.
- **Auditing the daemon runs that started themselves at login (`W32.plist-relogin`) — DECLINED by the owner
  2026-08-16.** Until `9b05a62` every `stop`/park/COMPLETE only `launchctl bootout`ed the job and left the
  LaunchAgent plist installed with `RunAtLoad=true`, so the next GUI login restarted the daemon with no human
  — observed in `daemon.log` on 2026-08-05 (power-off 15:25, boot 21:56:53, `daemon up (pid 1701)` 22:00:20).
  That violated the standing rule that **only the owner starts the daemon**, and the runs it produced spent
  budget and pushed to `main` unasked. He was offered a read-only log audit (every `daemon up` with no
  preceding human start, what those sessions committed, rough cost) and the same audit plus an
  owner-start-token file the daemon would refuse to run without; **both declined.** His reasoning: the fix has
  landed — all three stop paths remove the plist, `start` reinstalls it, and the plist is gone from
  `~/Library/LaunchAgents/` — so the exposure is closed going forward, and the commits those sessions produced
  went through the ordinary gates and stand as ordinary work. ⛔ **Do not re-open the audit, and do not file a
  start-token guard.** A later session reading that same `daemon.log` evidence will find exactly what prompted
  the offer; it has been made and turned down. Full fix record: `SUITE_TODO_DONE.md`
  §*"Autonomous daemon — full review, Wave 32"* (`W32.plist-relogin`).

- **Changing the Tier-2 mutation-proof discipline so a proof can't touch the owner's real defaults domain —
  DECLINED by the owner 2026-08-10.** Context: closing `W26.fixturehang` required planting each hunk's old
  behaviour back to prove a test went red, and those runs by construction write the real
  `com.archivereader.app` domain — which left his `ar.viewState` and `ar.excludedFolders` polluted, and the
  session then *deleted* the four keys because the originals were unrecoverable. He was walked through three
  alternatives and **turned all three down**: a throwaway defaults domain even when the mutation is *about*
  the real one (weakens the proof), snapshot-and-restore around such a run (itself a write, and the read path
  hangs under TCC), and park-and-ask-first (stalls the daemon). **So: keep the discipline exactly as it is
  and accept the occasional settings reset.** His reasoning, which is the part worth not relitigating: the
  *shipped* code no longer touches his domain at all, so this can only recur when a proof deliberately
  re-plants the old bug, and every alternative dilutes the one gate that caught a vacuous guard. ⛔ Do not
  re-open this as a Daemon Report entry, and do not "improve" it in passing while working a nearby item.
  Full incident record: `SUITE_TODO_DONE.md` §Wave 26 (`W26.fixturehang`).

- **An `androidTest` source set + Compose UI-test lane for ArchiveCapture — DECLINED by the owner
  2026-07-31.** ArchiveCapture has no instrumented-test lane, so every Compose line ships visually
  unverified, and a session has now written this up **three times** (W23.h4's `AlertDialog`, W23.m1, and
  W23.m8's two status rows) as "if you ever want this closed…". The owner considered it in the Morning
  Review walkthrough and chose not to spend the build-config change on it. **So: ship Compose changes with
  headless JVM coverage of the logic — which is what `./gradlew --offline testDebugUnitTest` already gives —
  state plainly in the commit that the pixels are unverified, and do NOT open a new Daemon Report entry
  about the missing lane.** One line in the Session Log is enough. Revisit only if the owner asks.


## Archive Reader at corpus size, and the owner's notes of 2026-11-10

The owner used the Reader on the full corpus (about 91,000 PDFs) and sent fifteen points; his instruction was to fix
shared causes, not symptoms. What was read and measured, the causes, and which item answers which point:
`execution-plans/reader-owner-notes-2036-11-10.md` (delete when the last item here ships). In short: every small change
is handled as a whole-library change on the main actor; the view model does whole-corpus work in view bodies; the viewer
rebuilds everything on each file switch; the selection has no anchor or current item; shortcuts and names are written in
several places and drift; the item type is stored as a colour. The Reader's VM UITests pass on macOS 27 since
`W40.vm-macos27-reader` (2026-11-12); Reader items verify with the unit bundle, `ReaderAtSizeTests`, the render guards and
their UITests in the guest. Owner's calls, 2026-11-10: a row that drops out of a smart folder or search leaves at once and the
next row is selected (point 12); the UIUC and Bower pages are tests of the pipeline, and a bulk re-read of the corpus
waits until the pipeline is sorted out (points 6, 9).


## Archive Reader — the owner's notes of 2026-11-13

Owner, 2026-11-13: eight points on the Reader, filed as given. The first is a bug and goes first.

### Archive Reader — holistic pre-user-testing review (owner, 2026-11-25)



## Archive Notes — owner requests (2026-10-28)

### Archive Notes — holistic pre-user-testing review (owner, 2026-11-25)



## ArchiveCore, Shared Packages & Suite Infrastructure — holistic pre-user-testing review (owner, 2026-11-25)


## Model interface — CLI, MCP server & Agent Skill (1.1 release) — W51 (owner, 2026-11-28)

*Owner, 2026-12-09: the 1.1 label is dropped. Open app items under this heading are part of the Closed Beta or sit behind the 2.0 gate; see "Closed Beta operations and the 1.1 fold-in — W50.beta". The heading is kept because completed entries cite it.*

One UI-free Swift executable (`archivesuite`) built directly on `packages/ArchiveCore` and an extracted `packages/ArchiveNotesCore`, exposing both a fast CLI + `SKILL.md` for host-shell agents (Claude Code, Codex, Antigravity, Cursor) and a lean `stdio` MCP server mode (`archivesuite mcp`) packaged as a one-click `.mcpb` bundle for desktop chat/VM-sandboxed apps (Claude Desktop Chat & Cowork). Read-only by default; writes require explicit opt-in (`--allow-writes`) and route strictly through Archive Suite's audited writers (`CatalogueWriter`, `ImproveOCRManifest`, `NoteStore`). Never alters archival PDF bytes or spends API money silently.


## December 1 benchmark preparation


## Manual work on existing archive collections (owner, 2026-11-30)


## Additional 1.1 release work (owner, 2026-11-30)

*Owner, 2026-12-09: the 1.1 label is dropped. Open app items under this heading are part of the Closed Beta or sit behind the 2.0 gate; see "Closed Beta operations and the 1.1 fold-in — W50.beta". The heading is kept because completed entries cite it.*

- [ ] **W52.proc-note-link-vlm-ship — Decide whether to package and wire a local 4B VLM (`Qwen3-VL-4B-Instruct`, 4-bit MLX) into Archive Processor for printed note linking [M · Tier-2]** (lane: processor-runtime) (uses: build,vm) (blocked-on: W49.note-link-final-check, W52.proc-note-link-vlm-holdout-eval, W52.proc-note-link-vlm-localize, W52.proc-note-link-def-and-router, W52.proc-note-link-vlm-mac-verify) — **Owner, 2026-12-09:** gate answered. If `W52.proc-note-link-def-and-router` and `W52.proc-note-link-vlm-mac-verify` clear their recorded bars, ship the local note-linking model as an optional download like the other models; no further owner question unless a bar is missed. — **Owner, 2026-12-04; updated 2026-12-08:** `W52.proc-note-link-vlm-localize` is complete ([results & measurement card](ArchiveProcessor/segbench-results/note-link-vlm-localize.md)). The frozen 4-bit `Qwen3-VL-4B-Instruct` route (`2.895 GiB` disk, `≤ 5.082 GB` worker lifetime peak footprint; combined Processor+worker RAM unmeasured) raised sealed 8-book body localization `43.6% → 74.3%` (`94.2%` non-tabular) with `0/32` VLM-added wrong links, `0` duplicates, `0` baseline lost, and `+9.77 pp` over Vision-only strips (`65/307`), reaching `87/98 (88.8%)` in a post-hoc 3-book subgroup where `PrintedNoteLinks.swift` parsed note definitions; however, pooled exact coverage failed 3/11 gates (`95/307 = 30.94%`, `+10.42 pp` vs Vision `63/307`, `1.324 GiB` peak host swap delta [`−0.312 GiB` signed start→end]; replay median `70.5 min/book` excluding initial OCR, `108.0 min` on a 1,374-page control) because `133/228` localized markers did not link downstream and Stage-1 over-routed `64.1%` of pages. **Owner, 2026-12-08:** keep the trained 4-bit weights (skip tabular dagger retraining), hold packaging for 1.1, and solve note-definition recovery + target-gated routing (`W52.proc-note-link-def-and-router`) first, then run isolated Mac RAM/swap/latency verification (`W52.proc-note-link-vlm-mac-verify`) only once Parts 1–2 are solved before returning to `W52.proc-note-link-vlm-ship-owner-ok`. — Owner, 2026-12-19 walkthrough: 1.0 ships and gates at frozen `v2` 4-bit MLX (`1A-3` stays skipped; 6/8-bit edge-case test & further localizer work queued for 2.0 in `W52.note-link-vlm-2.0-width-and-model`). — **Measurement review 2026-12-21 pass 26 (P26-8):** synchronize frozen `v2` 4-bit's conflicting `processor_config.json` with `preprocessor_config.json` (`3,136..500,192 px`) or pin image-processor bounds in `LocalModelWorker.py` before packaging.

## Broader historian adoption & 1.1 feature batch — W52 (owner, 2026-12-04)

*Owner, 2026-12-09: the 1.1 label is dropped. Open app items under this heading are part of the Closed Beta or sit behind the 2.0 gate; see "Closed Beta operations and the 1.1 fold-in — W50.beta". The heading is kept because completed entries cite it.*

Owner-queued 2026-12-04 for 1.1 (runs below `TIER RC` so 1.0 release-candidate blockers always drain first; all items are designed for high autonomous verification with zero or minimal owner review sheets). Respects the standing boundaries: strict corpus file safety (Reader never mutates archival PDF bytes), no in-app AI/agent research workflows, and strict division of labor with Zotero. **Progressive disclosure rule (owner, 2026-12-04; codified in `CLAUDE.md` §"Progressive disclosure"):** every new capability must be *discoverable on demand* (menus, context menus, discreet `+ Add …` buttons, collapsed disclosures, or opt-in settings) rather than adding permanent controls, rows, or chrome that overwhelm users when unused. The three `W52.ux-*-calm` passes run first at the top of W52 so default surfaces are calm before new 1.1 features land (defaults can be tuned further through real usage).











- [ ] **W52.bench-strata-efficiency — Every-3-days ArchiveOCRBench strata-freezing efficiency audit (acquisition yield + pipeline speed) [S · standing]** (lane: ops,bench) (uses: light) (blocked-on: W52.bench-strata-efficiency-due) — **Owner, 2026-12-23 (standing 3-day cadence via `ops/agent/arch-review.py` `upkeep`):**
  - Measure recent strata-freezing throughput over the past 3 days from `~/.local/state/archive-autonomous/ledger.jsonl`, `~/.local/state/agent-manager/heavy-jobs.log`, and git history: freeze yield per session (freezing commits vs. discovery/dead-end/partial-staging checkpoints), median/p90 session duration, `heavy-lock` waits, `churro_audit_stream.py` runtimes/failures/RSS, and stratum ID collision or rebase churn.
  - Audit acquisition & verification bottlenecks: run `triage_clickthroughs.py` on newly downloaded folders in `W52.bench-expand-clickthroughs/`, check pre-download hit rate (books dropped after download vs. frozen), verify high-yield active-login portals (PARADISEC, AILLA, CrossAsia, Academia.edu, ResearchGate, Stanford Libraries databases & LibGuides) and `SHOPPING_LIST.md` are being mined effectively, and check whether downloaded leads are draining ahead of open-web hunting.
  - Identify the top 1–2 concrete code, tooling, or acquisition-workflow bottlenecks slowing strata freezing; implement small direct improvements (with unit tests) or queue larger follow-ups in `SUITE_TODO.md` + `.maintenance/AUTONOMOUS_PLAN.md`.
  - Never tick `[x]` on this standing item. On each pass, append a dated `W52.bench-strata-efficiency-YYYYMMDD` summary line to `SUITE_TODO_DONE.md`, run `python3 ops/agent/arch-review.py strata-efficiency-done`, and re-arm the gate with `ops/autonomous/plan-edit.sh .maintenance/AUTONOMOUS_PLAN.md rearm W52.bench-strata-efficiency-due "<date>: <summary>"`. Each pass's commit message must name the bare tag `W52.bench-strata-efficiency`.

- [ ] **W52.bench-expand-hygiene — Weekly bench-expand hygiene, drift audit & catalog refresh [S · standing]** (lane: ops,bench) (uses: light) (blocked-on: W52.bench-expand-hygiene-due) — **Owner, 2026-12-19 (standing 7-day cadence via `ops/agent/arch-review.py` `upkeep`; Stage G5 of `bench-expand-goals-plan.md`, closed via `W52.bench-goals-close`):**
  - Verify `ArchiveOCRBench/build.py --check`, all `ArchiveOCRBench` & corpus unit tests, `ops/autonomous/check-policy-coherence.sh`, `ops/autonomous/check-plan-sync.sh`, and `ArchiveProcessor/scripts/segbench/corpus/bench_progress.py --audit`.
  - Fix unregistered strata, schema drift, stale `panel-data.json`, missing caches, or contamination mismatches; update completed Tier 1.a/1.b flags and saturation notes in `ArchiveOCRBench/data/bench_coverage_plan.json` and refresh `script-specialist-catalog.md`; once `ArchiveOCRBench/data/strata_index_meta.json` lands, verify every newly frozen Tier-1 stratum has its 7 sidecar fields and `ai_index_targets` shortfall counts stay current (`execution-plans/archiveocr-index-v1-plan.md`); rebuild `ArchiveOCRBench` if stale.
  - Never tick `[x]` on this standing item. On each pass, append a dated `W52.bench-expand-hygiene-YYYYMMDD` summary line to `SUITE_TODO_DONE.md`, run `python3 ops/agent/arch-review.py bench-hygiene-done`, and re-arm the gate with `ops/autonomous/plan-edit.sh .maintenance/AUTONOMOUS_PLAN.md rearm W52.bench-expand-hygiene-due "<date>: <summary>"`. Each pass's commit message must name the bare tag `W52.bench-expand-hygiene`.

- [ ] **W52.ops-storage-safety-audit — Whole-project storage-safety & backup audit; move/mirror irreplaceable assets out of caches and re-arm weekly [S · Tier-2 · standing]** (lane: ops) (uses: light) (blocked-on: W52.ops-storage-safety-audit-due) — **Owner, 2026-12-18 (near top of TIER RC; first full-project audit runs immediately, then weekly via `ops/agent/arch-review.py` 7-day cadence):**
  - Audit all project storage locations (`~/Library/Caches/ArchiveSuiteRehearsal/`, `~/Library/Application Support/ArchiveSuiteRehearsal/`, `~/Models/archive-suite/`, `/Volumes/Archive Test/`, and any script-default paths in `ArchiveProcessor/scripts/`, `ArchiveOCRBench/`, and `ops/`) against the two-zone CrashPlan backup rule in `~/Claude/CLAUDE.md` ("Custom fine-tuned model weights, LoRA adapters, trained checkpoints, and the exact inputs behind a kept model or a published figure — training/eval packs, split manifests, fingerprint files, hash lists, labels, benchmark strata — must live in CrashPlan-backed `~/Models/archive-suite/` with a verified copy on `/Volumes/Archive Test/Models/archive-suite/`, never only in `~/Library/Caches/`, `Application Support/ArchiveSuiteRehearsal/`, or `_NoBackup`").
  - **Make all necessary changes directly — do NOT pause to consult the owner:** consolidate/copy any remaining unbacked irreplaceable files (including any extension strata missing from `~/Models/archive-suite/bench-corpus/extension-v1/kept/`, note-link/segmenter training/eval packs, LoRA adapters, and published-figure receipts) into `~/Models/archive-suite/` and mirror them to `/Volumes/Archive Test/Models/archive-suite/`; update code defaults (plus `gt_review.json` pins if touching `segbench/corpus/*.py`) and leave symlinks at legacy cache paths so running workers don't break; verify unit tests (`test_gt_integrity.py`, `test_arch_review.py`, etc.).
  - **Tier-2 adversarial review required on every pass (owner, 2026-12-18):** before committing/pushing, run `Agent Manager/bin/review-diff` (preferring a different model family; same-family fallback only when another subscription is unavailable) covering both the git diff and the full list of file moves, mirrors, symlinks, and deletions performed during the pass, and fix any findings before shipping.
  - Never tick `[x]` on this standing item. On each pass, append a dated summary line to `SUITE_TODO_DONE.md`, run `python3 ops/agent/arch-review.py storage-audit-done`, and re-arm the gate with `ops/autonomous/plan-edit.sh .maintenance/AUTONOMOUS_PLAN.md rearm W52.ops-storage-safety-audit-due "<date>: <summary>"`.

- [ ] **W52.bench-index-vllm-shakeout — Stage and hold tiny 6-page ArchiveOCR-Dev v1.0 vLLM config shakeout pack for Sherlock [XS]** (lane: bench,segbench-ocr) (uses: light) (cluster: sherlock) — **Owner, 2026-12-22 (`I00a` of [`execution-plans/archiveocr-index-v1-plan.md`](execution-plans/archiveocr-index-v1-plan.md); 1.0, `PREP_ONLY`):** Stage `ArchiveProcessor/scripts/segbench/sherlock/index-shakeout/` into `$AGENT_STATE/artifacts/index-vllm-shakeout-20261223-dev`, verify `submit.sh --dry-run` and `batch.check_pack` (manifest `packs/W52.bench-index-vllm-shakeout.json`, 4 jobs, 8.25 GPU-h ceiling: `gemma-4-12b-it`, `gemma-4-31b-it`, `Mistral-Small-3.2-24B-Instruct-2506`, `Qwen3.6-35B-A3B-FP8`, `Qwen3.5-122B-A10B-FP8`, `GLM-4.6V-FP8`), and hand off with plain `plan-edit.sh hold` (`"ready to submit: ..."` — never `--sherlock` on a `sherlock`-marked item) for the next every-other-day Sherlock Duo pass. Notes: [`execution-plans/items/W52.bench-index-vllm-shakeout.md`](execution-plans/items/W52.bench-index-vllm-shakeout.md).
  **Collect in the next owner-started Sherlock session (2026-12-23):** job `56851209` (4x H100: qwen3.5-122b, glm-4.6v, gemma-4-31b) was submitted by hand, so `batch_mac.py` does not list it. Once it has ended, copy `sherlock-results/index-vllm-shakeout-20261223b/` into `$AGENT_STATE/artifacts/index-vllm-shakeout-20261223b-results/`. The other results of that rerun are already there. An engine session never contacts Sherlock.
  Pass 27 evidence condition (2026-12-23). Stage six real, pinned, licensed Dev images. Record per-candidate image inference, timing, caps and table-mode output before reporting a configuration as ready for Wave 1. Keep distinct server-startup results for candidates that only pass the health check.


- [ ] **W52.ovis-max-pixels-probe — Test OvisOCR3's recommended 2880x2880 image limit on capped pages before any rescore [S]** (lane: segbench-ocr) (uses: light) — **Owner, 2026-12-23 ("Queue work that's better queued"):** our OvisOCR3 runs set no image limit, unlike its model card. In the two packs rerun on 2026-12-23, 164 of 400 pages were capped and 9 errored because the image filled the 16,384-token context.
  - Prepare one pack of at most 60 pages from OvisOCR3 packs already run: about 40 capped or errored pages over 2880x2880 pixels in area, spread over at least six strata, and about 20 large pages that finished normally. Fix the page list and its rule before running. Change only the limit (`max_pixels` 2880*2880); keep the revision, prompt, context, token cap and vLLM version.
  - Hand it to the next `W52.sherlock-weekly-vllm-batch` bundle. Never contact Sherlock from an engine session.
  - Compare with the existing replies on the same pages: capped and errored counts, strict NES with a paired bootstrap interval, and any loss on the pages that finished normally. Pages at or under the limit are unaffected by it, so count how many scored pages exceed it.
  - Report the result and the size of a full rerun to the owner. Do not rerun or rescore other packs, and do not change the default, without his answer.

- [ ] **W52.sherlock-weekly-vllm-batch — Every-other-day bundled Sherlock prep for vLLM-compatible benchmark/eval backlog (Colab focuses on T4/non-vLLM work, with periodic expansion check) [S · standing]** (lane: segbench-ocr) (uses: light) (cluster: sherlock) — **Owner, 2026-12-22 (top of TIER RC; standard submission interval updated from weekly to every other day / every 2 days):**
  - **Colab vs. Sherlock split:** Inspect `~/.local/state/agent-manager/colab/queue/` and any newly ready `W52.bench-lang-script-expand` / `segbench` packs. Select all **vLLM-compatible L4/G4/A100 packs** (`LightOnOCR-3-4B`, `OvisOCR3`/OmniVision, `Qwen`, `GLM-OCR`, etc.) for Sherlock, and leave **Kraken, PaddleOCR, QARI, custom-env script specialists, and T4-only jobs** on Colab by default.
  - **Scope-expansion check (owner, 2026-12-22):** On each bundle pass, check (a) current Colab queue depth & 7-day T4/L4 drain rate (`~/.local/state/agent-manager/colab/cu-log.jsonl` and `queue/`) vs. expiring Colab CUs, and (b) recent Sherlock turnaround and fairshare from the previous batch. Record in `execution-plans/items/W52.sherlock-weekly-vllm-batch.md` whether it is worth expanding the next Sherlock bundle to include **PaddleOCR** (already has `$SH_PPOCR_ENV` via `setup-ppocr-job.sh`), **Kraken**, or **HF/QARI specialist overlays** (lightweight `--system-site-packages` venvs over `$SH_IMG` with weights staged in the CPU job) when Colab's T4/non-vLLM queue is backing up faster than Colab drains it.
  - **Bundled Sherlock kit (`PREP_ONLY` — never contact Sherlock):** Package the selected packs into 1–2 consolidated Sherlock GPU jobs (each ≥30 min of work on L40S/H100, modeled on `ArchiveProcessor/scripts/segbench/sherlock/corpus-phase2/g4-fallback-job.sh` with `--max-num-seqs 64` default cap, resumable skip-ok per pack/candidate, and results rsynced to `$GROUP_HOME/$USER/archive-suite/sherlock-results/`). Keep the bundle under 2 GB if possible so `batch_mac.py send` works directly without DTN; otherwise note DTN upload steps explicitly.
  - **Provenance, dry-run, and Colab dedup list:** Record the exact list of bundled Colab job IDs in `execution-plans/items/W52.sherlock-weekly-vllm-batch.md` (alongside the size-and-necessity review and GPU-hour ceiling) so those queued Colab jobs can be cancelled cleanly at Sherlock submit time (do **not** cancel them before submit). Commit the batch manifest at `ArchiveProcessor/scripts/segbench/sherlock/packs/W52.sherlock-weekly-vllm-batch.json`, verify `submit.sh --dry-run` and `batch.check_pack` (0 problems) + unit tests, and end with `ops/autonomous/plan-edit.sh .maintenance/AUTONOMOUS_PLAN.md hold W52.sherlock-weekly-vllm-batch "ready to submit: ..." --sherlock`.
  - **Every-other-day cadence (owner, 2026-12-22):** Never tick `[x]` on this standing item. After each Sherlock batch is submitted/collected and scored, append a dated `W52.sherlock-weekly-vllm-batch-YYYYMMDD` summary line to `SUITE_TODO_DONE.md` and prepare the next bundle **2 days later** (every other day).
  - **2026-12-23:** first bundle fetched (55 packs, 8,496 planned page inputs). Imported and verified the 51 completed packs (8,016 replies). Scoring and collection of the three failed-pack reruns are pending. [Batch notes](execution-plans/items/W52.sherlock-weekly-vllm-batch.md).

- [ ] **W52.ops-colab-a100-g4-trial-review-20261224 — Review 1-week A100/G4 trial for W52.bench-lang-script-expand [XS]** (lane: ops) (uses: light) (not-before: 2026-12-24) — **Owner, 2026-12-17:** Runs automatically on or after `2026-12-24` to revisit the 1-week `A100`/`G4` allowance (`2026-12-17` → `2026-12-24`) for `W52.bench-lang-script-expand` (packed `<= 8B–9B` batches, keeping the `350 CU` reserve floor and P1/P2 ML priority). Inspect `colab/cu-log.jsonl` and `colab/done/` in `~/.local/state/agent-manager/` and report (a) allocation success rate vs. `L4`/`T4`, (b) CU burned/day vs. the `2027-01-15` expiry pace, (c) throughput gain per CU and per wall-hour, and (d) whether the `350 CU` reserve floor and P1/P2 ML queue stayed healthy. Recommend keep, adjust, or return to `L4`/`T4` only, append a `(needs you)` `Daemon Report` entry via `plan-edit.sh report` with the numbers and recommendation so the owner is alerted once when ready, and wait for the owner's call before changing policy (the trial stays active until the owner decides).
- [ ] **W52.proc-note-link-def-and-router — Fix printed-note definition recovery (deterministic + stronger OCR reader where Vision drops note starts) and target-gated Stage-1 VLM routing [M]** (lane: processor,segbench) (uses: light,build) (blocked-on: W52.proc-note-link-def-and-router-owner-ok) — **Owner, 2026-12-08 (bottom of 1.0/1.1 queue; keep the trained 4-bit `Qwen3-VL-4B-Instruct` weights from `W52.proc-note-link-vlm-localize` — skip tabular dagger retraining):** Address the two root causes that blocked `W52.proc-note-link-vlm-localize` ([results](ArchiveProcessor/segbench-results/note-link-vlm-localize.md)): **(1) Note-definition recognition (where `133/228` VLM-localized body markers failed to link downstream):** fix 2-column backmatter endnote section detection and 2-up same-page footnote matching in `PrintedNoteLinks.swift`, and evaluate recovering missed footnote-start numbers (e.g., where Apple Vision read `0/41` leading footnote numbers on `fresh-sym-2`) — do **not** assume Apple Vision alone can solve footnote-start reading; test whether one of Archive Processor's stronger existing OCR readers (local or cloud OCR, or cropped footnote-zone reads) is needed when Vision misses note prefixes. Replay against both plain baseline and the cached frozen 4-bit VLM body-marker outputs (zero VLM retraining) while preserving `0` baseline losses, `0` duplicates, and `≤ 2%` wrong links. **(2) Target-gated Stage-1 VLM routing:** replace the loose heuristic router (`64.1%` of pages routed; `6,214` tiles / `108 min` on a 1,374-page no-notes control) so VLM crops only run on pages with parsed unlinked note targets (or opt-in mode), measuring tile/page reduction on controls and note books without losing recalled links. Keep tuning strictly separated from final untouched verification (any work inspected for tuning becomes diagnostic; verify final numbers on fresh untouched books before closing). — **Owner, 2026-12-10 walkthrough:** moved to the top of the queue so it runs on Claude before Codex and Gemini return on 2026-12-12 (its final untouched-book reference must be drafted outside the Gemini and GPT teacher families, so Claude is the only family that can do it). — **Owner, 2026-12-10 (later):** the endnote work goes to the back of the 1.0 queue (supersedes this morning's move to the top of TIER RC); W52.proc-note-link-vlm-mac-verify and W52.proc-note-link-vlm-ship follow it there. — **Measurement review 2026-12-21 pass 26 (P26-7, P26-8):** (a) final untouched-book verification must run whole-book (never scored-page-only tiles) on split PDFs including full control pages (not `0`-tile `LA7HK33N`); (b) before adopting `1B-3 mlx-8bit`, run the plan's required 44-crop footnote diagnostic (`>= 90%`) and untouched book-level replay, reporting `unmatched_predictions`/precision alongside Option A recall.
  Pass 27 evidence condition (2026-12-23). Before pooling final book scores, verify each row against current PDF/evidence, configuration, model, scripts and scorer/build fingerprints. Distinguish pages selected for routing from pages with tile receipts. The two manually checked rows stand.
  Pass 22 evidence condition. The final untouched-book reference must include a drafter outside the two teacher families (Gemini 4 Neon, GPT-6.2 Astra) or owner adjudication of the disputed boxes; report agreement with the teacher-convention reference separately; and include a pre-fix Apple Vision arm so the shipped matcher fix's gain on untouched books is measured. Reasons: [pass 22](execution-plans/processing-review/measure-reviews/2026-12-09.md) finding 1. **Owner, 2026-12-10 walkthrough:** the outside drafter is Claude Sonnet 5.6 (updated 2026-12-21 from 5.5) through the Claude subscription (`claude -p`, $0), blind to the teacher reference and the student outputs; no separate re-score of the sealed 8 books (the proposed W50.note-link-ref-claude was dropped as overkill).
  **Owner, 2026-12-10 — new target, supersedes the footnote, 2-column, dagger and mixed-panel parts above:** ship for one case, a well-scanned monograph with numbered endnotes in a single one-column Notes section at the back. 2-up books are split into single pages before anything reads them; endnotes only; on-device models only for linking (Vision, the trained 4-bit localizer and every reader the app downloads); quality before speed. The fresh panel is rebuilt to that case. Criteria, measurement and draft ship bars: [note-link-endnote-target.md](execution-plans/note-link-endnote-target.md). The rest moves behind 2.0: `W52.note-link-footnotes`, `W52.note-link-endnote-layouts`, `W52.note-link-symbols`, `W52.note-link-low-quality`, `W52.note-link-llm-reader`.
  The diagnostic scratch case [S-281](verification/SUSPECTS.md#s-281--the-endnote-replay-can-skip-a-reference-above-the-notes-heading) checks routing above a mid-page Notes heading. Keep it separate from the untouched-book measurement.
  Measurement review pass 25 (2026-12-19), finding 9: the 6+1 panel in `note-link-6plus1-eval.md` is now in-sample (tuned by `ea017f92d`), and `2up-1 (6IUPGATG)` (69% of panel refs) has duplicate Notes scans across which the frozen blind reference splits destinations (causing 10/48 strict wrong clicks vs 0/48 under alternate-copy sensitivity). Treat the 6+1 panel as diagnostic only; build a truly untouched fresh book panel (checking for duplicate Notes scans before freezing blind truth) for the final ship gate, and keep `"Active min"` vs `"Inference min"` timing columns consistent.

- [ ] **W52.note-link-footnotes — Link same-page and 2-up footnotes [M]** (lane: processor,segbench) (uses: light,build) (blocked-on: W50.v3-release) — **Owner, 2026-12-21:** moved to 3.0 gate (`W50.v3-release`; was `2.0-spare`). **Owner, 2026-12-10:** split out of W52.proc-note-link-def-and-router when it was narrowed to one-column numbered endnotes. Includes the measured stronger-reader gain on footnote numbers (Claude relabel on two diagnostic books: 0/41 → 41/41 and 18/54 → 50/54). Context: [note-link-endnote-target.md](execution-plans/note-link-endnote-target.md).
  The existing 2.0 gate also applies to the mixed-spread and ambiguous-number scratch cases, S-288 and S-289 in the suspect register.
- [ ] **W52.note-link-endnote-layouts — Link two-column Notes sections and per-essay or per-chapter Notes in edited volumes [M]** (lane: processor,segbench) (uses: light,build) (overflow: 2.0-spare) — Owner, 2026-12-16: 2.0 spare-overflow gate (runs only when no higher non-standing item is runnable). **Owner, 2026-12-10:** split out of W52.proc-note-link-def-and-router when it was narrowed to one-column numbered endnotes; behind 2.0. Builds on the 2026-12-10 per-article and 2-column matcher work in W52.proc-note-link-def-and-router. Context: [note-link-endnote-target.md](execution-plans/note-link-endnote-target.md).
- [ ] **W52.note-link-symbols — Link symbol and dagger note markers, including dense tabular daggers [M]** (lane: processor,segbench) (uses: light,build) (cluster: colab) (blocked-on: W50.v3-release) — **Owner, 2026-12-21:** moved to 3.0 gate (`W50.v3-release`; was `2.0-spare`). **Owner, 2026-12-10:** split out of W52.proc-note-link-def-and-router when it was narrowed to one-column numbered endnotes. Dense tabular daggers need localizer retraining (fresh-sym-1: 18/84 markers found). Context: [note-link-endnote-target.md](execution-plans/note-link-endnote-target.md).
- [ ] **W52.note-link-low-quality — Note links on worn or low-quality scans and poor text layers [M]** (lane: processor,segbench) (uses: light,build) (overflow: 2.0-spare) — Owner, 2026-12-16: 2.0 spare-overflow gate (runs only when no higher non-standing item is runnable). **Owner, 2026-12-10:** split out of W52.proc-note-link-def-and-router when it was narrowed to one-column numbered endnotes; behind 2.0. Measure separately from the well-scanned target case. Context: [note-link-endnote-target.md](execution-plans/note-link-endnote-target.md).
- [ ] **W52.note-link-llm-reader — An optional subscription or cloud reader for note numbers [S]** (lane: processor,segbench) (uses: light,build) (overflow: 2.0-spare) — **Owner, 2026-12-21:** moved to 2.0 spare-overflow gate (runs only when no higher non-standing item is runnable; was `W50.v2-release`). **Owner, 2026-12-10:** split out of W52.proc-note-link-def-and-router when it was narrowed to one-column numbered endnotes; behind 2.0. Put the route, privacy and cost question to the owner with the measured gain before building. Context: [note-link-endnote-target.md](execution-plans/note-link-endnote-target.md).


- [ ] **W52.proc-note-link-vlm-mac-verify — Verify isolated-host Mac swap, combined Processor+VLM RAM, and end-to-end OCR+VLM latency for the local 4B note-linking route [S]** (lane: processor,segbench) (uses: light,machine) (blocked-on: W52.proc-note-link-def-and-router) — **Owner, 2026-12-08 (bottom of 1.0/1.1 queue; strictly gated behind solving `W52.proc-note-link-def-and-router`):** Do not run until `W52.proc-note-link-def-and-router` demonstrates that note-definition recovery and target-gated routing clear the coverage and tile-budget bars. On an isolated, quiescent 18 GB M3 Pro (no concurrent heavy load or sleep/wake cycles), measure (a) combined concurrent Archive Processor + 4-bit `Qwen3-VL-4B-Instruct` physical footprint (`≤ 10 GB` target), (b) isolated-host swap growth (`≤ 0.250 GiB`), and (c) true end-to-end whole-book wall time including initial OCR (and any stronger footnote-zone reader) + target-gated VLM crops + matching/writing. Update [note-link-vlm-localize.md](ArchiveProcessor/segbench-results/note-link-vlm-localize.md) and hand the final scorecard to `W52.proc-note-link-vlm-ship-owner-ok` / `W52.proc-note-link-vlm-ship`. — Owner, 2026-12-19 walkthrough: 1.0 ships and gates at frozen `v2` 4-bit MLX (`1A-3` stays skipped; 6/8-bit edge-case test & further localizer work queued for 2.0 in `W52.note-link-vlm-2.0-width-and-model`). — **Measurement review 2026-12-21 pass 26 (P26-7, P26-8):** synchronize frozen `v2` 4-bit's conflicting `processor_config.json` with `preprocessor_config.json` (`3,136..500,192 px`) or pin image-processor bounds in `LocalModelWorker.py` before packaging; if `1B-3 mlx-8bit` (`4.77 GiB`, `7.66 GiB` combined with `v2`) is carried forward, measure its combined Processor + `LocalModelWorker.py` RAM and parity too.

- [ ] **W52.bench-lang-script-expand — Incrementally expand public OCR benchmark coverage across languages, scripts, time periods, and item types using spare capacity [S per slice · standing]** (lane: colab) (uses: light,long-clock) (cluster: colab) — **Owner, 2026-12-05 (updated 2026-12-19; cycling spare-capacity item; never tick `[x]`):** keep the 895-page public benchmark frozen; add versioned extension strata (`N7+`/`L10+`, `E1+`) under the **70/15/15 Tier 1/2/3 split** (`2027-01-15` horizon; never throttle freezing for local lag; prioritize Tier 1 in `ext_colab_batch.py`). Follow the unified authoritative charter: [`execution-plans/items/W52.bench-lang-script-expand.md`](execution-plans/items/W52.bench-lang-script-expand.md).
  **Owner, 2026-12-23 (first reads are scripted):** upkeep runs `ext_colab_batch.py autoqueue --apply`, which queues the `PaddleOCR-VL-1.6` packs. Sessions do not queue those by hand; they collect, check and score results, and queue only specialists, challengers and reruns (charter §Colab Queue Prioritization).
  **Owner, 2026-12-14 (standing source threshold):** Once any non-European continent has more than 2 European-language sources, all new sources for that continent must come from non-European languages (exceptions may be made for creoles, not for mainstream European languages). This threshold also applies to handwritten manuscripts.
  **Owner, 2026-12-22 walkthrough:** (1) Keep post-bundle `OvisOCR3` and `LightOnOCR-3` packs off Colab so they accumulate for next week's Sherlock bundle (Colab stays focused on PaddleOCR/Kraken/Calamari/Qari). (2) Use Claude Sonnet 5.6 for new benchmarks going forward, and hold off on redoing existing benchmarks with new Claude models until closer to release.
- [ ] **W52.bench-expand-cloud-hydrogen — Score unscored and newly frozen extension strata with Gemini Helium/4 Hydrogen (low effort) [S per slice · standing]** (lane: bench) (uses: light,long-clock) (agent: gemini) (gate: final-day) — **Owner, 2026-12-17 (updated 2026-12-23: final 24 hours only, the same rule as Claude and Codex; `$0` API; never tick `[x]`):** blocked by `(gate: final-day)` until Gemini is `<24 h` from its weekly reset with quota left. Then score 3–5 strata/session via `ext_cloud_hydrogen.py` (`--routing auto`: `gemini-helium-low` clean/ceiling/mid, `gemini-4-hydrogen-low` hard/Hebrew/tabular/low-resource MS; no High/XHigh). Prioritize unscored strata, then missing Gemini comparators; batch-per-session. Charter: [`execution-plans/items/W52.bench-lang-script-expand.md`](execution-plans/items/W52.bench-lang-script-expand.md).
- [ ] **W52.bench-expand-cloud-eow — Backfill missing cloud OCR scores using a subscription in its final 24 hours [S per slice · standing]** (lane: bench) (uses: light,long-clock) (gate: final-day) — **Owner, 2026-12-16 (updated 2026-12-19, 2026-12-22; final-day spend-down track; never tick `[x]`):** unlocked by `(gate: final-day)` when a subscription is `<24 h` from reset with `<100%` used (spend out to 100%; `ops/autonomous/bin/agy` quota floor removed to match 2026-12-16 policy). Strict same-family `$0` API rule: **Claude (`Sonnet 5.6` / `Haiku`, below-Opus ceiling)**, **Codex (`GPT-6.2 Sol` low)**, and **Gemini (`gemini-helium-low` / `gemini-4-hydrogen-low`)**. Select strata via `ArchiveProcessor/scripts/segbench/corpus/bench_progress.py --next-cloud-eow claude|codex` — prioritizing strata where **Gemini scores poorly (`gemini_nes < 0.70`)** and **Tier 1 gaps** during final-24h leftover subscription quota (plus a targeted pre-release pass before 1.0 launch, when the owner asks for it). Charter: [`execution-plans/items/W52.bench-lang-script-expand.md`](execution-plans/items/W52.bench-lang-script-expand.md).
- [ ] **W52.bench-expand-depth — Source, verify, and freeze Tier 1 scholarly-language strata (with automatic `1.a → 1.b → 2 → 3` rollover) [S per slice · standing]** (lane: bench) (uses: light) (rotate: bench-tier1) — **Owner, 2026-12-19 (70% Tier 1 weight via `ROTATE_TIER_WEIGHTS`; replaces legacy `2:1 depth:breadth`; never tick `[x]`):** pick next open item via `ArchiveProcessor/scripts/segbench/corpus/bench_progress.py --next tier1` (fills Tier 1.a 18 core scholarly languages first, rolls into Tier 1.b 21 secondary traditions, then Tier 2/3). Handwriting vs. Type per language fill plan; hard-script stop rule; `Tables & Ledgers` runs in 1.0 via `execution-plans/archiveocr-index-v1-plan.md`; all 5 pre-freeze checks & original-script rules unchanged. Charter: [`execution-plans/items/W52.bench-lang-script-expand.md`](execution-plans/items/W52.bench-lang-script-expand.md).
- [ ] **W52.bench-expand-strata-ancient — Source, verify, and freeze Tier 2 / early-period historical OCR/HTR/epigraphy strata [S per slice · standing]** (lane: bench) (uses: light) (rotate: bench-tier2) — **Owner, 2026-12-19 (15% Tier 2 weight; never tick `[x]`):** prioritize `bench_progress.py --next tier2` (Top-40 + non-Tier-1 UN national languages) and `Pre-0 BCE`/`0–1000 CE` original-script Unicode witnesses (no transliteration; 1 artifact = 1 page; deterministic Leiden brackets). Charter: [`execution-plans/items/W52.bench-lang-script-expand.md`](execution-plans/items/W52.bench-lang-script-expand.md).
- [ ] **W52.bench-expand-strata-africa — Source, verify, and freeze Sub-Saharan African historical OCR/HTR strata (Tier 3 breadth) [S per slice · standing]** (lane: bench) (uses: light) (rotate: bench-tier3) — **Owner, 2026-12-19 (15% Tier 3 weight; never tick `[x]`):** prioritize `bench_progress.py --next tier3` for smaller/uncovered Sub-Saharan languages, scripts, and geographies; fast pivot (5–10 min), ≤2 European-language/region cap, 5 pre-freeze checks, original-script only. Charter: [`execution-plans/items/W52.bench-lang-script-expand.md`](execution-plans/items/W52.bench-lang-script-expand.md).
- [ ] **W52.bench-expand-strata-africa-north-sahel — Source, verify, and freeze North African, Sahelian, and Nile Valley historical OCR/HTR strata (Tier 3 breadth) [S per slice · standing]** (lane: bench) (uses: light) (rotate: bench-tier3) — **Owner, 2026-12-19 (15% Tier 3 weight; never tick `[x]`):** prioritize `bench_progress.py --next tier3` across Maghreb, Sahel/Timbuktu Ajami, Sudan/Nubia, Egypt/Coptic/Geniza; ≤2 European-language cap, 5 pre-freeze checks, original-script only. Charter: [`execution-plans/items/W52.bench-lang-script-expand.md`](execution-plans/items/W52.bench-lang-script-expand.md).
- [ ] **W52.bench-expand-strata-americas-oceania — Source, verify, and freeze Americas and Caribbean historical OCR/HTR strata (Tier 3 breadth) [S per slice · standing]** (lane: bench) (uses: light) (rotate: bench-tier3) — **Owner, 2026-12-19 (15% Tier 3 weight; never tick `[x]`):** prioritize `bench_progress.py --next tier3` across South America (one-time exception allowing 3 European-language sources for `L23` only), Caribbean, and North America outside U.S. East Coast; fast pivot, 5 pre-freeze checks. Charter: [`execution-plans/items/W52.bench-lang-script-expand.md`](execution-plans/items/W52.bench-lang-script-expand.md).
- [ ] **W52.bench-expand-facsimile-edition-search — Find books that print page photographs beside an edited transcription for Hiligaynon, Woleaian, Bikol and Palauan [XS]** (lane: bench) (uses: light) — **Owner, 2026-12-23:** `N170` and `L96` were withdrawn because their reference text is an unproofread conversion of the printed book; library or interlibrary scan requests are the route for a proper source. Search library catalogues for facsimile or diplomatic editions, edited manuscript or letter collections, and documented human transcriptions of original pages in these four languages (or a close relative in the Philippines or Micronesia). For each candidate record the edition, the pages with photographs, who edited the text, and the holding library, in `execution-plans/items/W52.bench-expand-clickthroughs/`. **Do not place requests or contact any publisher**; list the requests worth making in the Daemon Report. No candidate found is a valid result.
- [ ] **W52.bench-expand-book-survey-paleography — Survey six Greek, Latin and Spanish paleography volumes the owner supplied for usable benchmark pages [M]** (lane: bench) (uses: light) — **Owner, 2026-12-23:** "Make sure they're surveyed for anything useful, as many cover broad areas." Go through Cavallo & Maehler, two Turyn volumes, Lowe's CLA VIII and Millares Carlo vols. 1 and 3 plate by plate, against every open slot in all tiers. File a lead for each usable group and record the rest as surveyed. Do not freeze here. Brief, files and rules: [`execution-plans/items/W52.bench-expand-clickthroughs/BOOK_SURVEY_20261223.md`](execution-plans/items/W52.bench-expand-clickthroughs/BOOK_SURVEY_20261223.md).
- [ ] **W52.bench-expand-book-survey-languages — Survey seven Syriac, Hebrew, Chaghatay, Huastec, Bislama, Kosraean and Navajo books the owner supplied for usable benchmark pages [M]** (lane: bench) (uses: light) — **Owner, 2026-12-23:** same request. Start with the Huastec and Chaghatay books, which are born digital, then Hatch and Yardeni, then the other three. File a lead for each usable group and record the rest as surveyed. Do not freeze here. Brief, files and rules: [`execution-plans/items/W52.bench-expand-clickthroughs/BOOK_SURVEY_20261223.md`](execution-plans/items/W52.bench-expand-clickthroughs/BOOK_SURVEY_20261223.md).
- [ ] **W52.bench-expand-strata-oceania-pacific — Source, verify, and freeze Australia and Pacific Islands historical OCR/HTR strata (Tier 3 breadth) [S per slice · standing]** (lane: bench) (uses: light) (rotate: bench-tier3) — **Owner, 2026-12-19 (15% Tier 3 weight; never tick `[x]`):** prioritize `bench_progress.py --next tier3` across Australia, Aotearoa NZ, Polynesia, Melanesia & Micronesia; fast pivot, ≤2 European-language/region cap, 5 pre-freeze checks. Charter: [`execution-plans/items/W52.bench-lang-script-expand.md`](execution-plans/items/W52.bench-lang-script-expand.md).
- [ ] **W52.bench-expand-strata-asia-mena — Source, verify, and freeze Asian (Central, East, SE, South) and MENA/Caucasus OCR/HTR strata (Tier 2) [S per slice · standing]** (lane: bench) (uses: light) (rotate: bench-tier2) — **Owner, 2026-12-19 (15% Tier 2 weight; never tick `[x]`):** prioritize `bench_progress.py --next tier2` (Top-40 + non-Tier-1 UN national languages in Asia/MENA); CHURRO-DS & ready pools (OpenITI MAKHZAN, BDRC, Surya Burmese, Nôm, Calfa, NDL, GLOBALISE); original-script only. Charter: [`execution-plans/items/W52.bench-lang-script-expand.md`](execution-plans/items/W52.bench-lang-script-expand.md).
- [ ] **W52.bench-expand-strata-europe-diaspora — Source, verify, and freeze European and Europe-diaspora OCR/HTR strata (Tier 2) [S per slice · standing]** (lane: bench) (uses: light) (rotate: bench-tier2) — **Owner, 2026-12-19 (15% Tier 2 weight; never tick `[x]`):** prioritize `bench_progress.py --next tier2` (non-Tier-1 UN national European languages, e.g. Finnish, Norwegian, Estonian, Latvian, Lithuanian, Slovak, etc.) plus diaspora sweep; HTR-United, ICDAR 2026 Medieval HWR, Post Scriptum, GloSAT; European-criteria fallback exception. Charter: [`execution-plans/items/W52.bench-lang-script-expand.md`](execution-plans/items/W52.bench-lang-script-expand.md).
- [ ] **W52.bench-expand-local — Run Mac-local Apple Vision, cached PaddleOCR, and offline scoring slices [S per slice · standing]** (lane: bench) (uses: light) — **Owner, 2026-12-16/19 (opportunistic; never tick `[x]`):** `$0` Mac-local sweeps (under Mac heavy lock; never throttle freezing for local lag), offline rescoring, guide refreshes, and local script-specialist catalog slices (8-page pilot first, batch-per-session). Charter: [`execution-plans/items/W52.bench-lang-script-expand.md`](execution-plans/items/W52.bench-lang-script-expand.md).
- [ ] **W52.bench-index-degradation-sheet-prep — Build private Apps Script two-rater degradation rating sheet for Category 2 candidates [S]** (lane: bench) (uses: light) (blocked-on: W52.bench-index-cluster-audit, W52.bench-index-gap-fill, W52.bench-index-degradation-sheet-prep-owner-ok) — **Owner, 2026-12-22 (`I10` of [`execution-plans/archiveocr-index-v1-plan.md`](execution-plans/archiveocr-index-v1-plan.md); 1.0):** Stage 3 fixed-zoom pages per existing and newly acquired degradation candidate in a private Google Apps Script web app (personal Drive, token-gated, `<5% / 5–25% / >25%` stroke-impairment clicks, no script reading required) and append a `(needs you)` Daemon Report entry announcing the link. **Built 2026-12-23, awaiting the owner's deployment:** [notes](execution-plans/items/W52.bench-index-degradation-sheet-prep.md).
- [ ] **W52.bench-index-degradation-fold — Fold completed two-rater degradation ratings into strata_index_meta.json and recompute shortfalls [XS]** (lane: bench) (uses: light) (blocked-on: W52.bench-index-degradation-sheet-prep, W52.bench-index-degradation-ratings-done) — **Owner, 2026-12-22 (`I11` of [`execution-plans/archiveocr-index-v1-plan.md`](execution-plans/archiveocr-index-v1-plan.md); 1.0):** Import the two-rater answers, compute inter-rater kappa, assign Category 2 eligibility (`≥5%` on ≥2/3 pages by both raters), update `strata_index_meta.json` and `ai_index_targets.json`, and run unit tests.
- [ ] **W52.bench-index-freeze — Freeze ArchiveOCR-Index v1.0 main holdout (15×10 clusters), canonical prompts, seed, and private manifest SHA-256 [S]** (lane: bench) (uses: light) (blocked-on: W52.bench-index-dev-parity, W52.bench-index-tables-scaleup, W52.bench-index-private-val-acquire, W52.bench-index-degradation-fold, W52.bench-index-dev-harness, W52.bench-strata-plan-complete) — **Owner, 2026-12-22 (`I13` of [`execution-plans/archiveocr-index-v1-plan.md`](execution-plans/archiveocr-index-v1-plan.md); 1.0):** Lock the `15×10` page-level `source_cluster_id` sample (respecting `≤2`-per-family caps and `≥2 accessible / ≥3 challenging` floors; or 5-category contingency only if owner explicitly invokes cutoff), frozen prompt contract, FineWeb-2 pin, random seed, main manifest SHA-256, and single private-manifest SHA-256 (`PV-01`..`PV-12` never named).
  Pass 27 evidence condition (2026-12-23). Demonstrate a single feasible selection per category meeting distinct-page, script/hand-family and difficulty constraints together. Distinguish inventory counts from freeze readiness. Resolve the ten Latin-script table clusters vs the published two-per-family rule, and verify exact image pairing before counting them.
- [ ] **W52.bench-index-layer-a-sheet-prep — Build 60-page Layer A mechanical & convention audit Apps Script sheet after freeze [S]** (lane: bench) (uses: light) (blocked-on: W52.bench-index-freeze) — **Owner, 2026-12-22 (`I14` of [`execution-plans/archiveocr-index-v1-plan.md`](execution-plans/archiveocr-index-v1-plan.md); 1.0):** Sample 60 pages across 60 frozen clusters (10/category) with exact resized model inputs + canonical prompt flags into a private Google Apps Script audit sheet (checking page alignment, `convention_flags` match, `[lacuna]`/apparatus artifacts, crop legibility — no foreign-script reading required) and append a `(needs you)` Daemon Report entry.
- [ ] **W52.bench-index-layer-a-fold — Fold 60-page Layer A audit results (≤5/60 pass bar) and repair any systematic convention causes [XS]** (lane: bench) (uses: light) (blocked-on: W52.bench-index-layer-a-sheet-prep, W52.bench-index-layer-a-owner-ok) — **Owner, 2026-12-22 (`I15` of [`execution-plans/archiveocr-index-v1-plan.md`](execution-plans/archiveocr-index-v1-plan.md); 1.0):** Record Layer A page-defect rate and affected score share (≤5/60 pass bar), fix any systematic convention-flag or preprocessing defect, and record any optional Layer B specialist spot-checks.
- [ ] **W52.bench-index-eval-sherlock-wave1 — Prepare and hold early Wave 1 Sherlock open-VLM pass on already-verified clusters [S]** (lane: bench) (uses: light) (cluster: sherlock) (blocked-on: W52.bench-index-cluster-audit, W52.bench-index-vllm-shakeout) — **Owner, 2026-12-22 (`I16a` of [`execution-plans/archiveocr-index-v1-plan.md`](execution-plans/archiveocr-index-v1-plan.md); 1.0, `PREP_ONLY`):** Package shakeout-verified multi-GPU H100 and flagship open-weight VLMs (`Qwen3.5-122B-A10B-FP8`, `Gemma 4 31B`, `Mistral-Small-3.2-24B`, and `GLM-4.6V-FP8` with `transformers`/overlay fallback if needed) over already-verified stable clusters (Categories 1, 3, 4, 5, 6 after `I03` verifies `convention_flags`, keyed strictly by `(page_sha, prompt_sha)` so `I16` skips unchanged pages at `I13` freeze) writing under `ArchiveProcessor/segbench-results/archiveocr-index/` (never `ext-*.json`); hand off with plain `plan-edit.sh hold` (`"ready to submit: ..."`).
  Pass 27 evidence condition (2026-12-23). Select only candidates with per-model image inference receipts and source clusters with verified convention flags and paired images. Table-conversion success alone does not qualify a cluster.
- [ ] **W52.bench-index-eval-sherlock — Prepare and hold open-weight ECI-linked Sherlock evaluation pack [S]** (lane: bench) (uses: light) (cluster: sherlock) (blocked-on: W52.bench-index-freeze) — **Owner, 2026-12-22 (updated 2026-12-23; `I16` of [`execution-plans/archiveocr-index-v1-plan.md`](execution-plans/archiveocr-index-v1-plan.md); 1.0, `PREP_ONLY`):** Package frozen `ArchiveOCR-Index v1.0` main-set open-weight ECI-linked VLMs (`Qwen3-VL`, `Qwen3.5/3.6`, `Gemma 4`, `Mistral`, etc. — chosen on merit/ECI coverage, never excluding models for lacking vLLM support; use vLLM where supported and `transformers`/PyTorch or lightweight venv overlays otherwise) into a consolidated Sherlock bundle writing under `ArchiveProcessor/segbench-results/archiveocr-index/` (never `ext-*.json`), skipping `(page_sha, prompt_sha)` outputs already collected in Wave 1 (`I16a`), dry-run verify, and hand off with plain `plan-edit.sh hold` (`"ready to submit: ..."` — do not pass `--sherlock` on a `sherlock`-marked item).
- [ ] **W52.bench-index-eval-colab — Run remaining open-weight and OCR-specialist models on frozen ArchiveOCR-Index v1.0 via Colab [S]** (lane: bench) (uses: light,long-clock) (cluster: colab) (blocked-on: W52.bench-index-freeze) — **Owner, 2026-12-22 (`I17` of [`execution-plans/archiveocr-index-v1-plan.md`](execution-plans/archiveocr-index-v1-plan.md); 1.0):** Evaluate non-Sherlock open-weight VLMs and companion OCR specialists (`PaddleOCR-VL`, `LightOnOCR-3`, `CHURRO-3B` [overlap flagged], script specialists) on the frozen main set, storing results under `ArchiveProcessor/segbench-results/archiveocr-index/` (never `ext-*.json`).
- [ ] **W52.bench-index-eval-final — Run proprietary ECI-linked models and single private-set pass on frozen ArchiveOCR-Index v1.0 [M]** (lane: bench) (uses: light,paid,long-clock) (blocked-on: W52.bench-index-layer-a-fold, W52.bench-index-eval-sherlock, W52.bench-index-eval-colab) — **Owner, 2026-12-22 (`I18` of [`execution-plans/archiveocr-index-v1-plan.md`](execution-plans/archiveocr-index-v1-plan.md); 1.0):** Run 5–7 proprietary ECI-linked models (below Opus unless explicitly waived; preferring Stanford Gateway / Batch APIs within the `$25–$50` estimated budget and `$0` late-stage or final-day EOW subscriptions backed by `I01` parity check) on the frozen main set plus the single direct-route pass over `PV-01`..`PV-12` (zero retention/training; update `spend-ledger.json`; store under `ArchiveProcessor/segbench-results/archiveocr-index/`).
  Pass 27 evidence condition (2026-12-23). Keep service-specific scores separate unless matched model, pixels, prompt and settings meet a declared equivalence margin with source-aware uncertainty. Distinguish answered-only medians from strict results including filtered pages. The December dev read still supports its same-service prompt and billing observations.
- [ ] **W52.bench-condensed-index — Compute final statistics and publish ArchiveOCR-Index v1.0 (ECI scorecard, Benchmark Card, Dev Harness, and Epoch reviewer access) [M]** (lane: bench) (uses: light) (blocked-on: W52.bench-index-guards, W52.bench-index-progress-view, W52.bench-index-eval-final) — **Owner, 2026-12-22 (`I19`, `closes: execution-plans/archiveocr-index-v1-plan.md`; 1.0):** Compute headline & 6-category scores, paired source-cluster bootstrap + t-based CIs, leave-one-cluster-out rank stability, same-source NES floors, public-vs-private contamination gap, and companion OCR-specialist table; publish `archiveocr-index-v1.json`/`.csv`, Benchmark Card, Public Dev Harness, and confidential Epoch reviewer-access procedure; rebuild `ArchiveOCRBench` in a separate generated-only commit.
  Pass 27 evidence condition (2026-12-23). Verify that the offered public Dev kit reconstructs its promised pages from pinned inputs and checks actual page identities against the frozen holdouts. A manifest with unpinned archives is insufficient.
- [ ] **W52.bench-expand-showcase — Curate downloadable showcase mini-archives and failure-mode probe slices [S per slice · standing]** (lane: bench) (uses: light) (overflow: 2.0-spare) — **Owner, 2026-12-21:** moved to 2.0 spare-overflow gate (was `W50.v2-release`). **Owner, 2026-12-19: decoupled from `bench-expand` and deferred behind 2.0.** Independent item to curate public-domain starter archives (`S1+`) under `docs/showcase-mini-archives/` and failure-mode probe slices. Excluded from `bench_coverage_plan.json`, `bench_progress.py`, and `ArchiveOCRBench` Coverage Progress charts.
  - **Owner, 2026-12-23 (decisions pass): "Publish both".** This approves publishing two new packs under `docs/showcase-mini-archives/`, each only if its rights check passes: S1, the 1665 London plague pamphlet (Wellcome Collection, public domain mark) with the 1604 Bagot family letter (Folger Library); S3, the 18 June 1945 White House minutes with the typed table, from a National Archives or Truman Library scan. Confirm the image terms on the holding library's own record and cite them in the pack before any scan is committed. If a source fails, do not substitute another without asking the owner.
  - Build them like the existing 13 packs, one per session. Add no more stand-alone exercises. Close the item when both are published or ruled out.
  - **2026-12-23:** S3 is published (`white-house-minutes-june-1945.zip`). S1 waits on the owner: the Folger letter's image terms could not be confirmed. **Owner, 2026-12-23:** the Folger page says public domain; build S1 with both halves. Notes: `execution-plans/items/W52.bench-expand-showcase.md`.
- [ ] **W52.colab-dec27-archive-close — Parent closeout & offline-restore verification gate for `colab-dec27-finetune-plan.md` (1D) [S]** (lane: segbench-ocr) (uses: light,machine,drive) (blocked-on: W52.note-link-colab-1a1-and-1b, W52.note-link-vlm-v3-ablate-polish, W52.note-link-vlm-v3-confirm, W52.note-link-vlm-v3-mac-eval, W52.note-link-def-reader-1b2-1b3, W46.seg-adapt-second-material-colab-pilot, W46.seg-scale-96win-probe, W52.colab-jan15-p2-surplus) — **Owner, 2026-12-17:** parent closeout gate (`closes: execution-plans/colab-dec27-finetune-plan.md`, `0 CU`, Mac) ensuring no stage of the plan can be silently dropped. Verify all §6.3 checklist items: two-location archive (`~/Models/archive-suite/` + `/Volumes/Archive Test/ModelArchive-202612/` + Drive where not waived) with exact packs beside weights, `SHA256SUMS.txt`, isolated empty-cache offline restore & re-merge proof, final CU ledger reconciliation, `0` active Colab sessions, and update/archive `execution-plans/colab-dec27-finetune-plan.md` + `SUITE_TODO.md` §"Active execution plans".
  Progress: [`execution-plans/items/W52.colab-dec27-archive-close.md`](execution-plans/items/W52.colab-dec27-archive-close.md).
- [ ] **W52.bench-external-survey — Survey external historical OCR, HTR, and paleography benchmarks to borrow datasets, metrics, and findings [S · standing]** (lane: bench) (uses: light) (blocked-on: W52.bench-external-survey-due) — **Owner, 2026-12-19 (weekly cadence, changed from daily):** gated on `W52.bench-external-survey-due` in `## RECURRING` (7-day cadence via `ops/agent/arch-review.py` in `upkeep.sh`; rearm after each pass with `python3 ops/agent/arch-review.py survey-done && bash ops/autonomous/plan-edit.sh .maintenance/AUTONOMOUS_PLAN.md rearm W52.bench-external-survey-due "<date>: pass done"`). **Owner, 2026-12-13:** periodically survey new and extant historical OCR/HTR/paleography/layout benchmarks (starting with Paleo-Bench `https://d-flood.github.io/paleo-bench/` and Editio-Bench v2.1 `https://kmpenner.hcommons.org/2026/12/09/what-editio-bench-v2-1-measures-and-how-to-read-it/`, plus HTR-United, ICDAR historical tracks, OmniDocBench updates, etc.) to identify borrowable findings, methodological ideas (e.g. memorisation probes, task-group splits, provisional ground-truth notices), and open-license datasets/strata for `ArchiveOCRBench` and `W52.bench-lang-script-expand`. Write a concise survey note under `ArchiveProcessor/segbench-results/external-benchmark-survey.md` with explicit borrow/skip decisions and license/contamination checks; never tick `[x]` (append dated `W52.bench-external-survey-YYYYMMDD` entries to `SUITE_TODO_DONE.md`). **Owner, 2026-12-16:** Watch for a public WildHandBench release with paired page images and human-verified reference annotations. **Owner, 2026-12-17:** Whenever a survey spots a promising new `<= 8B–9B` open OCR reader, script/genre specialist, below-top-tier cloud reader, or newly relevant hard-media/script test case, feed it into the `W52.bench-lang-script-expand` 8–12 stratum diagnostic screen (or diagnostic-subset refresh), `script-specialist-catalog.md`, or `W46.eval-new-models` so the automatic re-evaluation loop covers every benchmark dimension.
  Pass 22 N7 evidence condition is superseded by the [integrity withdrawal](ArchiveProcessor/segbench-results/bench-corpus/gt-audit.md). Exclude those figures from advice and do not rescore the retired pages. Any future comparison needs a new independent draw.
  Each pass's commit message must name the bare tag `W52.bench-external-survey` (for example `W52.bench-external-survey (pass …)`). The engine does not count a suffixed tag such as `W52.bench-external-survey-20261216` as progress, so four December 16 passes registered as sessions without progress.
- [ ] **W52.newspaper-outside-near — Use the outside lines' own Vision text, placed after the nearest region, in place of reading their crops [S]** (lane: processor-ocr) (uses: build,light) (blocked-on: W40.h4) — Filed by W46.p22-newspaper-outside-lines (2026-12-10, `ArchiveProcessor/segbench-results/newspaper-outside-lines.md`). Behind the Closed Beta freeze, so it waits for Public 1.0. Today `NewspaperPagePlan.prepare` reads the Vision lines no region touches as small crops, after every region. On the 15 L9 scans, using those lines' own Vision text (the app already holds it) placed right after the nearest read region's reading scores +1.0 strict NES [+0.5, +1.5] over the shipped crops (12 of 15 pages ahead), keeps the words dropping them loses (5.7 against 7.0 missed per 100) and saves the 80 outside-crop reads; on the 15 photographed clippings it ties (+1.0 [-0.1, +2.6]). The same Vision text where the crops sit now is a tie (+0.2 [-0.0, +0.7]); it is the placement that pays. Alternative measured: merging the lines into the nearest region's crop and reading it again, +1.3 [+0.1, +2.4] on L9 and +3.2 [+0.1, +7.0] on the clippings (three pages carry most of it), at a re-composed image and a read per merged region and a wide added-words tie (+3.6 [-3.3, +14.4]) on L9; if the implementer prefers it, say why in the commit. Nearest region = the read region with the smallest rectangle gap to the group's lines (`newspaper_outside_lines.swift`). Keep the read-poorly flag's region comparison (W49.proc-read-flag-newspaper-app) consistent: it joins Vision on the plan images, outside crops included. Functional test: the newspaper layout harness (`scripts/test-newspaper-layout.sh`) plus a rescore with `newspaper_outside_lines.py`.

## Nice-to-have (1.1 release) & 2.0 release — W46 / W50 (owner, 2026-10-22; split 2026-11-24)

*Owner, 2026-12-09: the 1.1 label is dropped. Open app items under this heading are part of the Closed Beta or sit behind the 2.0 gate; see "Closed Beta operations and the 1.1 fold-in — W50.beta". The heading is kept because completed entries cite it.*

**2026-11-04:** the owner retired the twelve items that were here (not run; §"⛔ DECLINED") and promoted four into §"Document processing review — W46".
**2026-11-24:** separated into three gates: **`W46.gateway-budget-reset`** (1.0 items waiting only for the Dec 1 Stanford gateway budget reset), **`W46.nice-to-have`** (1.1 release), and **`W50.v2-release`** (2.0 release: major new platforms/features and heavy R&D / new truth campaigns).

**2026-12-01 (owner):** The four remaining GPT OCR and app-workflow benchmarks wait for the 2.0 release gate. The December 1 Stanford gateway budget-reset gate was approved.





- [ ] **`W46.owner-set-grow` — grow the owner's reading set by about 200 random English pages [M]** (lane: bench) (uses: light,paid) — Owner review of the pipeline doc, 2026-11-17: the 96 resolve about 3 NES; 730-2,303 pages are needed for 1 point. Draw at random under the JPEG-originals rules, draft truth with a reader not under test (through the gateway), owner rules disputed words on a sheet; prepare the sheet and size the owner's time before asking. The $7 rule applies. (blocked-on: W46.owner-set-grow-owner-ok, W50.v2-release)
- [ ] **`W46.newspaper-photo-truth` — a small truth set of photographed newspapers [M]** (lane: bench) (blocked-on: W46.p20-newspaper-scope) (uses: light) (blocked-on: W46.newspaper-photo-truth-prep) (blocked-on: W46.gateway-budget-reset) (blocked-on: W46.newspaper-photo-truth-owner-ok) — **Held for next release / post-1.0 (owner, 2026-12-02 Neon review; decoupled from `W50.rc-reverify`).** Owner review of the pipeline doc, 2026-11-17: no photographed newspaper with truth exists (L9 is 15 scans). (needs: owner) **Updated 2026-12-04 (owner):** delegate checking the 19 existing corpus newspaper photographs to a student worker using the verified self-contained offline ZIP (`~/Library/Caches/ArchiveSuiteRehearsal/newspaper-photo-truth/student-handoff/`, ~2–2.5 student hours for all 19 pages, superseding the earlier 4-page owner-only scope). Await the returned private answer export before folding and publishing results. Pass 20. Use the scoped fold before publishing results from the private answer sheet.
- [ ] **`W47.item-fields-inference` — the owner's inference level for item fields and names, measured before it is a setting [M]** (lane: processor-ocr) (uses: build) (blocked-on: W50.v2-release) — The owner's sheet notes ask for inference as a user-set level: a name from a first name or initials, a paper from its initials. Since `W49.proc-metadata-unified-apply` (2026-12-03), cloud routes extract item fields and names inside the unified metadata prompt while local Mac routes keep the separate item-field prompt (`W49.proc-metadata-unified-mac`); both currently prohibit guessing from general knowledge. Measure any loosened inference level on both the cloud unified prompt and the local Mac item-field prompt against the item-field truth set (both OCR sets where the field applies) and fill by the same rule before it becomes a setting; inferred values are marked inferred, as the entity feature's are. detail: `ArchiveProcessor/segbench-results/item-fields-score.md` §"The fold".
- [ ] **`W46.ocr-input-colour-dropout-more` — colour dropout: an owner-checked truth, a stamp cue that tells stamps from coloured print, and dropout for Vision's lines only [M]** (lane: segbench-ocr) (uses: light) (blocked-on: W50.v2-release) — Filed by W46.ocr-input-colour-dropout (2026-11-11, `ArchiveProcessor/segbench-results/ocr-colour-dropout.md`): on draft truth, dropout ties for Vision on the 40 stamp-class pages (+0.7) and loses for Gemini (-7.2); a probable Vision gain only on the 16 with a real coloured mark (+3.4, -0.1 to +8.4), which the colour cue cannot separate from coloured print (24 of its 40). Three things would settle it: the owner checks the gateway draft on the built sheet (`colour_dropout_sheet.py orient`, then `build`; rerun `ocr_colour_dropout.py images` first if the bench cache dropped the images; `fold` writes the truths the report prefers); a cue (or a Vision-only test) that keeps stamps and drops coloured print; and dropout used for Vision's line geometry only, the reader's text from raw (dropout's lines under the mark hold 7.9 words a line against raw's 5.0). Only if a route then wins on the stamps with no harm on the controls and the 96 does an R02 change go to the owner. Gateway spend so far $1.22 of the item's $2 cap. — **Measurement review pass 13 (2026-11-11, P13-4, `execution-plans/processing-review/measure-reviews/2026-11-11-2.md`):** the 60 pages' draft is Gemini 3.7 Flash itself (medium reasoning, both images), the scored Gemini arm's own model, so Gemini's arms are scored only on the owner-checked truth or on a drafter that is not the scored model; the ungated Gemini arm on the 96 was never read (the report's row copies raw) and is read before any row reports it; the Vision gain on the 16 is judged on the owner's sheet.


- [ ] **`W46.eval-new-models` — evaluate new document-reading models as they appear [S per model · standing]** (lane: segbench-ocr) (uses: light,long-clock) (blocked-on: W46.nice-to-have, W46.model-sweep, W46.eval-new-models-due) — Owner, 2026-11-06; **2026-12-02 (Neon review):** gated on `W46.eval-new-models-due` in `## RECURRING` (14-day cadence via `ops/agent/arch-review.py` in `upkeep.sh`, rearm via `arch-review.py eval-done` + `plan-edit.sh rearm W46.eval-new-models-due` after each pass) so it stops re-dispatching continuously between sweeps. After the initial sweep, add genuinely new or substantially revised candidates and check what it would take to run them. Use the sweep inventory and prior measurements to avoid duplicate runs. For each promoted route, run matching settings on the 96 owner pages and 895 public pages wherever both are authorized. Update the measurement card and ArchiveOCRBench. **Owner, 2026-12-17 (full-scope automatic re-evaluation for `W52.bench-lang-script-expand`):** On every 14-day pass, re-evaluate all benchmark map dimensions—not only the core-3 Colab generalists (`LightOnOCR-3-4B`, `OvisOCR3`, `PaddleOCR-VL-1.6`), but also GPU and Mac-local script/genre specialists (`script-specialist-catalog.md`, cap 1–2 per matching stratum), standing/final-day cloud comparators (`W52.bench-expand-cloud-hydrogen`, `W52.bench-expand-cloud-eow`, under the Dec 10 below-top-tier ceiling), the 8–12 stratum diagnostic subset itself (keeping it representative as new global strata land), and app-integration candidates in `ArchiveProcessor/LOCAL_MODEL_INTEGRATION.md` / `W52.proc-local-compact-managed-ocr`. Queue promising new `<= 8B–9B` generalists onto the 8–12 stratum diagnostic screen (never directly full-corpus), update `SUITE_TODO.md`, `W52.bench-lang-script-expand.md`, `ext-batches/`, and live queued jobs whenever a challenger or specialist displaces a current entry, rebuild `ArchiveOCRBench`, and refresh `docs/HISTORICAL_OCR_GUIDE.md` when advice shifts.

**Filed by Phase 4 of the processing review (2026-11-06):** confirmations and extensions the rule notes asked for that change no route or default today; each names the note that raised it in `execution-plans/processing-review/13-stage-rules/`.

- [ ] **W46.seg-adapt-second-material — Test per-collection segmenter adaptation on a second material** (lane: segbench-seg) (uses: light,long-clock) (cluster: colab) (blocked-on: W50.v2-release) — 2.0. On a non-Lincoln pair, use about 200 reviewed training gaps, a separately judged second box including internal starts, and two training seeds. Compare with the best general model available, measure review time saved and lost starts, and implement or document personal adaptation if the benefit transfers. Use the existing private Colab handoff. Agent selects the box pair. Students 3–6 h, owner 0–30 min for unresolved boundary conventions.

- [ ] **W46.seg-free-colab — Make personal adaptation usable on free Colab if demonstrated** (lane: segbench-seg) (uses: light) (blocked-on: W50.v2-release, W46.seg-adapt-second-material) — 2.0. Build a resumable public Lincoln notebook from preparation through training, held-out checks, Mac conversion and import. Have a tester complete it on an actual free-tier allocation. Record assigned GPU, peak memory, wall time, interruption recovery and hands-on time. Document supported configurations and offer the workflow only where proved. One tester 30–60 min hands-on, no new labels.

- [ ] **`W46.seg-enclosure-truth` — the cover-to-enclosure truth, classes A to D [M]** (lane: bench) (uses: light) (blocked-on: W50.v2-release) — So enclosure handling is scored rather than inferred from two gaps (`10-gap-audit.md`, segmentation paragraph); evaluate the cloud unified-metadata enclosure proposals shipped in `W49.proc-metadata-unified-apply` (2026-12-03) alongside segmentation-time cues.

- [ ] **`W46.ocr-mac-27b` — a 27B-class reader on a 32 and 64 GB Mac [S]** (lane: segbench-ocr) (uses: light,machine) (blocked-on: W50.v2-release) — Qwen3.6 27B 4-bit (8-bit at 64 GB) on the 96, both sets, with peak memory and seconds a page, for reading, the dating image pass and trace prompt, and the entity prompt (and check whether a 32/64 GB Mac can revisit the unified metadata call with images or a stronger 27B+ model, since `W49.proc-metadata-unified-mac` kept separate calls on local Macs); fills the upper Mac tiers, which pick from the 16 GB rows until then. Needs hardware the lab lacks (gap audit open question 4; the owner's 32 GB Mac only if necessary).

- [ ] **`W46.layout-by-reader-size` — whole page against regions by reader size and kind [S]** (lane: segbench-ocr) (uses: light,paid) (cluster: colab) — **Owner, 2026-12-21:** moved to 1.0 queue (was `2.0-spare`; open-weight arms run on Colab). E-layout test 3 on the 96 and L1, L3, L4, order-free scoring (about $0.40 paid arm); settles clippings and periodicals, which read whole today.


- [ ] **`W46.truth-96-human-keyed` — Transcribe 95 of the 96 OCR benchmark pages independently and settle differences [M-L]** (lane: bench) (uses: light) (blocked-on: W50.v2-release, W46.truth-96-human-keyed-prep) — Owner, 2026-11-18: two people each transcribe every page from the images, and a third settles their differences. The owner chooses the readers. Share the materials privately with the assigned students under the standing access grant. The comparison will replace an OCR reference drafted by Claude Opus 5.5 and Gemini 3.8 Flash with an independently typed reference for this trial (`ocr-truth-bias.md`). Record before-review agreement and the third reader’s time. Owner, 2026-11-30: exclude p081 from both student assignments and collect no student timing. Preserve partial work, portable backups and difficult-page flags. Report flagged pages separately and compare both references on the same settled pages. Save the settled text as a new reference version alongside the existing one, then rescore the saved OCR outputs with no new model calls. Report the Gemini and Claude score changes first and bring any ranking changes to the owner. Deferred to 2.0 on 2026-11-24. Full preparation moved to 1.1 on 2026-11-28. [Work plan](execution-plans/items/W46.truth-96-human-keyed.md).




- [ ] **`W46.marks-truth-independent` — an independent marks truth and a boxes test [M]** (lane: bench) (uses: light) (blocked-on: W50.v2-release, W46.marks-sampling-support) — A second owner draw of pages the pre-flag did not choose (MRK-1), the 8 excluded core pages resolved, and a test of a VLM that returns boxes with its text against the owner's mark boxes; any detector ranking waits on it.

- [ ] **`W46.capture-warning` — a capture warning calibrated on real captures [M]** (lane: segbench) (uses: light) (blocked-on: W50.v2-release) — Real phone captures with known truth (L-capture test 10, about 40 minutes of the owner's time, or SmartDoc-QA), sharpness in Vision word boxes with a held-out cut; intermediate ladder rungs for a pixel floor and the framing check (quad against raw; 20 capture tags spot-checked) folded in. Gates any live warning in the companions. **Owner, 2026-11-19 (call 15):** "Keep this in Nice to Have." Moved to 2.0 (2026-11-24). When the warning is calibrated, ask him again whether to offer it (call 13).
- [ ] **`W46.kinds-mixed-truth` — a body-text truth on mixed pages, and the document prior [M]** (lane: bench) (uses: light) (blocked-on: W50.v2-release) — A body-text score on mixed pages drawn at random under the owner's cut, not by a pre-flag (an owner sheet); and whether a document prior fixes any of the 16 under-floor minority pages.
- [ ] **`W46.newspaper-recheck-human` — Re-score the newspaper flags and layout on human-checked photographs [S]** (lane: segbench,processor) (uses: light) (blocked-on: W50.v2-release, W46.newspaper-photo-truth) — **Owner, 2026-12-09:** the beta ships the two newspaper read-poorly flags on scan-only calibration and the photographed-newspaper layout on model-agreed truth. When the student's 19-photograph sheet is back, re-score all three on it and adjust the cuts or routing if the checked truth disagrees. **Input from `W46.p24-newspaper-shape-false-positives` (2026-12-17):** the 22 false newspaper calls in Vision OCR's set sit at 63–197 lines and widest lines 0.222–0.309, the owner's five at 99–181 and 0.257–0.287, all inside the 60–199 / 0.15–0.31 addition; read with Vision they cost about 4 s a page and give the same words in column order, not a worse reading (`segbench-results/newspaper-shape-false-positives.md`). A re-fit that drops them gives up the clippings that edge was added for.
- [ ] **`W46.seg-general-eval-human-recheck` — Repeat the local segmenter comparison on owner-reviewed collections [S]** (lane: segbench,processor) (uses: build,machine) (blocked-on: W50.v2-release, W46.seg-owner-rc-collections) — **Owner, 2026-12-09:** the beta decides `shipped-c1` against `c3` on model-agreed provisional truth. Repeat the paired replay on the owner's reviewed collections and change the shipped default if the human-reviewed result differs.
- [ ] **`W50.v2-release-branch-decide` — Decide whether 1.0.x patches get a release branch [S · owner]** (lane: ops) (uses: light) (blocked-on: W50.v2-release, W40.h4) (needs: owner) — **Owner, 2026-12-09:** deferred from the beta, where only fixes and named items touch app code on `main`. After Public 1.0, put to the owner whether patch releases need their own branch; it needs a change to the Agent Manager's `publish-main` helper and a plan for the tracker on two branches.
- [ ] **`W52.proc-local-layout-tables-specialists` — Evaluate local layout, reading-order, and structured table extraction models for Processor [M]** (lane: processor,segbench) (uses: build,vm) (blocked-on: W50.v2-release) — **Owner, 2026-12-17:** queued for 2.0 from [LOCAL_MODEL_INTEGRATION.md](ArchiveProcessor/LOCAL_MODEL_INTEGRATION.md) Slice C. Compare `Indra` (`det`/`order`/`tsr_split`/`tsr_rel`), `Granite Docling V2 2B`, and full vendor layout pipelines (`PP-DocLayoutV4` + `PaddleOCR-VL-1.8`, `MiniCPM` SDK) on independently labelled multi-column regions and tables (including `rowspan`/`colspan`), shipping one validated opt-in structured route and one validated specialist first with fallback to whole-page reads.
- [ ] **`W52.proc-local-cpu-shadow-evidence` — Feed fast CPU geometry/text pre-passes as shadow evidence ahead of VLM segmentation and note linking [S-M]** (lane: processor,segbench) (uses: light,build) (overflow: 2.0-spare) — **Owner, 2026-12-21:** moved to 2.0 spare-overflow gate (was `W50.v2-release`). **Owner, 2026-12-17:** queued for 2.0 from [LOCAL_MODEL_INTEGRATION.md](ArchiveProcessor/LOCAL_MODEL_INTEGRATION.md) Slice D. Supply cached CPU line/layout/reading-order geometry as shadow evidence through the segmentation and footnote/endnote queues, verifying on independently judged held-out boxes/books that VLM requests saved and runtime gains come with zero regression in wrong groupings or links.
