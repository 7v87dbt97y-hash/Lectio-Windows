"""General worksheet rules: classify from evidence, never invent answers or source content."""
import re
from docx.text.paragraph import Paragraph

W='{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
BULLET=re.compile(r'^\s*[-•*–]\s+\S')
LINK_REQUEST=re.compile(r'(?i)^\s*(?:\*\*)?(?:link|url|enlace|lien)\s*:(?:\*\*)?\s*')
FAQ=re.compile(r'(?i)\bFAQ\b[^\n]*["“”«]([^\n]*\?)["”»]?\s*$')
CALC_LABEL=re.compile(r'(?i)^(?:(?:[^:]{1,40}),\s*)?(?:formel|indsatte tal|mellemregninger|resultat)\s*:$')
INTRO=re.compile(r'(?i)^(?:du|i|vi)\s+skal\s+(?:arbejde med|bruge (?:en |et |din |dit )?(?:blyant|papir|pen|computer|lineal)\b)')

WORKSHEET_RULE = '''GENERELLE REGLER FOR OPGAVESVAR:
En kort billedtekst under et billede, typisk med mindre skrift, er materiale, også med ?. Ingen fed, svar eller skriveplads.
En indledning om emnet eller redskaber er ikke en opgave. Kolon alene gør ingen linje til en opgave: den skal meningsfuldt indlede en tilhørende liste, punkter eller spørgsmål.
Korte linjer, som opdeler indholdet uden at være spørgsmål, er mellemoverskrifter. Brug Markdown-overskrifter under opgavetitlens niveau i appens egen tekst, så Word får rigtige overskriftstypografier. Spørgsmål, instruktioner og etiketter med svar efter kolon er ikke mellemoverskrifter. Lærerens eksisterende typografier bevares.
Besvar hvert underspørgsmål og hvert punkt i en opgaves hændelsesliste særskilt: originalt punkt med fed, eget svar direkte under. Aldrig fælles svar før punkterne. Har læreren en boks, skal svarene stå i boksen. Ved én fælles boks gentages hvert underspørgsmål ordret med fed i boksen med dets eget svar under; spørgsmålslinjerne udenfor får instruktion. Ved én boks pr. punkt får hver boks kun det punkts svar.
Behandler svaret flere mærker, personer eller grupper hver for sig, skriv en kort fed etiket for hver ting på sin egen linje og forklaringen under. Udled etiketten af det faktiske indhold, ikke af en fast navneliste.
Del hver beregning op med fede etiketter på egne linjer: Formel:, Indsatte tal:, Mellemregninger:, Resultat:. Gentag for hver delberegning med enhed. Opgavens egne data og produktetiketter bliver samlet før beregningen.
Tegn ønskede diagrammer med lectio-figur. Skriv aldrig en figurtekst uden en faktisk figur. Brug bogens læste figur som forbillede for den navngivne model eller figurtype; angiv manglen, hvis den ikke findes. Gæt ikke udseendet.
Bevar de relevante billeder og sæt dem samlet ved den tekst, de hører til. Et billedfilnavn er ingen erstatning for billedet.
Titlen står kun én gang. Medtag kun den valgte opgave fra en side eller slide; ingen naboopgaver, løse materiale-URL'er eller afklippede tekstlinjer.
Besvar også spørgsmål citeret i opgaven (fx en FAQ), før næste nummererede spørgsmål. En citeret replik i en læsetekst bliver ikke automatisk en opgave.
Citater fra det læste materiale får præcis (l. xx) eller (ll. xx-yy), når materialet har stabile linjer eller linjenumre. Tæl i det læste materiale; opfind aldrig numre fra ombrudt OCR eller egne Word-afsnit. Meld manglende linjegrundlag uden for svaret.
Spørgsmål og svar står ved venstre margen. Svar arver ingen listeindrykning.
I sætningsanalyse står hver originalsætning fed på sin egen linje med dens analyse under; brug samme struktur hele vejen og en fed instruktionslinje. Gentag ikke en samlet tekstblok ovenover.
En Excel-opgave løses helt i Excel, også tekstspørgsmålene, uden en ekstra Word-besvarelse. Tekstsvar står i tekstboksen direkte ved hvert spørgsmål, via task_answers, også når cells er tom. Følg den læste bogs skabelon i bokse øverst på arket, med enkle formler og kontrollér bogens krav. Har arket et felt til hver delopgave (»B.«, »C.«), står delopgavens beregning i sit eget felt, aldrig samlet under arkets sidste felt. Gæt ikke en skabelon, du ikke har læst. Kan en del ikke rummes i arket, angiv præcis den del under missing; opret ikke et ekstra Word-dokument som omgåelse.
Et felt med Link: skal have det efterspurgte faktiske link, som bliver bevaret. Opfind ingen URL; meld det som en mangel, hvis den ikke kan findes.'''


def is_intro(text):
    return bool(INTRO.match(str(text).strip()))


def listed(paragraph):
    return bool(BULLET.match(paragraph.text) or paragraph._p.xpath('./w:pPr/w:numPr/w:numId[@w:val!="0"]'))


