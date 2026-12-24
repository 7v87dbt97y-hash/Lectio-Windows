"""A teacher's code for a locked PDF written in the lesson ("Karen_Blixen-Ringen.pdf kode: litthist_tekst").

The code is the teacher's own, given openly to the class for that file; it only unlocks the copy on
this Mac so the text can be read. Without a written code nothing changes.
"""
import re
from io import BytesIO
from urllib.parse import unquote, urlparse

_CODE = re.compile(r'(?i)\b(?:kode|kodeord|adgangskode|password|passwort|code|contraseña)\s*[:=]\s*["“»]?([^\s"”«,;]{3,64})')
_FILE = re.compile(r'(?i)([^\s/\\:"]+\.pdf)\b')


def lesson_codes(text):
    """(file name or '', code) for every code the lesson text names, with the file on the same line."""
    found = []
    for line in str(text or '').splitlines():
        for match in _CODE.finditer(line):
            name = next((m[1] for m in _FILE.finditer(line[:match.start()])), '') or next((m[1] for m in _FILE.finditer(line)), '')
            found.append((name.casefold(), match[1].rstrip('.')))
    return found


def codes_for(name, url, codes):
    """The codes worth trying for one file: the code written beside its name first, then the others."""
    names = {str(name or '').casefold(), unquote(urlparse(str(url or '')).path.rsplit('/', 1)[-1]).casefold()}
    first = [code for file, code in codes if file and file in names]
    rest = [code for file, code in codes if code not in first]
    return list(dict.fromkeys(first + rest))


def unlocked_pdf(data, candidates):
    """The PDF without its lock when one of the codes opens it; the same bytes when it is not locked."""
    from pypdf import PdfReader, PdfWriter
    try:
        reader = PdfReader(BytesIO(data))
    except Exception:
        return data
    if not reader.is_encrypted:
        return data
    # Locked only against printing or copying: it opens without a code, here as in every other reader.
    try:
        if reader.decrypt(''):
            return data
    except Exception:
        pass
    for code in candidates:
        try:
            if not reader.decrypt(code):
                continue
            writer = PdfWriter()
            for page in reader.pages:
                writer.add_page(page)
            output = BytesIO()
            writer.write(output)
            return output.getvalue()
        except Exception:
            continue
    raise ValueError('PDF-filen er låst med en kode. Skriv koden i lektien som "kode: …", eller åbn filen selv.')
