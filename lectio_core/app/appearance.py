"""Dark counterparts for the app's shared CSS, without changing light-mode styles.

Only CSS paint declarations are adapted. Images, embedded documents, SVG data
URLs, layout, animations and source files retain their original content.
"""
import colorsys
from functools import lru_cache
import re

_COLOR=re.compile(r'#[0-9a-fA-F]{8}\b|#[0-9a-fA-F]{6}\b|#[0-9a-fA-F]{4}\b|#[0-9a-fA-F]{3}\b|(?<![-\w])(?:white|black)\b|\brgba?\([^()]+\)',re.I)
_URL=re.compile(r'url\((?:[^()"\']|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\')*\)',re.I)


def _rgba(value):
    value=value.lower()
    if value in ('white','black'):return (1,1,1,1) if value=='white' else (0,0,0,1)
    if value.startswith('#'):
        raw=value[1:]
        if len(raw) in (3,4):raw=''.join(c*2 for c in raw)
        return tuple(int(raw[i:i+2],16)/255 for i in (0,2,4))+(int(raw[6:8],16)/255 if len(raw)==8 else 1,)
    parts=re.split(r'\s*[,/]\s*|\s+',value[value.index('(')+1:-1].strip())
    if len(parts) not in (3,4):raise ValueError('Unsupported CSS color')
    def channel(v):return float(v[:-1])/100 if v.endswith('%') else float(v)/255
    return tuple(channel(v) for v in parts[:3])+(float(parts[3].rstrip('%'))/(100 if parts[3].endswith('%') else 1) if len(parts)==4 else 1,)


def _bluish(hue):
    return .52<=hue<=.72


@lru_cache(maxsize=2048)
def dark_color(value,role):
    """Night is the day turned over: near-black layers, near-white text, neutral greys instead of navy."""
    try:r,g,b,alpha=_rgba(value)
    except ValueError:return value
    if alpha==0:return value
    hue,light,saturation=colorsys.rgb_to_hls(r,g,b)
    # The app's blue-greys are its neutral; at night they become true greys, only real colours keep their hue.
    grey=_bluish(hue) and saturation<.45
    if role=='shadow':rgb=(0,0,0)
    elif role=='text':
        if light>.88:rgb=(r,g,b)  # White labels on colored buttons stay white.
        else:
            # Lighter than before (.89/.84, 1.12.2026): secondary text stands clear of the glass at night.
            new_light=.96 if light<.30 else .92 if saturation>.20 else .90
            rgb=colorsys.hls_to_rgb(hue,new_light,0 if grey else min(saturation,.65))
    # Crisp separators on the near-black cards, neutral rather than blue.
    elif role=='border':rgb=colorsys.hls_to_rgb(hue,.40 if light>.6 else .46,0 if grey or light>.6 and _bluish(hue) else min(saturation,.24))
    elif role=='page':rgb=(.04,.04,.04)  # The page sits beneath every card: almost black.
    else:
        if light>.72:
            neutral=saturation<.10 or light>.965 or grey or light>.93 and _bluish(hue)
            # Keep white reading surfaces, pale panels and tinted headings
            # visibly separate rather than flattening them to one dark color.
            # Cards (white) lie above the page; pale fills inside cards lie slightly above the card.
            new_light=.15 if light>.985 else .17 if light>.965 else min(.40,.18+(1-light)*1.8)
            rgb=colorsys.hls_to_rgb(hue,new_light,0 if neutral else min(.12 if _bluish(hue) else .24,saturation))
        else:rgb=colorsys.hls_to_rgb(hue,max(.17,min(.40,light*.78)),0 if grey else min(saturation,.64))
    values=[round(max(0,min(1,c))*255) for c in rgb]
    if alpha>=1:return '#'+''.join(f'{v:02x}' for v in values)
    return 'rgba('+','.join(map(str,values))+','+format(alpha,'.3f').rstrip('0').rstrip('.')+')'


