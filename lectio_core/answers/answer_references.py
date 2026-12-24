"""Keep retrieval evidence internal and omit provenance from coursework documents.

The policy (the user's, since the first version): no source sections, source lists, file names or "ifølge bogen" in
the documents; the app's internal evidence stays. Two rules on top of it, the same in every run:

1. a reference is removed whole: a link the model wrote as its own sentence after the sentence it supports
   ("… blev grundlagt i 1990. [Anmeldelse](https://…).") or in parentheses goes with its punctuation and its blue
   look, never leaving its label behind as a sentence ("… i 1990. Anmeldelse."); a label that is part of the
   sentence ("som vist i [filmen](https://…)") stays as plain black text; no relationship is left without its link;
2. when the sheet or the task's own instruction asks for source references (source_label: "kildehenvis", "angiv
   kilder", "cite your sources", "indica las fuentes" …), they are kept, written the way a student does: a short
   source name in parentheses after the sentence it supports, "(Kilde: Danmarks Statistik)", a Word hyperlink on
   the name. The model is told so (source_instruction) and the guard writes every reference in that one form.
"""
from difflib import SequenceMatcher
import copy
import re

DOCUMENT_SOURCE_POLICY_VERSION = 5

REFERENCE_INSTRUCTION = '''KILDER I DOKUMENTER:
Brugeren ønsker aldrig kildeafsnit, kildelister, kildehenvisninger, kilde-URL'er,
filnavne eller beskrivelser af, hvor oplysningerne blev hentet, i dokumenterne.
Skriv selve det faglige svar direkte. Undlad også proveniens som "ifølge bogen",
"hentet fra" eller "fundet i", og skriv aldrig kildens navn efter en sætning som henvisning
(fx »… on TikTok. Spectrum News«). Returnér altid document_source_ids: [].
Denne visningsregel gælder alle fag. Besvar fortsat faglige spørgsmål om fx
kildekritik, og bevar lærerens konkrete spørgsmål. Brug stadig materialet til
faglig kontrol; appens interne kildegrundlag og citations-felt bevares.
'''

_REFERENCE_HEADING = r'(?:(?:anvendte|brugte)\s+)?(?:kilder|kildeliste|kildehenvisninger|litteraturliste|referencer|sources|references|bibliography)'
_PROVENANCE_LINE = re.compile(r'^(?:kilder?|sources?|kildegrundlag|kildehenvisninger|hentet fra|fundet i|læst i|materialegrundlag)\s*[:–—-]\s*\S',re.I)
_LINK = re.compile(r'\[([^\[\]\n]+)\]\((https?://[^\s()]+(?:\([^\s()]*\))?[^\s()]*)\)')

# ---------------------------------------------------------------- does the task ask for sources?

# A request for source references in the sheet's or the instruction's own words, with the label a student writes in
# that language. Words, not a list of tasks: any sheet that says so is covered.
_REQUESTS = (
    ('Kilde', r'kildehenvis\w*|\bkildeangiv\w*|\bangiv\w*\s+(?:\w+\s+){0,2}kilde\w*|\bhusk\s+(?:\w+\s+){0,3}kilde\w*'
              r'|\bhenvis\w*\s+til\s+(?:\w+\s+){0,2}kilde\w*|\bskriv\w*\s+(?:\w+\s+){0,2}kilde\w*\s+på'),
    ('Source', r'\bcite\s+(?:\w+\s+){0,2}sources?\b|\bcite\s+where\b|\b(?:reference|list|state|include|give|add|acknowledge)\s+'
               r'(?:\w+\s+){0,2}sources\b|\bsource\s+references?\b|\breferences?\s+to\s+(?:\w+\s+){0,2}sources\b'
               r'|\bcitez\s+(?:\w+\s+){0,2}sources\b|\bindiquez\s+(?:\w+\s+){0,2}sources\b'),
    ('Fuente', r'\b(?:indica|cita|menciona|incluye|añade|señala)\w*\s+(?:\w+\s+){0,2}fuentes?\b'),
    ('Quelle', r'\bquellen?(?:angaben?|\s+angeben|\s+nennen)\b|\b(?:gib|gebt|nenne|nennt)\w*\s+(?:\w+\s+){0,2}quellen?\b'),
)
_NEGATION = re.compile(r'(?i)\b(?:ikke|ingen|aldrig|uden|not|no|never|without|sin|keine?n?|nicht|ohne|pas|sans)\b')


