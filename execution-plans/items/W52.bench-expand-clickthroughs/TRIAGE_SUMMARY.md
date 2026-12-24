# Click-Through Download Triage Summary

Generated: `2026-12-24` by `ArchiveProcessor/scripts/segbench/corpus/triage_clickthroughs.py`.

## Counts by Bucket

| Bucket | Count | Action |
|---|---:|---|
| `already_frozen` | 2 | Synced JSON `status` → `"frozen"` + `frozen_stratum` |
| `ready` | 18 | Immediately extractable (scans + target-script text present) — queue for regional freeze workers |
| `needs_pair` | 1 | Missing either ≥10 photographic plates/scans OR clean Unicode target-script text (check legacy font / pair edition) |
| `drop` | 0 | Unsuitable (<10-page floor, empty/corrupt, or transliteration-only without plates) |
| **Total triaged** | **21** | |

## Already Frozen (Status Synced) (2)

| Lead ID | Language / Script | Stratum / Target | Triage Summary |
|---|---|---|---|
| `he-brill-aramaic-bowl-spells-v2` | Jewish Babylonian Aramaic (Hebrew square script, ink on ceramic bowl) | N254 | Already frozen as N254 (25 pp. in manifest); manifest N254 (jba_bowls_2013) matches tokens [aramaic, babylonian, bhayro, bowl]. |
| `hebrew-aramaic-curse-texts-20963` | Jewish Babylonian Aramaic (Hebrew square script) | N254 | Already frozen as N254 (25 pp. in manifest); manifest N254 (jba_bowls_2013) matches tokens [aramaic, brill, jewish]. |

## Ready for Immediate Extraction (18)

