#!/usr/bin/env python3
"""Freeze N95: 23 medieval Egyptian Arabic documentary paper documents (1032–1500 CE, APD + ONB/CUDL IIIF)."""
from __future__ import annotations

import argparse
from hashlib import sha256
import html as htmllib
from io import BytesIO
import json
from pathlib import Path
import re
import ssl
import time
import unicodedata
from urllib.request import Request, urlopen

from PIL import Image

import extension_manifest as ext
import gt_integrity as gt

STRATUM = "N95"
SOURCE = "apd-onb-cudl-egypt-arabic-paper"
APD_BASE = "https://www.apd.gwi.uni-muenchen.de/apd"
COLLECTION = (
    "Medieval Egyptian Arabic Documentary Paper Documents (1032–1500 CE, "
    "Austrian National Library & Cambridge University Digital Library / Arabic Papyrology Database)"
)

LICENCE = (
    "Transcriptions: The Arabic Papyrology Database (APD, LMU München, www.naher-osten.lmu.de/apd; "
    "published scholarly editions by Diem, Khan, Stern, and Thung). "
    "Digital images: Österreichische Nationalbibliothek (ONB Vienna, Papyrussammlung, P.Vind.inv. A.Ch., IIIF v3) "
    "and Cambridge University Digital Library (CUDL, Taylor-Schechter Collection, MS-TS-*, IIIF); "
    "research use only, bench images stay outside the published bench (publish_image: false)."
)
CONVENTION = (
    "Single documentary side (recto or verso, visually verified against the IIIF canvas contact sheets) "
    "of a medieval Egyptian Arabic paper document dated 1032–1500 CE (1000_1500: 15 ONB P.Vind.inv. A.Ch.* "
    "Fatimid/Ayyubid/Mamluk documents and 8 CUDL MS-TS-* Fatimid petitions disjoint from N51/N59/N64/N87), "
    "paired with its published scholarly edition in the Arabic Papyrology Database (APD, papyrustext.jsp). "
    "Original-script Arabic Unicode only (NFC-normalized, bidi control characters stripped, HTML entities "
    "decoded, trailing line numbers stripped, internal whitespace collapsed to single spaces; zero "
    "transliteration, zero LLM edits). Strict cleanliness gate: zero lacunae (*), zero editorial brackets "
    "or punctuation, zero APD paleographic sigla (÷, ø, θ), zero Latin letters, zero non-Arabic code points, "
    ">= 4 lines, >= 100 non-space characters. ONB images fetched verbatim at IIIF v3 /full/max/0/default.jpg; "
    "CUDL images at /full/2000,/0/default.jpg."
)
CONTAMINATION = (
    "Not a CHURRO-DS source; see the N95 pre-freeze CHURRO-DS audit record. "
    "Excluded: any Arabic papyrology HTR/VLM model trained on ONB P.Vind.inv. A.Ch. or CUDL MS-TS-* "
    "images/transcriptions from the Arabic Papyrology Database."
)

BIDI_RE = re.compile(r"[\u200e\u200f\u202a-\u202e\u2066-\u2069\ufeff]")
FORBIDDEN_CHARS = set("*[](){}<>⟦⟧?…/\\÷øθ")

