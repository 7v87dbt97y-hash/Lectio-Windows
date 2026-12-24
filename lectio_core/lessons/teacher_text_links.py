"""Web addresses the teacher typed as plain text in the lesson ("Om Amalie Skram: https://…"), as the lesson's links.

Lectio only links what the teacher inserted as a link; an address pasted into the text stays text and was never shown
as a card. Each address becomes one link, with the label in front of it as its title. "(ikke lektie)" after it keeps
the link visible but marks it as background, never homework to read and answer.
"""
import re

from lectio_core.tasks.material_references import clean_link, public_reference_url

# The role of a link the teacher marked "(ikke lektie)"; kept in BACKGROUND_ROLES in the app.
NOT_HOMEWORK_ROLE='not_homework'
_URL=re.compile(r'(?i)\bhttps?://[^\s<>"\'«»]+')
# "(ikke lektie)", "ikke obligatorisk", "(frivilligt)", "til orientering": shown, not homework.
_NOT_HOMEWORK=re.compile(r'(?i)^[\s(\[–-]*(?:ikke\s+(?:en\s+)?(?:lektie|lektier|obligatorisk|pensum)|frivillig[t]?(?:\s+læsning)?|til\s+orientering)[\s)\]!.]*$')
# "Om Amalie Skram: https://…" or "Kilde – https://…": a short label and a separator before the address ending its line.
_LABEL=re.compile(r'^(?P<label>[^:\n]{1,80}?)\s*[:–-]\s*$')
_FIELDS=(('note','other'),('homework_text','homework'),('other_text','other'))


# The address without the sentence's punctuation, keeping a bracket that belongs to it (one rule for all links).
_clean=clean_link


def same_page_key(url):
    """One key for one address however Lectio or the teacher wrote it: http/https, a trailing slash and an empty "#" do not differ."""
    url=re.sub(r'(?i)^https?://','',str(url or '').strip())
    host,_,rest=url.partition('/')
    return (host.casefold()+('/'+rest if rest else '')).rstrip('#/')


def teacher_text_links(item):
    """The links an item's own text adds: every public address not already among its links, once.

    Returns ModuleLink fields as dicts. http is opened as https, like every other link the app opens.
    """
    urls=[link.get('url') if isinstance(link,dict) else getattr(link,'url','') for link in item.get('links') or []]
    known={same_page_key(url) for url in urls if url}
    # "…/alfabet-og-udtale/" in the text is the page Lectio already links as "…/alfabet-og-udtale/#Udtaleregler".
    pages={key.split('#')[0].rstrip('/') for key in known}
    found=[]
    for field,section in _FIELDS:
        lines=str(item.get(field) or '').splitlines()
        for index,line in enumerate(lines):
            for match in _URL.finditer(line):
                url=_clean(match.group())
                if not public_reference_url(url):continue
                url=re.sub(r'(?i)^http://','https://',url)
                key=same_page_key(url)
                if key in known or '#' not in key and key in pages:continue
                known.add(key);pages.add(key.split('#')[0].rstrip('/'))
                before=line[:match.start()];after=line[match.start()+len(_clean(match.group())):]
                marked=bool(_NOT_HOMEWORK.match(after))
                # A title only from a label before an address that ends the line; a sentence around it is no title.
                label=_LABEL.match(before.strip()) if marked or not after.strip(' .,;:!?') else None
                title=' '.join(label['label'].split()) if label else ''
                if re.fullmatch(r'(?i)(?:link|se|læs|her|tryk|klik|gå\s+ind)(?:\s+(?:her|på|link))?',title):title=''  # "Link: …", "tryk: …" are only the link
                following=next((l for l in lines[index+1:] if l.strip()),'')
                background=marked or bool(_NOT_HOMEWORK.match(following))
                found.append(dict(title=title or url,url=url,section='other' if background else section,direct_module_link=True,
                                  text_link=True,reference_role=NOT_HOMEWORK_ROLE if background else ''))
    return found


def with_teacher_text_links(item):
    """An item (fx a saved lesson) with the addresses in its text as links; the item itself is not changed."""
    added=teacher_text_links(item)
    return dict(item,links=list(item.get('links') or [])+added) if added else item