| Lead ID | Language / Script | Stratum / Target | Triage Summary |
|---|---|---|---|
| `africa-isixit-isigidimi-sama-xosa` | isiXhosa (Latin) | new (Southern Africa / 1870s isiXhosa Lovedale newspaper print) | Scans/plates and target-script text present: 41 files (21.3 MB), 0 PDF pp. (0 pp. w/ 0 imgs), 40 img files, 6,916 text chars [Latin 100% (3,495)]. |
| `arabic-arab-traders-own-words-brill` | Arabic (Arabic documentary letters) | ar-hw-early-abbasid-book (unassigned) | Scans/plates and target-script text present: 1 files (5.8 MB), 711 PDF pp. (46 pp. w/ 48 imgs), 0 img files, 894,572 text chars [Latin 67% (527,590), Arabic 33% (258,525), Modifier 0% (1,270)]. |
| `arabic-yemeni-manuscript-tradition-brill` | Arabic (Yemeni manuscript tradition, Arabic script) | ar-hw-early-abbasid-book (unassigned) | Scans/plates and target-script text present: 1 files (7.8 MB), 317 PDF pp. (42 pp. w/ 42 imgs), 0 img files, 588,399 text chars [Latin 90% (437,386), Arabic 8% (41,003), Modifier 1% (5,703)]. |
| `cy-eebo-a07530-midleton-1593` | Welsh (Latin, 1593 early modern print) | cy-type-16c-print (Tier 3 Celtic / Welsh) | Scans/plates and target-script text present: 3 files (51.6 MB), 13 PDF pp. (13 pp. w/ 13 imgs), 0 img files, 23,631 text chars [Latin 100% (22,459)]. |
| `east-se-asia-vernacular-han-nom-smc-dg` | Chinese / Vietnamese Chữ Nôm / Sawndip (Han/Nôm script) | vi-hw-nom-cursive / zh-hw-xingshu (multi-source) | Scans/plates and target-script text present: 1 files (20.2 MB), 354 PDF pp. (65 pp. w/ 2376 imgs), 0 img files, 647,633 text chars [Latin 99% (582,240), Han 1% (7,790), Kana 0% (106)]. |
| `fr-huygens-vangogh-french-letters` | French (Latin, 1888 Arles handwritten letters) | fr-hw-19c-cursive (depth expansion) | Scans/plates and target-script text present: 42 files (12.9 MB), 0 PDF pp. (0 pp. w/ 0 imgs), 30 img files, 1,699,461 text chars [Latin 100% (1,108,538)]. |
| `greek-hieratic-demotic-plb-34861` | Greek (Greek papyri) & Coptic (Coptic) | el-hw-majuscule-late-ant (depth expansion) | Scans/plates and target-script text present: 1 files (37.3 MB), 422 PDF pp. (159 pp. w/ 645 imgs), 0 img files, 1,083,879 text chars [Latin 99% (903,757), Greek 1% (8,171), Coptic 0% (713)]. |
| `he-brill-aramaic-bowls-museums` | Syriac (Syriac script) & Jewish Babylonian Aramaic (Hebrew script) | syc-hw-estrangela / he-hw-aramaic-incantation-bowls (multi-source) | Scans/plates and target-script text present: 1 files (34.2 MB), 335 PDF pp. (141 pp. w/ 213 imgs), 0 img files, 531,216 text chars [Latin 86% (358,638), Hebrew 12% (49,100), Syriac 1% (6,227)]. |
| `hebrew-euclid-elements-70281` | Medieval Hebrew (Hebrew script) & Arabic (Arabic script) | he-hw-medieval-semicursive / ar-hw-early-abbasid-book (multi-source) | Scans/plates and target-script text present: 1 files (5.6 MB), 712 PDF pp. (153 pp. w/ 174 imgs), 0 img files, 702,693 text chars [Hebrew 47% (212,768), Arabic 41% (186,319), Latin 11% (51,268)]. |
| `hu-dhupla-kassak-a-tett` | Hungarian (Latin, 1915-1916 avant-garde printed periodical) | hu-type-20c-periodical (depth expansion) | Scans/plates and target-script text present: 46 files (21.1 MB), 0 PDF pp. (0 pp. w/ 0 imgs), 30 img files, 70,745 text chars [Latin 100% (65,408)]. |
| `hu-dhupla-teleki-laszlo-18c` | Hungarian (Latin, 18th-century manuscript cursive) | hu-hw-early-modern | Scans/plates and target-script text present: 50 files (216.7 MB), 0 PDF pp. (0 pp. w/ 0 imgs), 40 img files, 232,507 text chars [Latin 100% (219,957), Cyrillic 0% (2)]. |
| `latin-dura-europos-military-papyri-cup` | Latin (Roman military cursive papyri, 200-260 CE) | la-hw-uncial-late-ant (unassigned) | Scans/plates and target-script text present: 11 files (317.5 MB), 676 PDF pp. (262 pp. w/ 1478 imgs), 0 img files, 1,012,823 text chars [Latin 100% (792,390), Greek 0% (3,830)]. |
| `nl-huygens-vangogh-dutch-letters` | Dutch (Latin, 1872-1886 handwritten letters) | nl-hw-19c-cursive (depth expansion) | Scans/plates and target-script text present: 35 files (11.7 MB), 0 PDF pp. (0 pp. w/ 0 imgs), 22 img files, 2,147,814 text chars [Latin 100% (1,374,804)]. |
| `oceania-kusaiean-lee-1976` | Kosraean (Latin) with English definitions | unassigned | Scans/plates and target-script text present: 1 files (20.7 MB), 340 PDF pp. (80 pp. w/ 240 imgs), 0 img files, 781,603 text chars [Latin 100% (689,839)]. |
| `syriac-abdiso-gazarta-72262` | Classical Syriac (Syriac script) | syc-hw-serto-west (unassigned) | Scans/plates and target-script text present: 1 files (7.9 MB), 311 PDF pp. (14 pp. w/ 16 imgs), 0 img files, 516,015 text chars [Latin 91% (391,012), Syriac 6% (24,610), Han 2% (8,917)]. |
| `tenek-quiros-1711-hurch` | Tének (Huastec) / Spanish (Latin) | unassigned | Scans/plates and target-script text present: 1 files (33.9 MB), 254 PDF pp. (252 pp. w/ 252 imgs), 0 img files, 235,319 text chars [Latin 100% (204,747)]. |
| `xinka-zeeje-rogers` | Xinka and Spanish (Latin) | Tier 3 Americas colonial bilingual handwriting | Scans/plates and target-script text present: 2 files (21.7 MB), 66 PDF pp. (20 pp. w/ 20 imgs), 0 img files, 94,149 text chars [Latin 100% (88,217), Modifier 0% (7), Superscript 0% (1)]. |
| `yucatec-xiu-bolles` | Yucatec Maya (Latin) | unassigned | Scans/plates and target-script text present: 2 files (34.0 MB), 332 PDF pp. (80 pp. w/ 182 imgs), 0 img files, 600,463 text chars [Latin 100% (545,185), Greek 0% (13)]. |

## Needs Pair (Scans-Only, Text-Only, or Legacy Font) (1)

| Lead ID | Language / Script | Stratum / Target | Triage Summary |
|---|---|---|---|
| `syriac-hatch-dated-mss-1946` | Syriac (Estrangela, Serto / West Syriac, East Syriac / Nestorian, Melkite) | unassigned | Has >=10 scan/plate pages but 0 Unicode target-script chars (legacy font or transliteration-only; needs Unicode transcript pair or drop): 1 files (631.2 MB), 500 PDF pp. (500 pp. w/ 1363 imgs), 0 img files, 368,106 text chars [Latin 97% (299,906), Halfwidth 2% (4,759), Fullwidth 1% (3,732)]. |

## Drop Candidates (<10 Pages or Unsuitable) (0)

_None._
