# L167 — Minangkabau (*Kăbar si Oemboet Moedå*, 1896)

- **Worker / item:** `W52.bench-expand-acquire-2` (leased `tier3:Southeast Asia`)
- **Date:** 2026-12-24
- **Stratum:** `L167` (Tier 3 Southeast Asia, new language: Minangkabau `min`, script `Latn`)
- **Pages:** 15 consecutive validated (`q=4`) pages (PDF pp. 14–28; book pp. 7–21), 19,232 chars
- **Draw SHA-256:** `88f920c397394cb5fa2e546231a798a008984fd09d0e7845621d442ea99d87c8`
- **Source:** Charles Adriaan van Ophuijsen (ed.), *Kăbar si Oemboet Moedå: Eene Minangkabausche Vertelling* (Leiden: P. W. M. Trap, 1896), KITLV 0173 2187, public-domain Google Books scan via Wikimedia Commons (`File:Kăbar si Oemboet Moedå.pdf`, SHA-256 `6f4e63313b82ef93c3642d52fcf1d34bfdc8592484dfdbc58a20b68d91990a41`, SHA-1 `49e8ef59c993c443a3d86c814ab00e2278cb43c7`).
- **Transcription:** Pinned `min.wikisource.org` ProofreadPage revisions (all level-4 validated, CC BY-SA 4.0).
- **Script:** `ArchiveProcessor/scripts/segbench/corpus/l167_minangkabau_oemboet_1896.py`
- **Mirrors verified:**
  - `~/Models/archive-suite/bench-corpus/extension-v1/kept/L167/` (31 files, 2,473,849 bytes)
  - `/Volumes/Archive Test/Models/archive-suite/bench-corpus/extension-v1/kept/L167/` (31 files, 2,473,849 bytes)

## 5 Pre-Freeze Checks
1. **Non-scriptural:** Minangkabau literary epic (*kaba*) in prose and indented *pantun* verse. Not scripture.
2. **Memorization / overlap:** Public-domain 1896 print digitized by Google Books and validated on `min.wikisource.org` (disclosed in `contamination`). `L167-churro-audit.json` passed (`audit_fast_index_used: true`, `audit_heldout_skipped: false`, zero CHURRO-DS overlap, zero duplicates).
3. **Uniqueness:** First Minangkabau stratum in `ArchiveOCRBench`. (`L165` was already occupied in `kept/` by concurrent Pessoa work, so `L167` was reserved atomically via `register_stratum.py --reserve L`.)
4. **Licensing / attribution:** Scan public domain (1896 Leiden print); transcription CC BY-SA 4.0 (`min.wikisource.org`). `publish_image=false` (standard safe default).
5. **Alignment & visual QA:** Visually inspected title page (`p8`) and body pages (`p14`, `p15`, `p23`). Every word and Van Ophuijsen vowel diacritic (`ă`, `å`, `ä`, `ï`) matches the scan; proofreaders systematically omitted the raised glottal-stop hook (`ˁ`), documented explicitly in `convention`.

## Hugging Face Specialist Search
No dedicated Minangkabau OCR/HTR model (`<= 9B`) exists on Hugging Face (only text embeddings `apsys/minang-embedder` and MT dataset `SEACrowd/minangnlp_mt`).

## Other Candidates Checked & Rejected This Session
- **`NusaAksara/NusaAksara` remaining subsets** (resolves the prior `tier3:Southeast Asia` reopen trigger):
  - `Lampung` (`ljp`): `non_ascii=0` — legacy ASCII font encoding (`ppA`, `bebek\/`, `mEAtEri`), fails original-script Unicode rule.
  - `Batak` (`bbc`, `batak-images`): modern Indonesian/Batak primer (*Penuntun Praktis Pemakaian : Aksara Batak*) with interlinear Latin transliterations on nearly every page and vocabulary tables; only 2 pure Batak prose pages (`Batak_13`, `Batak_19`) without Latin glosses (below the 10-page floor).
  - `Bali` (N278), `Lontara` (N265), `Sunda` (N273), `Pegon` (N280): already frozen. `Jawa` and `Jawi`: Tier 2 (already covered).
- **`Kaba Curito Siti Sjamsiah.pdf` (`min.wikisource.org`):** marked `q=4` on Wikisource, but visual QA caught heavy uncorrected OCR errors (`Alsi-alai` for `Alai-alai`, `divlang` for `diulang`, `barn baumua atam tahun oae two` for `baru baumua anam tahun nan tuo`). Rejected.
