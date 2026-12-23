#!/usr/bin/env python3
"""Stage CAREXIL-FR (Spanish refugee letters, France 1939-1940) page and edition pairs."""

import argparse
import html
from hashlib import sha256
from pathlib import Path
import re
import unicodedata
import xml.etree.ElementTree as ET

import extension_manifest as ext

PAGE_URL = "https://carexil.huma-num.fr/index.php?action=file&id={}.xml"
COLLECTION = "Université Paris 8 · CAREXIL-FR"
MIN_CHARS = 300
INELIGIBLE = ("del", "gap", "supplied", "unclear")


def title_of(data):
    match = re.search(r"<h1>(.*?)</h1>", data.decode("utf-8"), re.S)
    return " ".join(html.unescape(match.group(1)).split()).removesuffix(" Edición electrónica")


def _body(data):
    match = re.search(r"<div id=mtxt>(.*?)</div>\s*<script", data.decode("utf-8"), re.S)
    return ET.fromstring(match.group(1))


def first_facsimile(data):
    return _body(data).find(".//pb").get("facs")


def _token(element):
    """Written form of one token: its own text, without the dtok analysis children."""
    parts = [element.text or ""]
    for child in element:
        if child.tag == "pb":
            raise ValueError("page break inside a word")
        if child.tag == "lb":
            # A word split at a line end is joined and loses its break hyphen.
            parts = ["".join(parts).rstrip().rstrip("-=")]
            parts.append((child.tail or "").lstrip())
            continue
        if child.tag == "dtok":
            continue
        parts.append(_token(child))
        parts.append(child.tail or "")
    return "".join(parts).strip()


def page_text(data, facs):
    parts, current, bad, found, ids = [], None, set(), 0, []

    def walk(element):
        nonlocal current, found
        if element.tag == "pb":
            current = element.get("facs")
            found += current == facs
            return
        if element.tag == "note":
            return
        here = current == facs
        if element.tag == "tok":
            if here:
                bad.update(c.tag for c in element.iter() if c.tag in INELIGIBLE)
                ids.append(element.get("id"))
                parts.append(_token(element))
            return
        if here:
            if element.tag in INELIGIBLE:
                bad.add(element.tag)
            if element.tag == "lb":
                parts.append(" ")
            if element.text:
                parts.append(element.text)
        for child in element:
            walk(child)
            if current == facs and child.tail:
                parts.append(child.tail)

    walk(_body(data))
    if len(ids) != len(set(ids)):
        bad.add("repeated-token-id")
    if found != 1 or bad:
        raise ValueError(f"{facs}: ineligible edition page (breaks={found}, marks={sorted(bad)})")
    text = unicodedata.normalize("NFC", " ".join("".join(parts).split()))
    if len(text) < MIN_CHARS or "En preparación" in text:
        raise ValueError(f"{facs}: transcription is missing or too short")
    return text


