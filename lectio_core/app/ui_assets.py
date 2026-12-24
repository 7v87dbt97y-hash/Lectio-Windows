"""Content-addressed resources for a single UI session."""
import base64
import hashlib
from pathlib import Path
import re
import threading

from lectio_core.foundation.storage import ContentFingerprints


class UIAssets:
    """Serve images once instead of embedding megabytes in every UI update."""
    def __init__(self, secret, limit=64_000_000):
        self.secret,self.limit,self.size=secret,limit,0
        self.lock=threading.RLock()
        self.assets={}
        self.files={}
        self.file_fingerprints=ContentFingerprints()

    def url(self, value):
        if not isinstance(value,str) or not value.startswith('data:image/'):return value
        # Retain only the digest and binary asset, never a second base64 copy.
        if len(value)>4*((self.limit+2)//3)+32:return value
        key=hashlib.sha256(self.secret.encode())
        key.update(value.encode())
        url='/assets/'+key.hexdigest()
        with self.lock:
            if url in self.assets:return url
        if not re.fullmatch(r'data:image/(?:png|jpeg|webp|gif);base64,[A-Za-z0-9+/=]+',value):return value
        prefix,encoded=value.split(',',1)
        try:raw=base64.b64decode(encoded,validate=True)
        except ValueError:return value
        with self.lock:
            if url in self.assets:return url
            if self.size+len(raw)>self.limit:return value
            self.assets[url]=(prefix[5:-7],raw)
            self.size+=len(raw)
        return url

    def put(self,mime,raw):
        key=hashlib.sha256(self.secret.encode())
        key.update(raw)
        url='/assets/'+key.hexdigest()
        with self.lock:
            if url not in self.assets:
                self.assets[url]=(mime,raw);self.size+=len(raw)
        return url

    def get(self, path):
        with self.lock:
            asset=self.assets.get(path);file=self.files.get(path)
        if asset:return asset
        if file:
            mime,source,digest=file
            try:
                raw=source.read_bytes()
                if hashlib.sha256(raw).hexdigest()==digest:return mime,raw
            except OSError:pass
        return None

    def put_file(self,mime,path):
        # Large slide decks stay on disk; only a requested slide is read into memory.
        source=Path(path).resolve();digest=self.file_fingerprints.digest(source)
        url='/assets/'+hashlib.sha256((self.secret+mime+digest).encode()).hexdigest()
        with self.lock:self.files[url]=(mime,source,digest)
        return url
