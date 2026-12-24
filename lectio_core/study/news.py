"""Two small helps: new hand-ins in Lectio, and exercises answered before."""
import re

MANY = 3
KEEP = 30


class AssignmentNews:
    """Says once when a hand-in turns up that was not in the list before. The first reading ever is not news, and neither
    is an old one that shows because Lectio's own filter was changed: its deadline has passed."""

    def __init__(self, store, notify, subject_of):
        self.store, self.notify, self.subject_of = store, notify, subject_of

    def known_before(self, ids):
        """The hand-ins the app has saved already, so the first round after the update has something to compare with."""
        def work(data):
            if data['assignments'] is None and ids:
                data['assignments'] = dict(known=sorted(set(map(str, ids))), news=[])
        self.store.change(work)

    def seen(self, rows, now):
        rows = [row for row in rows if row.get('id')]
        state = self.store.data['assignments']
        known = None if state is None else set(state['known'])
        fresh = [] if known is None else [row for row in rows if str(row['id']) not in known]
        if known is not None and not fresh:
            return []
        new = [row for row in fresh if str(row.get('deadline_iso') or '') >= now.isoformat(timespec='minutes') and row.get('status_kind') != 'submitted']

        def work(data):
            before = data['assignments'] or dict(known=[], news=[])
            data['assignments'] = dict(known=sorted(set(before['known']) | {str(row['id']) for row in rows}),
                                       news=([dict(id=str(row['id']), title=str(row.get('title') or ''), subject=self.subject_of(str(row.get('subject') or '')),
                                                   deadline=str(row.get('deadline') or ''), deadline_iso=str(row.get('deadline_iso') or ''), found=now.isoformat(timespec='minutes'))
                                              for row in new]+before['news'])[:KEEP])
        self.store.change(work)
        if self.store.data['notices']:
            from lectio_core.app import notice_text
            if len(new) > MANY:
                self.notify(*notice_text.assignments_many(len(new)), 'assignments', '')
            else:
                for row in new:
                    self.notify(*notice_text.assignment_new(row.get('title'), self.subject_of(str(row.get('subject') or '')), row.get('deadline')), 'assignment-'+str(row['id']), '')
        return new


def _number(title):
    match = re.search(r'\d+(?:\.\d+)+', str(title or ''))
    return match[0] if match else ''


def answer_part(answer, title):
    """The part of an answer that belongs to one exercise, by its number in a heading; '' when it cannot be told apart."""
    number, lines = _number(title), str(answer or '').splitlines()
    if not number:
        return ''
    own = re.compile(r'^\W*(?:(?:opgave|case)\s+)?'+re.escape(number)+r'(?![\d.]*\d)', re.I)
    other = re.compile(r'^(?:#{1,3}\s|\W*(?:(?:opgave|case)\s+)\d+(?:\.\d+)*|\W*\d+\.\d+\b)', re.I)
    start = next((index for index, line in enumerate(lines) if len(line) < 200 and own.match(line)), None)
    if start is None:
        return ''
    end = next((index for index in range(start+1, len(lines)) if len(lines[index]) < 200 and other.match(lines[index]) and not own.match(lines[index])), len(lines))
    return '\n'.join(lines[start:end]).strip()


def answered_before(answers, modules, limit=12):
    """Book exercises that stand in several lessons, one of them answered: [{title, url, answered, lessons}]."""
    where = {}
    for module in modules:
        for link in module.get('links') or []:
            if str(link.get('matched_book_reference') or '').startswith('exercise ') and link.get('url') and module.get('url'):
                where.setdefault(link['url'], dict(title=str(link.get('title') or ''), lessons={}))['lessons'][module['url']] = \
                    dict(url=module['url'], title=str(module.get('title') or ''), date=str(module.get('module_date') or ''))
    rows = []
    for url, row in where.items():
        if len(row['lessons']) < 2:
            continue
        done = [item for item in answers if item['url'] in row['lessons'] and item['answer']]
        for item in sorted(done, key=lambda item: item['updated'], reverse=True):
            part = answer_part(item['answer'], row['title'])
            others = [lesson for address, lesson in row['lessons'].items() if address != item['url'] and not any(each['url'] == address for each in done)]
            if part and others:
                rows.append(dict(url=url, title=row['title'], subject=item['subject'], part=part[:12000], answered=row['lessons'][item['url']],
                                 lessons=sorted(others, key=lambda lesson: lesson['date'], reverse=True)))
                break
    return sorted(rows, key=lambda row: row['lessons'][0]['date'], reverse=True)[:limit]