@lru_cache(maxsize=512)
def _role(name):
    if name.startswith('--'):
        if re.search(r'shadow',name):return 'shadow'
        if re.search(r'line|edge|border|grid',name):return 'border'
        if name=='--bg':return 'page'
        # "--br-blue-bg", "--chat-bg": a variable named as a background is painted behind text, never as text.
        # "--chat-soft", "--chat-bubble", "--t-sunken", "--chat-pop" are fills too. Read as text, their pale grey
        # became the look's ink, and the module chat's sources and the user's bubbles turned black (1.12.2026).
        if re.search(r'background|surface|wash|card$|hover|selected|soft|bubble|sunken|-pop$|--white$|-bg(?:-|$)',name):return 'background'
        return 'text'
    if name in ('color','fill','stroke','caret-color','text-decoration-color'):return 'text'
    if name in ('background','background-color','background-image','accent-color'):return 'background'
    if name.endswith('shadow'):return 'shadow'
    if name in ('border','border-top','border-right','border-bottom','border-left','border-inline','border-block','outline','column-rule') or name.endswith('-color'):return 'border'
    return None


def _split(text,delimiter):
    """Split CSS syntax only outside strings, comments, brackets and functions."""
    if not any(marker in text for marker in ('"', "'", '(', '[', '/*')):
        yield from text.split(delimiter)
        return
    start=0;quote=None;depth=0;i=0
    while i<len(text):
        c=text[i]
        if quote:
            if c=='\\':i+=2;continue
            if c==quote:quote=None
        elif text.startswith('/*',i):
            end=text.find('*/',i+2);i=len(text) if end<0 else end+2;continue
        elif c in ('"',"'"):quote=c
        elif c in '([':depth+=1
        elif c in ')]':depth-=1
        elif c==delimiter and depth==0:yield text[start:i];start=i+1
        i+=1
    yield text[start:]


def _declarations(body,convert=True):
    out=[]
    for declaration in _split(body,';'):
        if ':' not in declaration:continue
        name,value=declaration.split(':',1);name=re.sub(r'/\*.*?\*/','',name,flags=re.S).strip();role=_role(name)
        if not role:continue
        # Never rewrite bytes inside a CSS image URL.
        urls=[]
        def hide(match):urls.append(match[0]);return 'LECTIO_IMAGE_'+str(len(urls)-1)+'_END'
        protected=_URL.sub(hide,value)
        changed=_COLOR.sub(lambda match:dark_color(match[0],role),protected) if convert else protected
        # Keep later var(), inherit, transparent and zero-border declarations.
        # Otherwise an earlier scoped literal overrides the original cascade.
        for index,url in enumerate(urls):changed=changed.replace('LECTIO_IMAGE_'+str(index)+'_END',url)
        out.append(name+':'+changed.strip())
    return ';'.join(out)


_SYNTAX=re.compile(r"""[{};'"]|/\*""")


def _rules(css):
    start=0;i=0;quote=None;depth=0;opened=None
    while i<len(css):
        if not quote:
            token=_SYNTAX.search(css,i)
            if not token:break
            i=token.start()
        char=css[i]
        if quote:
            if char=='\\':i+=2;continue
            if char==quote:quote=None
        elif char=='/':
            end=css.find('*/',i+2);i=len(css) if end<0 else end+2;continue
        elif char in ('"',"'"):quote=char
        elif char=='{':
            if depth==0:opened=i
            depth+=1
        elif char=='}':
            depth-=1
            if depth==0 and opened is not None:
                head=re.sub(r'/\*.*?\*/','',css[start:opened],flags=re.S).strip()
                yield head,css[opened+1:i]
                start=i+1;opened=None
        elif char==';' and depth==0:start=i+1
        i+=1


_THEMED=re.compile(r'\[data-theme\b')


