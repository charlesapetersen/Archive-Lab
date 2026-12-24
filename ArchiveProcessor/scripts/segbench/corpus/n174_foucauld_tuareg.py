#!/usr/bin/env python3
"""Stage 30 proofread pages of Charles de Foucauld's Ahaggar Tamahaq / Tifinagh dictionary (1940)."""
from __future__ import annotations

import argparse
from hashlib import sha256
from pathlib import Path
import re
import subprocess
import tempfile
import unicodedata

import extension_manifest as ext

DJVU_FILE = "Foucauld_Noms_Propres.djvu"
DJVU_SHA256 = "5bc1e8abdd6ebf6b8dae3dc275ae27ef58a7a7fb778d4153418542f60ed47a83"
COMMONS_URL = (
    "https://commons.wikimedia.org/wiki/"
    "File:Foucauld,_Dictionnaire_Touareg_Noms_Propres.djvu"
)
INDEX_URL = (
    "https://fr.wikisource.org/wiki/"
    "Livre:Foucauld,_Dictionnaire_Touareg_Noms_Propres.djvu"
)
PAGE_URL_BASE = (
    "https://fr.wikisource.org/w/index.php?"
    "title=Page:Foucauld,_Dictionnaire_Touareg_Noms_Propres.djvu/{page}&oldid={revid}"
)

# (djvu_frame, fr.wikisource revid, raw wikitext SHA-256)
PINNED_PAGES: tuple[tuple[int, int, str], ...] = (
    (297, 12470087, "c4573498f7ddbe2f505f604e8283de4a269e2a373e4d36f4fc6516c538cfa30f"),
    (299, 12470089, "c3d2f32c94fa2405a8d9c1fc3df95fda43c0693da24168fbb1e5f930954a8d2f"),
    (300, 12470090, "7203bff3823093cb3190f7fee34e6352031a4126ac87899da6c001f292a23d99"),
    (307, 12470098, "a139d9982cb0f072ea9fddc3ce31c397bc1937516b59a7c923dad13fe0025c2b"),
    (308, 12470099, "869e1ae509f2d772460679d5a4a12036a572d2848a9e4b328ff16ad93a04f0c4"),
    (310, 12470101, "24f959edba239f6c3d2e218ee1b9b27ccefcb528da8460cb54028f7967ca381b"),
    (311, 12470102, "949d58fdc85f08744249f45016b7d058e149e08d3375f84f46ec0109ff332cf4"),
    (314, 12470105, "d732a33f2bd1b2768b0fc5628a85dd76b42ab2746aac7ee5cdd09c3752c5ee1c"),
    (315, 12470106, "7093b6e86653516769447bd6f1a9b749f1c8e76590bcb1ca52160f3e579a615f"),
    (316, 12470108, "99ca0581839b7d1d41e91627d3787328c37be5369fe40fd34d6714e1258759f7"),
    (318, 12470111, "9516fe4e7a1aeabfe29e2564a141201b52a76cd073fa6f7c6e518a984836dadd"),
    (320, 12470114, "0547c404e3b1c68f077e9daa8ee3b5b47dc82e393975819376992f4916be02c3"),
    (323, 12470117, "9491ef5bf5e5b33748d0bb77a281fd0baae4ad40236cc5db12675a5d3061145d"),
    (324, 12470119, "3c35ac75a0b458475bf80b19396dfbf1df01c345e4fcabb18961202dbda76703"),
    (325, 12470120, "be5d957d3ee13c882f0cbc50a845c5587d4c92fe1f8873cc8430a9f2a9d67d1b"),
    (332, 12470128, "3d4446431051a649e6e8d35177283eec6f5d107d5142baf60acedcd6340affbb"),
    (336, 12470132, "e3f37b54d9b578eccf661a2efe039d63922e80cad2e9134cbe555e56c52360fe"),
    (337, 12470133, "a0ff947b4c739f360a308beef0129f917ee1524926275c82342a4fe57dcc2cb9"),
    (338, 12470134, "127383ecbc07b682fb5fedff2474d142aa0b43781646c3b682f4c548d95a1a37"),
    (342, 12470138, "bfd32fa1c01e744ebb24c672e3ce0a3d423f94faa609eb64015db21c28e5d814"),
    (343, 12470139, "ea4989e64d97657770bad3f1eeb764f7ac3aacc4d2bfe8751a7a471395523abb"),
    (344, 12470140, "285ead9960ee5866790d08197fd5adaf4873d7cbf22e5af90f3423033e7447df"),
    (345, 12470141, "e2aeea87ab5cb139fc5ad62435c3e8c208ba046a51009fe43a4910978062308b"),
    (348, 12470144, "403d698c148ef2b18407b543b2d53e8e2e12301e4a94919090589f5846d8e773"),
    (350, 12470146, "f36b0072ba6ed1777fe1751773a2f6934a74724d8dfe0fdb1613fa1009b56c88"),
    (352, 12470149, "0608e206a62f034a14edfc0b744dd1d7d1bdf88ac86915773403403f98d04749"),
    (358, 12470157, "4db4eb6b325d47581cc2b8df768b61f3c59cbeb5e32788fbcc6a81aaf8e6ad24"),
    (361, 12470161, "d570f88dfbb309d805c63506db297e9cb87b3f5fc7a61faaafbff308dce54d80"),
    (363, 12470163, "f8a4677bea0d5911298dae12ff11b536ae0d36360d3d13120139d4dae33a7a88"),
    (366, 12470166, "d14e63c6e9ee033d59bb22864108a0338f9c78b0124fe38fa6731706360ef629"),
)