# The user's standing wish is "aldrig kildehenvisninger" in documents. Keeping references when the sheet itself asks
# for them ("I skal kildehenvise hver gang") is built but stays off until the user says yes to it (asked 16.11.2026).
CITE_WHEN_ASKED = False


def source_label(*texts):
    """The label of a source reference ("Kilde", "Source", "Fuente", "Quelle") when one of the texts asks for source
    references, else ''. "Der skal ikke angives kilder" asks for none. Always '' while CITE_WHEN_ASKED is off."""
    if not CITE_WHEN_ASKED:
        return ''
    for text in texts:
        for sentence in re.split(r'(?<=[.!?\n])\s+', str(text or '')):
            for label, pattern in _REQUESTS:
                for match in re.finditer(pattern, sentence, re.I):
                    if not _NEGATION.search(sentence[max(0, match.start() - 30):match.end()]):
                        return label
    return ''


def task_source_label(sources=(), paths=()):
    """source_label of the tasks' own text (sources of kind opgave/case) and of their Word sheets (paths)."""
    texts = [s.get('text') for s in sources or () if s.get('source_kind') in ('opgave', 'case') and not s.get('error')]
    for path in paths or ():
        try:
            from docx import Document
            texts.append('\n'.join(''.join(p.xpath('.//w:t/text()')) for p in Document(str(path)).element.body.iter(
                '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p')))
        except Exception:
            continue
    return source_label(*texts)


def source_instruction(label):
    """What the model is told when the task asks for sources (label from source_label); '' otherwise."""
    if not label:
        return ''
    return ('\n\nKILDEHENVISNINGER ØNSKET AF OPGAVEN: Opgavearket eller opgavens instruktion beder selv om kildehenvisninger. '
            'Det går her forud for KILDER I DOKUMENTER: Skriv efter hver sætning, der bygger på en bestemt kilde, kildens korte navn i '
            f'parentes som Markdown-link, sådan: »… steg med 4 procent i 2023 ({label}: [Danmarks Statistik](https://www.dst.dk/…)).« '
            'Kun kilder, du faktisk har brugt og har adressen på. Ingen kildeliste, intet kildeafsnit, ingen filnavne og ingen interne '
            'kilde-ID\'er; skriv aldrig kildens navn som en sætning for sig.')


def found_link_instruction(web):
    """What the model is told when it may search the web for this lesson (web): what it finds there and uses gets
    its link, on a "Link:" line the guard keeps (worksheet_rules.LINK_REQUEST); '' otherwise."""
    if not web:
        return ''
    return ('\n\nLINK TIL DET, DU FINDER PÅ NETTET (går her forud for KILDER I DOKUMENTER): Beder opgaven dig finde noget selv '
            '(en reklame, en artikel, en video, en virksomheds side, et eksempel, aktuelle tal), så find det med websøgningen; '
            'brug ikke bogens eget eksempel i stedet. Lige under den sætning, hvor du præsenterer det fundne, står en linje '
            'for sig af præcis denne form: »Link: https://…« med den nøjagtige adresse på netop den side, du fandt og bruger. '
            'Én Link-linje pr. fundet ting, kun adresser websøgningen faktisk gav dig; opfind eller gæt aldrig en adresse. '
            'Fandt du ingen brugbar side, så skriv ingen Link-linje og sig det i missing. Bogen, lærerens materiale og almen '
            'viden får stadig ingen henvisning.')


# ---------------------------------------------------------------- where a reference stands in its sentence

_JOIN = re.compile(r'\s*(?:,|;|&|/|og|and|y|e|und|et)\s*', re.I)
_CUE = re.compile(r'(?i)(?:(?<!\w)(?:kilder?|kildehenvisning|sources?|fuentes?|quellen?|références?|references?|referencer)\s*:\s*'
                  r'|(?<!\w)(?:se|jf\.|cf\.|see|véase|siehe|voir|via)\s+)$')