def _size(paragraph):
    sizes=[r.font.size for r in paragraph.runs if r.text.strip() and r.font.size]
    if sizes:return max(sizes)
    style=paragraph.style
    while style is not None:
        if style.font.size:return style.font.size
        style=style.base_style
    return None


def is_caption(paragraph, document):
    # Proximity alone is insufficient: a real question can stand immediately below a picture.
    text=paragraph.text.strip()
    if not text or len(text)>240 or listed(paragraph):return False
    previous=paragraph._p.getprevious()
    while previous is not None and previous.tag==W+'p' and not ''.join(previous.xpath('.//w:t/text()')).strip() and not previous.xpath('.//w:drawing|.//w:pict'):
        previous=previous.getprevious()
    # What stands before may be something else than a paragraph or a table (a bookmark, a content control): python-docx
    # gives such an element no "w:" prefix to search by, so the picture is looked for by its full name.
    if previous is None or next(previous.iter(W+'drawing',W+'pict'),None) is None:return False
    if paragraph.style.name.casefold() in ('caption','billedtekst'):return True
    size=_size(paragraph)
    # A file whose body style has another name and id than Normal is measured from its text, as one without a size.
    try:normal=document.styles['Normal'].font.size
    except KeyError:normal=None
    if normal is None:
        # The body size is the size most of the text has; one larger line (a title, a lead) does not set it.
        from collections import Counter
        weights=Counter()
        others=[p for p in document.paragraphs if p is not paragraph and p.text.strip()]
        for p in [p for p in others if len(p.text)>100] or others:
            found=_size(p)
            if found:weights[found]+=len(p.text)
        normal=weights.most_common(1)[0][0] if weights else None
    return bool(size and normal and size<normal)


def _caption_key(text):
    return ' '.join(re.sub(r'[^\w]+',' ',str(text or '').casefold()).split())


def image_caption_keys(image):
    """The keys the image's caption may have. The reader names a picture "<caption> i <page title>", and the page
    title can hold " i " itself ("… hjemme ved dig? i Opgave 18.4: Mælkeforbruget i en familie"), so the caption
    is the title before any one of its " i "; only a line of the task's own text that equals one of them is it."""
    caption=str(image.get('caption') or '').strip()
    title=str(image.get('title') or '').strip()
    found=[caption] if caption else [title[:m.start()] for m in re.finditer(r' i ',title)]
    return {_caption_key(c) for c in found if c.strip() and not re.fullmatch(r'(?i)(?:figur|figure|billede|image)\s*\d*',c.strip())}


def image_captions(source):
    """The lines of a task's text that are the captions of its pictures, known from where each picture and its text
    came from (never guessed from the words): such a line is material, not a question, in every run."""
    keys=set().union(*[image_caption_keys(image) for image in source.get('images') or [] if isinstance(image,dict)])
    keys.discard('')
    return {line.strip() for line in str(source.get('text') or '').splitlines() if line.strip() and _caption_key(line) in keys}


def caption_instructions(sources):
    """The rule for the model when a task's picture has a caption that reads like a question; '' when none has."""
    found=[(str(s.get('title') or 'Opgaven'),line) for s in sources or () if s.get('source_kind') in ('opgave','case') and not s.get('error')
           for line in sorted(image_captions(s))]
    if not found:return ''
    return '\n\nBILLEDTEKSTER: '+' '.join('I »'+title[:80]+'« er »'+line[:160]+'« billedteksten under opgavens billede.' for title,line in found)+(
        ' En billedtekst er materiale, ikke et spørgsmål: skriv ingen overskrift, intet svar og ingen udfyldningslinje til den.')


def _cut_repeat(line, earlier):
    """The line is the start of an earlier line read once more and cut off (a slide's text read twice by OCR, one
    sign misread: "… (genstandsled) 4 og dativobjekt" under "… (genstandsled) Δ og dativobjekt (hensynsled) i …")."""
    import difflib
    a=' '.join(str(line).split());b=' '.join(str(earlier).split())
    if len(a)<25 or len(a)>=len(b)*0.9 or re.search(r'[.!?]["”»]*$',a):return False
    # A table's row, a line to write on and a line with other figures are the task's own: "Variable omkostninger | 60" in
    # the second table is not the start of "Variable omkostninger | 90 | 70" in the first.
    figures=re.findall(r'\d+',a);others=re.findall(r'\d+',b[:len(a)])
    if '|' in a or '__' in a or figures and others and figures!=others:return False
    return difflib.SequenceMatcher(None,a.casefold(),b[:len(a)].casefold()).ratio()>=0.9


