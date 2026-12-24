#!/usr/bin/env python3
"""Stage 15 upright Persian Qajar administrative letters from Yale MS 235 (Ghassem Ghani Collection).

Source: Series III-A, Box 1, Folder 12 (Amir Kabir to Naser al-Din Shah, c. 1848–1851 / 1264–1268 AH).
Transcriptions by Fereydun Vahman, collated against the originals by Saghar Sadeghian.

Selection rule: all 15 upright one-page manuscript scans from the first catalogue page (17 fetched
pairs; giiia-012 and giiia-013 excluded because the manuscript leaf is scanned upside down at 180 deg).
Deterministic boundary extraction takes only the Persian letter body between the standalone reference
marker line ("G III A <N>") and the editorial footnote ("پانوشت: ..."), excluding English headers,
editorial introductions ("درآمد: ..."), and footnotes.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import tempfile
import unicodedata

from bs4 import BeautifulSoup
from PIL import Image

import common as C  # noqa: F401  (path setup shared by the stratum scripts)
import extension_manifest as E

STRATUM = "N246"
SOURCE = "yale-ghani-ms235-giiia"

# (doc_num, stem, html_sha256, pdf_sha256, html_url, pdf_url)
RECORDS = [
    (1, "giiia-001", "db56684adcc585fff50197cb80986d5b2dac251017c5fa995fb56898569f3105", "ac1acc414bc8e557c0029774ee8d7d1b7baa06f556c3222390611379fff35571", "https://ghani.macmillan.yale.edu/g-iii-1-0", "https://ghani.macmillan.yale.edu/sites/default/files/ms_0235_s03_b001_f0012_d0001.pdf"),
    (2, "giiia-002", "59c35b2d03dd631e5d50eb2d2007776d1375569152ff04e0b336299cf5fc05a5", "faec70b55e07023affc2ad76880464515e3a4118e51416b902a8d5239bd37f1d", "https://ghani.macmillan.yale.edu/g-iii-2-0", "https://ghani.macmillan.yale.edu/sites/default/files/ms_0235_s03_b001_f0012_d0002.pdf"),
    (3, "giiia-003", "a8f5e704508a1236b0c80fa17ad329eb5a5a0859e8810b78a296796ce12c2e91", "4a5f510f2ea4325936f595a4ecea7864895d126fc69ff8f6eee3bf20c6811cc2", "https://ghani.macmillan.yale.edu/g-iii-3", "https://ghani.macmillan.yale.edu/sites/default/files/ms_0235_s03_b001_f0012_d0003.pdf"),
    (4, "giiia-004", "505cbc4b5fdce097c3d4039c68151b4c633be91150f48e60196208090e739f5f", "909c1c468b0135e66e2fab82edf979573103ef37b385630b02bf885dbbbe21cd", "https://ghani.macmillan.yale.edu/g-iii-4", "https://ghani.macmillan.yale.edu/sites/default/files/ms_0235_s03_b001_f0012_d0004.pdf"),
    (5, "giiia-005", "3c04e2f3cf631f60c1cd86bcc43aeb5b71f27a79e2f6f0121c0e3ddde4f31dbf", "76b39424145821b9927101975c4d6b16f0b73c02c943132f28375e2c095e933b", "https://ghani.macmillan.yale.edu/g-iii-5-0", "https://ghani.macmillan.yale.edu/sites/default/files/ms_0235_s03_b001_f0012_d0005.pdf"),
    (6, "giiia-006", "fae86987b5b3339ae47dd3c64d0bc7cd56c250bc2e8f820a8cecc095897c816b", "1d6f55021ad159f94ff328eb4eb46da4b86eecfc625d7d11abe5e4ec5a0d88be", "https://ghani.macmillan.yale.edu/g-iii-6", "https://ghani.macmillan.yale.edu/sites/default/files/ms_0235_s03_b001_f0012_d0006.pdf"),
    (7, "giiia-007", "404f2dd78000b74543497449546f1539798f89da8fc6b5e427ddda41ff224393", "5a930d6172082b2fb7200e7e5d3a7f7aa15ff76bbb59caf208850f049f124850", "https://ghani.macmillan.yale.edu/g-iii-7-0", "https://ghani.macmillan.yale.edu/sites/default/files/ms_0235_s03_b001_f0012_d0007.pdf"),
    (8, "giiia-008", "a20c051a927e5fa294a39385983d0ffae1b9c58928d1c259266910f456e79007", "e60f823f7fe4a60cbf7b40077b0909643eae2319df8a385e35a453874573d35a", "https://ghani.macmillan.yale.edu/g-iii-8-0", "https://ghani.macmillan.yale.edu/sites/default/files/ms_0235_s03_b001_f0012_d0008.pdf"),
    (9, "giiia-009", "9e43276971657a41649b766042c6a8fe8b7059c4e7573a843505f89b73ec2400", "772f67a81cea13067195a871f82195d64786d419cf2adec31d5a00fcbc2a1a18", "https://ghani.macmillan.yale.edu/g-iii-9-0", "https://ghani.macmillan.yale.edu/sites/default/files/ms_0235_s03_b001_f0012_d0009.pdf"),
    (14, "giiia-014", "f814d2c1fe5745137894709e41be1a0986113d6272759fa11290b9195f1643dc", "002583d4fd52e55319aed5d072f31a823cf3116132d6757de6c064ab79a2dfe3", "https://ghani.macmillan.yale.edu/g-iii-14-0", "https://ghani.macmillan.yale.edu/sites/default/files/ms_0235_s03_b001_f0012_d0014.pdf"),
    (15, "giiia-015", "94857ed4bd8734c23e6f1aa81cf46c95ca9ba8b06f4fea0c94a34fd83f270d10", "c2a6aabeb4771959dd8b0c861cbd61b7249ae89fbc3d19ec92b381c3c3d728c6", "https://ghani.macmillan.yale.edu/g-iii-15", "https://ghani.macmillan.yale.edu/sites/default/files/ms_0235_s03_b001_f0012_d0015.pdf"),
    (16, "giiia-016", "60149f676454a241bd1efecb9b4af5b310c2d3135a77be717884f834d574692e", "63531cc6ccca6e834816dbfe298fb0e8735aa6c6fca0d687292eed9ab7a203fd", "https://ghani.macmillan.yale.edu/g-iii-16-0", "https://ghani.macmillan.yale.edu/sites/default/files/ms_0235_s03_b001_f0012_d0016.pdf"),
    (18, "giiia-018", "1643579a200cfe1cf03ad743753b1085644dd49ebaed9fed719a1bcc7087da81", "f8c59a7e854b02113f8fbf56950bd5e68615d47d5cd1851b41f178c538e744d7", "https://ghani.macmillan.yale.edu/g-iii-18", "https://ghani.macmillan.yale.edu/sites/default/files/ms_0235_s03_b001_f0012_d0018.pdf"),
    (19, "giiia-019", "4092d74efb859bba4fcb9ee1f3c2245002adf20d83f0cfea180751fb5eac8f17", "a6ebd6dbf8fb5c256a427f93e76edfbe48351caa47d722e9228352f1b49291f1", "https://ghani.macmillan.yale.edu/g-iii-19-0", "https://ghani.macmillan.yale.edu/sites/default/files/ms_0235_s03_b001_f0012_d0019.pdf"),
    (20, "giiia-020", "874fd5babbd35ae92c5405a010491859bf5efe051088ea82fb1b51f6bdc73fea", "6b236a4e4b3a8f89dc026167d339a78709eec8810b373a3187583ac7709ea856", "https://ghani.macmillan.yale.edu/g-iii-20-0", "https://ghani.macmillan.yale.edu/sites/default/files/ms_0235_s03_b001_f0012_d0020.pdf"),
]


def pinned(path: Path, digest: str) -> bytes:
    data = path.read_bytes()
    actual = hashlib.sha256(data).hexdigest()
    if actual != digest:
        raise ValueError(f"{path.name}: expected sha256 {digest}, got {actual}")
    return data


def extract_transcription(html_bytes: bytes, doc_num: int) -> str:
    soup = BeautifulSoup(html_bytes.decode("utf-8"), "html.parser")
    body = soup.select_one(".field-name-body .field-item")
    if body is None:
        raise ValueError(f"G III A {doc_num}: missing .field-name-body .field-item")
    blocks = []
    for el in body.find_all(["p", "div"], recursive=False):
        txt = el.get_text(" ", strip=True)
        txt = txt.replace("\u00a0", " ").replace("\u200b", "")
        txt = re.sub(r"[ \t]+", " ", txt).strip()
        if txt:
            blocks.append(txt)
    ref_idxs = [i for i, t in enumerate(blocks) if re.fullmatch(r"G\s*III\s*A\s*\d+", t)]
    if not ref_idxs:
        raise ValueError(f"G III A {doc_num}: missing standalone reference marker")
    note_idxs = [i for i, t in enumerate(blocks) if t.startswith("پانوشت")]
    start = ref_idxs[-1] + 1
    end = note_idxs[0] if note_idxs else len(blocks)
    if end <= start:
        raise ValueError(f"G III A {doc_num}: empty body range [{start}:{end}]")
    text = "\n".join(blocks[start:end]).strip()
    if re.search(r"[A-Za-z]", text):
        raise ValueError(f"G III A {doc_num}: unexpected Latin text in extracted body")
    return unicodedata.normalize("NFC", text)


def render_pdf_page(pdf_path: Path, work: Path) -> bytes:
    out_prefix = work / "page"
    subprocess.run(
        ["pdftoppm", "-f", "1", "-l", "1", "-singlefile", "-png", "-r", "150", str(pdf_path), str(out_prefix)],
        check=True,
    )
    png_path = work / "page.png"
    with Image.open(png_path) as im:
        rgb = im.convert("RGB")
        # Cap longest side to 2048 px to stay friendly to benchmark storage & VLM caps.
        if max(rgb.size) > 2048:
            rgb.thumbnail((2048, 2048), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        rgb.save(buf, "JPEG", quality=92)
        return buf.getvalue()


def stage(fetched: Path, out_dir: Path, stratum: str = STRATUM) -> None:
    pages = []
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        for doc_num, stem, html_sha, pdf_sha, html_url, pdf_url in RECORDS:
            html_bytes = pinned(fetched / f"{stem}.html", html_sha)
            pinned(fetched / f"{stem}-scan.pdf", pdf_sha)
            text = extract_transcription(html_bytes, doc_num)
            jpg_bytes = render_pdf_page(fetched / f"{stem}-scan.pdf", work)
            pages.append(
                E.StagedPage(
                    f"d{doc_num:03d}",
                    jpg_bytes,
                    text,
                    {
                        "source_page": doc_num,
                        "source_reference": f"MS 235, Series III-A, Box 1, Folder 12, G III A {doc_num}",
                        "reference_url": html_url,
                        "scan_url": pdf_url,
                        "html_sha256": html_sha,
                        "pdf_sha256": pdf_sha,
                    },
                )
            )
    E.stage_stratum(
        out_dir,
        pages,
        fields=dict(
            stratum=stratum,
            track="breadth",
            source=SOURCE,
            iso_639_3="fas",
            language="Persian",
            script="Aran",
            era="1848-1851",
            kind="Qajar administrative correspondence (handwritten Shikaste-Nastaliq)",
            document_date="c. 1848–1851 (1264–1268 AH)",
            document_type="administrative letters / court correspondence",
            publication_city="Tehran",
            publication_country="Iran",
            collection="Ghassem Ghani Collection (Yale MS 235), Series III-A, Box 1, Folder 12",
            item_url="https://ghani.macmillan.yale.edu/transcribed-documents/giiia",
            licence="Yale University Library Digital Collections — Ghassem Ghani Collection (MS 235). "
                    "Images carry a translucent 'The Ghani Collection at Yale' watermark; private scholarly benchmark use only.",
            licence_permits_images=False,
            convention="Published Persian transcription by Fereydun Vahman, collated against the originals by "
                       "Saghar Sadeghian. Deterministic extraction keeps only the letter body between the standalone "
                       "'G III A <N>' marker and any 'پانوشت:' footnote, excluding English headers, editorial "
                       "'درآمد:' summaries, and footnotes. Marginal diagonal continuation lines are included in "
                       "reading order. Word-paste U+200B zero-width spaces stripped; Persian U+200C ZWNJ preserved. "
                       "NFC. Archival shelfmark stamps (e.g. 'III A: 1') are excluded from the reference.",
            contamination="Online scholarly transcription at Yale Macmillan Center; unlikely to be a major "
                          "pretraining target but treated as publicly visible text.",
            truth_tier="external-human-verified",
        ),
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fetched", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--stratum", default=STRATUM)
    args = ap.parse_args()
    stage(args.fetched, args.out, args.stratum)


if __name__ == "__main__":
    main()