_END = re.compile(r'([.!?…]["”»’]*)(\s+)$')
_START = re.compile(r'^\s*(?:[-*•]\s*|\d+[.)]\s*)?$')
_AFTER = re.compile(r'[ \t]*[.;!?]?["”»’]*')


def reference_groups(text, links):
    """The references among the links of a line of text. links: [(start, end)] of each link in text, in order.

    Returns [dict(members, remove=(a, b), cite=(a, b, before, after))]: members are the indexes of the links that
    stand together as one reference ("[A](…), [B](…)."); remove is the span that goes when references are removed
    (keeping the supported sentence's own full stop); cite is the span replaced by before + the links + after when
    they are written as "(Kilde: …)". A link whose label is part of a sentence is in no group."""
    found, index = [], 0
    while index < len(links):
        last = index
        while last + 1 < len(links) and _JOIN.fullmatch(text[links[last][1]:links[last + 1][0]]):
            last += 1
        members, start, end = list(range(index, last + 1)), links[index][0], links[last][1]
        index = last + 1
        cue = _CUE.search(text[:start])
        lead = cue.start() if cue else start
        before, after = text[:lead], text[end:]
        opening, closing = re.search(r'\(\s*$', before), re.match(r'\s*\)', after)
        if opening and closing:
            # "(Kilde: [A](…))", "([A](…))": the parentheses go with it.
            left = len(before[:opening.start()].rstrip())
            found.append(dict(members=members, remove=(left, end + closing.end()),
                              cite=(opening.start(), end + closing.end(), '(', ')')))
            continue
        tail = _AFTER.match(after)
        rest = after[tail.end():]
        if rest.strip() and not (rest[:1].isspace() and not rest.lstrip()[:1].islower()):
            continue  # the sentence goes on after the link: its label is part of it
        stop = end + tail.end()
        sentence = _END.search(before)
        if sentence:
            # "… i 1990. [Anmeldelse](…)." -> "… i 1990." or "… i 1990 (Kilde: Anmeldelse)."
            mark = sentence.start(1)
            found.append(dict(members=members, remove=(sentence.end(1), stop),
                              cite=(mark, stop, ' (', ')' + sentence.group(1))))
        elif _START.match(before):
            # A line that is only the reference ("- [NPS](…)", "Kilde: [NPS](…)").
            found.append(dict(members=members, remove=(len(before), stop), cite=(lead, stop, '(', ')')))
    return found


def _url_key(url):
    return str(url or '').strip().rstrip('.,;:)').rstrip('/')


def _settle_line(line, label='', keep=()):
    """One line of Markdown with its references settled: removed whole (no label), or written "(Kilde: [A](…))"
    (label). A link to a kept URL (the teacher's) stays as it is; any other link whose label is part of its sentence
    becomes its words (removed) or stays a link (label)."""
    matches = [m for m in _LINK.finditer(line) if _url_key(m[2]) not in keep]
    if not matches:
        return line
    groups = reference_groups(line, [(m.start(), m.end()) for m in matches])
    grouped = {i for group in groups for i in group['members']}
    edits = []
    for group in groups:
        if label:
            a, b, before, after = group['cite']
            links = ', '.join('[%s](%s)' % (matches[i][1], matches[i][2]) for i in group['members'])
            edits.append((a, b, before + label + ': ' + links + after))
        else:
            edits.append((*group['remove'], ''))
    for index, match in enumerate(matches):
        if index not in grouped and not label:
            edits.append((match.start(), match.end(), match[1]))
    for a, b, value in sorted(edits, reverse=True):
        line = line[:a] + value + line[b:]
    return line


# ---------------------------------------------------------------- text (the answer's Markdown)

