"""Recover exact publisher anchors without guessing from a short link label.

Optional Boghenvisninger.json files contain fingerprints from the original book
HTML. Reading still uses the actual Word text/tables, never HTML from the client.
"""
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import re
import unicodedata
from xml.etree import ElementTree as ET

from lectio_core.foundation.archives import checked_office_zip

W='{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
MANIFEST='Boghenvisninger.json'
BLOCKS={'p','li','table','h1','h2','h3','h4','h5','h6','figcaption'}


def fingerprint(text):
    value=re.sub(r'\s+','',unicodedata.normalize('NFKC',str(text))).casefold()
    return hashlib.sha256(value.encode()).hexdigest() if value else ''

