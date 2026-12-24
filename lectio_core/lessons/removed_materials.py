"""A task follows the material it came from.

When the teacher takes a PowerPoint or a task sheet off a lesson, or puts another file in its place that no longer
holds the task, the tasks read from it are no longer the lesson's work: they leave the lesson with their task
sheets and answers. They come back by themselves, without AI, when the lesson gives the same task again.

Nothing is deleted. A task set aside keeps its whole record (``superseded_task_receipts`` with the reason
``material_removed_by_teacher``) and its files stay where they are on disk; they are only no longer the lesson's.

A task is set aside only on what the lesson page itself says:

* the reading is whole (no error, and the page's sections were told apart),
* the task came from a material: a task on a slide from its presentation, a task sheet from its file,
* the lesson the answer was made from showed that material as the teacher's own link, on a line of its own
  (a file the app found itself in a book, an earlier lesson or the team's documents is never on such a line),
* the new reading has neither the link's address, its name on any link, nor its name as a line of the page
  (a link that could not be read is still there), or it has the link as another, readable file,
* the new reading no longer gives the task, under its own name or with the same words under a new heading
  (the same task from a file uploaded again stays),
* and a second whole reading, at least CONFIRM_SECONDS later, says the same: one odd page is not the teacher.

What a reading found is written down on the answer with its evidence (``material_removal_seen``), because the
lesson an answer was made from is replaced as soon as new work is queued for it.

A task written in the teacher's own text is not covered here: a corrected typo would take an answer away.
"""
import copy
import json
import re
from datetime import datetime
from difflib import SequenceMatcher

from lectio_core.lessons.module_text import SIZE_NOTE, _plain
from lectio_core.tasks.processed_tasks import is_task, plain, task_key

REMOVED = 'material_removed_by_teacher'
CONFIRM_SECONDS = 20
BUSY = ('queued', 'preparing', 'running')
SAME_WORDS = 0.8
# A link with one of these was found by the app (in a book, inside another material, in an earlier lesson, as
# background); the lesson page never showed it.
FOUND_BY_APP = ('generated_book_source', 'ibog_discovered_link', 'origin_materials', 'reference_role',
                'continuation_reference', 'continuation_supporting', 'source_module_url')
FILE_FIELDS = ('worksheet_files', 'excel_files', 'presentation_files')
_SIZE_AFTER = re.compile(r'\s+' + SIZE_NOTE + r'$', re.I)
_BOOKKEEPING = ('retired_reason', 'removed_material', 'removed_at', 'removed_item_files', 'not_returned')


def clean_read(lesson):
    """A whole reading of the lesson page: not a failed one, and not one whose sections could not be told apart."""
    return isinstance(lesson, dict) and not lesson.get('error') and lesson.get('sections_known') is True


def busy(item):
    """The answer, or a task's PowerPoint, is waiting or being made: nothing is taken out or put back under it."""
    jobs = item.get('presentation_jobs')
    return item.get('status') in BUSY or isinstance(jobs, dict) and any(isinstance(job, dict) and job.get('status') == 'running' for job in jobs.values())


def material_name(title):
    """A material's name as compared: no bullet, case or extra spaces, and without Lectio's size note after it."""
    return _SIZE_AFTER.sub('', _plain(title))


def task_origin(task):
    """What ties a task to a material of the lesson: ('name', …) for a task on a slide, ('url', …) for a task sheet."""
    if task.get('task_kind') == 'slide_assignment' and task.get('slide_source_title'):
        return 'name', material_name(task['slide_source_title'])
    if task.get('assignment_material_url'):
        return 'url', str(task['assignment_material_url'])
    return None


def page_lines(lesson):
    """Every line the lesson page shows: the lines that are only a link, and the lines of the teacher's texts."""
    lines = [str(line) for line in lesson.get('link_lines') or []]
    for key in ('note', 'homework_text', 'other_text'):
        lines += str(lesson.get(key) or '').splitlines()
    return {material_name(line) for line in lines} - {''}


