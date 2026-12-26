# W52.bench-expand-acquire-5 — N436: Royal Thai Government Gazette, Vol. 25 Special Issue (1908)

- **Date:** 2026-12-26
- **Stratum:** `N436` (Tier 1.b slot `th-type-20c-news`)
- **Lead:** `th-ws-kot-mai-1907` (lease `f7af373f2791`)
- **Source:** *ราชกิจจานุเบกษา เล่ม ๒๕ ฉบับพิเศษ* (Royal Thai Government Gazette, Vol. 25, Special Issue, 1 June R.S. 127 / 1908 CE — promulgating the Siamese Penal Code, *กฎหมายลักษณะอาญา ร.ศ. ๑๒๗*, Bangkok Grand Palace). 82-page 2433×3533 DjVu scan on Wikimedia Commons (`File:Kot Mai 2450-04-15.djvu`, public domain; SHA-256 `ebb23df8a13ba54b5cf9cc4362d07e6cb94eb465e649956203728857c758e827`) paired with Thai Wikisource ProofreadPage quality level 4 (`หมวดหมู่:ตรวจสอบแล้ว`, CC BY-SA 4.0).
- **Draw:** All 19 q4-validated two-column body pages (DjVu pp. 3, 4, 7, 9, 11, 13, 15, 17, 20, 21, 24, 26, 28, 30, 32, 38, 40, 42, 46; excludes cover page 1 which carries the royal coat of arms and vertical marginal printer imprint outside the wikitext). 34,353 NFC chars (96.29% Thai, 33,080 Thai chars, 286 non-empty lines).
- **Extractor:** `ArchiveProcessor/scripts/segbench/corpus/n436_th_wikisource_ratchakitcha_1908.py` (pinned in `gt_review.json`).
- **Draw digest (`gt_integrity.draw_digest`):** `01c65d6cd33c1eb5e20f96bb029ce5767ac946286b8475ecbec81b415506f0ad`
- **Mirrors:** 39/39 files (15,251,586 B) SHA-256 verified to `~/Models/archive-suite/bench-corpus/extension-v1/kept/N436` and `/Volumes/Archive Test/Models/archive-suite/bench-corpus/extension-v1/kept/N436`.
- **Pre-Freeze Gate (all 5 checks):**
  1. Non-scriptural historical official government gazette / statutory promulgation (1908 Bangkok imprint), distinct from `N23` (1923 single-column diplomatic book).
  2. Clean CHURRO-DS audit (`N436-churro-audit.json`): fast index, 78.5 MB peak RSS, `heldout_perceptual_skipped=false`, 0 manifest duplicates, 0 intra-draw duplicates, 0 passage hits, 0 held-out matches.
  3. Original-script pre-modern Thai Unicode (NFC, 96.29% Thai, zero transliteration, zero leftover markup).
  4. Visual check on `p001`, `p011`, and `p028` against rendered DjVu scans confirmed faithful 1908 pre-modern Thai orthography (`เปน`, `ปรากฎ`, `เสพย์`, `อาฆาฎ`, `ประทุษฐร้าย`, `รวางโทษ`, `ชีวิตร์`, `สฐาน`) and two-column wavy-divider gazette layout.
  5. `gt_review.json` pinned (`external-human-verified`, `th.wikisource.org`) + `strata_index_meta.json` / `ai_index_targets.json` refreshed.
- **Specialist search (<=9B):** Checked `script-specialist-catalog.md`; no dedicated early-20c Thai two-column gazette specialist model <=9B currently cataloged beyond core laptop generalists (`LightOnOCR-3-4B`, `OvisOCR3`, `PaddleOCR-VL-1.6`).
- **Scoring & cost:** Unscored (first reads via Colab/Mac-local; cloud scoring restricted to final-24h items), `$0`, `0 CU`.