# (papname, inv, material, date_label, kind, city, lat, lon, host, image_url, item_url, canvas_label)
PAGES = (
    ('Diem_Vind_III_750', 'P.Vind.inv. A.Ch. 12315 verso', 'paper', '1095 CE', 'Official letter, administrative document', 'al-Ušmūnayn', 27.78144, 30.80358, 'onb', 'https://api.onb.ac.at/iiif/image/v3/10087C38/uk4nGb4kQHkbJhjU/full/max/0/default.jpg', 'https://viewer.onb.ac.at/10087C38', 'canvas-2'),
    ('Diem_Vind_I_580', 'P.Vind.inv. A.Ch. 12711 verso', 'paper', '1100 CE', 'Order for payment or delivery', 'Egypt (exact findspot unrecorded)', 30.06263, 31.24967, 'onb', 'https://api.onb.ac.at/iiif/image/v3/100735E5/uk4nGb4kQHe3msbC/full/max/0/default.jpg', 'https://viewer.onb.ac.at/100735E5', 'canvas-1'),
    ('Diem_Vind_III_740', 'P.Vind.inv. A.Ch. 11286 recto', 'paper', '1100 CE', 'Official letter, administrative document', 'Egypt (exact findspot unrecorded)', 30.06263, 31.24967, 'onb', 'https://api.onb.ac.at/iiif/image/v3/10050532/uk4nGb4kQHe3msbC/full/max/0/default.jpg', 'https://viewer.onb.ac.at/10050532', 'canvas-1'),
    ('Diem_Vind_III_490ve', 'P.Vind.inv. A.Ch. 15707 verso', 'paper', '1300 CE', 'Official declaration', 'Egypt (exact findspot unrecorded)', 30.06263, 31.24967, 'onb', 'https://api.onb.ac.at/iiif/image/v3/10079A02/uk4nGb4kQHe3msbC/full/max/0/default.jpg', 'https://viewer.onb.ac.at/10079A02', 'canvas-1'),
    ('Diem_VindIII_210', 'P.Vind.inv. A.Ch. 10780 verso', 'paper', '1100 CE', 'Official letter, administrative document', 'al-Ušmūnayn', 27.78144, 30.80358, 'onb', 'https://api.onb.ac.at/iiif/image/v3/10079898/uk4nGb4kQHe3msbC/full/max/0/default.jpg', 'https://viewer.onb.ac.at/10079898', 'canvas-1'),
    ('Thung_CPR_430', 'P.Vind.inv. A.Ch. 12463 recto', 'paper', '1286 CE', 'Receipt for payment or delivery', 'Egypt (exact findspot unrecorded)', 30.06263, 31.24967, 'onb', 'https://api.onb.ac.at/iiif/image/v3/1005A720/2MhDcsAJLUPQbA244xn6xgCwguiv/full/max/0/default.jpg', 'https://viewer.onb.ac.at/1005A720', 'canvas-1'),
    ('Diem_Vind_III_770', 'P.Vind.inv. A.Ch. 12316 recto', 'paper', '1300 CE', 'Official letter, administrative document', 'al-Ušmūnayn', 27.78144, 30.80358, 'onb', 'https://api.onb.ac.at/iiif/image/v3/1007988F/uk4nGb4kQHe3msbC/full/max/0/default.jpg', 'https://viewer.onb.ac.at/1007988F', 'canvas-1'),
    ('Diem_Vind_III_630re', 'P.Vind.inv. A.Ch. 12495 recto', 'paper', '1309 CE', 'Petition', 'al-Ušmūnayn', 27.78144, 30.80358, 'onb', 'https://api.onb.ac.at/iiif/image/v3/1007986D/uk4nGb4kQHe3msbC/full/max/0/default.jpg', 'https://viewer.onb.ac.at/1007986D', 'canvas-1'),
    ('Diem_Vind_III_690', 'P.Vind.inv. A.Ch. 12511 recto', 'paper', '1309 CE', 'Official letter, administrative document', 'al-Ušmūnayn', 27.78144, 30.80358, 'onb', 'https://api.onb.ac.at/iiif/image/v3/100945B9/D2WD4QHBij7iHPDgGMFxmc/full/max/0/default.jpg', 'https://viewer.onb.ac.at/100945B9', 'canvas-1'),
    ('Diem_VindIII_p_240', 'P.Vind.inv. A.Ch. 12503 verso', 'paper', '1299 - 1309 CE', 'Official declaration', 'al-Ušmūnayn', 27.78144, 30.80358, 'onb', 'https://api.onb.ac.at/iiif/image/v3/1005728D/uk4nGb4kQHe3msbC/full/max/0/default.jpg', 'https://viewer.onb.ac.at/1005728D', 'canvas-1'),
    ('Diem_Vind_I_2101', 'P.Vind.inv. A.Ch. 14543 verso', 'paper', '1100 CE', 'Business letter', 'Egypt (exact findspot unrecorded)', 30.06263, 31.24967, 'onb', 'https://api.onb.ac.at/iiif/image/v3/10057F92/uk4nGb4kQHe3msbC/full/max/0/default.jpg', 'https://viewer.onb.ac.at/10057F92', 'canvas-1'),
    ('Diem_Vind_I_590', 'P.Vind.inv. A.Ch. 28014 recto', 'paper', '1100 CE', 'Order for payment or delivery', 'Egypt (exact findspot unrecorded)', 30.06263, 31.24967, 'onb', 'https://api.onb.ac.at/iiif/image/v3/1005062C/uk4nGb4kQHe3msbC/full/max/0/default.jpg', 'https://viewer.onb.ac.at/1005062C', 'canvas-1'),
    ('Diem_Vind_II_231', 'P.Vind.inv. A.Ch. 20633 recto', 'paper', '1100 CE', 'Private letter', 'al-Ušmūnayn', 27.78144, 30.80358, 'onb', 'https://api.onb.ac.at/iiif/image/v3/100507A6/uk4nGb4kQHe3msbC/full/max/0/default.jpg', 'https://viewer.onb.ac.at/100507A6', 'canvas-1'),
    ('Diem_VindIII_50', 'P.Vind.inv. A.Ch. 18877 recto', 'paper', '1500 CE', 'Official declaration', 'Egypt (exact findspot unrecorded)', 30.06263, 31.24967, 'onb', 'https://api.onb.ac.at/iiif/image/v3/100B04F5/uk4nGb4kQHe3msbC/full/max/0/default.jpg', 'https://viewer.onb.ac.at/100B04F5', 'canvas-1'),
    ('Diem_VindIII_20', 'P.Vind.inv. A.Ch. 10219 recto', 'paper', '1495 CE', 'Official declaration', 'Egypt (exact findspot unrecorded)', 30.06263, 31.24967, 'onb', 'https://api.onb.ac.at/iiif/image/v3/10074F2E/uk4nGb4kQHe3msbC/full/max/0/default.jpg', 'https://viewer.onb.ac.at/10074F2E', 'canvas-1'),
    ('Khan_GenizahCambr_700', 'MS-TS-AR-00007-00038/2', 'paper', '1032 CE', 'Petition', 'Fusṭāṭ (Old Cairo)', 30.0055, 31.2308, 'cudl', 'https://images.lib.cam.ac.uk/iiif/MS-TS-AR-00007-00038-000-00002.jp2/full/2000,/0/default.jpg', 'https://cudl.lib.cam.ac.uk/view/MS-TS-AR-00007-00038/2', 'canvas-2'),
    ('Khan_Cambr_710', 'MS-TS-B-00012-00039/2', 'paper', '1036 CE', 'Petition', 'Fusṭāṭ (Old Cairo)', 30.0055, 31.2308, 'cudl', 'https://images.lib.cam.ac.uk/iiif/MS-TS-B-00012-00039-000-00002.jp2/full/2000,/0/default.jpg', 'https://cudl.lib.cam.ac.uk/view/MS-TS-B-00012-00039/2', 'canvas-2'),
    ('Stern_FatimidPetitions_1', 'MS-TS-AR-00042-00158/1', 'paper', '1094 CE', 'Petition', 'Fusṭāṭ (Old Cairo)', 30.0055, 31.2308, 'cudl', 'https://images.lib.cam.ac.uk/iiif/MS-TS-AR-00042-00158-000-00001.jp2/full/2000,/0/default.jpg', 'https://cudl.lib.cam.ac.uk/view/MS-TS-AR-00042-00158/1', 'canvas-1'),
    ('Khan_Cambr_750', 'MS-TS-AR-00039-00470/1', 'paper', '1095 CE', 'Petition', 'Fusṭāṭ (Old Cairo)', 30.0055, 31.2308, 'cudl', 'https://images.lib.cam.ac.uk/iiif/MS-TS-AR-00039-00470-000-00001.jp2/full/2000,/0/default.jpg', 'https://cudl.lib.cam.ac.uk/view/MS-TS-AR-00039-00470/1', 'canvas-1'),
    ('Khan_Cambr_720', 'MS-TS-K-00025-00221/2', 'paper', '1100 CE', 'Petition', 'Fusṭāṭ (Old Cairo)', 30.0055, 31.2308, 'cudl', 'https://images.lib.cam.ac.uk/iiif/MS-TS-K-00025-00221-000-00002.jp2/full/2000,/0/default.jpg', 'https://cudl.lib.cam.ac.uk/view/MS-TS-K-00025-00221/2', 'canvas-2'),
    ('Khan_GenizahCambr_820', 'MS-TS-AR-00039-00391/1', 'paper', '1155 CE', 'Petition', 'Fusṭāṭ (Old Cairo)', 30.0055, 31.2308, 'cudl', 'https://images.lib.cam.ac.uk/iiif/MS-TS-AR-00039-00391-000-00001.jp2/full/2000,/0/default.jpg', 'https://cudl.lib.cam.ac.uk/view/MS-TS-AR-00039-00391/1', 'canvas-1'),
    ('Khan_GenizahCambr_860', 'MS-TS-AR-00042-00177/1', 'paper', '1171 CE', 'Petition', 'Fusṭāṭ (Old Cairo)', 30.0055, 31.2308, 'cudl', 'https://images.lib.cam.ac.uk/iiif/MS-TS-AR-00042-00177-000-00001.jp2/full/2000,/0/default.jpg', 'https://cudl.lib.cam.ac.uk/view/MS-TS-AR-00042-00177/1', 'canvas-1'),
    ('Khan_Cambr_950_rc', 'MS-TS-NS-00096-00066/1', 'paper', '1171 CE', 'Petition', 'Fusṭāṭ (Old Cairo)', 30.0055, 31.2308, 'cudl', 'https://images.lib.cam.ac.uk/iiif/MS-TS-NS-00096-00066-000-00001.jp2/full/2000,/0/default.jpg', 'https://cudl.lib.cam.ac.uk/view/MS-TS-NS-00096-00066/1', 'canvas-1'),
)


