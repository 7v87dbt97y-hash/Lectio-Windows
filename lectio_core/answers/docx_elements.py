"""Every element in a Word file answers xpath with the usual prefixes.

python-docx only gives its own known tags the xpath that knows "w:" and the like. Any other tag in a teacher's file
(a bookmark, a proofing mark, a content control) is a plain element, where the same call fails with
"Undefined namespace prefix" and stops the answer.
"""
import re

from docx.oxml.ns import nsmap
from docx.oxml.parser import element_class_lookup
from docx.oxml.xmlchemy import BaseOxmlElement


_NOT_IN_WORD = re.compile('[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]')


def word_text(text):
    """text as a Word file can hold it, or python-docx stops the whole document. The Mac's reader writes U+FFFE for a
    sign in a PDF without a name, often a multiplication dot ("8.000 stk. · 10 kr."): it shows as "\ufffd", never as a
    guess and never left out. A page break is a new line, and control characters and half an emoji go."""
    return _NOT_IN_WORD.sub(lambda m: '\ufffd' if m[0] in '\ufffe\uffff' else '\n' if m[0] in '\x0b\x0c\x1c\x1d\x1e' else '', str(text or ''))


def prefixes_on_every_element():
    for prefix in ('w', 'a', 'm', 'r', 'wp', 'pic'):
        element_class_lookup.get_namespace(nsmap[prefix])[None] = BaseOxmlElement
