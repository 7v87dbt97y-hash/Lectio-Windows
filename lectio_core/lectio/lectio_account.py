"""Bind cached schoolwork to one verified Lectio student identity."""
import json
import math
import re
from pathlib import Path
from urllib.parse import parse_qs, urlparse
from lectio_core.foundation.storage import atomic_json, load_json, StateRecoveryError


class AccountMismatch(ValueError):
    pass


def page_identity(soup, url):
    parsed=urlparse(url)
    school=re.fullmatch(r'/lectio/(\d+)/.*',parsed.path)
    title=soup.select_one('#s_m_HeaderContent_MainTitle')
    student=re.fullmatch(r'S(\d+)',str(title.get('data-lectiocontextcard',''))) if title else None
    if parsed.scheme!='https' or parsed.hostname!='www.lectio.dk' or not school or not student:
        raise AccountMismatch('Elevens identitet kunne ikke bekræftes. Log ind med et elevlogin på Lectio igen.')
    text=title.get_text(' ',strip=True)
    name=text.removeprefix('Eleven ').rsplit(' - ',1)[0]
    return dict(school=school[1],student=student[1],name=name)


def legacy_identity(data, school):
    identities=set()
    for module in data.get('modules',[]):
        parsed=urlparse(module.get('url',''))
        match=re.fullmatch(r'/lectio/(\d+)/.*',parsed.path)
        ids=parse_qs(parsed.query).get('elevid',[])
        if parsed.hostname=='www.lectio.dk' and match and ids and ids[0].isdigit():
            identities.add((match[1],ids[0]))
    if len(identities)>1:
        raise AccountMismatch('De gemte skoledata indeholder flere elev-ID’er. Hentningen er stoppet, så oplysningerne ikke blandes.')
    if identities:
        owner_school,student=identities.pop()
        return dict(school=owner_school,student=student)
    if data.get('modules') or data.get('homework') or data.get('updated'):
        raise AccountMismatch('Ejeren af de gemte skoledata kunne ikke bekræftes. De gemte oplysninger er bevaret.')
    return None


def valid_binding(value):
    return isinstance(value,dict) and all(isinstance(value.get(k),str) and value[k].isdigit() for k in ('school','student'))


class AccountBinding:
    def __init__(self,path):self.path=Path(path)

    def verify(self,identity,legacy_data,school):
        if identity['school']!=school:
            raise AccountMismatch('Dette login tilhører en anden skole. Appen er endnu kun sat op til din nuværende skole.')
        try:owner=load_json(self.path,None,validator=lambda value:value is None or valid_binding(value))
        except StateRecoveryError as exc:
            raise AccountMismatch('Den gemte elevidentitet kunne ikke læses. Hentningen er stoppet; skoledata er bevaret.') from exc
        if owner is None:owner=legacy_identity(legacy_data,school)
        if owner and any(owner[key]!=identity[key] for key in ('school','student')):
            raise AccountMismatch('Du er logget ind på en anden Lectio-elev. Log ind med eleven, som de gemte skoledata tilhører. Flere elever i samme app understøttes endnu ikke.')
        if owner!=identity:atomic_json(self.path,identity,validator=valid_binding)
        return identity


def session_cookies(path,now):
    """A damaged optional session cache must never crash startup."""
    try:data=json.loads(Path(path).read_text())
    except (OSError,ValueError):return []
    return login_cookies(data.get('cookies') if isinstance(data,dict) else None,now)


def login_cookies(rows,now):
    """Lectio's own, still valid cookies among the rows; every other site's and every malformed one is left out."""
    if not isinstance(rows,list):return []
    result=[]
    for cookie in rows:
        if not isinstance(cookie,dict):continue
        domain=cookie.get('domain');expires=cookie.get('expires');path=cookie.get('path')
        if not isinstance(domain,str) or domain.lstrip('.') not in {'lectio.dk','www.lectio.dk'}:continue
        if not isinstance(expires,(int,float)) or not math.isfinite(expires) or not (expires==-1 or expires>now):continue
        if not isinstance(path,str) or not path.startswith('/'):continue
        if not all(isinstance(cookie.get(key),str) for key in ('name','value')):continue
        result.append(cookie)
    return result
