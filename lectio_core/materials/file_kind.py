"""What a file is, from its own content (16.12.2026: "Samtale om fremtidsdrømme" lay on Lectio under a name without
.docx or .pdf; it was taken for a web page, and the card said "Page.goto: Download is starting").

A name that says its type is believed as before; only a file whose title and address say nothing is looked into."""
from io import BytesIO
from pathlib import PurePosixPath
from urllib.parse import unquote, urlparse
from zipfile import BadZipFile, ZipFile
import re

READABLE=frozenset({'.docx','.pptx','.pdf','.txt','.ppt','.doc','.xls','.xlsx','.png','.jpg','.jpeg','.webp','.gif','.tif','.tiff','.zip'})
UNKNOWN_KIND='Filtypen kan ikke læses. Bed om filen som PDF, Word, PowerPoint, Excel eller et billede.'
_OFFICE=(('word/document.xml','.docx'),('ppt/presentation.xml','.pptx'),('xl/workbook.xml','.xlsx'))
# The old Office files share one container; the name of the main stream in it (UTF-16) tells them apart.
_OLD_OFFICE=(('WordDocument','.doc'),('PowerPoint Document','.ppt'),('Workbook','.xls'),('Book','.xls'))


def lectio_file_address(url):
    """Lectio's own address of a file under a lesson: /lectio/577/lc/…/res/…/name."""
    return bool(re.search(r'/lc/\d+/res/\d+(?:/|$)',urlparse(str(url or '')).path,re.I))


def download_started(error):
    """The browser's word for an address that gave a file instead of a page."""
    return 'Download is starting' in str(error or '')


def file_kind(data,headers=None):
    """The file's extension ('.docx', '.pdf', …), or '' when it is none the app reads."""
    data=bytes(data or b'');headers={str(key).lower():str(value) for key,value in dict(headers or {}).items()}
    if b'%PDF-' in data[:1024]:return '.pdf'
    for start,kind in ((b'\x89PNG\r\n\x1a\n','.png'),(b'\xff\xd8\xff','.jpg'),(b'GIF87a','.gif'),(b'GIF89a','.gif'),(b'II*\x00','.tif'),(b'MM\x00*','.tif')):
        if data.startswith(start):return kind
    if data.startswith(b'RIFF') and data[8:12]==b'WEBP':return '.webp'
    if data.startswith(b'PK\x03\x04'):
        try:
            with ZipFile(BytesIO(data)) as archive:names=set(archive.namelist())
        except (BadZipFile,ValueError,OSError):return ''
        for part,kind in _OFFICE:
            if part in names:return kind
        # Other formats packed as zip (OpenDocument, Pages) are not an archive of materials.
        return '' if 'mimetype' in names or any(name.startswith('Index/') or name.endswith('.iwa') or name=='[Content_Types].xml' for name in names) else '.zip'
    if data.startswith(b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1'):
        return next((kind for name,kind in _OLD_OFFICE if name.encode('utf-16-le') in data),'')
    # Plain text has no mark of its own: the sender has to say so.
    named=re.search(r"filename\*?=(?:UTF-8'')?\"?([^\";]+)",headers.get('content-disposition',''),re.I)
    said=PurePosixPath(unquote(named[1].strip())).suffix.lower() if named else ''
    if (said=='.txt' or headers.get('content-type','').lower().startswith('text/plain')) and b'\x00' not in data[:4096]:return '.txt'
    return ''


def plain_file_text(data):
    """A text file's words. A CSV from Excel, or an older text file, is often not UTF-8 but Windows' or the Mac's own
    Danish characters ("Omsætning" came to the AI as "Oms?tning"): the one of the two that gives æ, ø and å is taken."""
    if data[:2] in (b'\xff\xfe',b'\xfe\xff'):return data.decode('utf-16',errors='replace')  # "Unicode" in Notepad and Excel
    try:return data.decode('utf-8-sig')
    except UnicodeDecodeError:pass
    # A few damaged bytes in a file that is UTF-8 all the same: only they are lost.
    readings=[data.decode(name,errors='replace') for name in ('cp1252','mac_roman')]
    damaged=data.decode('utf-8-sig',errors='replace')
    if any(sign in damaged for sign in 'æøåÆØÅ'):return damaged
    # The Mac's "ø" and "Æ" are Windows' "¿" and "®": a Spanish word list from Windows ("¿dónde?") is not the Mac's, so
    # each sign counts only where it can stand in a word.
    letters=r'[æøåáéíóúüñ]|(?<![a-zæøå])[ÆØÅ](?=[^\W\d_])|(?<!\w)(?:¿(?=[^\W\d_][^\n]*\?)|¡(?=[^\W\d_][^\n]*!))'
    return max(readings,key=lambda text:len(re.findall(letters,text)))