# Page ID, saved edition page SHA-256, facsimile SHA-256. The first facsimile of one letter per
# writer, sampled in the order of SHA-256("<ID>.xml"). Eligibility was judged by eye, never by a
# tested reader. Left out: a facsimile the server did not return or under 600 px, transcriptions that repeat a
# token ID, and a second copy of a near-identical letter.
DRAW = (
    ("CAREXIL_2051182",
     "a8fca05af8e43db69c7791568dc38e2cc8d4db0766fc7d3e86b0c395fc4c6273",
     "6323f5bdcc3ad3e41381bd60eba4e9558bf669513a29b8e361c8a2aefbc3398c"),
    ("CAREXIL_2051303",
     "438827eddacf950e97ac0884988da07e66873213db9adf9e8a8e78975d84734a",
     "b6f1051076fd2cf04ad025072d8b8ae9e9875d1cadb50a53f065ef1fb830aa69"),
    ("CAREXIL_2051305",
     "540f83ebc1ba31af33c81564de076b424d844249b74bdbedc8d0eca8027da7da",
     "770cee7405592b70d626fe141ea088ca8894a0aebead7cf42bd24ce521638bb8"),
    ("CAREXIL_3107034r",
     "f5d6669a2c10937472ffeac0ba480efea3a9f973a4076a1b5e8145b01ea6a8a2",
     "c7874846f8526dead684ceb3e10897c90e204c2bab326e331e553a0b9fe9072b"),
    ("CAREXIL_4138020r",
     "43e420afeaf085742d7ba95ea979e36168ef8bfcde401a60b183563d06f482d3",
     "538b4435b2b04f0ba56f6b2aee8f279cd5bc9d7aca9e7a28c8753293cbc3ed2a"),
    ("CAREXIL_4142026r",
     "bd5958a44f20ee66dd368839f3c665b89d7f765db2868d67fbee63c6bb0b36ef",
     "f4059af70d6e1a8f110b1a117172b6135e2f44d6853a8369c036fd27274f74f8"),
    ("CAREXIL_4144083r",
     "cdf54ea824606904e77274b23aea560c0c9e23c166e0a44f63d350d8595fe179",
     "d1360c0bf904ba7efc0f19ef5180f85ca7e0f6cbf81b7ae84426e613088d87a0"),
    ("CAREXIL_5177010",
     "e25a3f7cabaaa6692edc1ad546f266288effdcf06d4c10886c4b93585ade41c1",
     "20702785b3b8d0631f253a50bc10048dde4a578b64a3eab3c8f907a7cd7cacd2"),
    ("CAREXIL_5177059",
     "22c78026c0ca97d298511ef78b6fb1f616e2ff5d555103595cf1530c376d8ceb",
     "3499e5935b36474a6d06f3d5826f79eea96d9913d03c7f400c9c665d026447dc"),
    ("CAREXIL_5190052",
     "a9dfa3d6aec0d9172441df5fcd073a9db17bd22d09875eb898c540f8b8f7101d",
     "99e345cdff0d67cd504b344100517c17f2042e5b6901fd7648b8cc6dd49ead28"),
    ("CAREXIL_5197019",
     "0b406ad7c62ac679770e8c2db14c5758df4bb8e5c4218df9a125f691f91fa779",
     "dcaacd123410e96156a23193574f82ada7684346751d996a6fd91579d07f2bb3"),
    ("CAREXIL_5205004r",
     "630a0980d8f754fda3aa5d045be9be9bcb5c8f050e7e52abe24af0038a90c55d",
     "10683a3a3eb62418148be89e31969214c7d57740042c4081324b21fc31854036"),
    ("CAREXIL_5206072r",
     "8d16fc5c9b472141afec73aac3b3af1ff26641e4f236ef20b725b1fd092f6698",
     "a5b510af8f0d757d302464c04cb550469dbc2d344a051eaa67ea356b6d76b48c"),
    ("CAREXIL_5206083r",
     "014d23f3f173696dffe3f29da11c2eb14b29de17c7600ba5838c6e002b64b9bc",
     "79ac5463c3ec1eb1fe76f1722de59e7f820332cadcc8488a5faaae789b786104"),
    ("CAREXIL_5206097",
     "47ee73291dd4978a5681ba5563ab9b99f7e7dc64bd4b945ec9bdda4c16fa3466",
     "b4e6c460de3a341956a45dc358bec4689dd21074593863a93cf72b7fdefbd423"),
    ("CAREXIL_5206126",
     "fa921821127c00935ba947d59a5d7a6dbb991407ebd093a5a989f3ee44379dd4",
     "6fc2d7ddab2b85b2cea51404194b7b106cc8a1db0b3dc92dd9aeb605f4f24061"),
    ("CAREXIL_6213006r",
     "c73f4300914a0c1adc67adf36e7ea5a26e8db26224694af597d202bc7cc66eb7",
     "24a61634d526068b3c5e582dfcb6cbcdac8f27e3c362afa207cce5dbadaca4ea"),
    ("CAREXIL_7250247",
     "4c8c764b9a06cd02e95f19fe25949a7373e347f420492e1ba060db82b4dbe05f",
     "148ad18d8c9a74dc892126e05ef85d3e12790e0d9745b91780086b34c25475ae"),
    ("CAREXIL_7252013",
     "1e378861a2a3070f1ba6744cb41614d086ebbd12bfa3ecd4d8b826d82ea3ddca",
     "822c876fef65632105046c9e4edd67253732b1ff7389b347471e7205820957e1"),
    ("CAREXIL_7261022r",
     "7deef0f6f155fb5fe8f1e1f6a49e01b6ee1f1a94735e568b2d475da545553f7a",
     "94f8920a00744a2d26978f060658d573df9e74d10079e9c3b135c67b87ffa540"),
    ("CAREXIL_7261038r",
     "3350951a8bb69ee39a04515c9536fb785e48dc66ca8519eb1149bdd3a710e95b",
     "69ed290906c16971d257d81782cb533e72c98a82f1d4fb86ac55c029507610c6"),
    ("CAREXIL_7261051r",
     "5f03436a9c7626787aad2924f3778322cac10b85a631b67b7197fac030948b0c",
     "9fd5811d467ce54269bdd19fb30ee7f1de75ed1bd1db4111b2c71c40e755e007"),
    ("CAREXIL_7261053",
     "ef42f73d57dd197a7e73940e210d861ed85e88c76863a7c526ba3e6e20839daa",
     "bcb43d7ede3619a224482de42659baf1d6a8241548f0d43e91ef7df0cb9dbd0f"),
    ("CAREXIL_7261055",
     "a915ed3d4125e96b53a1d1c2cc8e1b3c1265baafe97f96ed1b9fdfabcd5ed6ee",
     "aff1aa1dd0317cbfe745cbd231956c325432d1c2f89e92b85e921654998c7d7a"),
    ("CAREXIL_7261131r",
     "5475970d298855e1edb2ff509138ddc75b5f0527ac9ff5897292271078728a06",
     "54f4de2f0a9796eecfd043b2ce87bf2b689349916573dc777716d738b145e0c5"),
    ("CAREXIL_8270011",
     "09463d8cd2d846a260dd78d858391e21272744f3d3993611b3a9dd9f2dd70410",
     "33127c7561bae1dc830b3c08bd0a6789cff69d64426cd15a088e61614f8c7f06"),
    ("CAREXIL_8276005",
     "37bcb4576ea488013de1a7df5c96648c79196dec904a0a43de6b4340424987f7",
     "d6fa63417f54f3d0961d2a11ce60263dfbd303f779dfa1e770bf8f20533e2b0a"),
)
CONVENTION = (
    "One photographed manuscript page per item (the letter's first facsimile). The edition's "
    "paleographic transcription layer: original spelling, accents and capitalisation as "
    "written, including dates, signatures, addresses, archive folio numbers and the French or "
    "Spanish notes added by the recipients where the edition transcribes them, in the edition's "
    "order. Editorial notes are dropped, manuscript lines are flattened to single spaces and "
    "words split at a line end are joined. NFC."
)