def without_reference_sections(value):
    """Remove generated reference sections, retaining any following answer section.

    A section ends at the next heading that is no deeper and at the next question, however it is written: the answers
    after it are no sources. A bold or plain "Kilder" line is no heading, so any heading ends its list."""
    from lectio_core.answers.question_formatting import is_question_prompt
    text=str(value or '')
    matches=list(re.finditer(r'(?mi)^[ \t]*(?:(#{1,6})[ \t]+|\*\*)?'+_REFERENCE_HEADING+r'[ \t]*(?:\*\*)?:?[ \t]*$',text))
    for match in reversed(matches):
        heading=re.compile(r'#{1,'+str(len(match[1] or '######'))+r'}[ \t]+')
        end=next((match.end()+line.start() for line in re.finditer(r'(?m)^.+$',text[match.end():])
                  if heading.match(line[0]) or is_question_prompt(line[0])),len(text))
        text=text[:match.start()]+text[end:]
    return text.rstrip()


def document_references(context,result):
    """Compatibility for saved/recovery callers; evidence itself stays untouched."""
    return []


def reference_markdown(references):
    return ''


_URL=re.compile(r'https?://[^\s<>"\]”]+')


def teacher_urls(sources=(),paths=()):
    """URLs the teacher put in the assignment itself (task text or the worksheet's own links).

    The source policy removes provenance the AI adds; the teacher's links are part of the
    assignment template and must stay usable in the answer.
    """
    urls=set()
    for source in sources or ():
        if source.get('source_kind') not in ('opgave','case') or source.get('error'):continue
        urls.update(_url_key(m[0]) for m in _URL.finditer(str(source.get('text') or '')))
        urls.update(_url_key(r.get('url')) for r in source.get('embedded_references') or [] if r.get('url'))
    for path in paths or ():
        import zipfile
        try:
            from lectio_core.tasks.material_references import document_links
            from lectio_core.foundation.archives import checked_office_zip
            with checked_office_zip(path) as archive:urls.update(_url_key(r.get('url')) for r in document_links(archive))
        except Exception:continue
    urls.discard('')
    return frozenset(urls)


def _without_links(text,keep=(),label=''):
    from lectio_core.worksheets.worksheet_rules import LINK_REQUEST
    if LINK_REQUEST.match(str(text).replace('**','')):return text
    keep={_url_key(url) for url in keep}
    text=_settle_line(text,label,keep)
    kept=[]
    def protect(match):
        kept.append(match[0]);return '\x00%d\x00'%(len(kept)-1)
    # The teacher's URLs, and the references kept as links (label), are not stripped below.
    text=_LINK.sub(lambda m:protect(m) if label or _url_key(m[2]) in keep else m[0],text)
    if keep:text=_URL.sub(lambda m:protect(m) if _url_key(m[0]) in keep else m[0],text)
    text=_strip_links(text)
    return re.sub('\x00(\\d+)\x00',lambda m:kept[int(m[1])],text) if kept else text


def _strip_links(text):
    text=re.sub(r'(?i)\b(?:vurderingen|svaret|besvarelsen|analysen|dette afsnit)\s+(?:følger|bygger på|er baseret på|tager udgangspunkt i)\s+(?:bogen|bogens|materialet|kilden|kilderne|kapitlet|udgiverens|den vedlagte)\b[^.!?]*[.!?]\s*','',text)
    text=re.sub(r'(?i)^ifølge\s+(?:bogen|bogafsnittet|opgaveteksten|casen|kilden|materialet)\b\s*','Her ',text)
    text=re.sub(r'(?i)\bifølge\s+(?:bogen|bogafsnittet|opgaveteksten|casen|kilden|materialet)\b\s*','',text)
    prefix=re.match(r'(?i)^(?:bogen|bogafsnittet|opgaveteksten|casen|kilden|materialet)\s+(?:viser|forklarer|beskriver|oplyser),?\s+(?:at\s+)?',text)
    if prefix:text=text[prefix.end():];text=text[:1].upper()+text[1:]
    text=re.sub(r'(?i)\bse videoen\.\s*','',text)
    text=re.sub(r'\[([^\]\n]+)\]\(https?://[^\s)]+\)',r'\1',text)
    text=re.sub(r'\(\s*https?://[^\s)]+\s*\)', '', text)
    text=re.sub(r'https?://[^\s<>\]]+', '', text)
    return re.sub(r'[ \t]+([.,;:!?])',r'\1',re.sub(r'[ \t]{2,}',' ',text)).rstrip()