def own_material(lesson, origin):
    """The material the task came from (title, url, digest), when the lesson page itself showed it on a line of its own."""
    kind, value = origin
    lines = None
    for link in lesson.get('links') or []:
        if not isinstance(link, dict) or not link.get('direct_module_link') or any(link.get(mark) for mark in FOUND_BY_APP):
            continue
        if value != (material_name(link.get('title')) if kind == 'name' else str(link.get('url') or '')):
            continue
        if lines is None:
            lines = page_lines(lesson)
        if material_name(link.get('title')) in lines:
            return dict(title=str(link.get('title') or ''), url=str(link.get('url') or ''), digest=str(link.get('content_digest') or ''))
    return None


def _links(lesson, material):
    """The lesson's links with the material's address or name (also one that could not be read)."""
    name, url = material_name(material.get('title')), str(material.get('url') or '')
    return [link for link in lesson.get('links') or []
            if isinstance(link, dict) and ((url and str(link.get('url') or '') == url) or (name and material_name(link.get('title')) == name))]


def linked(lesson, material):
    return bool(_links(lesson, material))


def on_lesson(lesson, material):
    """The lesson still has the material in any form: as a link, or its name as a line of the page."""
    name = material_name(material.get('title'))
    return linked(lesson, material) or bool(name) and name in page_lines(lesson)


def replaced(lesson, material):
    """The lesson links to the material as another file than the one the task was read from, and that file was read."""
    stamp = str(material.get('digest') or '')
    links = _links(lesson, material)
    return bool(stamp and links) and all(not link.get('error') and str(link.get('text') or '').strip()
                                         and link.get('content_digest') and link['content_digest'] != stamp for link in links)


def off_lesson(lesson, material):
    """The file the task was read from is no longer the lesson's: taken off it, or another file stands in its place."""
    return not on_lesson(lesson, material) or replaced(lesson, material)


def gone_from_lesson(item, lesson):
    """(receipt, material) for each saved task whose own material the new reading no longer has as it was.

    Cheap, so it can run on every reading; whether the lesson still gives the task is checked afterwards."""
    if not clean_read(lesson):
        return []
    made = item.get('payload') or {}
    found = []
    for receipt in item.get('task_receipts') or []:
        origin = task_origin(receipt.get('task') or {})
        material = own_material(made, origin) if origin else None
        if material and off_lesson(lesson, material):
            found.append((receipt, material))
    return found


def note_gone(item, lesson, moment):
    """Write down, with its evidence, each saved task whose material this whole reading no longer has.

    A note stays while the task is saved and the material is still gone, also after the answer's own copy of the
    lesson was replaced by new work. Returns whether the notes changed."""
    if not clean_read(lesson):
        return False
    seen = item.get('material_removal_seen') or {}
    saved = {task_key(receipt['task']) for receipt in item.get('task_receipts') or []}
    notes = {key: note for key, note in seen.items() if isinstance(note, dict) and key in saved and off_lesson(lesson, note)}
    for receipt, material in gone_from_lesson(item, lesson):
        notes.setdefault(task_key(receipt['task']), dict(material, first=moment.isoformat()))
    if notes == seen:
        return False
    if notes:
        item['material_removal_seen'] = notes
    else:
        item.pop('material_removal_seen', None)
    return True


def still_given(task, given):
    """The lesson gives the task: under its own name, or the same words under a new heading."""
    if task_key(task) in given:
        return True
    words = plain(task.get('text'))
    return bool(words) and any(source.get('task_kind') == task.get('task_kind')
                               and SequenceMatcher(None, words, plain(source.get('text'))).ratio() >= SAME_WORDS for source in given.values())


def check_notes(item, given, version, moment):
    """Compare every note with what this version of the lesson gives. A task still given is marked so (and not looked
    at again until the lesson changes); one that stopped being given starts its wait now. Returns whether a note changed."""
    notes = item.get('material_removal_seen') or {}
    tasks = {task_key(receipt['task']): receipt['task'] for receipt in item.get('task_receipts') or []}
    changed = False
    for key, note in notes.items():
        if note.get('given') == version or key not in tasks:
            continue
        if still_given(tasks[key], given):
            note['given'] = version
            changed = True
        elif 'given' in note:
            del note['given']
            note['first'] = moment.isoformat()
            changed = True
    return changed