def dark_stylesheet(css):
    """Preserve cascade order and conditional rules; prefix every actual selector."""
    out=[]
    for head,body in _rules(css):
        if head.startswith('@'):
            if re.match(r'@(media|supports|container|layer)\b',head):
                nested=dark_stylesheet(body)
                if nested:out.append(head+'{'+nested+'}')
            continue
        declarations=_declarations(body)
        if not declarations:continue
        selectors=[];written=[]
        for selector in _split(head,','):
            selector=selector.strip()
            if not selector:continue
            # A rule already written for a theme. Prefixed again it became html[data-theme="dark"][data-theme="dark"] …
            # and its colours were darkened a second time. A night rule is repeated here as written instead: it then
            # still comes after the night copy of the day rule it corrects, with its own colours. A day rule is left out.
            if _THEMED.search(selector):
                if _DARK.search(selector):written.append(selector)
                continue
            if selector.startswith(':root'):selector='html[data-theme="dark"]'+selector[5:]
            elif re.match(r'^html(?=[.#:\s>+~\[]|$)',selector):selector=selector.replace('html','html[data-theme="dark"]',1)
            else:selector='html[data-theme="dark"] '+selector
            selectors.append(selector)
        if selectors:out.append(','.join(selectors)+'{'+declarations+'}')
        if written:out.append(','.join(written)+'{'+_declarations(body,convert=False)+'}')
    return '\n'.join(out)


# The look (Glas, and the iPhone app's own) has its own colours. The app's stylesheets are full of fixed blues,
# so every blue paint declaration is repeated here with the look's token in its place. The other colours (a red warning, a
# green status) stay what they are. Every paint declaration is repeated, blue or not, so the cascade between them holds.
# Nyt design itself is included: its day is neutral paper and its night neutral black, so the old blue-greys must follow it too.
SKIN_SCOPE='[data-design="ny"]'
# Nyt design's own night is neutral black on purpose; only the looks on top of it bring a tint of their own.
LOOK_SCOPE='[data-design="ny"][data-skin]'
_DARK=re.compile(r'\[data-theme=["\']?dark["\']?\]')


def _skin_token(role,light,saturation):
    vivid=saturation>=.42 and .22<=light<=.72
    if role=='text':
        # The app's body text and headings are a dark navy. Only a lighter blue is a link or an icon, and only those take the accent.
        if vivid and light>=.35:return 'accent'
        return 'ink' if light<.32 or light>=.86 else 'ink-2' if light<.52 or light>=.72 else 'muted'
    if role=='border':
        if vivid and saturation>.5:return 'accent'
        return 'line-strong' if .35<=light<.72 else 'line'
    # A vivid blue behind text is a fill. Most looks paint it with their accent (design.css gives --z-fill that value);
    # a look whose accent is too pale to carry white text gives the fill a colour of its own.
    if vivid:return 'fill'
    if light>=.965:return 'surface'
    if light>=.9:return 'surface-2'
    if light>=.8 and saturation>=.5:return 'accent-soft'
    if light>=.72:return 'sunken'
    if light>=.4:return 'line'
    return 'sunken' if light>=.24 else 'surface' if light>=.15 else 'bg'


@lru_cache(maxsize=2048)
def skin_color(value,role):
    """The look's token for a fixed blue; anything that is not blue comes back unchanged."""
    try:r,g,b,alpha=_rgba(value)
    except ValueError:return value
    if alpha==0:return value
    hue,light,saturation=colorsys.rgb_to_hls(r,g,b)
    if role=='shadow':
        # A shadow carries no colour of its own, and a blue one would show under every look.
        if 195<=hue*360<=280 and saturation>.12:return 'rgba(0,0,0,'+format(alpha,'.3f').rstrip('0').rstrip('.')+')'
        return value
    white=role=='background' and min(r,g,b)>.995
    blue=195<=hue*360<=280 and saturation>.12 and max(r,g,b)-min(r,g,b)>.012 and light>.06
    if not white and not blue:return value
    token='var(--z-'+_skin_token(role,light,saturation)+')'
    return token if alpha>=1 else 'color-mix(in srgb,'+token+' '+format(alpha*100,'.0f')+'%,transparent)'