def without_source_rests(lines):
    """A task's text without what only came along with it from the page or slide: a cut-off repeat of an earlier
    line, and the loose words after the slide's own source link at its end ("https://…" then "Kugleled", "Drejeled":
    labels of a picture beside the task). Lines of the task itself are never touched."""
    def short(value):
        return re.sub(r'^\s*[-•*–]\s+','',value).strip().casefold()
    def misread(a,b):
        # A short label read twice with a letter lost ("• Prarbejde:" under "Pararbejde:"); never two words that only look alike
        # ("Vosotros" and "Nosotros", "Opgave B" and "Opgave A", "Fordele for køber" and "Fordele for sælger"), never words with figures
        # (data lines differ only in their numbers) and never the same line again (a repeated question is the task's).
        a,b=short(a),short(b)
        return a.endswith(':') and len(a)+1==len(b) and len(b.split())<=3 and not re.search(r'\d',b) and any(b[:i]+b[i+1:]==a for i in range(1,len(b)-1))
    # The slide's footer link after tabs at the end of a task line ("Jeg så, at du gav hende en rose.<tab>https://…")
    # is the page's address, not the task's words (without_loose_urls removes the same from a finished file).
    lines=[re.sub(r'\t+\s*https?://\S+\s*$','',line) for line in lines];kept=[]
    for index,line in enumerate(lines):
        text=line.strip()
        if text and any(_cut_repeat(text,other.strip()) or misread(text,other) for other in kept if other.strip()):continue
        if re.fullmatch(r'https?://\S+',text):
            rest=[l.strip() for l in lines[index+1:] if l.strip()]
            if rest and all(len(l.split())<=3 and not re.search(r'[.!?:]$',l) for l in rest):
                kept.append(line);break
        kept.append(line)
    return kept


def colon_lead(paragraph, following):
    # A colon needs an attached list/question and a meaningful lead, not just punctuation.
    from lectio_core.answers.question_formatting import has_label, is_question_prompt
    text=paragraph.text.strip()
    return bool(text.endswith(':') and len(text.split())>=3 and following is not None
                and (listed(following) or has_label(following.text) or is_question_prompt(following.text))
                and not re.match(r'(?i)^(?:kilde|source|https?|note|nb|obs)\b',text))


def left_margin(paragraph, *, answer=False):
    from docx.shared import Twips
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    paragraph.paragraph_format.left_indent=Twips(0)
    paragraph.paragraph_format.right_indent=Twips(0)
    paragraph.paragraph_format.first_line_indent=Twips(0)
    paragraph.paragraph_format.alignment=WD_ALIGN_PARAGRAPH.LEFT
    if answer:
        props=paragraph._p.get_or_add_pPr()
        # The paragraph's own number or bullet is part of what it says (the teacher's numbered task, a listed
        # point) and stays; only numbering it merely inherits from a list style goes, by numId=0.
        if _style_numbering(paragraph) and not props.findall(W+'numPr'):props.get_or_add_numPr().get_or_add_numId().val=0
    # A line that keeps a Word number or bullet has it at the margin and its words right after it, at the list's
    # own distance. With no indent at all Word carries the words on to its next tab stop ("1.        A …").
    gap=_number_gap(paragraph)
    if gap:
        paragraph.paragraph_format.left_indent=Twips(gap)
        paragraph.paragraph_format.first_line_indent=Twips(-gap)


def _style_numbering(paragraph):
    """The numbering (w:numPr) the paragraph's styles give it, the nearest style first."""
    found=[];style=paragraph.style
    while style is not None:
        found+=style.element.xpath('./w:pPr/w:numPr');style=style.base_style
    return found


def _number_gap(paragraph):
    """The distance (twips) from a Word-numbered line's number to its words, as its list level sets it; None for a
    line without a live Word number or bullet (its own, or one its style gives it)."""
    found=paragraph._p.xpath('./w:pPr/w:numPr') or _style_numbering(paragraph)
    if not found:return None
    own=((found[0].xpath('./w:numId/@w:val') or [None])[0],(found[0].xpath('./w:ilvl/@w:val') or ['0'])[0])
    if own[0] in (None,'0'):return None
    try:
        numbering=paragraph.part.numbering_part.element
        abstract=numbering.xpath(f'./w:num[@w:numId="{own[0]}"]/w:abstractNumId/@w:val')[0]
        level=numbering.xpath(f'./w:abstractNum[@w:abstractNumId="{abstract}"]/w:lvl[@w:ilvl="{own[1]}"]/w:pPr/w:ind')
        hanging=int(level[0].get(W+'hanging') or 0) if level else 0
    except (AttributeError,IndexError,KeyError,NotImplementedError,ValueError):
        hanging=0
    # A list level without a hanging indent of its own gets Word's usual one (0.25").
    return hanging if hanging>0 else 360