def _ssl_ctx_legacy() -> ssl.SSLContext:
    ctx = ssl.create_default_context()
    ctx.options |= getattr(ssl, "OP_LEGACY_SERVER_CONNECT", 0x4)
    ctx.set_ciphers("DEFAULT:@SECLEVEL=1")
    return ctx


def _fetch_bytes(url: str, retries: int = 12) -> bytes:
    ctx_legacy = _ssl_ctx_legacy()
    ctx_std = ssl.create_default_context()
    for attempt in range(retries):
        ctx = ctx_std if attempt % 2 == 1 else ctx_legacy
        try:
            req = Request(url, headers={"User-Agent": "Mozilla/5.0 ArchiveSuiteBench/1.0", "Connection": "close"})
            with urlopen(req, timeout=45, context=ctx) as resp:
                return resp.read()
        except Exception:
            if attempt == retries - 1:
                raise
            time.sleep(min(8.0, 1.0 * (attempt + 1)))
    raise RuntimeError(f"Unreachable: {url}")


def _extract_apd_lines(raw_html: bytes, papname: str) -> str:
    html = raw_html.decode("utf-8", "replace")
    rows = re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S)
    lines: list[str] = []
    for r in rows:
        if 'class="six"' in r or "Please quote" in r or "Further name" in r or "TM Geo=" in r:
            continue
        if "&#x202E;" in r or "&#x202e;" in r or re.search(r"[\u0600-\u06FF]", r):
            t = re.sub(r"<[^>]+>", " ", r)
            t = htmllib.unescape(t)
            t = BIDI_RE.sub("", t).replace("\xa0", " ")
            t = re.sub(r"\s+", " ", t).strip()
            t = re.sub(r"\s+\d+[a-z]?$", "", t).strip()
            if t and re.search(r"[\u0600-\u06FF]", t):
                lines.append(unicodedata.normalize("NFC", t))
    if len(lines) < 4:
        raise ValueError(f"{papname}: expected >=4 lines, got {len(lines)}")
    text = "\n".join(lines) + "\n"
    for ch in text:
        if ch in "\n ":
            continue
        if ch in FORBIDDEN_CHARS:
            raise ValueError(f"{papname}: forbidden char {ch!r}")
        cp = ord(ch)
        if not (0x0600 <= cp <= 0x06FF or 0x0750 <= cp <= 0x077F or 0x08A0 <= cp <= 0x08FF or 0xFB50 <= cp <= 0xFDFF or 0xFE70 <= cp <= 0xFEFF):
            raise ValueError(f"{papname}: non-Arabic code point U+{cp:04X} ({ch!r})")
    if len(text.replace("\n", "").replace(" ", "")) < 100:
        raise ValueError(f"{papname}: fewer than 100 non-space chars")
    return text