def without_document_references(value,label=''):
    """The answer's Markdown without provenance; references removed whole, or kept as "(Kilde: …)" when the task asks
    for them (label from source_label)."""
    from lectio_core.answers.question_formatting import is_question_prompt
    lines=[];fenced=False;requested=False
    for line in without_reference_sections(value).splitlines():
        # Code blocks (fx an ASCII diagram) keep every space and character.
        if line.lstrip().startswith('```'):fenced=not fenced;lines.append(line);continue
        if fenced:lines.append(line);continue
        plain=re.sub(r'^\s*(?:#{1,6}\s+|[-*]\s+)','',line).replace('**','').strip()
        from lectio_core.worksheets.worksheet_rules import LINK_REQUEST
        if LINK_REQUEST.match(plain) or (requested and (_URL.search(line) or _LINK.search(line))):
            lines.append(line);requested=not bool(_URL.search(line));continue
        if plain:requested=False
        # A "Kilde: [NPS](…)" line is a reference the task asked for: it is written "(Kilde: NPS)" below.
        if _PROVENANCE_LINE.match(plain) and not (label and _LINK.search(line)):continue
        # Links that are part of an assigned question remain usable.
        if is_question_prompt(plain) or re.match(r'^\s*#{1,6}\s+',line):lines.append(line);continue
        cleaned=_without_links(line,label=label)
        # A line that was only a reference is gone, not left as a bullet or an empty line.
        if line.strip() and _START.match(cleaned) and cleaned.strip()!=line.strip():continue
        lines.append(cleaned)
    return '\n'.join(lines).rstrip()


# ---------------------------------------------------------------- the Word document

W='{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
_R='{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'
_HYPERLINK='http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink'
LINK_COLOUR='0563C1'  # the link colour word_links gives a hyperlink's words


def _replace_visible_text(node,original,cleaned,direct=False):
    """Remove reference text across split runs without flattening formatting.

    direct: original was read from the paragraph's own runs only (settle_paragraph); a text box or field inside a run
    has text of its own, which is then left out here too, or the offsets would fall on the wrong letters."""
    texts=node.xpath('./w:r/w:t|./w:hyperlink/w:r/w:t' if direct else './/w:t');replacements=[]
    for kind,a,b,c,d in SequenceMatcher(None,original,cleaned,autojunk=False).get_opcodes():
        if kind!='equal':replacements.append((a,b,cleaned[c:d]))
    edges=[];offset=0
    for text in texts:edges.append((offset,offset+len(text.text or '')));offset=edges[-1][1]
    linked=lambda i:bool(texts[i].xpath('ancestor::w:hyperlink'))
    def home(at):
        """The text a pure insertion goes into: the one it stands in or that ends at it (typing in Word takes the
        letters before), at the very start the first; at a link's end the plain text after it ("(Kilde: [A])")."""
        found=next((i for i,(a,b) in enumerate(edges) if a<at<=b),0 if at==0 else len(edges)-1)
        after=next((i for i,(a,b) in enumerate(edges) if a==at<b),None)
        return after if after is not None and at==edges[found][1] and linked(found) and not linked(after) else found
    # As a range, a pure insertion at a run's edge or the paragraph's start or end touched no text and was lost.
    homes={start:home(start) for start,stop,_ in replacements if start==stop}
    offset=0
    for index,text in enumerate(texts):
        value=text.text or '';end=offset+len(value);pieces=[];cursor=offset
        for start,stop,replacement in replacements:
            if start==stop:
                if homes[start]!=index:continue
            elif stop<=offset or start>=end:continue
            pieces.append(value[max(cursor,offset)-offset:max(start,offset)-offset])
            if start>=offset:pieces.append(replacement)
            cursor=max(cursor,min(stop,end))
        pieces.append(value[cursor-offset:]);text.text=''.join(pieces);offset=end


def _link_look_off(run):
    """A run reads as plain text: no link colour, underline or Hyperlink style."""
    props=run.find(W+'rPr')
    if props is None:return
    for node in list(props):
        if node.tag in (W+'u',) or (node.tag==W+'rStyle' and node.get(W+'val')=='Hyperlink') \
                or (node.tag==W+'color' and str(node.get(W+'val','')).upper()==LINK_COLOUR):
            props.remove(node)


