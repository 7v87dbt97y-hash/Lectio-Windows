"""Check Office ZIP containers before parsing or accepting an agent-produced file."""
from contextlib import contextmanager
from pathlib import PurePosixPath
from zipfile import ZipFile
from io import BytesIO
from xml.etree import ElementTree
from collections import OrderedDict
from pathlib import Path
import os
from stat import S_ISREG
import threading
import json
from zipfile import BadZipFile
from lectio_core.foundation.storage import ContentFingerprints
from lectio_core.foundation.storage import atomic_json
from lectio_core.foundation.read_pass import memoized_path_read

@contextmanager
def checked_office_zip(source):
    with ZipFile(source) as archive:
        infos=archive.infolist()
        if len(infos)>12000 or sum(i.file_size for i in infos)>300_000_000:
            raise ValueError('Office-filen pakker ud til for meget indhold. Del filen op.')
        names=set()
        for info in infos:
            path=PurePosixPath(info.filename)
            if info.filename in names or path.is_absolute() or '..' in path.parts or info.flag_bits & 1:
                raise ValueError('Office-filen indeholder ugyldige eller krypterede dele.')
            names.add(info.filename)
            if info.filename.endswith(('.xml','.rels')):
                if info.file_size>XML_PART_LIMIT:raise ValueError('En XML-del i Office-filen er for stor.')
            elif info.is_dir() or path.suffix.lower() in _NOT_PARTS or _xml_text(_head(archive,info)) is None:
                continue
            # Any part that is XML, whatever it is called: a relationship can name a part that does not end in .xml.
            # The raw bytes and the text decoded as UTF-8, UTF-16 or UTF-32: a UTF-16 '<!DOCTYPE' is not the ASCII
            # bytes a plain search looks for.
            raw=_bounded(archive,info,XML_PART_LIMIT);text=_xml_text(raw) or ''
            if any(marker in value for value in (raw.upper(),text.upper().encode('utf-8','replace')) for marker in (b'<!DOCTYPE',b'<!ENTITY')):
                raise ValueError('Office-filen indeholder XML, som ikke kan læses sikkert.')
        yield archive


XML_PART_LIMIT=32_000_000
_CHUNK=1<<20
# Pictures and web parts carry their own DOCTYPE (an Illustrator SVG, an HTML altChunk) and are never parsed as parts.
_NOT_PARTS=frozenset({'.svg','.htm','.html','.xhtml','.mht','.mhtml'})


def _head(archive,info):
    try:
        with archive.open(info) as member:return member.read(64)
    except NotImplementedError:return b''  # a picture packed in a way zipfile cannot read is not a part the app parses


def _bounded(archive,info,limit):
    """A part read in pieces, each inflated only that far: archive.read() inflates a part in one call first, so a
    header that understated its size cost the whole size in memory before the CRC check refused it."""
    pieces=[];size=0
    with archive.open(info) as member:
        while piece:=member.read(_CHUNK):
            size+=len(piece)
            if size>limit:raise ValueError('En XML-del i Office-filen er for stor.')
            pieces.append(piece)
    return b''.join(pieces)


def safe_xml(data):
    """lxml's tree of a lower-trust Office part, whatever the part is called: no DTD, no entities, no network.
    A part with a DOCTYPE is refused (a relationship may point at a part that checked_office_zip did not read)."""
    from lxml import etree
    root=etree.fromstring(data,etree.XMLParser(resolve_entities=False,no_network=True,load_dtd=False,huge_tree=False))
    if root.getroottree().docinfo.doctype:raise ValueError('Office-filen indeholder XML, som ikke kan læses sikkert.')
    return root


_BOMS=((b'\xef\xbb\xbf','utf-8'),(b'\xff\xfe\x00\x00','utf-32-le'),(b'\x00\x00\xfe\xff','utf-32-be'),(b'\xff\xfe','utf-16-le'),(b'\xfe\xff','utf-16-be'))
_FIRST=((b'<\x00\x00\x00','utf-32-le'),(b'\x00\x00\x00<','utf-32-be'),(b'<\x00','utf-16-le'),(b'\x00<','utf-16-be'))


def _xml_text(raw):
    """The text of a part that is XML in UTF-8, UTF-16 or UTF-32 (with or without a byte order mark), else None."""
    for mark,encoding in _BOMS:
        if raw.startswith(mark):return raw[len(mark):].decode(encoding,errors='replace')
    for first,encoding in _FIRST:
        if raw.startswith(first):return raw.decode(encoding,errors='replace')
    return raw.decode('utf-8',errors='replace') if raw.lstrip().startswith(b'<') else None