def normalize_answers(document, lines, sheet=None):
    """Format explicit answer labels; semantic entity detection belongs to the generation instruction."""
    from lectio_core.answers.question_formatting import _set_bold
    answers=[Paragraph(n,document) for n,r in lines if r=='answer']
    for node,role in lines:
        p=Paragraph(node,document);text=p.text.strip()
        if CALC_LABEL.match(text) or (BULLET.match(text) and text.endswith(':') and len(text.split())<=5):
            _set_bold(p,True)
    # Points written "Label: text" keep their in-line structure in a finished file: whether a label names a thing
    # that should stand on its own line is the generation instruction's (WORKSHEET_RULE), never guessed here.
    for paragraph in answers:
        text=paragraph.text.strip()
        # Normalise only explicit numeric line references; the source is the sole authority for the numbers.
        from lectio_core.answers.answer_references import _replace_visible_text
        # Counted in the letters _replace_visible_text counts in: paragraph.text also has a tab or a line break, which
        # is no w:t, and every later letter fell one place off ("Se<tab>linjerne (l. 1-5)" became "(l.l 1-5)").
        words=''.join(paragraph._p.xpath('.//w:t/text()'))
        corrected=re.sub(r'\(ll?\.\s*(\d+)\s*(?:[-–]\s*(\d+))?\)',
            lambda m:'(ll. '+m[1]+'-'+m[2]+')' if m[2] else '(l. '+m[1]+')',words)
        if corrected!=words:_replace_visible_text(paragraph._p,words,corrected)
        if CALC_LABEL.match(text) or (text.endswith(':') and len(text.split())<=6 and not LINK_REQUEST.match(text)):
            _set_bold(paragraph,True)
        # A rewritten line under its original keeps its indent (answer_look.pair_rewrites).
        from lectio_core.answers.answer_look import is_rewrite
        if not is_rewrite(paragraph):left_margin(paragraph,answer=True)


def separate_subquestions(document, sheet):
    """Repair ordered one-to-one blocks only; ambiguous joint answers must be regenerated."""
    from lectio_core.answers.question_formatting import line_key, is_question_prompt, _set_bold
    from lectio_core.answers.answer_references import _replace_visible_text
    import copy
    marked=set()
    for paragraph in list(document.paragraphs):
        chunks=paragraph.text.splitlines()
        if len(chunks)<2 or not all(BULLET.match(t) and is_question_prompt(re.sub(r'^\s*[-•*–]\s+','',t)) for t in chunks[1:] if t.strip()):continue
        if sheet is not None and line_key(paragraph.text) not in sheet:continue
        parts=[t.strip() for t in chunks if t.strip()]
        if len(parts)<3:continue
        # Keep formatting in the lead; child questions receive the teacher's paragraph properties.
        _replace_visible_text(paragraph._p,paragraph.text,parts[0])
        anchor=paragraph._p
        for text in parts[1:]:
            node=copy.deepcopy(paragraph._p)
            child=Paragraph(node,document);child.clear();child.add_run(text)
            anchor.addnext(node);anchor=node
            if sheet is not None:sheet.add(line_key(text))
        if sheet is not None:sheet.add(line_key(parts[0]))
    nodes=list(document.element.body)
    for i,node in enumerate(nodes):
        if node.tag!=W+'p':continue
        text=''.join(node.xpath('.//w:t/text()')).strip()
        if not subquestion_lead(text):continue
        # Data lists stay intact before the answer; they are never subquestions.
        if re.search(r'(?i)\b(?:data|oplysninger|tal|produkter|products)\b',text):continue
        block=[]
        for other in nodes[i+1:]:
            if other.tag!=W+'p':break
            p=Paragraph(other,document)
            from lectio_core.answers.question_formatting import has_label, _heading
            if _heading(p) or has_label(p.text):break
            if p.text.strip():block.append(p)
        children=[p for p in block if BULLET.match(p.text) and (sheet is None or line_key(p.text) in sheet)]
        answers=[p for p in block if p not in children and (sheet is None or line_key(p.text) not in sheet)]
        if len(children)<2:continue
        # The answer repeats each sub-question as a line of its own with its answer under it ("How are they branding
        # themselves?" under "- how are they branding themselves?"): each answer goes under the sheet's own line and
        # the repeat goes, so every sub-question stands once, bold, with its answer right under it.
        plain=lambda t:' '.join(re.sub(r'^\s*[-•*–]\s+','',t).replace('**','').split()).casefold().rstrip(' :')
        repeats=[next((p for p in answers if plain(p.text)==plain(child.text)),None) for child in children]
        # Two equal sub-questions met the same repeated line: it would be moved and taken away twice.
        if all(repeats) and len({id(p) for p in repeats})==len(repeats) and [answers.index(p) for p in repeats]==sorted(answers.index(p) for p in repeats):
            for position,(child,repeat) in enumerate(zip(children,repeats)):
                end=repeats[position+1] if position+1<len(repeats) else None
                group=answers[answers.index(repeat)+1:answers.index(end) if end is not None else len(answers)]
                anchor=child._p
                for answer in group:anchor.addnext(answer._p);anchor=answer._p
                repeat._p.getparent().remove(repeat._p)
            for child in children:_set_bold(child,True);marked.add(child._p)
            continue
        # Existing separate answers, or an ordered batch with exactly one paragraph per item, can be paired safely.
        if len(answers)==len(children) and (all(block.index(p)<block.index(children[0]) for p in answers)
                                          or all(block.index(p)>block.index(children[-1]) for p in answers)):
            for child,answer in zip(children,answers):child._p.addnext(answer._p)
        for child in children:_set_bold(child,True);marked.add(child._p)
    document._lectio_subquestions=marked


def is_instruction_lead(text):
    return bool(re.match(r'(?i)^(?:go (?:and |have )?|look |se |kig )',text))


