"""Typed message-list controls backed only by the inspected Lectio form.

The server's bulk dropdown currently has no advertised change event. Bulk
operations therefore use its explicit per-row controls, resolving each row
again after every response. Writes are never retried.
"""
from __future__ import annotations

import copy
import hashlib
import re
from urllib.parse import urlencode, urljoin

from bs4 import BeautifulSoup


_POSTBACK = re.compile(r"__doPostBack\(\s*(['\"])(.*?)\1\s*,\s*(['\"])(.*?)\3\s*\)", re.S)
_OPTIONS = re.compile(r"WebForm_PostBackOptions\(\s*(['\"])(.*?)\1\s*,\s*(['\"])(.*?)\3", re.S)
_BULK = {'read': ('Som læst', 'read'), 'unread': ('Som ulæst', 'unread'),
         'delete': ('Slet', 'hidden'), 'flag': ('Tilføj flag', 'flag'),
         'unflag': ('Fjern flag', 'flagoff')}
_SORT_LABELS = {'Data.IsFlagged': 'Markering', 'Data.IsRead': 'Læst/ulæst',
                'Data.RootTitle': 'Emne', 'Data.LatestMessageCreatedByUsrId': 'Seneste afsender',
                'Data.RootMessageCreatedByUsrId': 'Første afsender',
                'Data.LatestMessageDate': 'Ændret'}


def _text(node):
    return node.get_text(' ', strip=True) if node is not None else ''


def _enabled(node):
    return node is not None and not node.has_attr('disabled') and node.get('aria-disabled') != 'true' and 'aspNetDisabled' not in node.get('class', [])


def _postback(node):
    if not _enabled(node):
        return None
    script = ' '.join(str(node.get(key, '')) for key in ('onclick', 'onchange', 'href'))
    match = _POSTBACK.search(script) or _OPTIONS.search(script)
    if not match:
        return None
    return match[2], match[4]


def _opaque(prefix, target, argument):
    return prefix + '-' + hashlib.sha256((target + '\0' + argument).encode()).hexdigest()[:16]


def _owner(service):
    user = getattr(getattr(service, 'browser', None), 'api_user', None) or {}
    value = user.get('UsrId')
    return value if type(value) is int and value > 0 else None


