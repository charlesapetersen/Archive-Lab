# Click-Through Download Triage Summary

Generated: `2026-12-24` by `ArchiveProcessor/scripts/segbench/corpus/triage_clickthroughs.py`.

## Counts by Bucket

| Bucket | Count | Action |
|---|---:|---|
| `already_frozen` | 0 | Synced JSON `status` → `"frozen"` + `frozen_stratum` |
| `ready` | 15 | Immediately extractable (scans + target-script text present) — queue for regional freeze workers |
| `needs_pair` | 1 | Missing either ≥10 photographic plates/scans OR clean Unicode target-script text (check legacy font / pair edition) |
| `drop` | 0 | Unsuitable (<10-page floor, empty/corrupt, or transliteration-only without plates) |
| **Total triaged** | **16** | |

## Already Frozen (Status Synced) (0)

_None._

## Ready for Immediate Extraction (15)

| Lead ID | Language / Script | Stratum / Target | Triage Summary |
|---|---|---|---|
| `africa-isixit-isigidimi-sama-xosa` | isiXhosa (Latin) | new (Southern Africa / 1870s isiXhosa Lovedale newspaper print) | Scans/plates and target-script text present: 41 files (21.3 MB), 0 PDF pp. (0 pp. w/ 0 imgs), 40 img files, 6,916 text chars [Latin 100% (3,495)]. |
| `arabic-arab-traders-own-words-brill` | Arabic (Arabic documentary letters) | ar-hw-early-abbasid-book (unassigned) | Scans/plates and target-script text present: 1 files (5.8 MB), 711 PDF pp. (46 pp. w/ 48 imgs), 0 img files, 894,572 text chars [Latin 67% (527,590), Arabic 33% (258,525), Modifier 0% (1,270)]. |
| `arabic-bawit-to-marw-2015` | Arabic (Arabic), Coptic (Coptic), Greek (Greek) | ar-hw-early-abbasid-book / cop-hw-bohairic-paper (multi-source) | Scans/plates and target-script text present: 1 files (103.9 MB), 208 PDF pp. (34 pp. w/ 34 imgs), 0 img files, 320,415 text chars [Latin 96% (263,751), Arabic 2% (4,391), Coptic 1% (4,056)]. |
| `arabic-persian-haram-al-sharif-dg-2024` | Arabic & Persian (Arabic script, Mamluk/Jerusalem archival documents) | ar-hw-early-abbasid-book / fa-hw-classical-nastaliq (multi-source) | Scans/plates and target-script text present: 1 files (161.3 MB), 230 PDF pp. (21 pp. w/ 21 imgs), 0 img files, 267,083 text chars [Latin 83% (186,959), Arabic 17% (38,964), Modifier 0% (550)]. |
| `greek-coptic-leiden-papyri-63020` | Greek (Greek papyri) & Coptic (Coptic) | el-hw-majuscule-late-ant (unassigned) | Scans/plates and target-script text present: 1 files (55.6 MB), 306 PDF pp. (95 pp. w/ 140 imgs), 0 img files, 695,399 text chars [Latin 89% (514,021), Greek 11% (61,509), Coptic 0% (584)]. |
| `greek-coptic-sixty-five-papyri-15106` | Greek (Greek papyri) & Coptic (Coptic) | el-hw-majuscule-late-ant (unassigned) | Scans/plates and target-script text present: 1 files (9.4 MB), 432 PDF pp. (77 pp. w/ 88 imgs), 0 img files, 823,715 text chars [Latin 97% (625,330), Greek 3% (17,506), Coptic 0% (930)]. |
| `greek-latin-coptic-papyri-58703` | Greek (Greek), Coptic (Coptic), Latin (Latin) | el-hw-majuscule-late-ant / cop-hw-bohairic-paper (multi-source) | Scans/plates and target-script text present: 1 files (19.1 MB), 301 PDF pp. (76 pp. w/ 97 imgs), 0 img files, 799,578 text chars [Latin 93% (627,983), Greek 6% (42,603), Coptic 1% (6,680)]. |
| `he-brill-aramaic-bowl-spells-v1` | Jewish Babylonian Aramaic (Hebrew square script, ink on ceramic bowl) | he-hw-aramaic-incantation-bowls (unassigned) | Scans/plates and target-script text present: 1 files (9.1 MB), 396 PDF pp. (95 pp. w/ 108 imgs), 0 img files, 553,625 text chars [Latin 87% (366,969), Hebrew 13% (55,468), Modifier 0% (1,693)]. |
| `he-brill-aramaic-bowl-spells-v2` | Jewish Babylonian Aramaic (Hebrew square script, ink on ceramic bowl) | he-hw-aramaic-incantation-bowls (unassigned) | Scans/plates and target-script text present: 1 files (9.3 MB), 334 PDF pp. (91 pp. w/ 192 imgs), 0 img files, 362,655 text chars [Latin 85% (240,037), Hebrew 14% (39,055), Modifier 1% (1,894)]. |
| `he-brill-aramaic-bowls-museums` | Syriac (Syriac script) & Jewish Babylonian Aramaic (Hebrew script) | syc-hw-estrangela / he-hw-aramaic-incantation-bowls (multi-source) | Scans/plates and target-script text present: 1 files (34.2 MB), 335 PDF pp. (141 pp. w/ 213 imgs), 0 img files, 531,216 text chars [Latin 86% (358,638), Hebrew 12% (49,100), Syriac 1% (6,227)]. |
| `latin-dura-europos-military-papyri-cup` | Latin (Roman military cursive papyri, 200-260 CE) | la-hw-uncial-late-ant (unassigned) | Scans/plates and target-script text present: 11 files (317.5 MB), 676 PDF pp. (262 pp. w/ 1478 imgs), 0 img files, 1,012,823 text chars [Latin 100% (792,390), Greek 0% (3,830)]. |
| `oceania-kusaiean-lee-1976` | Kosraean (Latin) with English definitions | unassigned | Scans/plates and target-script text present: 1 files (20.7 MB), 340 PDF pp. (80 pp. w/ 240 imgs), 0 img files, 781,603 text chars [Latin 100% (689,839)]. |
| `tenek-quiros-1711-hurch` | Tének (Huastec) / Spanish (Latin) | unassigned | Scans/plates and target-script text present: 1 files (33.9 MB), 254 PDF pp. (252 pp. w/ 252 imgs), 0 img files, 235,319 text chars [Latin 100% (204,747)]. |
| `xinka-zeeje-rogers` | Xinka and Spanish (Latin) | Tier 3 Americas colonial bilingual handwriting | Scans/plates and target-script text present: 2 files (21.7 MB), 66 PDF pp. (20 pp. w/ 20 imgs), 0 img files, 94,149 text chars [Latin 100% (88,217), Modifier 0% (7), Superscript 0% (1)]. |
| `yucatec-xiu-bolles` | Yucatec Maya (Latin) | unassigned | Scans/plates and target-script text present: 2 files (34.0 MB), 332 PDF pp. (80 pp. w/ 182 imgs), 0 img files, 600,463 text chars [Latin 100% (545,185), Greek 0% (13)]. |

## Needs Pair (Scans-Only, Text-Only, or Legacy Font) (1)

| Lead ID | Language / Script | Stratum / Target | Triage Summary |
|---|---|---|---|
| `syriac-hatch-dated-mss-1946` | Syriac (Estrangela, Serto / West Syriac, East Syriac / Nestorian, Melkite) | unassigned | Has >=10 scan/plate pages but 0 Unicode target-script chars (legacy font or transliteration-only; needs Unicode transcript pair or drop): 1 files (631.2 MB), 500 PDF pp. (500 pp. w/ 1363 imgs), 0 img files, 368,106 text chars [Latin 97% (299,906), Halfwidth 2% (4,759), Fullwidth 1% (3,732)]. |

## Drop Candidates (<10 Pages or Unsuitable) (0)

_None._
