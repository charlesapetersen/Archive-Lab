#!/usr/bin/env python3
"""Stage Old Norwegian legal manuscript leaves from Menota DG 8 I and Alvin IIIF."""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
from unicodedata import normalize
import xml.etree.ElementTree as ET

import extension_manifest as ext


TEI = "{http://www.tei-c.org/ns/1.0}"
ME = "{http://www.menota.org/ns/1.0}"

EDITION_URL = "https://clarino.uib.no/menota/text/menota/DG-8-MLL"
XML_EXPORT_URL = (
    "https://clarino.uib.no/korpuskel-api/rest"
    "?command=download-document&session-id=&corpus=menota&document-id=DG-8-MLL"
)
ENTITIES_URL = "https://www.menota.org/menota-entities.txt"
CATALOGUE_URL = "https://manuscripta.kb.se/ms/101029"
IIIF_MANIFEST_URL = "https://www.manuscripta.se/iiif/101029/manifest.json"

XML_JSON_SHA256 = "f2fcc9cb4162533fa6962b2fbbff340e773f87c3ea0147fc73291c712f573daa"
XML_SHA256 = "aaa3660809acc6ef332e0a2dcf664dfda840d27d9ad89636b703345f49b4af10"
ENTITIES_SHA256 = "12e56c0474517d1bd650902fbb145671b743e02f39c30958311784a8ceabbf78"
IIIF_SHA256 = "7f5e009fba3ce683b65497c6411757492b736baaf310ef23c48355fded35958c"
CATALOGUE_SHA256 = "32e5c28584d36d65c86b8ba7f11ceae66305c6a0e74e57a6a39638f08719cd35"

# OICEN-HTR small/medium model cards explicitly name folios 34r-41r inclusive (15 sides).
OICEN_EXCLUDED_FOLIOS = frozenset(
    f"{n}{side}" for n in range(34, 42) for side in ("r", "v")
) - {"41v"}

# 40 clean, complete sides (zero <am> in <me:dipl>, zero <sic>/<note>/<abbr>/<space>, <= 2 <unclear>),
# strictly excluding OICEN 34r-41r, blank 33v, 57v, and empty 58r.
FOLIOS = (
    "2v", "7r", "7v", "9v", "12r", "13v", "14v", "19v", "20v", "21r",
    "21v", "22r", "22v", "24r", "25r", "26v", "27v", "28r", "29v", "31v",
    "42r", "42v", "43r", "44r", "44v", "45r", "45v", "46r", "47r", "48r",
    "48v", "49r", "50r", "50v", "51v", "52r", "54r", "55v", "56r", "56v",
)