def subquestion_lead(text):
    from lectio_core.answers.question_formatting import is_question_prompt, is_instruction, _LABEL
    plain=_LABEL.sub('',text).strip()
    if re.match(r'(?i)^(?:vælg|choose|select|sæt kryds|markér|marker|underline|highlight)\b',plain):return False
    return bool((text.endswith(':') and (is_question_prompt(text) or is_instruction(plain))) or is_instruction_lead(plain))


_ANALYSES=re.compile(r'["“”][^"“”]{1,80}["“”]\s+(?:is|are)\s+(?:the|an?)\s+\w|(?:^|\s)(?:[A-Z]{1,3}|[Δ□△○])\s*=\s*\S')


def grammar_roles(document, lines, sheet=None):
    """An analysis line proves the preceding short sentence is an exercise item, without subject-specific names."""
    from lectio_core.answers.question_formatting import _set_bold, line_key
    roles=dict(lines)
    analysis=re.compile(r'^(?:(?:[A-Z]{1,3}|[Δ□△○OX])\s*=\s*\S|["“”][^"“”]+["“”]\s+(?:is|are)\s+(?:the|an?)\s+)')
    # A line that opens with a quoted word of the sentence ("“Actively” functions as …") belongs to the analysis.
    quoted=re.compile(r'^\s*["“”„«»‘’\'][^"“”„«»]{1,80}["“”«»’\']\s')
    nodes=list(document.element.body)
    for index,node in enumerate(nodes[:-1]):
        if node.tag!=W+'p':continue
        p=Paragraph(node,document)
        following=nodes[index+1]
        value=''.join(following.xpath('.//w:t/text()')).strip()
        if following.tag!=W+'p' or not analysis.match(value):continue
        if '=' in value and len(re.findall(r'(?:\b[A-Z]{1,3}|[Δ□△○])\s*=',value))<2:continue
        if not 2<=len(p.text.split())<=60 or analysis.match(p.text) or ':' in p.text or '=' in p.text:continue
        previous=next((n for n in reversed(nodes[:index]) if n.tag!=W+'p' or ''.join(n.xpath('.//w:t/text()')).strip()),None)
        # A line that itself analyses ("In the first clause, “I” is the subject, …") is part of an analysis.
        if _ANALYSES.search(p.text):continue
        if quoted.match(p.text) and previous is not None and previous.tag==W+'p' \
                and analysis.match(''.join(previous.xpath('.//w:t/text()')).strip()):continue
        # On a sheet only its own sentences can become questions; prose inside an answer stays prose.
        if sheet is not None and line_key(p.text) not in sheet:continue
        _set_bold(p,True);roles[node]='question';roles[following]='answer'
        from lectio_core.answers.question_formatting import is_instruction
        for before in reversed(nodes[max(0,index-3):index]):
            if before.tag!=W+'p':break
            value=''.join(before.xpath('.//w:t/text()')).strip()
            if is_instruction(value):
                roles[before]='instruction';_set_bold(Paragraph(before,document),True);break
    return list(roles.items())


def without_placeholder_lines(document, sheet=None):
    """A written-in line that is only a place for the student to fill in ("Samarbejde: [skriv navne]") goes: the
    answer reads as if the student wrote it, and the gap is on the list of what is missing (missing_notes.
    with_open_lines). The sheet's own lines stay. Returns how many went."""
    from lectio_core.answers.answer_look import _all_bold
    from lectio_core.answers.missing_notes import placeholder_line
    from lectio_core.answers.question_formatting import line_key
    from lectio_core.tasks.lyrics import speaker_lines
    gone=0;nodes=list(document.element.body.iter(W+'p'));texts=[''.join(node.xpath('.//w:t/text()')) for node in nodes]
    # Who sings the lines under it ("[KOR]") stays; a heading or a question in bold ends what is sung.
    ends=lambda node:node.xpath('./w:pPr/w:pStyle[starts-with(@w:val,"Heading")]') or _all_bold(node)
    sings=speaker_lines(['# '+text if text.strip() and ends(node) else text for node,text in zip(nodes,texts)])
    for node,text,singer in zip(nodes,texts,sings):
        if singer or not placeholder_line(text) or (sheet and line_key(text) in sheet) or node.xpath('.//w:drawing|.//w:pict'):continue
        parent=node.getparent()
        if parent.tag==W+'tc' and len(parent.findall(W+'p'))<2:continue
        parent.remove(node);gone+=1
    return gone


def without_loose_urls(document, keep_urls=()):
    """A bare material URL or a tab-separated footer is not an answer; explicit Link fields stay usable."""
    from lectio_core.answers.answer_references import _replace_visible_text, _url_key, requested_document_urls
    keep={_url_key(u) for u in keep_urls}|requested_document_urls(document)
    for node in list(document.element.body.iter(W+'p')):
        text=''.join(node.xpath('.//w:t/text()'))
        if LINK_REQUEST.match(text):continue
        match=re.search(r'https?://[^\s]+\s*$',text)
        if not match:continue
        if match.start() and not node.xpath('.//w:tab'):continue
        url=re.search(r'https?://[^\s]+',match[0])[0]
        if _url_key(url) in keep:continue
        _replace_visible_text(node,text,text[:match.start()].rstrip())
        for tab in node.xpath('.//w:tab'):
            children=list(node.iter());tail=children[children.index(tab)+1:]
            if not any(t.tag==W+'t' and (t.text or '').strip() for t in tail):tab.getparent().remove(tab)
        if not ''.join(node.xpath('.//w:t/text()')).strip() and not node.xpath('.//w:drawing|.//w:pict'):
            parent=node.getparent()
            if parent.tag!=W+'tc' or len(parent.findall(W+'p'))>1:parent.remove(node)