class MessageList:
    def __init__(self, service, parse_messages, base):
        if not re.fullmatch(r'https://www\.lectio\.dk/lectio/[1-9][0-9]*/', base):
            raise ValueError('Ugyldig Lectio-skole.')
        self.service, self.parse_messages, self.base = service, parse_messages, base

    def _inspect(self, soup):
        if not isinstance(soup, BeautifulSoup):
            soup = BeautifulSoup(str(soup), 'html.parser')
        table = soup.select_one('table[id$=threadGV]')
        if table is None:
            raise ValueError('Beskedlisten kunne ikke læses. Opdatér forbindelsen.')
        rows = {}
        for row in table.select('tr'):
            anchor = row.select_one('a[id$="_ch"]')
            match = re.search(r'_MC_\$_(\d+)', anchor.get('onclick', '')) if anchor else None
            checkbox = row.select_one('input[id$=threadCB][name]')
            if not match or not _enabled(checkbox):
                continue
            image = row.select_one('img[id$="_flagId"]')
            flag = str(image.get('src', '')).lower() if image else ''
            image = row.select_one('img[id$="_readId"]')
            read = str(image.get('src', '')).lower() if image else ''
            image = row.select_one('img[id$="_hiddenId"]')
            hidden = str(image.get('src', '')).lower() if image else ''
            flag_state = True if 'flagon' in flag else False if 'flagoff' in flag else None
            read_state = False if 'munread' in read else True if 'mread' in read else None
            deleted_state = True if any(x in hidden for x in ('undelete', 'restore')) else False if 'delete' in hidden else None
            actions = {}
            for kind, suffix in [('read', 'MobilLæstBtn'), ('flag', 'MobilFlagBtn'), ('delete', 'MobilSletBtn')]:
                target = _postback(row.select_one('a[id$="' + suffix + '"]'))
                if target:
                    actions[kind] = target
            rows[match[1]] = dict(name=checkbox['name'], value=checkbox.get('value', 'on'),
                                  read=read_state, flagged=flag_state, deleted=deleted_state, actions=actions)
        search = soup.select_one('input[id$=SPSearchText_tb][name]')
        search_target = _postback(soup.select_one('a[id$=SPSearchBtn]'))
        all_read = _postback(soup.select_one('a[id$=MarkReadButton]'))
        show_node = soup.select_one('[id$=ShowHiddenMessages] a') or soup.select_one('a[id$=ShowHiddenMessagesMobile]')
        show_target = _postback(show_node)
        mobile = soup.select_one('a[id$=ShowHiddenMessagesMobile]')
        hidden_label = _text(mobile).lower()
        show_deleted = ('skjul' in hidden_label or 'vis ikke' in hidden_label) if mobile is not None else None
        sorts, pages = {}, {}
        table_target = table.get('id', '').replace('_', '$')
        for node in table.select('a[href],a[onclick],input[type=image][onclick]'):
            target = _postback(node)
            if not target or target[0] != table_target:
                continue
            argument = target[1]
            if argument.startswith('Sort$'):
                key = _opaque('sort', *target)
                label = _SORT_LABELS.get(argument[5:]) or _text(node) or _text(node.find_parent('th'))
                if label:
                    sorts[key] = dict(target=target, label=label)
            elif re.fullmatch(r'Page\$(?:[1-9][0-9]*|First|Last|Next|Prev|Previous)', argument, re.I):
                key = _opaque('page', *target)
                pages[key] = dict(target=target, label=_text(node) or {'Next': 'Næste', 'Prev': 'Forrige', 'First': 'Første', 'Last': 'Sidste'}.get(argument[5:], argument[5:]))
        select = soup.select_one('select[id$=MarkChkDD]')
        options = {option.get('value', '') for option in select.select('option') if _enabled(option)} if _enabled(select) else set()
        bulk = {}
        for ident, (label, option) in _BULK.items():
            kind = 'read' if ident in {'read', 'unread'} else 'flag' if ident in {'flag', 'unflag'} else 'delete'
            state = 'read' if kind == 'read' else 'flagged' if kind == 'flag' else 'deleted'
            if option in options and any(kind in row['actions'] and row[state] is not None for row in rows.values()):
                bulk[ident] = dict(label=label, kind=kind)
        return dict(soup=soup, rows=rows, search=search['name'] if _enabled(search) and search_target else None,
                    search_target=search_target, query=search.get('value', '') if search else '',
                    all_read=all_read, show_target=show_target, show_deleted=show_deleted,
                    sorts=sorts, pages=pages, bulk=bulk)

    def _clean(self, soup):
        soup = copy.deepcopy(soup)
        for node in soup.select('table[id$=threadGV] input[type=checkbox]'):
            node.attrs.pop('checked', None)
        select = soup.select_one('select[id$=MarkChkDD]')
        if select is not None:
            for option in select.select('option'):
                option.attrs.pop('selected', None)
                if option.get('value') == '-1':
                    option['selected'] = 'selected'
        return soup

    def _publish(self, soup, url, state):
        private = self._inspect(soup)
        data = self.parse_messages(str(soup))
        private.update(state=state.copy(), owner=_owner(self.service))
        token = self.service.keep_form(soup, url, 'message-list')
        self.service.forms[token]['message_list'] = private
        data.update(list_token=token, folder=state['folder'], query=private['query'], sort=state.get('sort', ''),
                    show_deleted=private['show_deleted'] if private['show_deleted'] is not None else state.get('show_deleted', False))
        data['controls'] = dict(can_search=bool(private['search']), can_show_deleted=bool(private['show_target']),
            can_mark_all_read=bool(private['all_read']), can_select=bool(private['rows']),
            sorts=[dict(value='', label='Lectios rækkefølge')] + [dict(value=key, label=item['label']) for key, item in private['sorts'].items()],
            bulk_actions=[dict(id=key, label=item['label'], destructive=key == 'delete') for key, item in private['bulk'].items()],
            pages=[dict(id=key, label=item['label']) for key, item in private['pages'].items()])
        for thread in data['threads']:
            row = private['rows'].get(str(thread['id']))
            thread['selectable'] = row is not None
            if row is not None:
                if row['flagged'] is not None:
                    thread['flagged'] = row['flagged']
                if row['deleted'] is not None:
                    thread['deleted'] = row['deleted']
        self.service.folders.update(str(folder['id']) for folder in data['folders'])
        self.service.thread_ids.update(str(thread['id']) for thread in data['threads'])
        # The hover preview reads only threads the list shows as read, and a new date means a new reply.
        states = getattr(self.service, 'thread_states', None)
        if isinstance(states, dict):
            states.update((str(thread['id']), (bool(thread.get('unread')), str(thread.get('date', '')))) for thread in data['threads'])
        return data

    async def load(self, body):
        if not isinstance(body, dict):
            raise ValueError('Ugyldigt beskedfilter.')
        folder = str(body.get('folder', '-70'))
        if folder not in self.service.folders:
            raise ValueError('Ukendt beskedmappe.')
        query, sort, show_deleted = body.get('query', ''), body.get('sort', ''), body.get('show_deleted', False)
        if not isinstance(query, str) or len(query) > 500 or '\0' in query or not isinstance(sort, str) or not isinstance(show_deleted, bool):
            raise ValueError('Ugyldigt beskedfilter.')
        url = urljoin(self.base, 'beskeder2.aspx?' + urlencode(dict(mappeid=folder)))
        soup = await self.service.fetch(url)
        private = self._inspect(soup)
        if sort and sort not in private['sorts']:
            raise ValueError('Sorteringen findes ikke i denne beskedmappe.')
        if query != private['query']:
            if not private['search']:
                raise ValueError('Lectio tilbyder ikke søgning i denne beskedmappe.')
            soup = await self.service.post(self._clean(soup), url, *private['search_target'], {private['search']: query})
            private = self._inspect(soup)
        if show_deleted != (private['show_deleted'] or False):
            if not private['show_target']:
                raise ValueError('Lectio tilbyder ikke visning af slettede i denne beskedmappe.')
            soup = await self.service.post(self._clean(soup), url, *private['show_target'])
            private = self._inspect(soup)
        if sort:
            if sort not in private['sorts'] and not private['rows']:
                # Empty filtered grids omit their sortable headers. There is no
                # ordering to apply and no advertised postback to invent.
                sort = ''
            elif sort not in private['sorts']:
                raise ValueError('Sorteringen findes ikke i denne beskedmappe.')
            else:
                soup = await self.service.post(self._clean(soup), url, *private['sorts'][sort]['target'])
        return self._publish(soup, url, dict(folder=folder, query=query, sort=sort, show_deleted=show_deleted))

    async def action(self, body):
        if not isinstance(body, dict):
            raise ValueError('Ugyldig beskedhandling.')
        token, action, ids = str(body.get('token', '')), str(body.get('action', '')), body.get('ids', [])
        form = self.service.form(token, 'message-list')
        private = form.get('message_list')
        if not private or private['owner'] is None or private['owner'] != _owner(self.service):
            raise ValueError('Beskedlisten tilhører et andet login. Opdatér listen.')
        if not isinstance(ids, list) or len(ids) > 200 or any(not isinstance(ident, str) or ident not in private['rows'] for ident in ids):
            raise ValueError('Vælg kun beskeder fra den viste liste.')
        ids = list(dict.fromkeys(ids))
        if action == 'mark-all-read':
            target = private['all_read']
        elif action in private['pages']:
            target = private['pages'][action]['target']
        elif action in private['bulk'] and ids:
            target = None
        else:
            raise ValueError('Handlingen findes ikke i den viste beskedliste.')
        if action == 'mark-all-read' and not target:
            raise ValueError('Lectio tilbyder ikke denne handling i beskedmappen.')
        self.service.forms.pop(token, None)
        soup, url = self._clean(form['soup']), form['url']
        if target:
            soup = await self.service.post(soup, url, *target)
            if private['owner'] != _owner(self.service):
                raise ValueError('Lectio-kontoen blev ændret. Opdatér beskedlisten.')
            return self._publish(soup, url, private['state'])
        kind = private['bulk'][action]['kind']
        state_key = 'read' if kind == 'read' else 'flagged' if kind == 'flag' else 'deleted'
        wanted = action in {'read', 'flag', 'delete'}
        confirmed = skipped = 0
        current = private
        try:
            for ident in ids:
                if private['owner'] != _owner(self.service):
                    raise ValueError('Lectio-kontoen blev ændret.')
                row = current['rows'].get(ident)
                if row is None or kind not in row['actions'] or row[state_key] is None:
                    raise ValueError('En valgt besked er ikke længere tilgængelig i listen.')
                if row[state_key] == wanted:
                    skipped += 1
                    continue
                soup = await self.service.post(self._clean(soup), url, *row['actions'][kind])
                if private['owner'] != _owner(self.service):
                    raise ValueError('Lectio-kontoen blev ændret.')
                current = self._inspect(soup)
                updated = current['rows'].get(ident)
                if (updated is None and kind == 'delete') or (updated is not None and updated[state_key] == wanted):
                    confirmed += 1
                else:
                    raise ValueError('Lectio bekræftede ikke beskedens nye status.')
        except Exception as exc:
            raise ValueError(f'{confirmed} ændringer er bekræftet. {skipped} beskeder havde allerede den valgte status. '
                             'Resten er ikke udført, eller resultatet af den seneste handling er ukendt. '
                             'Opdatér listen før et nyt forsøg.') from exc
        data = self._publish(soup, url, private['state'])
        data['action_result'] = dict(confirmed=confirmed, skipped=skipped)
        return data