QUALITY_RE = re.compile(r'<pagequality\s+level="([34])"\s+user="([^"]+)"\s*/?>')
NOINCLUDE_RE = re.compile(r"<noinclude>.*?</noinclude>", re.S)
ANCHOR_RE = re.compile(r"\{\{DctAncre\|[^}]*\}\}\s*")
ABBR_RE = re.compile(r"\{\{abbr\|([^|{}]*?)(?:\|[^{}]*)?\}\}")
LANG_RE = re.compile(r"\{\{lang\|(?:rtl\|)?(?:[a-zA-Z0-9_-]+\|)*(?:texte=)?([^{}|]+)\}\}")
LIA_RE = re.compile(r"\{\{lia\|[^{}|]*\|[^{}|]*\|([^{}|]+)(?:\|[^{}]*)?\}\}")
T4_RE = re.compile(r"\{\{T4\|([^{}]+)\}\}")
SC_RE = re.compile(r"\{\{sc\|([^{}]+)\}\}")
LC_RE = re.compile(r"\{\{lc\|([^{}]+)\}\}")
NDMT_RE = re.compile(r"\{\{ndmt\|([^}]+)\}\}")


def extract_page_text(raw: str, frame: int) -> tuple[str, str, str]:
    m = QUALITY_RE.search(raw)
    if not m:
        raise ValueError(f"frame {frame}: missing proofreadpage quality 3/4 marker")
    level, proofreader = m.group(1), m.group(2)
    body = NOINCLUDE_RE.sub("", raw)
    body = body.replace("<nowiki/>", "").replace("<nowiki />", "")
    body = ANCHOR_RE.sub("", body)
    body = body.replace("'''", "").replace("''", "")
    for _ in range(5):
        body = ABBR_RE.sub(r"\1", body)
        body = LANG_RE.sub(r"\1", body)
        body = LIA_RE.sub(r"\1", body)
        body = T4_RE.sub(r"\1", body)
        body = SC_RE.sub(r"\1", body)
        body = LC_RE.sub(r"\1", body)
    rem = [x for x in re.findall(r"\{\{[^}]+\}\}", body) if not x.startswith("{{ndmt|")]
    if rem:
        raise ValueError(f"frame {frame}: unresolved templates {rem[:5]}")
    out_lines: list[str] = []
    pending_root: str | None = None
    for raw_ln in body.splitlines():
        ln = raw_ln.strip()
        if not ln:
            continue
        rm = NDMT_RE.fullmatch(ln)
        if rm:
            pending_root = rm.group(1).strip()
            continue
        if pending_root is not None:
            ln = f"{pending_root} {ln}"
            pending_root = None
        ln = " ".join(ln.split())
        out_lines.append(unicodedata.normalize("NFC", ln))
    if pending_root is not None:
        out_lines.append(unicodedata.normalize("NFC", pending_root))
    text = "\n".join(out_lines)
    if "<" in text or ">" in text or "{{" in text or "}}" in text or "\ufffd" in text:
        raise ValueError(f"frame {frame}: residual markup or replacement char")
    if any(ord(c) >= 0x1F000 for c in text):
        raise ValueError(f"frame {frame}: unexpected emoji codepoint")
    return text, level, proofreader