def open_notes(item, version):
    """Notes not yet settled for this version of the lesson."""
    return [note for note in (item.get('material_removal_seen') or {}).values() if isinstance(note, dict) and note.get('given') != version]


def confirmed(item, moment, wait=CONFIRM_SECONDS):
    """(receipt, material) for each task the lesson no longer gives, whose material a whole reading at least `wait`
    seconds ago also found gone. Call after check_notes."""
    notes = item.get('material_removal_seen') or {}
    pairs = []
    for receipt in item.get('task_receipts') or []:
        note = notes.get(task_key(receipt['task']))
        if not isinstance(note, dict) or note.get('given'):
            continue
        try:
            age = (moment - datetime.fromisoformat(note.get('first'))).total_seconds()
        except (TypeError, ValueError):
            continue
        if age >= wait:
            pairs.append((receipt, {key: note.get(key, '') for key in ('title', 'url', 'digest')}))
    return pairs


def returned_to_lesson(item, lesson):
    """The records set aside whose material the new reading links to (again, or still as another file)."""
    if not clean_read(lesson):
        return []
    current = {task_key(receipt['task']) for receipt in item.get('task_receipts') or []}
    return [record for record in item.get('superseded_task_receipts') or []
            if record.get('retired_reason') == REMOVED and task_key(record['task']) not in current
            and linked(lesson, record.get('removed_material') or {})]


def same_task(saved, given):
    """The task the lesson gives now is the one that was saved: the same words, not a new task under the old name."""
    return plain(saved.get('text')) == plain(given.get('text'))


def _paths(receipt):
    files = [file.get('path') for field in FILE_FIELDS for file in receipt.get(field) or [] if isinstance(file, dict)]
    return {str(path) for path in [receipt.get('word'), receipt.get('text'), *files] if path}


def kept_paths(item):
    """Every file the answer still points to."""
    paths = {path for receipt in item.get('task_receipts') or [] for path in _paths(receipt)}
    return paths | {str(item[field]) for field in ('word', 'text') if item.get(field)}


def _page_key(task):
    """The task as the page names it (presentation_jobs, making_tasks)."""
    return json.dumps([task.get('source_file') or '', task.get('title') or ''], ensure_ascii=False, separators=(',', ':'))