# Pinned per-folio Alvin IIIF (1400 px width) JPEG SHA-256 hashes.
FOLIO_SCAN_SHA256: dict[str, str] = {
    "2v": "f10b9fe5012e72b0affab04a7160feb90c172bbfd67575cc91af6012a2651ba3",
    "7r": "7329ba31605042e608508ecb2e9e21874a420c57a744d7be8f3ee31db7eeb042",
    "7v": "8f479f467cb66862ebaa9d2978da347e621e2f17d8986cc8aad54daaa2e5a806",
    "9v": "0c0d436bfd577df49cd2a57f9261adf637ca7459ca031897b01df2c882e9dd76",
    "12r": "9c871250b1232d4371bf9e8cf13b9b9e0d8ce3611d76df46d1633c9a9a37e379",
    "13v": "32f4f41ad2dc6bdd741f45539d4f00a08952304bb978341751c80f5ce685c9fd",
    "14v": "51bcc54e3c0ebcae3dbe5936a5bb1bbe3b813c8a240ef0fb91becbcda9233780",
    "19v": "e94a874766a4a2c8da96571bac7db4184a9dc27ad4d34c61bf78e0c5e46a63be",
    "20v": "591622058de11f24d26bc1ff3e09b5acf60e19cb21ad779504b4cba0f0d49412",
    "21r": "a2a198b558de6d297eb07c84af36dfbbcae7f4895f7fd0ec485048571cf18380",
    "21v": "bbcd739feaa1298f9449c994f4e1d5a367ffdc38d66a7907a0c0f5e565a7f637",
    "22r": "1dd6a2d7b5eb5b5d40eafeb5b8263b06c1045f1e0914be4a83bd41481eac4515",
    "22v": "cdf5d775bd08e6e450622d26ade1a5e6c29d0ed3f8f0780d32ce61e9aa6b605f",
    "24r": "8e8329dc34bc4ee8d2ebd987d8274d4b09008e709f8c81ab9364241ec7244231",
    "25r": "0c2a1c05deefcb963170a00bd4968711c1e88c6b5b81653ec47aa5ccdce68df1",
    "26v": "0d00c5f841e775ac6fb389b81d3bd5c715b2782e341fac3b7b3cc7df6ab8d6e9",
    "27v": "0fc6371d575c7ffab86bf049c463c91d5cdd4ceaf83a0631f5c67b198e5b738a",
    "28r": "c02c085fe87ccc4c8f7c240d4a0df14a913d7c03977403f528906c34fcdd3805",
    "29v": "60b002de6aa511072ade72b04c1686ebbaca65e805f3ea055cc487527e099572",
    "31v": "d7564363b38cae1ff439ff3913e1910b36492ac274f717f9d9b8fa4ded1d6fa1",
    "42r": "9c1b4e3e8a728be519bda59fe347e3fe1fb339e020abf044b06eb27129dfac4a",
    "42v": "8fc854423d13fffeca726e5a62e9cf996d51b31171da29ef2971f1fc2ecb4a99",
    "43r": "f114cf0f64f53313c047fa70a13f4bee1bf72826cd8cc2814cc3d7bdbd38a7aa",
    "44r": "aed7a25f1e6345bcc3bb9ca1242548dbfb0cd2ecdbd5ebdc9d47eda2775558d1",
    "44v": "1de849d60674c9dc0e1804fe25e33f2e6911a6b65f20ef26eeb728c7b29c3f9a",
    "45r": "2bc8400e64a80748388c254e112423ce4ec07880fb83d75f2eec74c567860040",
    "45v": "f1db4a76a417850f8e2bc8bf2783fb3156e6d45ffefceeb6c370a045402f2c4d",
    "46r": "9967f5a7bade8c437f2f13c78c11a3e4fb9d604eb5bfce5e0799f24881ca13ad",
    "47r": "959c9a8e355343b0e02c0a33be61d92e2f34340ddb2b131c41f9517a027b6316",
    "48r": "6669633aed87d4252d0f48fb9e17f974383a83c030b4af40dda6fbb048034dba",
    "48v": "027b5fe8aa331874cd439f3cbc500c36867fb39765a2edde1ba9290371c326d4",
    "49r": "c85cf87b36847fcfdfacf77ebd86061f3d13df684c94e5b689a5ac2b5d777a72",
    "50r": "a90b7cd34aa4531f792362f534957d776a6e7b28bc30409e721bb37fce7b6b1c",
    "50v": "7a9e1e9c65f775fb9c17ceec33d35586194fbf48e6f5070455c028314a5533ce",
    "51v": "873f863c57b98232b9da0aa312e1a635b60b1d619fc45e206d0060025d3e0a2e",
    "52r": "0a365fb801771cd9f92b59279dcbeb9dbca34880fc248c5d7971122b8bec1a85",
    "54r": "7b58655096d7844a15c67f731dbebe4120b87eb5b898a15395da7dda4157a434",
    "55v": "95ee8fc52418d13fe5afd4a6de28db4d7432c7bc378eae09a12ad98645ec3b64",
    "56r": "53458fae0f91d000836c3a66e642a9f70377d6c3ca37c9aa3c2c2a27c63769cf",
    "56v": "63150c8f1461ed473adb3ac2ed61f707303d67f1762eaac409eca564b16d706f",
}