def _dead_link(run):
    """A run that still looks like a link but is none: the words of a link whose hyperlink was taken off."""
    return run.getparent().tag!=W+'hyperlink' and bool(run.xpath('./w:rPr/w:color[translate(@w:val,"abcdef","ABCDEF")="%s"]'%LINK_COLOUR))


def _simple(paragraph):
    """A paragraph of plain runs and hyperlinks only (each run holding text alone), which can be written anew."""
    for child in paragraph:
        if child.tag in (W+'pPr',W+'proofErr'):continue
        runs=[child] if child.tag==W+'r' else list(child) if child.tag==W+'hyperlink' else None
        if runs is None:return False
        for run in runs:
            if run.tag==W+'proofErr':continue
            if run.tag!=W+'r' or any(part.tag not in (W+'rPr',W+'t') for part in run):return False
    return True


def settle_paragraph(paragraph,document,label='',keep_urls=()):
    """The paragraph's references settled (the module's rules 1 and 2). Returns True when it changed."""
    keep={_url_key(url) for url in keep_urls}
    chars=[]  # [character, run, hyperlink element or None, plain]
    for child in paragraph:
        if child.tag in (W+'r',W+'hyperlink'):
            for run in ([child] if child.tag==W+'r' else child.findall(W+'r')):
                for character in ''.join(run.xpath('./w:t/text()')):
                    chars.append([character,run,child if child.tag==W+'hyperlink' else None,False])
    def external(link):
        relation=document.part.rels.get(link.get(_R+'id')) if link is not None and link.get(_R+'id') else None
        return relation if relation is not None and relation.is_external and _url_key(relation.target_ref) not in keep else None
    links,at=[],0
    while at<len(chars):
        link,run=chars[at][2],chars[at][1]
        live=external(link) is not None
        if not live and not (link is None and _dead_link(run)):at+=1;continue
        end=at
        while end<len(chars) and (chars[end][2] is link if live else chars[end][1] is run):end+=1
        links.append((at,end,live));at=end
    if not links:return False
    from lxml import etree
    original=etree.tostring(paragraph)
    text=''.join(c[0] for c in chars)
    groups=reference_groups(text,[(a,b) for a,b,_ in links])
    grouped={i for group in groups for i in group['members']}
    def plain_like(position):
        source=next((chars[i] for i in range(min(position,len(chars))-1,-1,-1) if chars[i][2] is None and not _dead_link(chars[i][1])),None) \
            or next((c for c in chars if c[2] is None and not _dead_link(c[1])),None) or chars[max(0,min(position,len(chars)-1))]
        return lambda value:[[character,source[1],None,True] for character in value]
    edits=[]
    for group in groups:
        live=[links[i] for i in group['members'] if links[i][2]]
        if label and live:
            a,b,before,after=group['cite'];make=plain_like(a);middle=[]
            for index,(start,end,_) in enumerate(live):
                if index:middle+=make(', ')
                middle+=[list(c) for c in chars[start:end]]
            edits.append((a,b,make(before+label+': ')+middle+make(after)))
        else:
            edits.append((*group['remove'],[]))
    for index,(start,end,live) in enumerate(links):
        if index in grouped or (label and live):continue
        # A label that is part of its sentence stays as its words, plain and black.
        edits.append((start,end,[[c[0],c[1],None,True] for c in chars[start:end]]))
    for a,b,value in sorted(edits,key=lambda edit:edit[0],reverse=True):chars[a:b]=value
    if not _simple(paragraph):
        # Fields, tabs or pictures in the paragraph: only the words change, the runs stay.
        new=''.join(c[0] for c in chars)
        _replace_visible_text(paragraph,text,new,direct=True)
        for link in paragraph.findall(W+'hyperlink'):
            if external(link) is not None and not label:
                parent,position=paragraph,paragraph.index(link)
                for run in list(link):parent.insert(position,run);position+=1
                parent.remove(link)
        for run in paragraph.iter(W+'r'):
            if run.getparent().tag!=W+'hyperlink':_link_look_off(run)
        return etree.tostring(paragraph)!=original
    from docx.oxml import OxmlElement
    for child in list(paragraph):
        if child.tag in (W+'r',W+'hyperlink',W+'proofErr'):paragraph.remove(child)
    # Runs are made anew per stretch of one look (run properties after the link look is taken off) and one link, so
    # neighbouring words of the same look are one run and a second pass writes the same paragraph.
    looks,pieces,current={},[],None
    for character,run,link,plain in chars:
        if (id(run),plain) not in looks:
            shell=copy.deepcopy(run)
            for part in list(shell):
                if part.tag!=W+'rPr':shell.remove(part)
            if plain:_link_look_off(shell)
            looks[id(run),plain]=(shell,etree.tostring(shell.find(W+'rPr')) if shell.find(W+'rPr') is not None else b'')
        shell,look=looks[id(run),plain]
        key=(look,id(link))
        if current is None or current[0]!=key:current=[key,shell,link,''];pieces.append(current)
        current[3]+=character
    wrapper,last_link=None,None
    for _,shell,link,value in pieces:
        new=copy.deepcopy(shell)
        node=OxmlElement('w:t');node.text=value;node.set('{http://www.w3.org/XML/1998/namespace}space','preserve');new.append(node)
        if link is None:paragraph.append(new);wrapper=last_link=None;continue
        if link is not last_link:
            wrapper=OxmlElement('w:hyperlink')
            for key,value in link.attrib.items():wrapper.set(key,value)
            paragraph.append(wrapper);last_link=link
        wrapper.append(new)
    return etree.tostring(paragraph)!=original