def render_djvu_png(djvu_path: Path, frame: int) -> bytes:
    with tempfile.TemporaryDirectory() as tmp:
        tif = Path(tmp) / f"p{frame:03d}.tif"
        png = Path(tmp) / f"p{frame:03d}.png"
        subprocess.run(
            ["ddjvu", "-format=tiff", f"-page={frame}", str(djvu_path), str(tif)],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )
        subprocess.run(
            ["magick", str(tif), "-strip", "PNG:" + str(png)],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )
        return png.read_bytes()


def stage(cache: Path, output: Path, stratum: str) -> list[dict]:
    djvu_path = cache / DJVU_FILE
    if sha256(djvu_path.read_bytes()).hexdigest() != DJVU_SHA256:
        raise ValueError(f"DJVU SHA-256 mismatch for {djvu_path}")
    pages: list[ext.StagedPage] = []
    for frame, revid, raw_sha in PINNED_PAGES:
        wt_path = cache / "wikitext" / f"page_{frame:03d}.wikitext"
        raw_bytes = wt_path.read_bytes()
        if sha256(raw_bytes).hexdigest() != raw_sha:
            raise ValueError(f"frame {frame}: wikitext SHA-256 mismatch")
        text, level, proofreader = extract_page_text(raw_bytes.decode("utf-8"), frame)
        img_bytes = render_djvu_png(djvu_path, frame)
        pages.append(
            ext.StagedPage(
                f"foucauld-p{frame:03d}",
                img_bytes,
                text,
                {
                    "item_url": COMMONS_URL,
                    "reference_url": PAGE_URL_BASE.format(page=frame, revid=revid),
                    "source_artifact_id": f"Foucauld_Noms_Propres.djvu frame {frame} (printed p. {frame - 20})",
                    "document_date": "1940",
                    "proofread_level": int(level),
                    "proofreader": proofreader,
                    "wikitext_revid": revid,
                    "wikitext_sha256": raw_sha,
                    "truth_lines": len(text.splitlines()),
                },
                suffix=".png",
            )
        )
    return ext.stage_stratum(
        output,
        pages,
        fields={
            "stratum": stratum,
            "source": "fr-wikisource-foucauld-tuareg",
            "collection": (
                "Charles de Foucauld (ed. André Basset), Dictionnaire abrégé "
                "touareg-français de noms propres (Dialecte de l'Ăhaggar), "
                "Paris, Larose Éditeurs, 1940 (Section II: Noms propres de personnes)"
            ),
            "track": "breadth",
            "language": "Ahaggar Tamahaq (Tuareg) with French glosses",
            "script": "Tfng+Latn",
            "era": "1940",
            "era_bucket": "1900_present",
            "kind": "Bilingual Ahaggar Tamahaq–French onomastic dictionary with traditional RTL Tifinagh",
            "publication_country": "FR",
            "licence": (
                "Public domain 1940 Leipzig University Library scan (Wikimedia Commons); "
                "CC BY-SA 4.0 proofread text (French Wikisource)."
            ),
            "convention": (
                "Full Section II body entries in reading order. Left-margin Tifinagh root "
                "radicals ({{ndmt}}) precede their first entry on the same line. Wikisource "
                "<noinclude> running headers and page numbers excluded. Original Tifinagh "
                "(logical Unicode order with U+2D7F consonant joiner) and Tamahaq Latin "
                "diacritics preserved verbatim; NFC normalized."
            ),
            "contamination": (
                "Not a CHURRO-DS source; see n174-foucauld-tuareg-churro-audit.json. "
                "Publicly hosted on French Wikisource (proofread text) and Wikimedia Commons "
                "(1940 Leipzig University Library scan), so undisclosed general LLM "
                "pretraining exposure is unknown. No known OCR/HTR benchmark training-set "
                "overlap found; exclude any model later found trained on French Wikisource "
                "Foucauld pages."
            ),
        },
        image_checks={"fmt": "PNG"},
    )


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cache", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--stratum", default="N174")
    args = ap.parse_args()
    rows = stage(args.cache, args.out, args.stratum)
    print(f"Staged {len(rows)} pages for {args.stratum} into {args.out}")


if __name__ == "__main__":
    main()
