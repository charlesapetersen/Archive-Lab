#!/usr/bin/env python3
"""Stage Icelandic minutes from the pinned University of Iceland edition."""
from __future__ import annotations

import argparse
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
from urllib.parse import parse_qs, unquote, urljoin, urlsplit

from bs4 import BeautifulSoup

import extension_manifest as ext


HOST = 'https://sigurdurmalari.hi.is/'
INDEX = HOST + 'wiki/index.php?title=Flokkur:7'
FOLIO_LINK = 'a[href*="Lbs04-0486/page#"]'
SOURCE_SHA256 = '7df1d9fb160c6908f57de2b09d9d462cea729f406f2c08902f8cac69dccf842a'
# Keep the publisher's unambiguous folios. Exclusions are recorded in the slice note.
FOLIOS = (
    '0012v', '0013r', '0013v', '0014r', '0014v', '0015r', '0015v', '0017r',
    '0018r', '0018v', '0019v', '0021v', '0024v', '0025r', '0026r',
    '0028r', '0028v', '0029r', '0029v', '0030r', '0031r', '0032r', '0032v',
    '0033r', '0033v', '0034r', '0034v', '0035r', '0035v', '0036r', '0036v',
    '0037r', '0037v', '0038r',
)


def source_files(edition: Path, scans: Path) -> list[Path]:
    meetings = sorted(edition.glob('meeting-*.html'))
    images = sorted(scans.glob('folio-*.jpg'))
    contents = ''.join(
        f'{sha256(path.read_bytes()).hexdigest()}  {path.name}\n'
        for path in images + meetings
    )
    if sha256(contents.encode()).hexdigest() != SOURCE_SHA256:
        raise ValueError('Evening Society publisher files differ from the pinned snapshot')
    return meetings


def extract(meetings: list[Path]) -> tuple[dict, dict]:
    paragraphs = defaultdict(list)
    provenance = defaultdict(list)
    for path in meetings:
        soup = BeautifulSoup(path.read_bytes(), 'html.parser')
        article = soup.select_one('#mw-content-text .mw-parser-output')
        footer = soup.select_one('a[href*="oldid="]')
        if article is None or footer is None:
            raise ValueError(f'{path.name}: missing article or revision')
        revision = urljoin(HOST, footer['href'])
        parts = urlsplit(revision)
        if parts.netloc != urlsplit(HOST).netloc or not parse_qs(parts.query).get('oldid'):
            raise ValueError(f'{path.name}: invalid publisher revision')
        in_text = False
        folio = None
        pending_figure = None
        for element in article.find_all(recursive=False):
            if element.name == 'h2':
                if in_text:
                    break
                headline = element.select_one('.mw-headline')
                in_text = headline is not None and headline['id'].rstrip(':') == 'Texti'
            if not in_text:
                continue
            marker = element.select_one(FOLIO_LINK)
            if element.name == 'figure':
                folio = None
                pending_figure = None
                if marker is not None:
                    figure_folio = urlsplit(marker['href']).fragment
                    original = None
                    if element.img and element.img.get('srcset'):
                        original = urljoin(HOST, element.img['srcset'].split()[0])
                    pending_figure = (figure_folio, original)
                continue
            if element.name == 'hr':
                folio = None
                continue
            if element.name in ('p', 'h3') and marker is not None:
                folio = urlsplit(marker['href']).fragment
                if folio in FOLIOS:
                    if pending_figure is None or pending_figure[0] != folio:
                        raise ValueError(f'{path.name}: figure and transcript anchors disagree for {folio}')
                    provenance[folio].append((revision, pending_figure[1]))
                pending_figure = None
                continue
            if folio not in FOLIOS:
                continue
            if element.name != 'p':
                raise ValueError(f'{path.name}: unsupported block markup <{element.name}> in {folio}')
            for note in element.select('sup.reference'):
                note.decompose()
            for line_break in element.find_all('br'):
                line_break.replace_with(' ')
            if any(node.name not in ('a', 'del', 'sup') for node in element.find_all(True)):
                raise ValueError(f'{path.name}: unsupported inline markup')
            line = ' '.join(element.get_text().split())
            if line:
                paragraphs[folio].append(line)
        if not in_text:
            raise ValueError(f'{path.name}: no transcript section')
    return paragraphs, provenance


def stage(edition: Path, scans: Path, output: Path, stratum: str) -> list[dict]:
    paragraphs, provenance = extract(source_files(edition, scans))
    pages = []
    for folio in FOLIOS:
        links = provenance[folio]
        revisions = [revision for revision, _ in links]
        images = {image for _, image in links}
        if None in images or len(revisions) != len(set(revisions)) or len(images) != 1:
            raise ValueError(f'{folio}: ambiguous revision blocks or scan URLs')
        (url,) = images
        image_name = Path(unquote(urlsplit(url).path)).name
        prefix = f'Lbs_486_4to,_{folio}_-_'
        sequence = image_name.removeprefix(prefix).removesuffix('.jpg')
        if not (url.startswith(HOST) and image_name.startswith(prefix)
                and image_name.endswith('.jpg') and sequence.isdecimal()):
            raise ValueError(f'{folio}: scan URL does not identify the expected witness and side')
        text = ' '.join(paragraphs[folio])
        if len(text) < 450:
            raise ValueError(f'{folio}: too little of the publisher transcript')
        pages.append(ext.StagedPage(f'folio-{folio}', (scans / f'folio-{folio}.jpg').read_bytes(), text, {
            'source_page': folio,
            'reference_url': revisions[0],
            'reference_urls': revisions,
            'image_url': url,
        }))
    return ext.stage_stratum(output, pages, fields={
        'stratum': stratum,
        'source': 'is-evening-society',
        'collection': 'Lbs 486 4to – Reykjavík Evening Society meeting minutes',
        'item_url': INDEX,
        'source_snapshot_sha256': SOURCE_SHA256,
        'track': 'breadth',
        'language': 'Icelandic',
        'script': 'Latn',
        'era': '1861–1862',
        'document_date': '1861–1862',
        'document_type': 'meeting minutes',
        'kind': 'Handwritten civic society proceedings',
        'publication_city': 'Reykjavík',
        'publication_country': 'Iceland',
        'licence': 'Historical manuscript in the public domain. Project edition is open access; image and transcription reuse terms undocumented. Evaluation only.',
        'licence_permits_images': False,
        'convention': 'Published Icelandic text in meeting order split by the edition folio labels, including struck-out manuscript words where retained by the edition. Omit web footnote markers; collapse whitespace and apply NFC.',
        'contamination': 'Public scholarly edition. Opaque pretraining exposure is unknown. Exclude Transkribus 19th Century Icelandic model 51788 unless its training inventory establishes separation, and any model known to have trained on this witness.',
    }, image_checks={'min_side': 500, 'portrait': True})


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('edition', type=Path)
    parser.add_argument('scans', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('stratum')
    args = parser.parse_args()
    stage(args.edition, args.scans, args.output, args.stratum)


if __name__ == '__main__':
    main()