def cmd_fetch(raw_dir: Path) -> None:
    img_dir = raw_dir / "images"
    html_dir = raw_dir / "apd_html"
    img_dir.mkdir(parents=True, exist_ok=True)
    html_dir.mkdir(parents=True, exist_ok=True)
    for row in PAGES:
        papname, _, _, _, _, _, _, _, _, img_url, _, _ = row
        ip = img_dir / f"{papname}.jpg"
        hp = html_dir / f"{papname}.html"
        if not ip.exists():
            data = _fetch_bytes(img_url)
            Image.open(BytesIO(data)).verify()
            ip.write_bytes(data)
            print(f"FETCH IMG {papname}: {len(data):,} bytes", flush=True)
        if not hp.exists():
            hdata = _fetch_bytes(f"{APD_BASE}/papyrustext.jsp?papname={papname}")
            hp.write_bytes(hdata)
            print(f"FETCH HTML {papname}: {len(hdata):,} bytes", flush=True)


def cmd_stage(raw_dir: Path, stage_dir: Path) -> None:
    entries: list[dict] = []
    images_out = stage_dir / "images"
    truth_out = stage_dir / "truth"
    images_out.mkdir(parents=True, exist_ok=True)
    truth_out.mkdir(parents=True, exist_ok=True)
    seen_img: set[str] = set()
    seen_txt: set[str] = set()

    for row in PAGES:
        papname, inv, material, date_label, kind, city, lat, lon, host, img_url, item_url, clabel = row
        img_bytes = (raw_dir / "images" / f"{papname}.jpg").read_bytes()
        html_bytes = (raw_dir / "apd_html" / f"{papname}.html").read_bytes()
        truth_text = _extract_apd_lines(html_bytes, papname)
        truth_bytes = truth_text.encode("utf-8")

        im = Image.open(BytesIO(img_bytes))
        width, height = im.size
        img_sha = sha256(img_bytes).hexdigest()
        txt_sha = sha256(truth_bytes).hexdigest()
        if img_sha in seen_img:
            raise ValueError(f"Duplicate image SHA-256 on {papname}")
        if txt_sha in seen_txt:
            raise ValueError(f"Duplicate truth SHA-256 on {papname}")
        seen_img.add(img_sha)
        seen_txt.add(txt_sha)

        page_id = papname
        (images_out / f"{page_id}.jpg").write_bytes(img_bytes)
        (truth_out / f"{page_id}.txt").write_bytes(truth_bytes)

        entries.append({
            "stratum": STRATUM,
            "source": SOURCE,
            "page_id": page_id,
            "collection": COLLECTION,
            "language": "Arabic",
            "script": "Arab",
            "kind": f"Handwritten {material} ({kind.lower()})",
            "era": date_label,
            "era_bucket": "1000_1500",
            "publication_city": "Egypt",
            "findspot": city,
            "publication_country": "Egypt",
            "lat": lat,
            "lon": lon,
            "shelfmark": inv,
            "material": material,
            "host": host,
            "canvas_label": clabel,
            "width": width,
            "height": height,
            "image_sha256": img_sha,
            "truth_sha256": txt_sha,
            "truth_chars": len(truth_text.replace("\n", "")),
            "truth_lines": len(truth_text.splitlines()),
            "image_url": img_url,
            "item_url": item_url,
            "reference_url": f"{APD_BASE}/show2.jsp?papname={papname}&line=1",
            "gt_tier": "external-human-verified",
            "licence": LICENCE,
            "licence_permits_images": False,
            "publish_image": False,
            "convention": CONVENTION,
            "contamination": CONTAMINATION,
        })

    manifest_p = stage_dir / "manifest.jsonl"
    manifest_p.write_text("".join(json.dumps(e, ensure_ascii=False, sort_keys=True) + "\n" for e in entries), encoding="utf-8")
    digest = gt.draw_digest(entries)
    total_lines = sum(e["truth_lines"] for e in entries)
    total_chars = sum(e["truth_chars"] for e in entries)
    print(f"STAGED {STRATUM}: {len(entries)} pages, {total_lines} lines, {total_chars} chars, draw_digest={digest}")