def _in_reading_prefix(document):
    """The assigned reading copied before the tasks (reading_documents): the book's own words, never touched."""
    from lectio_core.books.reading_documents import _START as start,_END as end
    inside,active=set(),False
    for node in document.element.body:
        names={b.get(W+'name') for b in node.iter(W+'bookmarkStart')}
        if start in names:active=True
        if active:inside.update(node.iter(W+'p'))
        if end in names:break
    return inside


def drop_orphan_links(document):
    """External hyperlink relationships no hyperlink uses any more are removed from the package. Returns how many."""
    used={value for node in document.element.iter() for key,value in node.attrib.items() if key.startswith(_R)}
    gone=[key for key,relation in document.part.rels.items() if relation.reltype==_HYPERLINK and relation.is_external and key not in used]
    for key in gone:document.part.rels.pop(key)
    return len(gone)


# The sheet's own line that asks for a link may stand without its colon ("Titel", "Link", "Hvad reklamen lover").
_LINK_LINE=re.compile(r'(?i)\s*(?:[-•*–]\s*|\d+[.)]\s*|[a-zæøå]\)\s*)?(?:links?|urls?|enlaces?|liens?)\s*')


def requested_document_urls(document):
    """The URL in a requested Link field is answer content, even under the no-provenance policy."""
    from lectio_core.worksheets.worksheet_rules import LINK_REQUEST
    found=set()
    for node in document.element.body.iter(W+'p'):
        text=''.join(node.xpath('.//w:t/text()'))
        if not (LINK_REQUEST.match(text.replace('**','')) or _LINK_LINE.fullmatch(text)):continue
        target=node
        if not _URL.search(text) and not node.xpath('.//w:hyperlink'):
            following=node.getnext()
            while following is not None and following.tag==W+'p' and not ''.join(following.xpath('.//w:t/text()')).strip():following=following.getnext()
            if following is not None and following.tag==W+'p':target=following
        found.update(_url_key(m[0]) for m in _URL.finditer(''.join(target.xpath('.//w:t/text()'))))
        for link in target.iter(W+'hyperlink'):
            rel=document.part.rels.get(link.get(_R+'id'))
            if rel and rel.reltype==_HYPERLINK:found.add(_url_key(rel.target_ref))
    return found


