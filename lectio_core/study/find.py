"""Søg i alt: one local full-text index (SQLite FTS5) of what the app has saved. Everything stays on this Mac.

Each kind of content is a group with a mark (its file's time and size); a group is written again only when its mark has
changed, so a search after the first is a few milliseconds.
"""
import json
import re
import sqlite3
import threading
from pathlib import Path

KINDS = ('module', 'answer', 'assignment', 'file', 'chat', 'training', 'book')
BODY = 60000
VERSION = 1


class SearchAll:
    def __init__(self, path, groups):
        """groups: {name: (mark(), rows())}; a row is (kind, title, subject, date, body, target dict)."""
        self.path, self.groups, self.lock = Path(path), groups, threading.Lock()
        self.base = None

    def _open(self):
        if self.base is None:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            base = sqlite3.connect(self.path, check_same_thread=False)
            try:
                if base.execute('pragma user_version').fetchone()[0] != VERSION:
                    raise sqlite3.DatabaseError('en anden udgave')
            except sqlite3.DatabaseError:
                base.close()
                for ending in ('', '-wal', '-shm', '-journal'):
                    Path(str(self.path)+ending).unlink(missing_ok=True)  # only an index: made again from the app's own data
                base = sqlite3.connect(self.path, check_same_thread=False)
            base.execute('pragma journal_mode=wal')
            base.execute('pragma synchronous=off')
            base.execute("create virtual table if not exists docs using fts5(title, subject, body, kind unindexed, day unindexed, target unindexed, grp unindexed, "
                         "tokenize=\"unicode61 remove_diacritics 0\", prefix='2 3')")
            base.execute('create table if not exists marks(name text primary key, mark text)')
            base.execute(f'pragma user_version={VERSION}')
            base.commit()
            self.base = base
        return self.base

    def refresh(self):
        """Brings the index up to date. Returns the groups that were written again."""
        with self.lock:
            base, done = self._open(), []
            for name, (mark, rows) in self.groups.items():
                try:
                    now = json.dumps(mark())
                    saved = base.execute('select mark from marks where name=?', (name,)).fetchone()
                    if saved and saved[0] == now:
                        continue
                    with base:
                        base.execute('delete from docs where grp=?', (name,))
                        base.executemany('insert into docs(title,subject,body,kind,day,target,grp) values(?,?,?,?,?,?,?)', (
                            (title, subject, str(body)[:BODY], kind, day, json.dumps(target, ensure_ascii=False), name) for kind, title, subject, day, body, target in rows()))
                        base.execute('insert or replace into marks values(?,?)', (name, now))
                    done.append(name)
                except Exception as exc:  # one group that cannot be read never empties the others
                    print('Søg i alt: '+name+' kunne ikke læses:', type(exc).__name__, flush=True)
            return done

    def search(self, text, kind='', limit=6):
        words = re.findall(r'\w+', str(text or ''))[:12]
        if not words:
            return dict(rows=[], counts={})
        wanted = ' '.join('"'+word+'"'+('*' if len(word) > 1 else '') for word in words)
        with self.lock:
            base = self._open()
            counts = dict(base.execute('select kind,count(*) from docs where docs match ? group by kind', (wanted,)).fetchall())
            rows = []
            for each in (kind,) if kind else KINDS:
                if counts.get(each):
                    rows += base.execute("select kind,title,subject,day,target,snippet(docs,2,char(2),char(3),' … ',18),bm25(docs,9,3,1) from docs where docs match ? and kind=? "
                                         'order by 7,day desc limit ?', (wanted, each, 40 if kind else limit)).fetchall()
        keys = ('kind', 'title', 'subject', 'date', 'target', 'text')
        found = [dict(zip(keys, row), score=row[6]) for row in rows]
        for row in found:
            row['target'] = json.loads(row['target'])
        # The kind whose best hit fits best comes first.
        best = {}
        for row in found:
            best[row['kind']] = min(best.get(row['kind'], 0), row['score'])
        found.sort(key=lambda row: (best[row['kind']], KINDS.index(row['kind'])))
        return dict(rows=found, counts=counts)

    def close(self):
        with self.lock:
            if self.base is not None:
                self.base.close()
                self.base = None
