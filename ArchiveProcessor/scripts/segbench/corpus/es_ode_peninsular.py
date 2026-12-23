#!/usr/bin/env python3
"""Stage ODE (Oralia Diacrónica del Español) peninsular manuscript page and edition pairs."""

import argparse
from hashlib import sha256
from pathlib import Path
import xml.etree.ElementTree as ET

import extension_manifest as ext

XML_URL = ("https://corpora.ugr.es/ode/index.php?action=getxml&type=tt"
           "&cid=ode/corpus/publicable/{}.xml")
COLLECTION = "Universidad de Granada · Oralia Diacrónica del Español (ODE)"

# Document ID, facsimile file, TEITOK XML SHA-256, image SHA-256.
# Eligibility was judged by eye, never by a tested reader. Left out: pages with a printed
# stamped-paper heading, lines or amount columns the edition omits, large facing-page
# text, a sideways image, or an image the server did not return.
DRAW = (
    ("AL1764D2562", "AL_0634.JPG",
     "66ae4955780ec372b7d5ca592a735fc143b7beeddf8a474bcecc3083163891c8",
     "3701445b41d844ae024898918c8b4928373cab0b9c2b2c1fb19cc68ac166dc83"),
    ("AL1764I2560", "AL_0623.JPG",
     "61a957bf35f11b5f561d650fb6e08fd5da94bda495f0611a43c326feea52fb18",
     "c930226952a1edc6e34ed181e4a9b9e764b617a369ebdd77118e41793b361344"),
    ("AL1827D9099", "IMG_4962.JPG",
     "98cd62b868edf6ccae9ce2d93264b1ac09aaa1ae16856f4cfec7384fca2e8ca3",
     "ab0cc48d698dfe25eec4c8b4c019c4d6c424f9b7828c6222fd422ab5f6842d11"),
    ("AR1800C4077", "ARCHV_PCR_0124_0001_0015.jpg",
     "1e1d871de021f65b3e1b7d1bb3a00e396185871f655d071141ac2df7ef92bce2",
     "4d1ede5c142b3bd8715e45159a8c106de8f489f1097bed0d6d53135460cb7e91"),
    ("CA1733I0309", "CAPR_004.jpg",
     "6293159855f4fd3395773b2a2eec7d31abf23ffa47cdd584314493b6565bd277",
     "03f9f0fa177751bd2d9e040ff5eeae169426afca520d2703ef8570bd60f35b3c"),
    ("CB1720C4017", "ARCHV_PCR_0318_0004_0002.jpg",
     "d33062652241c55a18ef7de6f95f793d6f7b3dd86dfadb8184419c5cd3907cdf",
     "a99889535a97500b815db71abd3e4eeab9afe00f03a2171ad1b48403e692d69c"),
    ("LR1727C4021", "ARCHV_PCR_0319_0008_0010.jpg",
     "8e4dc85d45c0d9836fc302515794ba8d1d02a472c4b084f770111507590ab238",
     "73bf40d6bb5233321954d470f270af2c35d01e756330dddcd5982991e9941149"),
    ("MA1783D9057", "IMG_4794.JPG",
     "d255a7f9ca1f2ad373ce9598cb2f4f0cab2760ba0d63944e5d2415a9ccbe0f1b",
     "4ac137709d7a06d7aae6aedbdf769e27f395ac9a34ed59db3bc2259444b4ed52"),
    ("MA1800D9095", "IMG_4826.JPG",
     "4a53acd6ce26869aa62a1fd0d48f346973ff9c2e257c7fae366a8d7a7ba594a6",
     "f9b63d378b87617fa900495c0f083de3e6387559de7330cfdb86225fc6e5a478"),
    ("MA1800D9095", "IMG_4828.JPG",
     "4a53acd6ce26869aa62a1fd0d48f346973ff9c2e257c7fae366a8d7a7ba594a6",
     "1adaeecd0721f44f682a5514c02098eec63a006f29ed38004dfd8dbff2d63ca9"),
    ("MD1751I0129", "MD_MUN0186.JPG",
     "df828685e590bcb3859dd4f0f50cb23be3921f6ab4403fc0952de37bfdc237cb",
     "9df35c4a7fcc08266995661692bd9f2af01bacc7c1a27803393f6a7f58ba6c93"),
    ("MU1790I2636", "MU_04455.JPG",
     "610507950f4200f2d6f99df4134df285a948d59d829498ee85840e01f7e4d0c3",
     "484e6952c2924c6dd497945a511dcfa2d8feb15fa5e8864dca3142939edceacb"),
    ("MU1792I2637", "MU_04469.JPG",
     "184fab4e5c8f3aead2b532ef48504f9c83f4ac2a54708c98e1a966a414f70f96",
     "00eb8094cd40884b7a98e9241d0f54688bad9b10c15bb5163dbcf6806f1fbccb"),
    ("MU1792I2637", "MU_04473.JPG",
     "184fab4e5c8f3aead2b532ef48504f9c83f4ac2a54708c98e1a966a414f70f96",
     "c934c3a2de56bf20b73433a3443f65448be0286fe41f3f9941896f8588c760cc"),
    ("PA1814C4005", "ARCHV_PCR_0402_0001_0011.jpg",
     "36ff68106f2040082ac9c2fa6f140624612de20983277a965d7fd087d8ca2274",
     "f66af71579712dd4368f23d0403e392ff9a70935647b3faa9605cb750b84a5d4"),
    ("SO1797C4055", "ARCHV_PCR_0042_0003_0006.jpg",
     "6876dc8b5081b2d1698908be71170f6a77d48268416b892d184a223798ba4b46",
     "97df18d14d506dee6806d6eacd5ecf31d1bbadda90e5565cde525f56f520d0a6"),
    ("SO1797C4055", "ARCHV_PCR_0042_0003_0009.jpg",
     "6876dc8b5081b2d1698908be71170f6a77d48268416b892d184a223798ba4b46",
     "3680024262ab82e3d7b55ff3a307f33afc82c649184969f14b42131842f88e4b"),
    ("VA1809C4060", "ARCHV_PCR_0016_0003_0009.jpg",
     "e8f0c7204fd465e0ecde7cb4f2e24d855c8ce97b6ce2f91fd52be04a11db0860",
     "7afd19d7ceac6c3a6ac7e12e18dc0b4d3beb1870dc57d459c0b1b499de9a6bb5"),
    ("VA1815C4008", "ARCHV_PCR_1422_0001_0005.jpg",
     "1cfc3ef5a9d669bfbbeac29a737a06169d1f76985aae720ecc436230b1eda06f",
     "da9b0532869de49b5e58767124ee705bcb0b59142a4132840ef30a57d8b463d2"),
    ("ZA1756C4009", "ARCHV_MO_1567_0006_0014.jpg",
     "b4cf343a7274662df26a01e0a322a6237b1b767a30b2373f2c75e6e1fe3d1f85",
     "da1f455980c75765a12db33f3767f7ebed32155af89f880fb28eab79871ff37e"),
)
CONVENTION = (
    "One photographed manuscript page per item, split at the edition's page breaks. The "
    "edition's diplomatic transcription layer (CHARTA criteria): original spelling, "
    "abbreviations as the edition writes them, editorial punctuation, accents and "
    "capitalisation. Editorial notes are dropped, manuscript lines are flattened to "
    "single spaces and words split at a line end are joined. Signatures and flourishes "
    "are included only where the edition transcribes them. NFC."
)


