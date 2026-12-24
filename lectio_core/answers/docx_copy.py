"""Copying Word XML from one document into another without dangling references.

A copied paragraph keeps the relationship IDs of the document it came from (r:id on a hyperlink, r:embed on a
picture) and its list IDs (w:numId). Unchanged in the new document they point at nothing or at the wrong part,
and Word reports the file as damaged. Used for the Word worksheet and for answers written into the teacher's sheet;
numbering_part and add_definition also for the combined page document (page_documents).
"""
import copy
from io import BytesIO

from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.oxml.ns import qn

_R = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'
_ORDER = ('numPicBullet', 'abstractNum', 'num', 'numIdMacAtCleanup')


def numbering_part(document):
    """document's numbering part (its list definitions); an empty one is made when it has none.

    A Word file without lists (from Word or Google Docs) has no numbering part, and python-docx's own
    numbering_part cannot make one (NotImplementedError), so lists copied into such a file would fail."""
    try:
        return document.part.part_related_by(RT.NUMBERING)
    except KeyError:
        pass
    from itertools import count
    from docx.opc.constants import CONTENT_TYPE as CT
    from docx.opc.packuri import PackURI
    from docx.oxml import parse_xml
    from docx.oxml.ns import nsdecls
    from docx.parts.numbering import NumberingPart
    used = {str(part.partname) for part in document.part.package.iter_parts()}
    name = next(name for name in ('/word/numbering%s.xml' % (n or '') for n in count()) if name not in used)
    part = NumberingPart(PackURI(name), CT.WML_NUMBERING, parse_xml('<w:numbering %s/>' % nsdecls('w')), document.part.package)
    document.part.relate_to(part, RT.NUMBERING)
    return part


def add_definition(numbering, node):
    """node (a w:abstractNum or w:num) into numbering after the others of its kind, in the schema's order
    (numPicBullet, abstractNum, num, numIdMacAtCleanup); Word may call a file with them out of order damaged."""
    later = {qn('w:' + tag) for tag in _ORDER[_ORDER.index(node.tag.split('}')[1]) + 1:]}
    anchor = next((child for child in numbering if child.tag in later), None)
    if anchor is None:
        numbering.append(node)
    else:
        anchor.addprevious(node)


def import_numbering(src, dst):
    """Bring src's list definitions into dst with fresh IDs; returns {old numId: new numId}.

    A document without lists (fx from Google Docs) has no numbering part: from such a src there is nothing to
    bring, and a dst without one gets one (numbering_part)."""
    try:
        source = src.part.part_related_by(RT.NUMBERING).element
    except KeyError:
        return {}
    numbering = numbering_part(dst).element
    abstract, numbers = {}, {}
    next_abstract = max([int(x.get(qn('w:abstractNumId'))) for x in numbering.findall(qn('w:abstractNum'))] + [-1]) + 1
    next_number = max([int(x.get(qn('w:numId'))) for x in numbering.findall(qn('w:num'))] + [0]) + 1
    for x in source.findall(qn('w:abstractNum')):
        new = copy.deepcopy(x)
        new.set(qn('w:abstractNumId'), str(next_abstract))
        abstract[x.get(qn('w:abstractNumId'))] = str(next_abstract)
        next_abstract += 1
        add_definition(numbering, new)
    for x in source.findall(qn('w:num')):
        ref = x.find(qn('w:abstractNumId'))
        if ref is None or ref.get(qn('w:val')) not in abstract:
            # A list whose definition is missing in src has no number there either; numId 0 is Word's "no
            # number", so the copied lines never take one of dst's own lists.
            numbers[x.get(qn('w:numId'))] = '0'
            continue
        new = copy.deepcopy(x)
        new.set(qn('w:numId'), str(next_number))
        numbers[x.get(qn('w:numId'))] = str(next_number)
        next_number += 1
        new.find(qn('w:abstractNumId')).set(qn('w:val'), abstract[ref.get(qn('w:val'))])
        add_definition(numbering, new)
    return numbers


def reconnect(node, src, dst, numbers=None):
    """Point node's relationship and list IDs at dst. External links and pictures are added to dst.

    Returns the relationship types that could not be brought over (an embedded object); their IDs are left as
    they were, so the caller decides (name it as missing, or not copy the node)."""
    unknown = []
    for element in node.iter():
        for attr, value in list(element.attrib.items()):
            if not attr.startswith(_R):
                continue
            rel = src.part.rels.get(value)
            if not rel:
                continue
            if rel.is_external:
                new = dst.part.relate_to(rel.target_ref, rel.reltype, is_external=True)
            elif rel.reltype.endswith('/image'):
                new, _ = dst.part.get_or_add_image(BytesIO(rel.target_part.blob))
            else:
                unknown.append(rel.reltype)
                continue
            element.set(attr, new)
    for number in node.iter(qn('w:numId')):
        old = number.get(qn('w:val'))
        if numbers and old in numbers:
            number.set(qn('w:val'), numbers[old])
    return unknown