def set_aside(item, pairs, lesson, moment):
    """Take the tasks out of the answer. Returns their records as kept in superseded_task_receipts.

    An answer left without any task becomes the lesson's empty record again, holding the lesson as it is now."""
    retired = [receipt for receipt, _ in pairs]
    gone = {task_key(receipt['task']) for receipt in retired}
    if not gone:
        return []
    item['task_receipts'] = [receipt for receipt in item.get('task_receipts') or [] if task_key(receipt['task']) not in gone]
    remaining = item['task_receipts']
    still = {path for receipt in remaining for path in _paths(receipt)}
    lost = {path for receipt in retired for path in _paths(receipt)} - still
    records = [dict(copy.deepcopy(receipt), retired_reason=REMOVED, removed_at=moment,
                    removed_material=dict(title=str(material.get('title') or ''), url=str(material.get('url') or ''),
                                          digest=str(material.get('digest') or ''), replaced=linked(lesson, material)))
               for receipt, material in pairs]
    # The answer's own lists of files lose the tasks' files too; each record keeps its entries, so they return as they were.
    for field in (*FILE_FIELDS, 'word_files'):
        if not isinstance(item.get(field), list):
            continue
        kept = []
        for file in item[field]:
            path = str(file.get('path') or '') if isinstance(file, dict) else ''
            named = isinstance(file, dict) and bool(file.get('task_title')) and task_key(file) in gone and path not in still
            if not (path in lost or named):
                kept.append(file)
                continue
            owner = next((record for record in records if path in _paths(record) or file.get('task_title') and task_key(file) == task_key(record['task'])), records[0])
            owner.setdefault('removed_item_files', {}).setdefault(field, []).append(copy.deepcopy(file))
        item[field] = kept
    item.setdefault('superseded_task_receipts', []).extend(records)
    if item.get('task_sources'):
        item['task_sources'] = [task for task in item['task_sources'] if task_key(task) not in gone]
    for payload in (item.get('payload'), item.get('observed_payload')):
        if isinstance(payload, dict) and payload.get('_task_scope_sources'):
            payload['_task_scope_sources'] = [source for source in payload['_task_scope_sources'] if not (is_task(source) and task_key(source) in gone)]
    jobs = item.get('presentation_jobs')
    if isinstance(jobs, dict):
        for receipt in retired:
            jobs.pop(_page_key(receipt['task']), None)
    if str(item.get('word') or '') in lost or str(item.get('text') or '') in lost:
        heir = next((receipt for receipt in remaining if receipt.get('word')), {})
        item.update(word=heir.get('word', ''), text=heir.get('text', ''), answer=heir.get('answer', ''))
    kept_gaps = {gap for receipt in remaining for gap in receipt.get('missing') or []}
    own_gaps = {gap for receipt in retired for gap in receipt.get('missing') or []} - kept_gaps
    item['missing'] = [gap for gap in item.get('missing') or [] if gap not in own_gaps]
    seen = item.get('material_removal_seen') or {}
    for key in gone:
        seen.pop(key, None)
    if not seen:
        item.pop('material_removal_seen', None)
    if not remaining:
        for key in ('pending_new_payload', 'pending_new_manual', 'pending_redo', 'pending_auto_refresh', 'silent_revision'):
            item.pop(key, None)
        item.update(status='ready', answer='', word='', text='', word_files=[], worksheet_files=[], excel_files=[], presentation_files=[],
                    sources=[], task_sources=[], missing=[], error='', material_changed=False,
                    payload=copy.deepcopy(lesson), observed_payload=copy.deepcopy(lesson))
        for field in ('title', 'subject'):
            if lesson.get(field):
                item[field] = lesson[field]
    elif item.get('status') in ('missing', 'error') and not item.get('error') and not item['missing'] and all(receipt.get('complete') for receipt in remaining):
        item['status'] = 'done'
    item['updated'] = moment
    return records


def bring_back(item, records, moment):
    """Put tasks set aside back into the answer, as they were. Returns the receipts now active again."""
    back = [record for record in records if any(record is kept for kept in item.get('superseded_task_receipts') or [])]
    if not back:
        return []
    item['superseded_task_receipts'] = [kept for kept in item['superseded_task_receipts'] if not any(kept is record for record in back)]
    receipts = item.setdefault('task_receipts', [])
    restored = []
    for record in back:
        receipt = {key: value for key, value in record.items() if key not in _BOOKKEEPING}
        receipts.append(receipt)
        restored.append(receipt)
        task = receipt['task']
        tasks = item.setdefault('task_sources', [])
        if not any(task_key(known) == task_key(task) for known in tasks):
            tasks.append(copy.deepcopy(task))
        files = dict(record.get('removed_item_files') or {})
        for field in FILE_FIELDS:
            files.setdefault(field, [])
            files[field] = list(files[field]) + [file for file in receipt.get(field) or [] if not any(file.get('path') == known.get('path') for known in files[field])]
        for field, entries in files.items():
            known = item.setdefault(field, [])
            known += [copy.deepcopy(file) for file in entries if isinstance(file, dict) and not any(file.get('path') == one.get('path') for one in known)]
        if receipt.get('word') and not item.get('word'):
            item.update(word=receipt['word'], text=receipt.get('text', ''), answer=receipt.get('answer', ''))
        item['missing'] = list(dict.fromkeys([*(item.get('missing') or []), *(receipt.get('missing') or [])]))
    if not busy(item) and not item.get('error'):
        item['status'] = 'done' if all(receipt.get('complete') for receipt in receipts) else 'missing'
    item['updated'] = moment
    return restored
