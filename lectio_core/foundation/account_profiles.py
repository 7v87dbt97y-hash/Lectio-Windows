"""Separate process, browser and storage roots for each verified Lectio student."""
import json
import re
import secrets
import shutil
import threading
from pathlib import Path
from lectio_core.foundation.storage import atomic_json


def school_number(value):
    value=str(value)
    if not re.fullmatch(r'[1-9][0-9]{0,8}',value):raise ValueError('Vælg en gyldig skole.')
    return value


class AccountProfiles:
    def __init__(self, data_root, root=None):
        self.data_root=Path(data_root)
        self.root=Path(root) if root else self.data_root/'accounts'
        self.path=self.root/'profiles.json'
        self.lock=threading.RLock()

    def read(self):
        if not self.path.exists():return {'active':'legacy','profiles':{}}
        try:
            value=json.loads(self.path.read_text())
            if not isinstance(value,dict) or not isinstance(value.get('profiles'),dict):raise ValueError()
            active=value.get('active')
            if active!='legacy' and not re.fullmatch(r'(?:pending-[a-f0-9]{24}|[0-9]+-[0-9]+)',str(active)):raise ValueError()
            if active!='legacy' and active not in value['profiles']:raise ValueError()
            return value
        except (OSError,ValueError,TypeError):
            # Corrupt routing must not open a previous student's default data.
            raise ValueError('Brugeroversigten kunne ikke læses. Dine gemte data er bevaret.') from None

    def active(self):
        state=self.read();key=state['active'];record=state['profiles'].get(key,{})
        if key=='legacy':
            binding=self.data_root/'ui/lectio-account.json'
            try:owner=json.loads(binding.read_text())
            except (OSError,ValueError):owner={}
            school=school_number(owner.get('school',577))
            return dict(key='legacy',school=school,legacy=True,pending=False,data_dir=self.data_root/'ui',browser_dir=self.data_root/'browser-profile')
        school=school_number(record['school'])
        folder=self.root/key
        return dict(key=key,school=school,legacy=bool(record.get('legacy')),pending=key.startswith('pending-'),
                    data_dir=self.data_root/'ui' if record.get('legacy') else folder/'ui',
                    browser_dir=self.data_root/'browser-profile' if record.get('legacy') else folder/'browser-profile')

    def _save(self,state):
        self.root.mkdir(parents=True,exist_ok=True,mode=0o700)
        atomic_json(self.path,state,validator=lambda d:isinstance(d,dict) and isinstance(d.get('profiles'),dict))
        self.path.chmod(0o600)

    def begin(self,school):
        school=school_number(school)
        with self.lock:
            state=self.read();key='pending-'+secrets.token_hex(12)
            # An earlier switch that never finished leaves its entry: a new switch gives it up (remove_stale_pending
            # deletes its folder at the next start).
            for old in [k for k in state['profiles'] if k.startswith('pending-')]:state['profiles'].pop(old,None)
            if not state['active'].startswith('pending-'):state['last']=state['active']
            state['profiles'][key]={'school':school}
            state['active']=key;self._save(state)
            return key

    def leave_pending(self):
        """Back to the student who used the app last, when a login was begun and never finished (the window closed, Lectio
        down): the unfinished login's own profile is empty, so the app stood there without the student's lessons and
        answers. Called by the server before anything is opened. False: no unfinished login, or no student before it."""
        with self.lock:
            state=self.read();key=state['active']
            if not key.startswith('pending-'):return False
            def used(name):
                folder=self.data_root/'ui' if name=='legacy' or state['profiles'][name].get('legacy') else self.root/name/'ui'
                try:return (folder/'mobile-user.json').stat().st_mtime
                except OSError:return 0
            students=[name for name in state['profiles'] if not name.startswith('pending-')]
            # The original install before its student was registered; without a student it is nobody's.
            if (self.data_root/'ui/lectio-account.json').is_file() and not any(state['profiles'][name].get('legacy') for name in students):students.append('legacy')
            if not students:return False
            last=state.get('last')
            # begin() from before 19.12.2026 did not note who was there: the one confirmed on Lectio last.
            if last not in students:last=max(students,key=used)
            state['profiles'].pop(key,None);state['active']=last;self._save(state)
            return True

    def remove_stale_pending(self):
        """Every pending-* folder but the active one: a finished switch (verify moved it to the student's own profile)
        or an abandoned one. Its browser profile holds the verified student's Lectio cookies. Called at start, when no
        browser uses it any more; a link named like one is removed as a link, never followed."""
        with self.lock:
            active=self.read()['active']
            try:folders=list(self.root.iterdir())
            except OSError:return
            for folder in folders:
                if folder.name==active or not re.fullmatch(r'pending-[a-f0-9]{24}',folder.name):continue
                try:
                    if folder.is_symlink() or not folder.is_dir():folder.unlink()
                    else:shutil.rmtree(folder)
                except OSError:pass  # Tried again at the next start.

    def verify(self,identity,api_user_id,cookies):
        """Only called after both the website identity and API user are verified."""
        school=school_number(identity['school']);student=str(identity['student'])
        if not student.isdigit() or type(api_user_id) is not int or api_user_id<=0:raise ValueError('Brugeren kunne ikke bekræftes.')
        key=school+'-'+student
        with self.lock:
            state=self.read();active=self.active()
            if active['school']!=school:raise ValueError('Login tilhører en anden skole.')
            if not active['pending']:
                existing=state['profiles'].get(key)
                if existing and existing.get('api_user_id') not in (None,api_user_id):raise ValueError('API-login tilhører en anden bruger.')
                state['profiles'][key]=dict(school=school,student=student,name=identity.get('name',''),api_user_id=api_user_id,legacy=active['legacy'])
                state['active']=key;self._save(state)
                return False
            record=state['profiles'].get(key)
            if record and record.get('api_user_id') not in (None,api_user_id):raise ValueError('API-login tilhører en anden bruger.')
            # Detect the original owner even if the first new login happens before
            # the original profile was registered through the updated code.
            if record is None:
                try:old=json.loads((self.data_root/'ui/lectio-account.json').read_text())
                except (OSError,ValueError):old={}
                legacy=old.get('school')==school and old.get('student')==student
                record={'school':school,'student':student,'legacy':legacy}
            record.update(name=identity.get('name',''),api_user_id=api_user_id)
            browser=self.data_root/'browser-profile' if record.get('legacy') else self.root/key/'browser-profile'
            browser.mkdir(parents=True,exist_ok=True,mode=0o700)
            # A one-use transfer overrides an expired cookie in the destination
            # Chromium profile. It is never sent to the UI or put in the index.
            transfer=browser/'next-session.json'
            safe=[c for c in cookies if c.get('domain','').lstrip('.') in {'lectio.dk','www.lectio.dk'}]
            # One use only: a newer handover replaces an unused one without a backup of its session cookies
            # (a next-session.bak from before is removed too).
            atomic_json(transfer,{'cookies':safe},validator=lambda d:isinstance(d.get('cookies'),list),backup=False)
            transfer.chmod(0o600);transfer.with_suffix('.bak').unlink(missing_ok=True)
            # The pending entry has become this account: it is not kept as a profile of its own.
            state['profiles'].pop(active['key'],None)
            state['profiles'][key]=record;state['active']=key;self._save(state)
            return True
