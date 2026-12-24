"""A module's whole context as plain text, ready to copy (Indstillinger → Kontekst).

The text is built from the same context the answer writer gets (build_context): the teacher's own words,
then every material that was read, each under its own heading. Nothing is rewritten or shortened here.
"""
import re

_FIGURE_NOTICE='Selve figuren er vedhæftet til AI'


def _clean(value):
    return str(value or '').replace('\r\n','\n').strip()


def _section(heading,text):
    text=_clean(text)
    return heading+'\n'+text if text else ''


def _source_block(source):
    title=_clean(source.get('title')) or 'Materiale'
    lines=['### '+title]
    kind=_clean(source.get('source_kind'))
    if kind:lines.append('Type: '+kind)
    if _clean(source.get('url')):lines.append('Link: '+_clean(source['url']))
    # Only the file's name: the folder is local, and a downloaded copy is just called "original".
    name=_clean(source.get('file')).rsplit('/',1)[-1]
    if name and name.rsplit('.',1)[0]!='original' and name!=title:lines.append('Fil: '+name)
    if _clean(source.get('pages')):lines.append('Sider: '+_clean(source['pages']))
    if _clean(source.get('notice')):lines.append('Bemærkning: '+_clean(source['notice']))
    if _clean(source.get('error')):lines.append('Kunne ikke læses: '+_clean(source['error']))
    text=_clean(source.get('text'))
    if text:lines.extend(['',text])
    return '\n'.join(lines)


def _is_figure(source):
    return bool(source.get('figure_path')) or (not _clean(source.get('text')) and _FIGURE_NOTICE in str(source.get('notice') or ''))


_LOGIN=re.compile(r'(?i)\blog(?:ge)?\s?ind?\b|\blogin\b|\badgang\b')


def missing_materials(context):
    """Materials the context names but could not read, each with why. `login`: signing in on its site may fix it."""
    missing=[]
    for source in context.get('sources') or []:
        if not isinstance(source,dict) or not _clean(source.get('error')) or _clean(source.get('text')):continue
        url=_clean(source.get('url'));error=_clean(source['error'])
        missing.append({'title':_clean(source.get('title')) or 'Materiale','url':url,'error':error,
                        'login':url.startswith('https://') and bool(_LOGIN.search(error))})
    return missing


def context_text(context,*,when='',teacher='',room='',stale=False):
    """The module's context as one text: a header, the teacher's words, and every material in full."""
    background=context.get('module_background') or {}
    field=lambda name:_clean(context.get(name)) or _clean(background.get(name))
    header=['# '+(_clean(context.get('title')) or 'Modul')]
    for label,value in (('Fag',context.get('subject')),('Tid',when),('Lærer',teacher),('Lokale',room)):
        if _clean(value):header.append(label+': '+_clean(value))
    if stale:header.append('Bemærk: Lectio kunne ikke opdateres; dette er senest gemte modulmateriale.')
    if _clean(context.get('notice')):header.append('Bemærk: '+_clean(context['notice']))
    parts=['\n'.join(header)]
    note,homework,other=field('teacher_note'),field('homework'),field('other_content')
    parts.extend(filter(None,[_section('## Note',note),_section('## Lektier',homework),_section('## Øvrigt indhold',other)]))
    # A task scope or a description (an assignment) is not in the three fields above.
    instructions=_clean(context.get('instructions'))
    if instructions and not (note or homework or other):parts.append(_section('## Opgave',instructions))
    group=context.get('student_group') or {}
    if _clean(group.get('assigned_topic')):parts.append(_section('## Din gruppes emne',group['assigned_topic']))
    sources=[s for s in context.get('sources') or [] if isinstance(s,dict)]
    figures=[s for s in sources if _is_figure(s)]
    materials=[s for s in sources if not _is_figure(s)]
    if materials:parts.append('## Materialer\n\n'+'\n\n'.join(_source_block(s) for s in materials))
    if figures:
        parts.append('## Figurer (billeder, kan ikke kopieres som tekst)\n'+'\n'.join('- '+(_clean(s.get('title')) or 'Figur') for s in figures))
    return '\n\n'.join(parts).strip()+'\n'