def separate_sentence_analysis(document, sheet=None):
    """A source paragraph can be redistributed only when every word survives in the ordered sentence prompts."""
    from lectio_core.answers.question_formatting import line_key, has_label, _heading
    paragraphs=list(document.paragraphs)
    analysis=re.compile(r'^(?:[A-Z]{1,3}|[Δ□△○])\s*=')
    for index,source in enumerate(paragraphs):
        if len(source.text)<80 or analysis.match(source.text) or (sheet is not None and line_key(source.text) not in sheet):continue
        parts=[]
        for j in range(index+1,min(len(paragraphs)-1,index+100)):
            p=paragraphs[j]
            if _heading(p) or has_label(p.text):break
            if analysis.match(paragraphs[j+1].text) and line_key(p.text) in line_key(source.text):parts.append(p)
        if len(parts)<2 or line_key(' '.join(p.text for p in parts))!=line_key(source.text):continue
        if sheet is not None:sheet.update(line_key(p.text) for p in parts)
        source._p.getparent().remove(source._p)


def keep_data_together(document, lines, sheet):
    """An inserted answer never cuts a contiguous list of the teacher's data in two."""
    if sheet is None:return
    from lectio_core.answers.question_formatting import line_key
    roles=dict(lines)
    for node,role in lines:
        text=''.join(node.xpath('.//w:t/text()'))
        if role not in ('question','instruction') or not re.search(r'(?i)\b(?:følgende data|following data|disse oplysninger)\b',text):continue
        data=[];answers=[];other=node.getnext()
        while other is not None and other.tag==W+'p':
            value=''.join(other.xpath('.//w:t/text()')).strip()
            if value and line_key(value) in sheet:
                if not BULLET.match(value):break
                data.append(other)
            elif value or other.xpath('.//m:oMath'):
                answers.append(other)
            other=other.getnext()
        if not data or not answers:continue
        anchor=node
        for item in data:anchor.addnext(item);anchor=item
        for item in answers:anchor.addnext(item);anchor=item


def figure_problems(document):
    """Report missing assets rather than fabricating pictures or silently losing the teacher's content."""
    problems=[]
    for node in document.element.body.iter(W+'p'):
        text=''.join(node.xpath('.//w:t/text()')).strip()
        if re.fullmatch(r'[^\s/\\]+\.(?:png|jpe?g|gif|webp|svg)',text,re.I) and not node.xpath('.//w:drawing|.//w:pict'):
            problems.append('Billedet mangler: '+text)
        if re.match(r'(?i)^(?:figur|figure)\s+\d+\s*:',text):
            previous=node.getprevious()
            if previous is None or not previous.xpath('.//w:drawing|.//w:pict'):
                problems.append('Figurtekst uden figur: '+text[:100])
    return problems


def settle_figures(document, sheet=None):
    """A caption without its figure goes to the gap report and stays where the figure belongs (the user keeps it
    there: the figure is what is missing, not the caption), while actual figures keep a bold caption label."""
    from lectio_core.answers.question_formatting import line_key
    gaps=figure_problems(document)
    for node in list(document.element.body.iter(W+'p')):
        text=''.join(node.xpath('.//w:t/text()')).strip()
        match=re.match(r'(?i)^((?:figur|figure)(?:\s+\d+)?\s*:)(.*)$',text)
        if match:
            previous=node.getprevious()
            if previous is None or not previous.xpath('.//w:drawing|.//w:pict'):
                continue
            p=Paragraph(node,document)
            # Caption text is generated; the label alone is bold, not the description. The sheet's own caption
            # keeps the teacher's look.
            if not node.xpath('.//w:hyperlink|.//w:drawing') and not (sheet is not None and line_key(text) in sheet):
                import copy
                runs=[r for r in p.runs if r.text]
                look=copy.deepcopy(runs[0]._r.rPr) if runs and runs[0]._r.rPr is not None else None
                p.clear()
                for part,strong in ((match[1],True),(match[2],False)):
                    run=p.add_run(part)
                    # The caption's own font, size and colour stay; only the label's bold is set.
                    if look is not None:run._r.insert(0,copy.deepcopy(look))
                    run.bold=strong
        # Pictures keep the place the sheet or the writer gave them: centring one in a finished file is not this
        # guard's (the user approved files with their pictures where they stood).
    document._lectio_asset_gaps=gaps
    return gaps


def record_asset_gaps(document, result, context):
    gaps=getattr(document,'_lectio_asset_gaps',[])
    if not gaps:return
    result['missing']=list(dict.fromkeys([*result.get('missing',[]),*gaps]));result['status']='missing'
    context.setdefault('_answer_layout_checks',[]).append(dict(kind='missing_figures',problems=gaps))


