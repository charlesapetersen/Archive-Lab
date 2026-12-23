# Queue L90/N120 PaddleOCR and Qari-OCR reads and consolidate into `mc105`, `mc106`, `mc107`

## Summary

Staged the two newly frozen `0-local` extension strata — **`L90`** (20p 15c German Bastarda codex, Inzigkofen c. 1420–1430, frozen in `cb213a4c2`) and **`N120`** (23p Hausa Ajami *Bakandamiya*, Kano 1973, frozen in `ffb53eb15`) — for all eligible non-vLLM Colab readers (`paddle-vl16` on `L90`/`N120`, `qari-ocr-v03-2b` on `N120`), and consolidated all three directly into existing compatible queued packs (`mc105`, `mc106`, `mc107`). Kept all Sherlock-lane vLLM families (`ovisocr3`, `lightonocr3-4b`, `bandit-ocr`) off Colab per the 2026-12-22 walkthrough.

## Actions and verification

1. **`l90-paddle-r100-20261223` → `mc105-paddle-r100-20261223` (`paddle-vl16`, p3 r100, `T4:standard`, fallback `L4`)**
   - Verified `L90` (`20/20 ready`) via `ext_colab_batch.py scan --strata N120,L90`.
   - Built and staged `l90-paddle-r100-20261223` (20p, 35,749,823 image bytes; `candidates_sha256` `fb0e9c8f2154730af49ca777303fbd6a456445b9146e43c34f15956d4088cd14`; `manifest_sha256` `cebeb23aed7c4c87291d6203b93e20a17b6041efc067977d8b1e1242f7d97742`; pilots `sbb-inzigkofen-de-bastarda__ms-germ-fol-1045-f10v`, `ms-germ-fol-1045-f4v`, `ms-germ-fol-1045-f11v`).
   - Submitted as `20261223-004304135-W52.bench-lang-script-expand-689c3f`, then consolidated via `ext_colab_batch.py consolidate --small-below-pages 210 --max-pages 240 --apply` with `9b1d1b` into **`mc105-paddle-r100-20261223`** (**225p**, 170.6 MB / 178,883,593 image bytes: `L78` 22, `L79` 20, `L80` 40, `L82` 20, `L83` 20, `N117` 40, `L84` 20, `N119` 23, `L90` 20; `manifest_sha256` `d2817211e55e99e2c6dd3436cc26fcc09ca3b878d1a65b0fadc8e43e354222f6`).
   - Queued as **`20261223-004323695-W52.bench-lang-script-expand-b64dce`**.

2. **`n120-qari-r200-20261223` → `mc106-qari-ocr-v03-2b-r200-20261223` (`qari-ocr-v03-2b`, p3 r200, `T4:high-mem`, fallback `L4`)**
   - Verified `N120` (`23/23 ready`).
   - Built and staged `n120-qari-r200-20261223` (23p, 43,363,408 image bytes; `candidates_sha256` `e5b324fab6d494cb10d205ffddafbb0fa353687e1d76e31d713b4a6142b4e47b`; `manifest_sha256` `3bd4fd66f62b7b512a6d7bf91f41ede493b9355d92e38c0689231ab12b3a3333`; pilots `ajami-htr-bakandamiya__bakandamiya_p23`, `bakandamiya_p09`, `bakandamiya_p07`).
   - Submitted as `20261223-004304284-W52.bench-lang-script-expand-f6b02f`, then consolidated with `mc102-qari-ocr-v03-2b-r200-20261223` (`054d7c`, 203p) into **`mc106-qari-ocr-v03-2b-r200-20261223`** (**226p**, 280.0 MB / 293,552,217 image bytes: `N15` 40, `N49` 22, `N8` 37, `N48` 40, `N52` 40, `N118` 24, `N120` 23; `manifest_sha256` `709bc3f84a207e63efb0205e507fa29b301f49bd3a1936640810c3cab8ce7613`).
   - Queued as **`20261223-004333520-W52.bench-lang-script-expand-7fdc9d`**.

3. **`n120-paddle-r100-20261223` → `mc107-paddle-r100-20261223` (`paddle-vl16`, p3 r100, `T4:standard`, fallback `L4`)**
   - After `qari-ocr-v03-2b` was queued for `N120`, `ext_colab_batch.py plan --batches` rotated `paddle-vl16` into `r100` for `N120`.
   - Built and staged `n120-paddle-r100-20261223` (23p, 43,363,408 image bytes; `candidates_sha256` `fb0e9c8f2154730af49ca777303fbd6a456445b9146e43c34f15956d4088cd14`; `manifest_sha256` `3bd4fd66f62b7b512a6d7bf91f41ede493b9355d92e38c0689231ab12b3a3333`), submitted as `20261223-004350556-W52.bench-lang-script-expand-17e23a`, and consolidated via `ext_colab_batch.py consolidate --small-below-pages 200 --max-pages 240 --apply` with `mc104-paddle-r100-20261223` (`090d6a`, 195p) into **`mc107-paddle-r100-20261223`** (**218p**, 159.2 MB / 166,952,484 image bytes: `N115` 20, `L85` 21, `N118` 24, `L86` 20, `N116` 20, `L87` 45, `L88` 25, `L89` 20, `N120` 23; `manifest_sha256` `2004c38f4024abd21fcddb5be1eb34a71f857eee56572d0e93cea65ddc8d237f`).
   - Queued as **`20261223-004403633-W52.bench-lang-script-expand-24e8b4`**.

4. **Audit notes & verification**
   - Verified across all 0 running + 25 queued `W52.bench-lang-script-expand` jobs: **104 `(reader, stratum)` pairs checked, 0 duplicates**.
   - `ext_colab_batch.py plan --batches`: **0 remaining `r100` entries** and **0 remaining non-vLLM entries** across **202 active extension strata** (`0-local: 28`, `1-local: 49`, `2-local: 64`, `3+: 61`, `specialists: 13`, pilot holds `N38:sinhala-pali-lightonocr-1b`, `N40:qari-ocr-v03-2b`).

## Queue state & cost

- Colab lane: **0 running / 25 queued** for `W52.bench-lang-script-expand` (net queue size unchanged while absorbing 43 newly frozen pages / 3 new runs).
- Cost: $0 API spend (Colab subscription CU only).