# Deterministic mapping from MUFI PUA and medieval presentation glyphs in <me:dipl>
# to standard Unicode characters (edition header notes its diplomatic character repertoire
# has not yet been simplified).
CHAR_MAP = str.maketrans({
    # Standard medieval presentation forms -> modern Latin equivalents
    "\u017F": "s",   # long s
    "\uA75B": "r",   # r rotunda
    "\uA77C": "f",   # insular f
    "\uA77B": "F",   # capital insular F
    "\uA769": "v",   # vend
    "\uA768": "V",   # capital vend
    "\uA739": "av",  # av ligature
    "\uA783": "r",   # insular r
    "\u0280": "R",   # small capital R
    "\uA731": "s",   # small capital S
    "\u1D07": "e",   # small capital E
    "\u01B6": "z",   # z with stroke
    "\u0292": "z",   # ezh (used for Old Norse z in guðz etc.)
    "\u1E8F": "y",   # y with dot above
    "\u1E45": "n",   # n with dot above
    "\u1E41": "m",   # m with dot above
    "\u022F": "o",   # o with dot above
    "\u0142": "l",   # l with stroke
    # MUFI PUA characters used in <me:dipl>
    "\uE7D3": "\u01EB",  # ocurl -> ǫ (o with ogonek)
    "\uE7D4": "\u00F8",  # oslashcurl -> ø
    "\uE433": "\u0105",  # acurl -> ą
    "\uE553": "\u00ED",  # jacute -> í (word-final stroke i/í in Old Norwegian)
    "\uE7E7": "v",       # vinsdot -> v
    "\uF223": "m",       # mrdes -> m
    "\uF23C": "m",       # munc -> m
    "\uF11A": "M",       # Munc -> M
    "\uF217": "E",       # Euncclose -> E
    "\uF110": "H",       # Hunc -> H
    "\uEEF7": "u",       # uenl -> u
    "\uEEEF": "n",       # nenl -> n
    "\uEEE0": "a",       # aenl -> a
    "\uEEF6": "\u00FE",  # thornenl -> þ
    "\uEEE6": "e",       # eenl -> e
    "\uEEE9": "h",       # henl -> h
    "\uEEEE": "m",       # menl -> m
    "\uEEE1": "b",       # benl -> b
    "\uEEEC": "k",       # kenl -> k
    "\uEEF1": "p",       # penl -> p
    "\uEEDF": "s",       # slongenl -> s
    "\uEEE8": "g",       # genl -> g
    "\uEAF1": "\u00E6",  # aeligenl -> æ
    "\uEBAE": "ks",      # kslonglig -> ks
    "\uEF22": "R",       # rscapdot -> R
    "\uF158": "\u204A",  # etslash -> ⁊
    "\uF161": ":",       # punctelev -> :
    # Combining marks -> drop when purely medieval abbreviation/ornament
    "\u0305": "",
    "\u035B": "",
    "\u0364": "",
    "\u1DD2": "",
    "\u1DD3": "",
    "\u02BC": "",
})

ALLOWED_CONTAINERS = frozenset({
    TEI + "body", TEI + "div", TEI + "p", TEI + "w", TEI + "hi",
    TEI + "add", TEI + "unclear", TEI + "ex", ME + "dipl", ME + "punct",
})
SKIP_SUBTREES = frozenset({ME + "facs", TEI + "del"})
EMPTY_TAGS = frozenset({TEI + "lb", TEI + "cb", TEI + "gap"})
FORBIDDEN_IN_TARGET = frozenset({TEI + "sic", TEI + "note", TEI + "abbr", TEI + "space"})


def _verify_sha256(path: Path, expected: str, label: str) -> bytes:
    data = path.read_bytes()
    actual = sha256(data).hexdigest()
    if actual != expected:
        raise ValueError(f"{label} SHA-256 mismatch: expected {expected}, got {actual}")
    return data


def _parse_entities(ent_bytes: bytes) -> dict[str, str]:
    entities: dict[str, str] = {}
    for m in re.finditer(r'<!ENTITY\s+([A-Za-z0-9._-]+)\s+"([^"]*)"\s*>', ent_bytes.decode("utf-8")):
        name, val = m.group(1), m.group(2)
        val = re.sub(r"&#x([0-9A-Fa-f]+);", lambda x: chr(int(x.group(1), 16)), val)
        val = re.sub(r"&#([0-9]+);", lambda x: chr(int(x.group(1))), val)
        entities[name] = val
    return entities


def _load_tei_root(xml_json_path: Path, entities_path: Path) -> ET.Element:
    raw_json = _verify_sha256(xml_json_path, XML_JSON_SHA256, "Menota export JSON")
    ent_bytes = _verify_sha256(entities_path, ENTITIES_SHA256, "Menota entities")
    xml_text = json.loads(raw_json)["data"]
    xml_bytes = xml_text.encode("utf-8")
    if sha256(xml_bytes).hexdigest() != XML_SHA256:
        raise ValueError("Extracted DG-8-MLL TEI XML SHA-256 mismatch")

    entities = _parse_entities(ent_bytes)
    clean = re.sub(r"<!--.*?-->", "", xml_text, flags=re.S)
    clean = re.sub(r"<!DOCTYPE\s+TEI\s*\[.*?\]>", "", clean, flags=re.S)

    def repl_entity(match: re.Match[str]) -> str:
        name = match.group(1)
        if name in ("lt", "gt", "amp", "quot", "apos"):
            return match.group(0)
        if name not in entities:
            raise ValueError(f"Unknown Menota entity &{name};")
        return entities[name].replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    clean = re.sub(r"&([A-Za-z0-9._-]+);", repl_entity, clean)
    return ET.fromstring(clean)


