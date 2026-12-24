"""Account-local copies of successfully read web material for temporary failures."""
import hashlib
import json
from datetime import datetime,timezone,timedelta
from pathlib import Path
from urllib.parse import urlsplit
from lectio_core.foundation.storage import atomic_json
from lectio_core.materials.browser_checks import says_unavailable


class WebMaterialCache:
    def __init__(self,directory,max_age_days=30):
        self.directory=Path(directory);self.max_age=timedelta(days=max_age_days)

    def path(self,url):
        parts=urlsplit(url)
        if parts.scheme!='https' or not parts.hostname or parts.username or parts.password:raise ValueError('Ugyldig materialehenvisning.')
        if parts.hostname in {'lectio.dk','www.lectio.dk'}:raise ValueError('Lectio-filer bruger deres egen adgangskontrol.')
        return self.directory/(hashlib.sha256(url.encode()).hexdigest()+'.json')

    def save(self,url,title,text,*,origin='app',references=None,workbook=''):
        text=str(text).strip()
        if len(text.split())<8 or len(text)>50000:raise ValueError('Webmaterialet indeholder ikke en læsbar tekst.')
        if origin in {'app','verified-book-page'} and len(text)<1500 and text.endswith(('...','…')):
            raise ValueError('Et afkortet webuddrag må ikke erstatte den kontrollerede originaltekst.')
        previous=self.get(url)
        if previous and previous.get('origin')=='reviewed-browser-content' and previous['text']==text:origin=previous['origin']
        value=dict(url=url,title=str(title),text=text,read_at=datetime.now(timezone.utc).isoformat(),origin=origin,
                   digest=hashlib.sha256(text.encode()).hexdigest())
        if workbook:value['workbook']=str(workbook)
        if references:
            from lectio_core.tasks.material_references import checked_document_links
            refs=checked_document_links(references,text)  # with the text: a page without tasks is not stopped by its links
            value.update(references=refs,references_digest=hashlib.sha256(json.dumps(refs,sort_keys=True).encode()).hexdigest())
        atomic_json(self.path(url),value);return value

    def get(self,url):
        try:
            value=json.loads(self.path(url).read_text());text=value['text'];read_at=datetime.fromisoformat(value['read_at'])
            age=datetime.now(timezone.utc)-read_at
            if value['url']!=url or not 0<=age.total_seconds()<=self.max_age.total_seconds():return None
            if not isinstance(text,str) or len(text.split())<8 or len(text)>50000 or says_unavailable(text):return None
            if hashlib.sha256(text.encode()).hexdigest()!=value['digest']:return None
            if value.get('references') and hashlib.sha256(json.dumps(value['references'],sort_keys=True).encode()).hexdigest()!=value.get('references_digest'):return None
            return value
        except (OSError,ValueError,KeyError,TypeError):return None

    def named_work(self,request):
        """Find a reviewed original by its exact named work, never an old answer."""
        from lectio_core.materials.topic_research import normalized
        work=normalized(request.get('work',''))
        if len(work.split())<2:return []
        found=[]
        for path in self.directory.glob('*.json'):
            try:
                raw=json.loads(path.read_text())
                if raw.get('origin')!='reviewed-browser-content' or work not in normalized(raw.get('title','')):continue
                value=self.get(raw['url'])
                if value and len(value['text'])>=650:
                    found.append(dict(title=value['title'],text=value['text'],url=value['url'],source_file=str(path),
                        source_kind='tekst',local_sufficient=True,notice='Kontrolleret kopi af den originale tekst, læst '+value['read_at'][:10]+'.'))
            except (OSError,ValueError,KeyError,TypeError):continue
        return found[:3]
