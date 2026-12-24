"""Resolve old textbook anchors through the book's own current table of contents."""
import re
from pathlib import Path


async def expand_reading_panels(target):
    """Only visible article accordions are reading controls; hidden responsive
    duplicates and unlabeled widget controls must not fail the entire page."""
    attempted=set();unread=[]
    for _ in range(3):
        opened=False
        for panel in (await target.locator('button.v-expansion-panel-title[aria-expanded="false"]').all())[:40]:
            if not await panel.is_visible():continue
            label=' '.join((await panel.inner_text(timeout=2000)).split())
            ident=(await panel.get_attribute('aria-controls') or await panel.get_attribute('id') or label) if hasattr(panel,'get_attribute') else label
            if not label or ident in attempted:continue
            attempted.add(ident)
            try:await panel.click(timeout=3000);opened=True
            except Exception:
                # A panel below the hidden browser's viewport cannot take a real
                # click; activating the same button in the page opens it.
                try:await panel.evaluate('button=>button.click()');opened=True
                except Exception:unread.append(label)
        if not opened:break
    return unread


async def book_material_text(target):
    script=Path(__file__).resolve().parents[2]/'assets'/'book-text.js'
    try:
        text=await target.evaluate(script.read_text(encoding='utf-8'))
        if isinstance(text,str) and text.strip():return text
    except Exception:pass
    return await target.inner_text(timeout=5000)


# How far a block is from showing its reading text. 2: it has text, and all of it is still hidden. 1: a foldable
# panel in it has been opened and shows nothing yet, or the block shows nothing but its panels' buttons. 0: its
# text is shown. Headings and buttons do not count as text; a shown picture, table, video or exercise field does.
UNOPENED_SCRIPT=r"""root=>{
  const shown=e=>{for(let n=e;n&&n.nodeType===1;n=n.parentElement){
      if(n.hidden||n.getAttribute('aria-hidden')==='true')return false;
      const s=getComputedStyle(n);if(s.display==='none'||s.visibility==='hidden')return false;
      if(n===root)break}
    return true};
  const chrome='button,nav,script,style,noscript,template,h1,h2,h3,h4,h5,h6';
  const texts=(from,count)=>{const walker=document.createTreeWalker(from,NodeFilter.SHOW_TEXT);
    for(let node=walker.nextNode();node;node=walker.nextNode()){
      const e=node.parentElement;
      if(!e||!node.textContent.trim()||e.closest(chrome))continue;
      count(shown(e))}};
  const media=from=>[...from.querySelectorAll('img,table,figure,iframe,video,audio,svg,canvas,input,textarea,select')].some(e=>!e.closest(chrome)&&shown(e));
  let visible=0,hidden=0;texts(root,is=>is?visible++:hidden++);
  if(visible===0&&!media(root)){if(hidden>0)return 2;if(root.querySelector('button[aria-expanded]'))return 1}
  for(const button of root.querySelectorAll('button[aria-expanded="true"]')){
    if(!shown(button))continue;
    const content=document.getElementById(button.getAttribute('aria-controls')||'')||button.nextElementSibling;
    if(!content)continue;
    let has=media(content);texts(content,is=>{if(is)has=true});
    if(!has)return 1}
  return 0}"""


class UnopenedBlock(ValueError):
    """Only the headings of a book block could be read: its text never came onto the page."""


async def settled_book_text(target,text,pause,whole=False):
    """The block's text once its opened panels show their content.

    A panel shows its content a moment after the click that opens it. Read in that moment, "Opgave 23.6" was only
    its heading and the heading "Spørgsmål": the text and both questions were missing, so the exercise could not
    be used as the lesson's task. The text is read again until it stands still and the block shows its own text.
    whole: the page's whole article, which is kept as read; one block whose text stays hidden is not read at all.
    """
    state=0
    for attempt in range(20):
        try:state=int(await target.evaluate(UNOPENED_SCRIPT) or 0)
        except Exception:state=0
        await pause(250)
        again=await book_material_text(target)
        # An opened panel with nothing in it may be an empty one: it is waited for, but not for as long.
        if again==text and (state==0 or state==1 and attempt>=11):return text
        # Text that has just come may hold panels of its own ("Spørgsmål" inside the exercise): they are opened too.
        if again!=text or attempt in (6,13):await expand_reading_panels(target)
        text=again
    if state==2 and not whole:
        raise UnopenedBlock('Opgavens tekst blev ikke foldet ud i netbogen, så kun overskrifterne kunne læses. Opdatér modulet for at læse den igen.')
    return text


async def book_fragment_target(article,fragment,title=''):
    if not re.fullmatch(r'c[0-9]+',fragment):raise ValueError('Ugyldig bogmarkering.')
    direct=article.locator('[id="'+fragment+'"], [name="'+fragment+'"]')
    # A rendered TOC can precede its asynchronously mounted content blocks.
    try:await direct.wait_for(state='attached',timeout=8000)
    except Exception:pass
    if await direct.count()==1:return direct
    labels=set()
    for link in await article.locator('a[href$="#'+fragment+'"]').all():
        label=' '.join((await link.inner_text(timeout=3000)).split())
        if label:labels.add(label)
    if len(labels)==1:
        heading=article.get_by_role('heading',name=next(iter(labels)),exact=True,include_hidden=True)
        try:await heading.wait_for(state='attached',timeout=8000)
        except Exception:pass
        if await direct.count()==1:return direct
        if await heading.count()==1:
            # Modern iBooks keep the original anchor in their TOC while rendering
            # the actual text in a Vuetify expansion panel without that DOM id.
            panel=heading.locator('xpath=ancestor::*[contains(concat(" ",normalize-space(@class)," ")," v-expansion-panel ")][1]')
            if await panel.count()==1:return panel
            frame=heading.locator('xpath=ancestor::*[contains(concat(" ",normalize-space(@class)," ")," ce-frame ")][1]')
            if await frame.count()==1:return frame
    if title:
        # An overview can link an old anchor that the page no longer has. The
        # exercise block whose first line is the exact title is the same task.
        found=await article.evaluate("""(root,title)=>{const norm=s=>String(s||'').replace(/\\s+/g,' ').trim().toLowerCase();
            const hits=[...root.querySelectorAll('.ce-frame,[class*="assignment"]')].filter(e=>norm(e.innerText.split('\\n')[0])===norm(title));
            const own=hits.filter(e=>!hits.some(other=>other!==e&&other.contains(e)));
            if(own.length!==1)return false;own[0].setAttribute('data-lectio-target',own[0].id||'1');return true}""",title)
        if found:return article.locator('[data-lectio-target]').first
    raise ValueError('Det linkede afsnit blev ikke fundet i netbogen: '+fragment)
