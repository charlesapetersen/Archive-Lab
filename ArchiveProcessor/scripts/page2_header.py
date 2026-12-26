"""Page 2's provenance header, read from disk (SPEC/tag-format.md §"Page-2 header").

Since W52.pdf-drop-burned-in-header the header is in the PDF's XMP (`archivesuite:pageHeaders`, one entry for each
page; `pageRoles` beside it says which is the text page) and page 2 is the reading alone. Older files, and files whose list does not fit their pages, have it inline at
the top of page 2. Standard library only.
"""
import re
import xml.etree.ElementTree as ET

SENTINEL = 'Extracted text.'
NS = {'rdf': 'http://www.w3.org/1999/02/22-rdf-syntax-ns#',
      'as': 'https://github.com/charlesapetersen/Archive-Suite/ns/pdf/1.0/'}
PROVENANCE = re.compile(r'^.+ · .+ · \d{1,2} (January|February|March|April|May|June|July|August|September|October|'
                        r'November|December) \d{4}$')
FIELD = re.compile(r'^(Classification|Kind|Document date|Sent with|Date evidence|Image straightened|Document kind|'
                   r'Title|Byline|Publication|Publication date|Recipient place)( \(lower confidence\))?: ')


def provenance_end(lines):
    """How many lines run from the sentinel through the provenance line; 0 when `lines` does not start a header."""
    if not lines or lines[0].strip() != SENTINEL:
        return 0
    return next((i + 1 for i in range(1, min(4, len(lines))) if PROVENANCE.match(lines[i].strip())), 0)


def carried_header(xmp, page_count, index=1):
    """Page `index`'s header block in the XMP packet, or None: no packet, no list, a list that does not fit the
    pages, an entry with no sentinel or no provenance line, or a page whose role is not `text`."""
    if isinstance(xmp, bytes):
        xmp = xmp.decode('utf-8', errors='replace')
    start, end = (xmp or '').find('<x:xmpmeta'), (xmp or '').rfind('</x:xmpmeta>')
    if start < 0 or end < start:
        return None
    try:
        root = ET.fromstring(xmp[start:end + len('</x:xmpmeta>')])
    except ET.ParseError:
        return None
    lists = (root.find(f'.//as:{name}/rdf:Seq', NS) for name in ('pageHeaders', 'pageRoles'))
    items, roles = ([] if seq is None else [li.text or '' for li in seq] for seq in lists)
    if len(items) != page_count or len(roles) != page_count or not 0 <= index < page_count or roles[index] != 'text':
        return None
    return items[index] if provenance_end(items[index].splitlines()) else None


def reader_header(reader, index=1):
    """`carried_header` for an open pypdf reader."""
    meta = reader.trailer['/Root'].get('/Metadata')
    return carried_header(meta.get_object().get_data(), len(reader.pages), index) if meta is not None else None


def split_page2(text, carried=None):
    """(header, body) of page 2's extracted text. A carried header leaves the whole page as the body. Inline, the
    header runs from the sentinel through the provenance line (at most two lines between) and the field lines under
    it. The header is None when the page has neither."""
    if carried is not None:
        return carried, text.strip()
    lines = [ln.strip() for ln in text.strip().splitlines()]
    end = provenance_end(lines)
    if not end:
        return None, text.strip()
    while end < len(lines) and FIELD.match(lines[end]):
        end += 1
    return '\n'.join(lines[:end]), '\n'.join(lines[end:]).strip()