def _normalize_text(raw: str) -> str:
    text = normalize("NFC", raw.translate(CHAR_MAP))
    pua = [f"U+{ord(ch):04X}" for ch in text if 0xE000 <= ord(ch) <= 0xF8FF]
    if pua:
        raise ValueError(f"Unmapped PUA character(s) left in ground truth: {sorted(set(pua))}")
    return " ".join(text.split())


def extract_diplomatic_pages(root: ET.Element, target_folios: tuple[str, ...]) -> dict[str, str]:
    body = root.find(f".//{TEI}body")
    if body is None:
        raise ValueError("Missing TEI body")

    target_set = set(target_folios)
    overlap = target_set & OICEN_EXCLUDED_FOLIOS
    if overlap:
        raise ValueError(f"Forbidden OICEN-HTR folio(s) requested: {sorted(overlap)}")

    seen_pbs: list[str] = []
    chunks: dict[str, list[str]] = {}
    current: str | None = None

    def append_if_target(text: str | None) -> None:
        if text and current in target_set:
            chunks[current].append(text)

    def walk(node: ET.Element, in_dipl: bool = False, in_word: bool = False) -> None:
        nonlocal current
        if node.tag in SKIP_SUBTREES:
            return
        if node.tag == TEI + "pb":
            folio = node.attrib.get("n")
            if not folio:
                raise ValueError("Encountered <pb> without n attribute")
            if folio in chunks:
                raise ValueError(f"Duplicate <pb n='{folio}'> outside skipped <me:facs>")
            current = folio
            seen_pbs.append(folio)
            chunks[folio] = []
            return
        if node.tag in EMPTY_TAGS:
            if node.tag == TEI + "lb" and in_dipl and not in_word:
                append_if_target(" ")
            return
        if node.tag in FORBIDDEN_IN_TARGET and current in target_set:
            raise ValueError(f"{current}: excluded tag {node.tag} present in selected folio")
        if node.tag == TEI + "am" and in_dipl and current in target_set:
            raise ValueError(f"{current}: unexpected <am> inside <me:dipl>")
        if node.tag not in ALLOWED_CONTAINERS:
            if current in target_set and in_dipl:
                raise ValueError(f"{current}: unexpected tag {node.tag} inside <me:dipl>")
            # Outside target folios, still traverse to find <pb> markers.
            for child in node:
                walk(child, in_dipl=in_dipl, in_word=in_word)
            return

        now_word = in_word or (node.tag == TEI + "w")
        now_dipl = in_dipl or (node.tag in (ME + "dipl", ME + "punct"))
        if now_dipl:
            append_if_target(node.text)
        for child in node:
            walk(child, in_dipl=now_dipl, in_word=now_word)
            if now_dipl:
                append_if_target(child.tail)
        if node.tag == TEI + "w":
            append_if_target(" ")
        elif node.tag == TEI + "p":
            append_if_target(" ")
        elif node.tag == ME + "punct":
            append_if_target(" ")

    walk(body)

    missing = [f for f in target_folios if f not in chunks]
    if missing:
        raise ValueError(f"Missing target folio(s) in XML: {missing}")

    result: dict[str, str] = {}
    for folio in target_folios:
        text = _normalize_text("".join(chunks[folio]))
        if len(text) < 1200:
            raise ValueError(f"{folio}: unexpectedly short diplomatic text ({len(text)} chars)")
        result[folio] = text
    return result


