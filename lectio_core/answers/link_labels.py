"""A link's label inside a question is shortened to the page's own name in the finished documents.

Lectio shows a link as "Historiesyn | DEN LILLE HJÆLPER TIL HISTORIE": the page, then the site. When the teacher
puts a link inside a question, that whole label lands in the question and so in the task's headings:
"4. Vurdér hvilket historiesyn, der kommer til udtryk i udsendelsen Historiesyn | DEN LILLE HJÆLPER TIL HISTORIE )".
In the worksheet and the answer the question reads "… i udsendelsen (Historiesyn)". Only the documents change:
the lesson's own text, which the app uses to recognise questions it has answered, stays as the teacher wrote it.
A line that is nothing but the label is a material's name and is left alone.
"""
import re

_LEAD=re.compile(r'^[\s#>*_-]*(?:(?:\d+(?:\.\d+)*|[a-zæøå])[.):]\s+)?[*_]*',re.I)


def link_names(titles):
    """(label, page name) for labels of the form "page | site", longest first so one label inside another wins."""
    pairs={}
    for title in titles or ():
        title=' '.join(str(title or '').split())
        if ' | ' in title and len(title)<=240:
            name=title.split(' | ',1)[0].strip()
            if len(name)>=2:pairs[title]=name
    return sorted(pairs.items(),key=lambda pair:-len(pair[0]))


def shorten_line(line,pairs):
    """One line with every inline link label shortened; unchanged when it has none or is only a label."""
    if ' | ' not in line:return line
    lead=_LEAD.match(line)[0];rest=line[len(lead):];tail=re.search(r'[\s*_]*$',rest)[0];core=rest[:len(rest)-len(tail)] if tail else rest
    changed=core
    for label,name in pairs:
        if label not in changed or ' '.join(changed.split()).strip(' )(')==label:continue
        # "… udsendelsen Historiesyn | SITE )": the teacher's bracket lost its opening when the link was made.
        closing=re.compile(r'(?<!\()'+re.escape(label)+r'\s*\)')
        while closing.search(changed) and changed.count(')')>changed.count('('):changed=closing.sub('('+name+')',changed,count=1)
        changed=changed.replace(label,name)
    if changed==core:return line
    changed=re.sub(r'\s+([.,;:?!])',r'\1',changed);changed=re.sub(r'(?<=\S) {2,}',' ',changed)
    return lead+changed+tail


def shorten_text(text,titles):
    pairs=link_names(titles)
    if not pairs or ' | ' not in str(text or ''):return text
    return '\n'.join(shorten_line(line,pairs) for line in str(text).split('\n'))


def shorten_document(document,titles):
    """The same for a Word document's paragraphs; returns how many were changed."""
    pairs=link_names(titles)
    if not pairs:return 0
    from docx.oxml.ns import qn
    changed=0
    for paragraph in document.element.body.iter(qn('w:p')):
        nodes=[node for node in paragraph.iter(qn('w:t'))]
        text=''.join(node.text or '' for node in nodes)
        if ' | ' not in text:continue
        new=shorten_line(text,pairs)
        if new==text:continue
        # The whole text goes into the first run; the paragraph's own formatting (a bold question) is unchanged.
        nodes[0].text=new;nodes[0].set('{http://www.w3.org/XML/1998/namespace}space','preserve')
        for node in nodes[1:]:node.text=''
        changed+=1
    return changed