def _texts(value):
    """The words of an action: a marking is a list of (text, colour) pairs (joining it stopped the whole check)."""
    if isinstance(value, str):return [value]
    return [item[0] if isinstance(item, tuple) else str(item) for item in value or []]


def slot_problems(slots, actions, missing):
    """Reject concrete omissions, without guessing whether arbitrary prose needs an answer."""
    problems=[]
    for index,slot in enumerate(slots):
        text=slot['text'];mark=slot['id'];kind,payload=actions.get(mark,(None,None))
        if mark in missing:continue
        if FAQ.search(text) and kind in ('ingen','instruktion'):
            problems.append(f'{mark}: det citerede FAQ-spørgsmål skal have sit eget svar eller stå under mangler.')
        if LINK_REQUEST.match(text) and not re.search(r'https?://',text+'\n'+'\n'.join(_texts(payload))):
            following=slots[index+1] if index+1<len(slots) else None
            value=actions.get(following['id'],(None,None))[1] if following else None
            if not re.search(r'https?://','\n'.join(_texts(value))):
                problems.append(f'{mark}: Link-feltet mangler den efterspurgte URL; skriv linket eller angiv det under mangler.')
        from lectio_core.worksheets.subquestion_boxes import box_subquestion_problems
        problems.extend(box_subquestion_problems(slots,index,actions,missing))
    return problems


def without_source_fragments(document, lines):
    """Drop only a trailing duplicate prefix of a full task line; arbitrary unfinished prose is never guessed away."""
    from lectio_core.answers.question_formatting import line_key
    own=[line_key(''.join(n.xpath('.//w:t/text()'))) for n,r in lines if r in ('question','instruction')]
    paragraphs=[p for p in document.paragraphs if p.text.strip()]
    if not paragraphs:return
    p=paragraphs[-1];text=p.text.strip();key=line_key(text)
    if len(text)<25 or re.search(r'[.!?:]["”»]*$',text) or p._p.xpath('.//w:drawing|.//w:hyperlink'):return
    if any(len(full)>len(key)*1.4 and full.startswith(key+' ') for full in own):p._p.getparent().remove(p._p)


def created_sheet_problems(plan):
    """Only new sheets are constrained; the teacher's existing coordinates always stay intact."""
    problems=[]
    for sheet in plan.get('sheets',[]):
        if not sheet.get('create'):continue
        rows=[int(m[1]) for c in sheet.get('cells',[]) if (m:=re.fullmatch(r'[A-Z]+([1-9]\d*)',str(c.get('address',''))))]
        if rows and min(rows)>5:problems.append('Det nye ark '+str(sheet.get('name',''))+' skal begynde øverst (række 1-5), ikke efter tomme rækker.')
    return problems


def _mentions(rest):
    """What follows "Case 4.3" on its line makes a sentence about it (" viser, at prisen stiger."), not its heading (": Prisen på te")."""
    return len(rest.split())>1 and bool(re.match(r',?\s+[a-zæøåáéíóúñü]',rest) or re.match(r'\s+\S',rest) and len(rest.split())>2 and re.search(r'[.!…]["”»’)]*$',rest))


def review_structure(answer, tasks):
    """Catch verifiable foreign task headings, bare image names and empty Link fields before export."""
    problems=[]
    titles={re.sub(r'\W+',' ',str(t.get('title','')).casefold()).strip() for t in tasks}
    # A note for the student names the task it stands in (its "# " heading), so it is listed under that task.
    task=lambda index:next((m[1].replace('**','').strip()+': ' for m in map(lambda l:re.match(r'^#[ \t]+(.+?)\s*$',l),reversed(str(answer or '').splitlines()[:index+1])) if m),'')
    # A numbered heading inside the task's own text ("Opgave 19.7: Fastfoodmenuer" under "Opgave 19.7: Fastfood menuer") is its own.
    label=re.compile(r'(?i)^(?:opgave|case|task|exercise)\s+\d+(?:\.\d+)+\b')
    if titles:titles|={re.sub(r'\W+',' ',l.casefold()).strip() for t in tasks for l in map(str.strip,str(t.get('text') or '').splitlines()) if label.match(l)}
    for number,line in enumerate(str(answer or '').splitlines()):
        plain=re.sub(r'^\s*(?:#{1,6}\s+|\*\*)','',line).replace('**','').strip()
        if label.match(plain) and not (_mentions(label.sub('',plain)) and not re.match(r'\s*#',line) and not re.fullmatch(r'\s*\*\*[^*]+\*\*\s*:?\s*',line)):
            key=re.sub(r'\W+',' ',plain.casefold()).strip()
            if titles and not any(key==t or key.startswith(t+' ') or t.startswith(key+' ') for t in titles):
                problems.append('En anden opgaves overskrift står i svaret: '+plain[:100])
        if re.fullmatch(r'[^\s]+\.(?:png|jpe?g|gif|webp)',plain,re.I):problems.append(task(number)+'der står et billednavn (»'+plain+'«), men selve billedet mangler. Sæt billedet ind selv.')
    lines=str(answer or '').splitlines()
    for index,line in enumerate(lines):
        if not LINK_REQUEST.match(line.replace('**','')):continue
        following=next((t for t in lines[index+1:] if t.strip()),'')
        if not re.search(r'https?://',line+'\n'+following):problems.append(task(index)+'linket mangler ved »'+line.replace('**','').strip()[:60]+'«. Indsæt selv adressen.')
    return problems


