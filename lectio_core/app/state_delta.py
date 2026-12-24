"""Bounded history of page versions and incremental updates."""
# The two long lists in a status reply. One changed answer or lesson used to send all of them again (11 MB each,
# parsed and compared by the page on every step of a running task); with patch=1 only the changed entries travel.
from collections import OrderedDict
import threading
STATE_LISTS={'data':'modules','answers':'items'}
_STATE_SENT={name:OrderedDict() for name in STATE_LISTS}
_STATE_SENT_LOCK=threading.Lock()


def build_delta(value,previous,versions,patch,*,digest,cache):
    """The parts of a status reply that differ from the versions the page already has.

    With patch, a long list is described by one key per entry. The page keeps the entries it has and receives
    only those whose key it has not seen; a page with an unknown or forgotten version receives every entry."""
    versions=dict(versions or {});reply={};listed={}
    for name,part in value.items():
        field=STATE_LISTS.get(name)
        if patch and field and isinstance(part,dict) and isinstance(part.get(field),list):
            # One read of the (version, keys) pair: read apart, a refresh in between paired new keys with old lessons.
            keyed=cache.get('keyed') if name=='data' else None
            cached=keyed[1] if keyed and versions.get(name)==keyed[0] else None
            keys=cached if cached is not None and len(cached)==len(part[field]) else tuple(digest(entry) for entry in part[field])
            rest={key:entry for key,entry in part.items() if key!=field}
            # state_data computed the version from exactly these keys and the remaining fields.
            if keys is not cached:versions[name]=digest([keys,rest])
            listed[name]=(field,keys,rest)
        elif name not in versions:versions[name]=digest(part)
    for name,part in value.items():
        if previous.get(name)==versions[name]:continue
        if name not in listed:reply[name]=part;continue
        field,keys,rest=listed[name]
        prior=previous.get(name)
        with _STATE_SENT_LOCK:base=_STATE_SENT[name].get(prior) if isinstance(prior,str) else None
        have=set(base) if base else set()
        reply[name+'_patch']=dict(field=field,keys=list(keys),rest=rest,entries={key:entry for key,entry in zip(keys,part[field]) if key not in have})
    with _STATE_SENT_LOCK:
        for name,(field,keys,rest) in listed.items():
            sent=_STATE_SENT[name];sent[versions[name]]=keys;sent.move_to_end(versions[name])
            while len(sent)>8:sent.popitem(last=False)
    return dict(reply,versions=versions)