def plain_word_document(data):
    """Only skip page rendering for documents whose complete meaning is plain paragraphs."""
    with checked_office_zip(BytesIO(data)) as archive:
        if any(n.startswith(('word/media/','word/embeddings/','word/charts/','word/header','word/footer','word/footnotes','word/endnotes')) for n in archive.namelist()):return False
        root=ElementTree.fromstring(archive.read('word/document.xml'))
        complex_tags={'drawing','pict','object','tbl','oMath','oMathPara','numPr','footnoteReference','endnoteReference','vertAlign','sym','fldSimple','instrText','altChunk','sdt','txbxContent','commentReference','del','ins','delText'}
        if any(node.tag.split('}')[-1] in complex_tags for node in root.iter()):return False
        # A paragraph style may supply automatic numbering even without a local numPr.
        if 'word/styles.xml' in archive.namelist():
            w='{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
            used={n.get(w+'val') for n in root.iter(w+'pStyle')}
            styles=ElementTree.fromstring(archive.read('word/styles.xml'))
            if any(s.get(w+'styleId') in used and s.find('.//'+w+'numPr') is not None for s in styles):return False
        return True

class SavedOfficeFiles:
    """Completion requires a readable Office package; unchanged files are checked once."""
    def __init__(self,root,limit=256,cache_path=None,extra_roots=()):
        self.root=Path(root).resolve();self.limit=limit;self.entries=OrderedDict();self.lock=threading.RLock()
        self.roots=tuple(dict.fromkeys([self.root,*[Path(value).resolve() for value in extra_roots]]))
        self.root_prefixes=tuple(str(root).rstrip(os.sep)+os.sep for root in self.roots)
        self.cache_path=Path(cache_path) if cache_path is not None else None
        self.dirty=False
        if self.cache_path is not None:
            try:
                value=json.loads(self.cache_path.read_text(encoding='utf-8'))
                if value.get('version')==1 and value.get('root')==str(self.root):
                    for entry in value.get('entries',[])[-limit:]:
                        path=Path(entry['path']);stamp=entry['stamp'];valid=entry['valid']
                        if path.is_absolute() and any(path.is_relative_to(root) for root in self.roots) and isinstance(stamp,list) and len(stamp)==5 and all(type(v) is int for v in stamp) and type(valid) is bool:
                            self.entries[path]=(tuple(stamp),valid)
            except (OSError,ValueError,TypeError,KeyError,AttributeError):
                self.entries.clear()  # A derived cache never prevents validation.

    def flush(self):
        """Persist a small derived cache once per response, never per file."""
        if self.cache_path is None:return
        with self.lock:
            if not self.dirty:return
            value={'version':1,'root':str(self.root),'entries':[dict(path=str(path),stamp=list(stamp),valid=valid) for path,(stamp,valid) in self.entries.items()]}
            try:atomic_json(self.cache_path,value,backup=False,durable=False)
            except (OSError,ValueError):return  # Validation itself remains valid.
            self.dirty=False

    @memoized_path_read
    def valid(self,value):
        if not value:return False
        try:
            # Asked for every saved file on every status poll: one realpath and one stat, compared as text,
            # instead of pathlib's part-by-part checks (half the time of a poll with 600 files).
            real=os.path.realpath(os.fspath(value))
            if not real.lower().endswith(('.docx','.xlsx','.pptx')) or not any(real.startswith(prefix) for prefix in self.root_prefixes):return False
            stat=os.stat(real)
            if not S_ISREG(stat.st_mode) or not stat.st_size:return False
            path=Path(real);stamp=(stat.st_dev,stat.st_ino,stat.st_mtime_ns,stat.st_ctime_ns,stat.st_size)
            with self.lock:
                cached=self.entries.get(path)
                if cached and cached[0]==stamp:
                    self.entries.move_to_end(path);return cached[1]
            valid=False
            try:
                with checked_office_zip(path) as archive:
                    main={'.docx':'word/document.xml','.xlsx':'xl/workbook.xml','.pptx':'ppt/presentation.xml'}[path.suffix.lower()]
                    if {'[Content_Types].xml','_rels/.rels',main}<=set(archive.namelist()) and archive.testzip() is None:
                        for name in archive.namelist():
                            if name.endswith(('.xml','.rels')):ElementTree.fromstring(archive.read(name))
                        root=ElementTree.fromstring(archive.read(main))
                        if path.suffix.lower()=='.docx':
                            w='{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
                            valid=root.tag==w+'document' and root.find(w+'body') is not None
                        elif path.suffix.lower()=='.xlsx':
                            s='{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
                            valid=root.tag==s+'workbook' and root.find(s+'sheets/'+s+'sheet') is not None and any(n.startswith('xl/worksheets/') and n.endswith('.xml') for n in archive.namelist())
                        else:
                            p='{http://schemas.openxmlformats.org/presentationml/2006/main}'
                            valid=root.tag==p+'presentation' and root.find(p+'sldIdLst/'+p+'sldId') is not None and any(n.startswith('ppt/slides/slide') and n.endswith('.xml') for n in archive.namelist())
            except (OSError,ValueError,KeyError,BadZipFile,ElementTree.ParseError,RuntimeError):
                pass
            if ContentFingerprints.stamp(path)!=stamp:return False
            with self.lock:
                self.entries[path]=(stamp,valid);self.entries.move_to_end(path)
                while len(self.entries)>self.limit:self.entries.popitem(last=False)
                self.dirty=True
            return valid
        except (OSError,ValueError,TypeError):return False
