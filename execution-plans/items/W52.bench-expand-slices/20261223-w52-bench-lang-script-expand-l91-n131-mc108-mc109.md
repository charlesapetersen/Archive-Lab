# Queue L91–L96 and N121–N131 non-vLLM Colab reads (`mc108`, `mc109`)

## Summary

Staged all **17 newly frozen `0-local` extension strata** since `2d876ca1b` (`L91`–`L96`, `N121`–`N131`, bringing active extension strata from 202 to **219**) for all eligible non-vLLM Colab-lane readers (`paddle-vl16`, `qari-ocr-v03-2b`, `indic-ocr-09b`, and `bdrc-tibetan-ocr`), and consolidated the two small specialist packs into existing compatible queued jobs (`mc108`, `mc109`). Kept all Sherlock-lane vLLM families (`ovisocr3`, `lightonocr3-4b`, `bandit-ocr`) off Colab per the 2026-12-22 owner walkthrough.

## Actions and verification

1. **`l91-n130-paddle-r100-20261223` (`paddle-vl16`, p3 r100, `T4:standard`, fallback `L4`)**
   - Verified `17/17` newly frozen strata `ready` via `ext_colab_batch.py scan --strata L91..L96,N121..N131`.
   - Built and staged **123p** (`L91` 45, `L94` 20, `N121` 13, `N124` 11, `N127` 14, `N130` 20; 196,884,578 image bytes; `candidates_sha256` `fb0e9c8f2154730af49ca777303fbd6a456445b9146e43c34f15956d4088cd14`; `manifest_sha256` `7bc9c4ae06804d76f9287dfbed75054d010139b428e6625eee6ad099e612cb85`; pilots `iapucp-ocr-peru-shipibo__ocrperu_l137_p01`, `hawaii-lca-book2-avakonohiki__lca2-p0435`, `epaveldas-lki-milkus__p011`).
   - Queued as **`20261223-015531550-W52.bench-lang-script-expand-333681`** (`/opt/homebrew/bin/python3`, `--no-high-mem`, `--no-release`, `--max-wall-s 7200`).

2. **`l92-n131-paddle-r100-20261223` (`paddle-vl16`, p3 r100, `T4:standard`, fallback `L4`)**
   - Built and staged **200p** (`L92` 20, `L93` 20, `L95` 20, `L96` 20, `N122` 30, `N123` 11, `N125` 20, `N126` 20, `N128` 10, `N129` 16, `N131` 13; 244,626,187 image bytes; `candidates_sha256` `fb0e9c8f2154730af49ca777303fbd6a456445b9146e43c34f15956d4088cd14`; `manifest_sha256` `43840fe70891bb2266ba594833c30e2ef0bbfc05447591c3616f35327d229e42`; pilots `hawaii-state-archives-g11-meles__g11-ms-p056`, `adv-forms-de-1930s__adv-q002-002-2139-r`, `atmo_jarring_prov24__prov24_2a`).
   - Queued as **`20261223-015531609-W52.bench-lang-script-expand-267ea2`** (`/opt/homebrew/bin/python3`, `--no-high-mem`, `--no-release`, `--max-wall-s 7200`).

3. **`n122-n128-qari-r200-20261223` (`qari-ocr-v03-2b`, `max_side=2800`, p3 r200, `T4:high-mem`, fallback `L4`)**
   - Built and staged **65p** (`N122` 30, `N124` 11, `N127` 14, `N128` 10; 228,879,681 image bytes; `candidates_sha256` `e5b324fab6d494cb10d205ffddafbb0fa353687e1d76e31d713b4a6142b4e47b`; `manifest_sha256` `98f8b95350eb369932761ba321766f797d05dc12a43c615b74983e15ebfc7b19`; pilots `atmo_jarring_prov24__prov24_2a`, `ajami-htr-gandal-fii-rewugol-alla__gandal_p03`, `openiti-makhzan-babak-khurrami-1956__6737_1542727`).
   - Queued as **`20261223-015531667-W52.bench-lang-script-expand-415c7f`** (`/opt/homebrew/bin/python3`, `--high-mem`, `--max-wall-s 5400`).

4. **`n131-indic-r200-20261223` → `mc108-indic-ocr-09b-r200-20261223` (`indic-ocr-09b`, p3 r200, `T4:standard`, fallback `L4`)**
   - Built and staged `n131-indic-r200-20261223` (13p, `N131`, 1,381,078 image bytes; `candidates_sha256` `acb3502ade40ae8f1ae1580f66c64b8cbaa925e717d2760caf27b6590dbf8336`; submitted as `50d25a`), then consolidated via `ext_colab_batch.py consolidate --max-pages 240 --apply` with `n110-indic-r200-20261222b` (`df28ba`, 21p) into **`mc108-indic-ocr-09b-r200-20261223`** (**34p**, 14,217,458 image bytes; `manifest_sha256` `9104db43a1de7d8f6ab94a77c228a3a25bece507a11db40f4ab87bea2a7a3fa9`).
   - Queued as **`20261223-015544272-W52.bench-lang-script-expand-82bb1c`**.

5. **`n123-bdrc-tibetan-r200-20261223` → `mc109-bdrc-tibetan-ocr-r200-20261223` (`bdrc-tibetan-ocr`, `peft-vlm-ocr-ext`, p3 r200, `L4`)**
   - Built and staged `n123-bdrc-tibetan-r200-20261223` (11p, `N123`, 6,976,101 image bytes; `candidates_sha256` `99eefc22006ec2c7a5c762e46dd1f0ea4c200b42f1b17ab057af87d3a085c855`; submitted as `8650e5`), then consolidated via `ext_colab_batch.py consolidate --max-pages 240 --apply` with `b239-bdrc-tibetan-n103-20261221` (`3b5146`, 30p) into **`mc109-bdrc-tibetan-ocr-r200-20261223`** (**41p**, 130,535,256 image bytes; `manifest_sha256` `768a688a8cb7f1b38afc5333156fda730352d72aefc6bf4ee6e6fb319df0a208`).
   - Queued as **`20261223-015549386-W52.bench-lang-script-expand-925dc5`**.

6. **Audit notes & verification**
   - Verified across all 0 running + 28 queued `W52.bench-lang-script-expand` jobs: **127 `(reader, stratum)` pairs checked, 0 duplicates**.
   - `ext_colab_batch.py plan --batches`: **0 remaining `r100` entries** and **0 remaining non-vLLM entries** across **219 active extension strata** (`0-local: 45`, `1-local: 49`, `2-local: 64`, `3+: 61`, `specialists: 13`, pilot holds `N38:sinhala-pali-lightonocr-1b`, `N40:qari-ocr-v03-2b`).

## Queue state & cost

- Colab lane: **0 running / 28 queued** for `W52.bench-lang-script-expand` (+3 net jobs absorbing 17 newly frozen strata / 412 new model-pages).
- Cost: $0 API spend (Colab subscription CU only).