def settle_document_references(document,label='',keep_urls=(),skip=None):
    """Every paragraph's references settled (body and cells), except skip(paragraph) -> True and the assigned
    reading; a paragraph that was only a reference goes. Orphaned link relationships go. Returns how many changed."""
    reading=_in_reading_prefix(document);changed=0
    keep_urls=set(keep_urls)|requested_document_urls(document)
    for node in list(document.element.body.iter(W+'p')):
        if node in reading or (skip is not None and skip(node)):continue
        before=''.join(node.xpath('.//w:t/text()'))
        if not settle_paragraph(node,document,label,keep_urls):continue
        changed+=1
        if before.strip() and not ''.join(node.xpath('.//w:t/text()')).strip() and not node.xpath('.//w:drawing|.//w:pict|.//w:br'):
            parent=node.getparent()
            if not (parent.tag==W+'tc' and len(parent.findall(W+'p'))==1):parent.remove(node)
    drop_orphan_links(document)
    return changed


def strip_document_references(document,question_texts=(),*,answer=False,keep_urls=(),label='',sheet=()):
    """Provenance out of the document; in an answer, references settled (removed whole, or "(Kilde: …)" when the task
    asks for sources: label). A list of sources ends as in without_reference_sections.

    sheet: the line keys of the teacher's sheet the answer stands on, whose sources before its questions stay."""
    from docx.text.paragraph import Paragraph
    from docx.oxml.ns import qn
    from lectio_core.answers.question_formatting import question_key,is_question_prompt,line_key
    keep_urls=set(keep_urls)|requested_document_urls(document)
    changed=0;known={question_key(text) for text in question_texts}
    nodes=list(document.element.body)
    def level(node):
        if node.tag!=qn('w:p'):return None
        name=Paragraph(node,document).style.name
        match=re.fullmatch(r'Heading ([1-9])',name)
        return int(match[1]) if match else None
    def question(node):
        text=''.join(node.xpath('.//w:t/text()'))
        return question_key(text) in known or is_question_prompt(text)
    if answer:
        section=[];gone=[];prefix=_in_reading_prefix(document)
        for node in nodes:
            if node.tag==qn('w:sectPr'):continue
            # The assigned reading is the book's own text: its "Kilder" section stays.
            if any(paragraph in prefix for paragraph in node.iter(qn('w:p'))):continue
            text=''.join(node.xpath('.//w:t/text()')).strip()
            if node.tag==qn('w:p') and re.fullmatch(_REFERENCE_HEADING+r'\s*:?',text,re.I):
                gone+=section;section=[node];depth=level(node) or 9;own=line_key(text) in sheet
            elif section and any(question(paragraph) for paragraph in node.iter(qn('w:p'))):
                gone+=[] if own else section;section=[]
            elif section and (node_level:=level(node)) is not None and node_level<=depth:gone+=section;section=[]
            elif section:section.append(node)
        for node in gone+section:document.element.body.remove(node);changed+=1
    reading=_in_reading_prefix(document)
    for node in list(document.element.body.xpath('.//w:p')):
        if node in reading:continue
        text=''.join(node.xpath('.//w:t/text()'))
        # "Kilde: NPS" on its own line goes, unless it is a linked reference the task asked for.
        if _PROVENANCE_LINE.match(text.strip()) and not (label and answer and node.xpath('.//w:hyperlink')):
            parent=node.getparent()
            if parent.tag==qn('w:tc') and len(parent.findall(qn('w:p')))==1:
                Paragraph(node,document).clear()
            else:parent.remove(node)
            changed+=1;continue
    if answer:
        changed+=settle_document_references(document,label,keep_urls,skip=question)
        for node in list(document.element.body.xpath('.//w:p')):
            if node in reading or node.getparent() is None or question(node):continue
            text=''.join(node.xpath('.//w:t/text()'))
            cleaned=_without_links(text,keep_urls,label)
            # A leading italic book title is a source attribution, not answer prose.
            if re.match(r'(?i)^ifølge\s+',cleaned):
                runs=Paragraph(node,document).runs;book=''
                for run in runs:
                    if run.italic:book+=run.text
                    elif book:break
                if book and cleaned.casefold().startswith(('ifølge '+book.strip()).casefold()):
                    cleaned='Her '+cleaned[len('Ifølge '+book.strip()):].lstrip()
            if cleaned!=text:_replace_visible_text(node,text,cleaned);changed+=1
    return changed