def cmd_freeze(stage_dir: Path, manifest_ext: Path, kept_dir: Path) -> None:
    ext_rows = [json.loads(line) for line in manifest_ext.read_text(encoding="utf-8").splitlines() if line.strip()]
    new_rows = [json.loads(line) for line in (stage_dir / "manifest.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]

    existing_imgs = {r["image_sha256"] for r in ext_rows if "image_sha256" in r}
    existing_txts = {r["truth_sha256"] for r in ext_rows if "truth_sha256" in r}
    existing_keys = {(r.get("source"), r.get("page_id")) for r in ext_rows}
    if any(r["stratum"] == STRATUM for r in ext_rows):
        raise ValueError(f"{STRATUM} already present in {manifest_ext}")

    for r in new_rows:
        if r["image_sha256"] in existing_imgs:
            raise ValueError(f"image_sha256 collision on {r['page_id']}")
        if r["truth_sha256"] in existing_txts:
            raise ValueError(f"truth_sha256 collision on {r['page_id']}")
        if (r["source"], r["page_id"]) in existing_keys:
            raise ValueError(f"(source, page_id) collision on {r['page_id']}")

    kept_dir.mkdir(parents=True, exist_ok=True)
    for r in new_rows:
        pid = r["page_id"]
        (kept_dir / f"{pid}.jpg").write_bytes((stage_dir / "images" / f"{pid}.jpg").read_bytes())
        (kept_dir / f"{pid}.txt").write_bytes((stage_dir / "truth" / f"{pid}.txt").read_bytes())

    manifest_ext.write_text(
        "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in ext_rows + new_rows),
        encoding="utf-8",
    )
    print(f"FROZEN {STRATUM}: appended {len(new_rows)} rows (total={len(ext_rows) + len(new_rows)})")


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    pf = sub.add_parser("fetch")
    pf.add_argument("raw_dir", type=Path)
    ps = sub.add_parser("stage")
    ps.add_argument("raw_dir", type=Path)
    ps.add_argument("stage_dir", type=Path)
    pr = sub.add_parser("freeze")
    pr.add_argument("stage_dir", type=Path)
    pr.add_argument("manifest_ext", type=Path)
    pr.add_argument("kept_dir", type=Path)
    args = ap.parse_args()
    if args.cmd == "fetch":
        cmd_fetch(args.raw_dir)
    elif args.cmd == "stage":
        cmd_stage(args.raw_dir, args.stage_dir)
    elif args.cmd == "freeze":
        cmd_freeze(args.stage_dir, args.manifest_ext, args.kept_dir)


if __name__ == "__main__":
    main()