@lru_cache(maxsize=2048)
def _night_grey(value,role):
    """At night the app's cards, fields and separators are neutral greys (see dark_color).
    Under a look they take the look's own night layers instead, in the same order of depth."""
    try:r,g,b,alpha=_rgba(value)
    except ValueError:return value
    if alpha==0 or max(r,g,b)-min(r,g,b)>.03:return value
    light=(max(r,g,b)+min(r,g,b))/2
    # Pure black and white are images, scrims and glare, not layers.
    if light<.02 or light>.9:return value
    if role=='border':token='var(--z-line)' if light<.43 else 'var(--z-line-strong)'
    elif role=='page':token='var(--z-bg)'
    elif light<.07:token='var(--z-bg)'
    elif light<.16:token='var(--z-surface)'
    elif light<.19:token='var(--z-surface-2)'
    elif light<.235:token='var(--z-sunken)'
    # Paler fills (hover, selected, raised) stay lighter than the deepest layer: the look's sunken layer lit by its own ink.
    else:token='color-mix(in srgb,var(--z-sunken),var(--z-ink) '+format(min(30,(light-.2)*150),'.0f')+'%)'
    return token if alpha>=1 else 'color-mix(in srgb,'+token+' '+format(alpha*100,'.0f')+'%,transparent)'


def _skin_declarations(body,night=False):
    out=[]
    for declaration in _split(body,';'):
        if ':' not in declaration:continue
        name,value=declaration.split(':',1);name=re.sub(r'/\*.*?\*/','',name,flags=re.S).strip()
        role=_role(name)
        if not role or name.startswith(('--d-','--z-')):continue
        if name=='--bg':role='page'
        urls=[]
        def hide(match):urls.append(match[0]);return 'LECTIO_IMAGE_'+str(len(urls)-1)+'_END'
        protected=_URL.sub(hide,value)
        if role=='page':changed=_COLOR.sub('var(--z-bg)',protected)
        else:changed=_COLOR.sub(lambda match:skin_color(match[0],role),protected)
        # A focus ring must stay as bright as it is; only layers and separators follow the look.
        if night and role in ('background','border','page') and not name.startswith('outline'):changed=_COLOR.sub(lambda match:_night_grey(match[0],role),changed)
        for index,url in enumerate(urls):changed=changed.replace('LECTIO_IMAGE_'+str(index)+'_END',url)
        out.append(name+':'+changed.strip())
    # White on the old blue must follow the look onto its accent, which is pale in many dark looks.
    if any(re.match(r'background(-color)?:.*var\(--(z-fill|z-accent|blue|blue-dark|d-accent)\)',item) for item in out):
        out=[re.sub(r'^color:(#fff(fff)?|white)\b','color:var(--z-on-accent)',item,flags=re.I) for item in out]
    # The edge of a filled shape is the fill's own colour, not the paler accent beside it.
    if any(re.match(r'background(-color)?:.*var\(--z-fill\)',item) for item in out):
        out=[item.replace('var(--z-accent)','var(--z-fill)') if item.startswith('border') else item for item in out]
    return ';'.join(out)


def skin_stylesheet(css):
    """The app's paint rules once more, for Nyt design and its looks ."""
    out=[]
    for head,body in _rules(css):
        if head.startswith('@'):
            if re.match(r'@(media|supports|container|layer)\b',head) and 'print' not in head:
                nested=skin_stylesheet(body)
                if nested:out.append(head+'{'+nested+'}')
            continue
        declarations=_skin_declarations(body)
        if not declarations:continue
        selectors=[]
        for selector in _split(head,','):
            selector=selector.strip()
            if not selector:continue
            if selector.startswith(':root'):selector='html:where('+SKIN_SCOPE+')'+selector[5:]
            elif re.match(r'^html(?=[.#:\s>+~\[]|$)',selector):selector='html:where('+SKIN_SCOPE+')'+selector[4:]
            else:selector='html:where('+SKIN_SCOPE+') '+selector
            selectors.append(selector)
        if selectors:out.append(','.join(selectors)+'{'+declarations+'}')
        # The night rules once more for the looks, with their neutral greys on the look's layers.
        night=[selector.replace('html:where('+SKIN_SCOPE+')','html:where('+LOOK_SCOPE+')',1) for selector in selectors if _DARK.search(selector)]
        if night:
            tinted=_skin_declarations(body,night=True)
            if tinted!=declarations:out.append(','.join(night)+'{'+tinted+'}')
    return '\n'.join(out)