GUIDE=re.compile(r'(?i)\b(?:using|use|brug\w*|ud fra|efter|with|med|følg\w*|follow\w*)\b[^.\n]{0,40}\b(?:guide\w*|model\w*|skabelon\w*|template\w*|vejledning\w*)\b')


def model_figure_gaps(document, sources):
    """A task line that says to use a guide or model from the book ("Analyze it using the guide in the English
    handbook") and whose page was read with its figure: when that figure is not among the answer's pictures, the
    model is missing from the answer and goes on the list of gaps. Only the model can choose to insert it; this is
    the check afterwards, by the figure file itself, never by a guess at its look."""
    import hashlib
    from pathlib import Path
    named={str(s.get('title') or '').strip() for s in sources or () if GUIDE.search(str(s.get('title') or ''))}
    if not named:return []
    have=set()
    for rel in document.part.rels.values():
        if rel.reltype.endswith('/image') and not rel.is_external:
            have.add(hashlib.sha256(rel.target_part.blob).hexdigest())
    gaps=[]
    tasks=[s for s in sources or () if s.get('source_kind') in ('opgave','case') and not s.get('error')]
    for source in sources or ():
        path=str(source.get('figure_path') or '')
        owner=str(source.get('title') or '').split(' · ',1)[0].strip()
        if not path or owner not in named or not Path(path).is_file():continue
        if hashlib.sha256(Path(path).read_bytes()).hexdigest() in have:continue
        # The note is the student's: it names the task, the model as the book names it, and the task line without
        # the link's own text glued on ("…English handbook:Guide" is the line "…English handbook" and its link "Guide").
        head,_,tail=owner.rpartition(':')
        line=head.strip() if head and len(tail.split())<=3 and GUIDE.search(head) else owner
        page=next((str(s.get('text') or '') for s in sources or () if str(s.get('title') or '').strip()==owner and s.get('text')),'')
        model=_model_name(page)
        key=' '.join(line.split()).casefold()[:40]
        task=next((t for t in tasks if key and key in ' '.join(str(t.get('text') or '').split()).casefold()),tasks[0] if len(tasks)==1 else None)
        gap=((str(task.get('title')).strip()+': ') if task else '')+('»'+model+'«' if model else 'Modellen')+' fra bogen er ikke sat ind i besvarelsen. Sæt bogens figur af modellen ind ved svaret på »'+line[:90]+'«.'
        if gap not in gaps:gaps.append(gap)
    return gaps


# "Use Lasswell's model of communication", "the Lasswell/Shannon/Weaver model", "Lasswells kommunikationsmodel".
_MODEL_NAME=re.compile(r"(?<![\w'’])([A-ZÆØÅ][\w/-]*(?:['’]s|s)?\s+(?:model\s+of\s+[a-z]+|[a-zæøå]*model(?:len)?)|(?:the\s+)?[A-ZÆØÅ][\w/-]+\s+model)\b")


def _model_name(text):
    """The model a guide page tells the student to use, as the book names it, or '' when it names none."""
    for match in _MODEL_NAME.finditer(str(text or '')):
        name=re.sub(r'^the\s+','',match[1])
        if not re.match(r'(?i)(?:use|the|this|a|an|our|your|en|et|den|det|denne)\b',name):
            return name
    return ''


def below_fields_gaps(plan, original, labels=()):
    """The original sheet has a field for each part of the task (a cell "B." or "c)" with room under it): answers
    written only below the last of those fields stand outside them. That is a gap, never an error: where in the
    field a calculation goes is the book template's, which only the model can follow. labels: the task's own part
    letters; a label of another exercise ("E." in a sheet for a.–c.) is no field of this task."""
    gaps=[];own={str(label).upper() for label in labels or ()}
    for sheet in plan.get('sheets',[]):
        if not isinstance(sheet,dict) or sheet.get('create'):continue
        cells=original.get(sheet.get('name'),{}) or {}
        labels=[int(m[1]) for address,data in cells.items() if (m:=re.fullmatch(r'[A-Z]+([1-9]\d*)',address))
                and re.fullmatch(r'\s*(?:[A-Ha-h]|\d{1,2})\s*[.)]\s*',str(data.get('value') or ''))
                and (not own or re.sub(r'[\s.)]','',str(data.get('value'))).upper() in own)]
        rows=[int(m[1]) for c in sheet.get('cells',[]) if isinstance(c,dict) and (m:=re.fullmatch(r'[A-Z]+([1-9]\d*)',str(c.get('address',''))))]
        if len(labels)>=2 and rows and min(rows)>max(labels):
            gaps.append('Excel-svaret står under arkets felter til delopgaverne (fra række '+str(min(rows))+' i '+str(sheet.get('name'))
                        +'), ikke i delopgavernes egne felter: flyt hver beregning op i sit felt.')
    return gaps
