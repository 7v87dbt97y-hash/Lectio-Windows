"""Private, retained attachments explicitly added to one tutoring conversation."""
from __future__ import annotations

import base64
import copy
import hashlib
from functools import lru_cache
import re
import secrets
from pathlib import Path

from lectio_core.foundation.storage import ContentFingerprints
from lectio_core.training.training_sources import read_training_material

MAX_BYTES=25_000_000
MAX_FILES=20
MAX_PENDING=6
MAX_TEXT=300_000
EXTENSIONS={'.docx','.xlsx','.pptx','.pdf','.txt','.md','.csv','.tsv','.png','.jpg','.jpeg','.webp'}


def public_attachment(record):
    return {key:copy.deepcopy(record[key]) for key in ('id','name','size','kind','notice','truncated') if key in record}


class TrainingAttachments:
    def __init__(self,directory,material_reader=None):
        self.root=Path(directory)/'TrainingAttachments'
        self.material_reader=material_reader
        self.fingerprints=ContentFingerprints(limit=128)

    def path(self,record):
        path=(self.root/record['relative_path']).resolve()
        if not path.is_relative_to(self.root.resolve()):raise ValueError('Ugyldig fil i træningen.')
        return path

    @staticmethod
    @lru_cache(maxsize=32)
    def _read_text(path,stamp,digest):
        raw=Path(path).read_bytes()
        if hashlib.sha256(raw).hexdigest()!=digest:raise ValueError('Filens læste tekst er ændret. Tilføj filen igen.')
        return raw.decode('utf-8')

    def text(self,record):
        # Older drafts made during this feature's rollout can still be read.
        if 'text_path' not in record:return str(record.get('text',''))
        path=(self.root/record['text_path']).resolve()
        if not path.is_relative_to(self.root.resolve()):raise ValueError('Ugyldig læst fil.')
        return self._read_text(str(path),ContentFingerprints.stamp(path),record['text_sha256'])

    def create(self,session_id,name,encoded):
        if not isinstance(session_id,str) or not re.fullmatch(r'[a-f0-9]{24}',session_id):raise ValueError('Ugyldig træningssamtale.')
        if not isinstance(name,str) or not name.strip() or len(name)>240 or '\x00' in name:raise ValueError('Ugyldigt filnavn.')
        name=Path(name.replace('\\','/')).name
        suffix=Path(name).suffix.lower()
        if suffix not in EXTENSIONS:raise ValueError('Vælg Word, Excel, PowerPoint, PDF, tekst eller et JPG/PNG/WebP-billede.')
        if not isinstance(encoded,str) or len(encoded)>((MAX_BYTES+2)//3)*4:raise ValueError('Filen må højst fylde 25 MB.')
        try:data=base64.b64decode(encoded,validate=True)
        except (ValueError,TypeError):raise ValueError('Filen kunne ikke læses. Vælg den igen.')
        if not data or len(data)>MAX_BYTES:raise ValueError('Vælg en fil på højst 25 MB.')
        ident=secrets.token_hex(12);folder=self.root/session_id/ident;folder.mkdir(parents=True,exist_ok=False)
        path=folder/('original'+suffix);text_path=folder/'text.txt'
        try:
            path.write_bytes(data);path.chmod(0o600)
            if suffix in {'.png','.jpg','.jpeg','.webp'}:
                if self.material_reader is None:raise ValueError('Billedet kunne ikke tekstlæses. Vælg PDF, Word eller tekst.')
                result=self.material_reader(data,suffix)
            else:
                result=read_training_material(path)
                if not str(result.get('text','')).strip() and self.material_reader and suffix in {'.pdf','.docx','.pptx'}:
                    result=self.material_reader(data,suffix)
            text=str(result.get('text') or '').strip()
            if not text:raise ValueError(result.get('error') or 'Der blev ikke fundet læsbar tekst i filen. Prøv en tydeligere udgave.')
            truncated=bool(result.get('truncated') or len(text)>MAX_TEXT)
            notice='Teksten er læst lokalt fra filens billeder og kan indeholde genkendelsesfejl.' if result.get('images') else str(result.get('notice') or '')
            if truncated:notice+=' Kun de første '+str(MAX_TEXT)+' tegn er læst.'
            # Keep large extracted texts out of training.json: saving a typed
            # draft should not rewrite every previously attached document.
            raw_text=text[:MAX_TEXT].encode('utf-8');text_path.write_bytes(raw_text);text_path.chmod(0o600)
            return dict(id=ident,name=name,size=len(data),kind=suffix[1:],sha256=hashlib.sha256(data).hexdigest(),
                relative_path=str(path.relative_to(self.root)),text_path=str(text_path.relative_to(self.root)),
                text_sha256=hashlib.sha256(raw_text).hexdigest(),notice=notice.strip(),truncated=truncated)
        except Exception as exc:
            # This private staging file was never attached or published.
            path.unlink(missing_ok=True);text_path.unlink(missing_ok=True);folder.rmdir()
            if isinstance(exc,(ValueError,OSError)):raise
            raise ValueError('Filen kunne ikke læses. Prøv en gyldig, ulåst udgave.') from exc

    def discard_staging(self,record):
        path=self.path(record);path.unlink(missing_ok=True)
        (path.parent/'text.txt').unlink(missing_ok=True);path.parent.rmdir()

    def sources(self,session,message_id):
        ordered=[]
        for message in session['messages']:
            if message['role']=='user':
                for attachment in message.get('attachments',[]):
                    ident=attachment.get('id')
                    if ident in ordered:ordered.remove(ident)
                    ordered.append(ident)
            if message['id']==message_id:break
        records={record['id']:record for record in session.get('attachments',[])}
        sources=[];warnings=[]
        for ident in reversed(ordered):
            record=records.get(ident)
            if not record:continue
            try:
                path=self.path(record)
                if self.fingerprints.digest(path)!=record['sha256']:raise ValueError('Filen er ændret.')
                text=self.text(record)
            except (OSError,ValueError):
                warnings.append(record['name']+' kunne ikke genåbnes. Tilføj filen igen.');continue
            sources.append(dict(title=record['name'],display_title=record['name'],subject=session['subject'],
                text=text,file=str(path),kind='upload',provenance='training_attachment',
                attachment_id=ident,notice=record.get('notice',''),truncated=record.get('truncated',False)))
        return sources,warnings
