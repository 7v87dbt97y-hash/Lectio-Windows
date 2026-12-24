"""A chat context made to fit in the one message a provider takes.

Google's Antigravity CLI (Gemini) cuts a message off after about 191 000 bytes without saying so to the app. The
chat's question stands last in the context, so a lesson with many work files or long materials lost exactly the
question: Gemini answered "Hvad vil du gerne have hjælp til?" or said the message was cut. Here the long texts of
the context are shortened, the longest first, until the whole message fits, and the context says that it was done.
"""
import copy
import json

GEMINI_MESSAGE_BYTES = 180_000   # measured: the message is cut at about 191 400 bytes; this leaves room for the notes around it
STEPS = (30_000, 20_000, 12_000, 8_000, 5_000, 3_000, 1_800, 1_000, 500)
# The texts that may be shortened, as (list in the context, field), the least needed first: the module chat's, and
# those of Chat in the side menu, which has other names for them.
FIELDS = (('saved_answers', 'answer'), ('editable_files', 'text'), ('sources', 'text'),
          ('videoer', 'undertekster'), ('vedhæftede_filer', 'tekst'), ('kilder', 'tekst'))
MARK = ' … [afkortet for at passe i én besked]'
NOTICE = 'Nogle lange tekster i konteksten er afkortet for at passe i én besked. Sig det kort, hvis svaret afhænger af noget, der mangler.'


def size(value):
    return len(json.dumps(value, ensure_ascii=False).encode('utf-8'))


def fitted(context, room, keep=None):
    """The context as it is when it fits in room bytes, else a copy with its long texts shortened until it does.

    keep(list name, entry) says which entries are left whole as long as anything else can give way (the file the
    student is working in). The conversation, the question and everything short are never touched. If nothing
    more can be shortened, the context is returned as short as it got.
    """
    if size(context) <= room:
        return context
    value = copy.deepcopy(context)
    value['shortened_notice'] = NOTICE
    for spare in (True, False):
        for step in STEPS:
            for name, field in FIELDS:
                for entry in value.get(name) or []:
                    text = entry.get(field) if isinstance(entry, dict) else None
                    if not isinstance(text, str) or len(text) <= step + len(MARK):
                        continue
                    if spare and keep is not None and keep(name, entry):
                        continue
                    entry[field] = text[:step] + MARK
                if size(value) <= room:
                    return value
    return value
