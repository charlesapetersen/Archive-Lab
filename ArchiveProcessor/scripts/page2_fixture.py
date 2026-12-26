"""A scratch two-page PDF in the Processor's shape, for the tests of page-2 readers. Standard library only."""
from pathlib import Path
from xml.sax.saxutils import escape


def write_pair(path, lines, headers=None, roles=('image', 'text')):
    """A blank image page, then a text page drawing `lines`. `headers` is the XMP `pageHeaders` list, None for none,
    and `roles` the `pageRoles` list beside it, None for none."""
    draw = 'BT /F1 12 Tf 72 720 Td 14 TL\n'
    for line in lines:
        text = line.replace('\\', r'\\').replace('(', r'\(').replace(')', r'\)')
        draw += f'({text}) Tj T*\n' if text else 'T* T*\n'
    draw = (draw + 'ET').encode('cp1252')
    objects = [b'<< /Type /Catalog /Pages 2 0 R' + (b' /Metadata 7 0 R' if headers is not None else b'') + b' >>',
               b'<< /Type /Pages /Kids [3 0 R 4 0 R] /Count 2 >>',
               b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] >>',
               b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 5 0 R'
               b' /Resources << /Font << /F1 6 0 R >> >> >>',
               b'<< /Length %d >>\nstream\n' % len(draw) + draw + b'\nendstream',
               b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>']
    if headers is not None:
        items = ''.join(f'<rdf:li>{escape(h)}</rdf:li>' for h in headers)
        role_list = '' if roles is None else ('<archivesuite:pageRoles><rdf:Seq>' + ''.join(
            f'<rdf:li>{escape(r)}</rdf:li>' for r in roles) + '</rdf:Seq></archivesuite:pageRoles>')
        xmp = ('<?xpacket begin="﻿" id="W5M0MpCehiHzreSzNTczkc9d"?><x:xmpmeta xmlns:x="adobe:ns:meta/">'
               '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"><rdf:Description rdf:about="" '
               'xmlns:archivesuite="https://github.com/charlesapetersen/Archive-Suite/ns/pdf/1.0/">'
               f'<archivesuite:pageHeaders><rdf:Seq>{items}</rdf:Seq></archivesuite:pageHeaders>{role_list}</rdf:Description>'
               '</rdf:RDF></x:xmpmeta><?xpacket end="w"?>').encode()
        objects.append(b'<< /Type /Metadata /Subtype /XML /Length %d >>\nstream\n' % len(xmp) + xmp + b'\nendstream')
    out, offsets = b'%PDF-1.6\n', []
    for number, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += b'%d 0 obj\n' % number + body + b'\nendobj\n'
    xref = len(out)
    out += b'xref\n0 %d\n0000000000 65535 f \n' % (len(objects) + 1)
    out += b''.join(b'%010d 00000 n \n' % o for o in offsets)
    out += b'trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n' % (len(objects) + 1, xref)
    Path(path).write_bytes(out)
