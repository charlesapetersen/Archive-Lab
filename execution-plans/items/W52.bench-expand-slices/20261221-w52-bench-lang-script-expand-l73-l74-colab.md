# Colab first reads for L73 and L74 and two follow-up packs

The planner offered first reads of Italian vernacular manuscripts (L73) and Papiamentu/Dutch print (L74), then OvisOCR3 for Greek documentary handwriting (N105), followed by five script strata that still need a PaddleOCR-VL-1.6 comparison. Each pack uses one pinned reader and three pilot pages. All 290 pairs passed the preflight image and reference hash check. Only scans and runner metadata go to the private Colab staging area. The original public895 benchmark and the local references are outside these packs.

| Pack | Strata | Pages | Image bytes | Reader | GPU slot | Queue rank |
| --- | --- | ---: | ---: | --- | --- | ---: |
| l73-paddle-r100-20261221 | L73 | 34 | 32,611,831 | PaddleOCR-VL-1.6 | T4 Standard | 100 |
| l74-ovis-r100-20261221 | L74 | 40 | 2,289,183 | OvisOCR3 | T4 High-RAM | 100 |
| n105-ovis-r300-20261221 | N105 | 22 | 17,041,552 | OvisOCR3 | T4 High-RAM | 300 |
| scripts-paddle-r400-20261221 | N26, L17, N30, N32, N91 | 194 | 157,556,151 | PaddleOCR-VL-1.6 | T4 Standard | 400 |

The estimated runtime is 15–45 minutes per pack, including setup, with a 5,400-second ceiling per run. At nominal T4 rates of 1.32 CU/h and 2.17 CU/h, the four-pack estimate is 1.75–5.24 CU. The scheduler applies its priority-3 reserve rules. The large pack shares a runtime across five strata, and the short packs can use existing warm slots. The 12 batch planner tests passed. No paid API calls or Mac inference are needed.

## Verification and submission status

The staged archives matched all 290 image hashes, and each pilot contained three distinct pages from its own pack. The two candidate configuration SHA-256 values and four frozen selection SHA-256 values follow.

| Pack | Candidate configuration SHA-256 | Frozen selection SHA-256 |
| --- | --- | --- |
| l73-paddle-r100-20261221 | `fb0e9c8f2154730af49ca777303fbd6a456445b9146e43c34f15956d4088cd14` | `5d71e4a3b7a0a8859b3834f52ffea45cc78257604eed02795a1ea0b4e3c60e84` |
| l74-ovis-r100-20261221 | `f770d3da5f12c98d8fe143f5cb69f7afb7fadac1b135f72e141b89e0c0dc3ceb` | `dd4a92c62da0012a7e7a1d76496c9b7df9407cad7be95fa6c6049e34f41a64c2` |
| n105-ovis-r300-20261221 | `f770d3da5f12c98d8fe143f5cb69f7afb7fadac1b135f72e141b89e0c0dc3ceb` | `e9899b0203cce13378962fc5a9e9a12e7f2468dc582b84e0a509075cafbcecc4` |
| scripts-paddle-r400-20261221 | `fb0e9c8f2154730af49ca777303fbd6a456445b9146e43c34f15956d4088cd14` | `42d491872437d69dc9492a074f9e43cd8740c954f75aa9a2eb88fb67db7f3d6e` |

All four packs are staged in the private Mac Colab folder. Automatic approval review rejected submission because it required explicit authorization in chat for this payload and the owner's private personal Colab destination. No jobs were created in this session. After authorization, recheck the live planner before submitting, so a newer job cannot duplicate these packs. Keep the staged images, local manifest and reference files for scoring.