def page_text(xml_bytes, facs):
    root = ET.fromstring(xml_bytes)
    parts, current, bad, first_line, found = [], None, set(), [], 0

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
            breaks = list(element.iter("pb"))
            if breaks:
                if here or any(b.get("facs") == facs for b in breaks):
                    raise ValueError(f"{facs}: page break inside a word")
                for b in breaks:
                    walk(b)
                return
            if here:
                bad.update(c.tag for c in element.iter() if c.tag in ("del", "supplied", "gap"))
                parts.append(element.get("form") or "".join(element.itertext()))
            return
        if here:
            if element.tag in ("gap", "del", "supplied"):
                bad.add(element.tag)
            if element.tag == "lb":
                first_line.append(element.get("n"))
                parts.append(" ")
            if element.text:
                parts.append(element.text)
        for child in element:
            walk(child)
            if current == facs and child.tail:
                parts.append(child.tail)

    walk(root.find(".//text"))
    if found != 1 or bad or (first_line and first_line[0] not in (None, "1")):
        raise ValueError(f"{facs}: ineligible edition page (breaks={found}, marks={sorted(bad)})")
    text = " ".join("".join(parts).split())
    if len(text) < 600:
        raise ValueError(f"{facs}: transcription is implausibly short")
    return text


def pinned(path, digest):
    data = path.read_bytes()
    if sha256(data).hexdigest() != digest:
        raise ValueError(f"{path.name}: source bytes differ from the pinned draw")
    return data


def page_pairs(source_dir):
    for doc, facs, xml_digest, image_digest in DRAW:
        xml = pinned(source_dir / f"{doc}.xml", xml_digest)
        image = pinned(source_dir / f"{doc}__{facs}", image_digest)
        yield ext.StagedPage(
            f"ode-{doc}-{Path(facs).stem}", image, page_text(xml, facs), {
                # Per document, so the statistics sidecar clusters pages by document.
                "collection": f"{COLLECTION} · {doc}",
                "item_url": XML_URL.format(doc),
                "reference_url": XML_URL.format(doc),
                "reference_page_id": f"{doc}:{facs}",
                "facsimile_id": facs,
                "facsimile_sha256": image_digest,
                "reference_source_sha256": xml_digest,
            })


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_dir", type=Path)
    parser.add_argument("--stage", required=True, type=Path)
    parser.add_argument("--stratum", required=True)
    args = parser.parse_args()
    ext.stage_stratum(args.stage, page_pairs(args.source_dir), fields={
        "stratum": args.stratum,
        "source": "ugr-ode-peninsular",
        "work_id": "ugr-ode-oralia-diacronica",
        "edition_id": "ugr-ode-calderon-campos-garcia-godoy-teitok",
        "collection": COLLECTION,
        "edition_url": "https://corpora.ugr.es/ode",
        "language": "Spanish",
        "script": "Latn",
        "era": "1720–1895",
        "acquisition_medium": "direct_scan",
        "modality": "handwriting",
        "kind": "Peninsular depositions, surgeons' certificates and household inventories",
        "licence": "Edition text CC BY-NC-SA. The edition states image use needs the holding "
                   "archive's permission. Private evaluation only; page and reference bytes "
                   "are not published.",
        "convention": CONVENTION,
        "contamination": "Public online corpus, so overlap with general training is possible. "
                         "Exclude readers with confirmed training on ODE or CORDEREGRA "
                         "documents.",
        "gt_origin": "external-human-verified",
        "track": "depth",
    # Some camera files are MPO-flavoured JPEG; the pinned publisher bytes are kept unchanged.
    }, image_checks={"fmt": None, "min_side": 600})


if __name__ == "__main__":
    main()