def pinned(path, digest):
    data = path.read_bytes()
    if sha256(data).hexdigest() != digest:
        raise ValueError(f"{path.name}: source bytes differ from the pinned draw")
    return data


def page_pairs(source_dir):
    for doc, source_digest, image_digest in DRAW:
        source = pinned(source_dir / f"{doc}.html", source_digest)
        image = pinned(source_dir / f"{doc}.jpg", image_digest)
        facs = f"{doc}.jpg"
        # The file ID drops the recto suffix that the facsimile name carries.
        url = PAGE_URL.format(doc.removesuffix("r"))
        yield ext.StagedPage(
            doc.lower().replace("_", "-"), image, page_text(source, facs), {
                # Per letter, so the statistics sidecar clusters pages by writer.
                "collection": f"{COLLECTION} · {doc}",
                "item_url": url,
                "reference_url": url,
                "reference_page_id": f"{doc}:{facs}",
                "facsimile_id": facs,
                "facsimile_sha256": image_digest,
                "reference_source_sha256": source_digest,
            })


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_dir", type=Path)
    parser.add_argument("--stage", required=True, type=Path)
    parser.add_argument("--stratum", required=True)
    args = parser.parse_args()
    ext.stage_stratum(args.stage, page_pairs(args.source_dir), fields={
        "stratum": args.stratum,
        "source": "paris8-carexil-fr",
        "work_id": "paris8-carexil-fr",
        "edition_id": "paris8-carexil-fr-lopez-izquierdo-teitok",
        "collection": COLLECTION,
        "edition_url": "https://carexil.huma-num.fr",
        "language": "Spanish",
        "script": "Latn",
        "era": "1939–1940",
        "acquisition_medium": "direct_scan",
        "modality": "handwriting",
        "kind": "Letters by Spanish republican refugees in France",
        "licence": "No licence stated by the edition; originals in the Archives nationales "
                   "(France), CAEERF papers. Private evaluation only; page and reference "
                   "bytes are not published.",
        "convention": CONVENTION,
        "contamination": "Public online corpus, so overlap with general training is possible. "
                         "Exclude readers with confirmed training on CAREXIL-FR.",
        "gt_origin": "external-human-verified",
        "track": "depth",
    }, image_checks={"fmt": None, "min_side": 600})


if __name__ == "__main__":
    main()