def stage(
    xml_json: Path,
    entities: Path,
    iiif_manifest: Path,
    catalogue: Path,
    scans_dir: Path,
    output: Path,
    stratum: str,
) -> list[dict]:
    _verify_sha256(catalogue, CATALOGUE_SHA256, "Manuscripta catalogue XML")
    iiif_raw = _verify_sha256(iiif_manifest, IIIF_SHA256, "Manuscripta IIIF manifest")
    iiif = json.loads(iiif_raw)
    iiif_urls: dict[str, str] = {}
    for canvas in iiif["sequences"][0]["canvases"]:
        label = canvas["label"].replace("f. ", "").strip()
        service = canvas["images"][0]["resource"]["service"]["@id"]
        if label in iiif_urls:
            raise ValueError(f"Duplicate IIIF canvas label: {label}")
        iiif_urls[label] = f"{service}/full/1400,/0/default.jpg"

    root = _load_tei_root(xml_json, entities)
    texts = extract_diplomatic_pages(root, FOLIOS)

    pages: list[ext.StagedPage] = []
    for folio in FOLIOS:
        if folio not in iiif_urls:
            raise ValueError(f"{folio}: missing IIIF canvas URL")
        scan_path = scans_dir / f"folio-{folio}.jpg"
        if not scan_path.exists():
            raise FileNotFoundError(f"Missing scan JPEG: {scan_path}")
        scan_bytes = _verify_sha256(scan_path, FOLIO_SCAN_SHA256[folio], f"Scan folio-{folio}.jpg")
        pages.append(
            ext.StagedPage(
                f"folio-{folio}",
                scan_bytes,
                texts[folio],
                {
                    "source_page": folio,
                    "reference_url": EDITION_URL,
                    "image_url": iiif_urls[folio],
                },
            )
        )

    return ext.stage_stratum(
        output,
        pages,
        fields={
            "stratum": stratum,
            "source": "menota-dg8-i",
            "collection": "Uppsala University Library, DG 8 I — Landslǫg Magnúss Hákonarsonar ok Farmannalǫg (part 1)",
            "item_url": EDITION_URL,
            "source_snapshot_sha256": XML_SHA256,
            "iiif_manifest_sha256": IIIF_SHA256,
            "catalogue_xml_sha256": CATALOGUE_SHA256,
            "entities_sha256": ENTITIES_SHA256,
            "track": "breadth",
            "language": "Old Norwegian",
            "script": "Latn",
            "era": "1300–1350",
            "document_date": "1300–1350",
            "document_type": "legal manuscript",
            "kind": "Medieval parchment legal codex handwriting",
            "publication_city": "Norway",
            "publication_country": "Norway",
            "licence": "Scans: Public Domain Mark 1.0 (Uppsala University Library via Alvin/Manuscripta). Edition XML: CC BY-SA 4.0 (Anna C. Horn, Karl G. Johansson, Odd Einar Haugen / Menota v0.9.5, 2017-02-26). Evaluation only.",
            "licence_permits_images": False,
            "convention": (
                "Menota DG 8 I v0.9.5 diplomatic layer (<me:dipl>), proofread by Anna C. Horn and "
                "Oliver Blomqvist (University of Oslo). Expands <ex> abbreviations, retains <add> and "
                "<unclear>, omits scribal deletions (<del>), and simplifies MUFI PUA and medieval "
                "presentation glyphs (long s, r rotunda, insular f, vend, enlarged initials, ocurl->ǫ, "
                "jacute->í, punctelev->:) to standard Unicode NFC with collapsed whitespace. "
                "Excludes OICEN-HTR folios 34r–41r, blank 33v, 57v, and 58r."
            ),
            "contamination": (
                "Public scholarly edition (Menota Ms. 21) and Public Domain scans (Alvin/Manuscripta). "
                "OICEN-HTR small (Zenodo 23031146) and medium (Zenodo 23217017) model cards explicitly "
                "name folios 34r–41r; those 15 sides are excluded and OICEN-HTR releases are excluded "
                "unless their full training inventory is verified disjoint. Exclude MEDUSA 0.2 variants "
                "(silver synthetic data cites Menota). Hold MEDUSA 0.1 pending Bifrost (Zenodo 15366896) "
                "witness inventory check. Menotec treebank is a potential text exposure route. "
                "Opaque model pretraining exposure is unknown."
            ),
        },
        image_checks={"min_side": 1000, "portrait": True},
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("xml_json", type=Path)
    parser.add_argument("entities", type=Path)
    parser.add_argument("iiif_manifest", type=Path)
    parser.add_argument("catalogue", type=Path)
    parser.add_argument("scans_dir", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("stratum")
    args = parser.parse_args()
    stage(
        args.xml_json,
        args.entities,
        args.iiif_manifest,
        args.catalogue,
        args.scans_dir,
        args.output,
        args.stratum,
    )


if __name__ == "__main__":
    main()
