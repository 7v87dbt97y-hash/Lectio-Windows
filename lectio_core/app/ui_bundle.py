"""The page's one script and one style sheet, for the app's server (ui_document) and the demo page
(tools/demo/byg-demoside.py). PARTS is the only list of the page's files: a new page is added here.
"""
import hashlib
import inspect
from functools import lru_cache, wraps
from pathlib import Path
from threading import RLock

from lectio_core.app import appearance
from lectio_core.app.appearance import dark_stylesheet, skin_stylesheet
from lectio_core.foundation.storage import atomic_bytes

# After app.js and app.css, in the order the page needs them: each part's script and its style sheet (None: it has
# no file of that kind).
PARTS = (
    ('page-frame.js', 'page-frame.css'), ('text-flow.js', None), ('ai-news.js', 'ai-news.css'), ('grades.js', 'grades.css'), ('training-panes.js', 'training-panes.css'), ('training.js', 'training.css'), ('training-schemes.js', 'training-schemes.css'), ('training-music.js', 'training-music.css'), ('training-symbols.js', 'training-symbols.css'), ('training-classes-bank.js', None), ('training-classes.js', 'training-classes.css'), ('training-tenses.js', 'training-tenses.css'), ('training-level.js', 'training-level.css'), ('training-mistakes.js', 'training-mistakes.css'), ('training-words.js', 'training-words.css'),
    ('exams.js', 'exams.css'),
    ('word-help.js', 'word-help.css'), ('lectio-features.js', 'lectio-features.css'), ('module-feedback.js', 'module-feedback.css'),
    ('module-preload.js', None), ('website-browser.js', 'website-browser.css'), ('automation.js', 'automation.css'), ('module-context.js', 'module-context.css'),
    ('material-login-ask.js', None), ('module-chapter.js', 'module-chapter.css'), ('book-review.js', 'book-review.css'),
    ('picture-descriptions.js', 'picture-descriptions.css'), ('training-review-steps.js', 'training-review-steps.css'), ('picture-tasks.js', 'picture-tasks.css'), ('training-desk.js', 'training-desk.css'), ('training-pictures.js', 'training-pictures.css'), ('training-voice.js', 'training-voice.css'), ('training-live.js', None), ('general-chat.js', 'general-chat.css'),
    ('nyt.js', 'nyt.css'), ('skoledag.js', 'skoledag.css'), ('palette.js', 'palette.css'), ('logos.js', 'logos.css'), ('notch-embed.js', None),
)
# Written after the parts and the dark copy of them: the looks, and the notch view (it only applies under ?notch=1).
LOOKS = ('appearance.css', 'design.css')
AFTER_SKIN = ('designs.css', 'phone-look.css', 'glas.css', 'notch-embed.css')  # phone-look.css is the iPhone app's, glas.css the Mac's.


def _read(folder, name):
    return (Path(folder) / name).read_text(encoding='utf-8')


def page_script(folder, base):
    """app.js (its placeholders already filled in) and every part's script."""
    return base + ''.join('\n' + _read(folder, script) for script, _ in PARTS if script)


def page_style(folder, base, kept=None):
    """app.css and every part's style, the dark copy of them, the looks and the skins.

    kept: a file that holds the sheet from the last start under a fingerprint of everything it is made from. Working
    out the dark copy and the skins takes a fifth of a second, while the app's window waits for it."""
    plain = base + ''.join('\n' + _read(folder, style) for _, style in PARTS if style)
    looks, after = [_read(folder, name) for name in LOOKS], [_read(folder, name) for name in AFTER_SKIN]
    if kept:
        made_from = '\0'.join([plain, *looks, *after, inspect.getsource(appearance), inspect.getsource(page_style)])
        mark = '/* ' + hashlib.sha256(made_from.encode()).hexdigest() + ' '
        try: head, _, sheet = Path(kept).read_text(encoding='utf-8').partition('*/\n')
        except (OSError, UnicodeError): head, sheet = '', ''
        if head == mark + hashlib.sha256(sheet.encode()).hexdigest() + ' ': return sheet
    content = plain + '\n' + dark_stylesheet(plain) + '\n' + looks[0] + '\n' + looks[1]
    content += '\n' + skin_stylesheet(content)
    content += ''.join('\n' + text for text in after)
    if kept:
        try: atomic_bytes(kept, (mark + hashlib.sha256(content.encode()).hexdigest() + ' */\n' + content).encode(), durable=False)
        except OSError: pass  # Only a faster start is lost.
    return content

def cached_document(build):
    """Serialise cold starts and cache invalidation for one app instance.

    lru_cache alone releases its lock during a miss. Multiple WebViews could
    then build identical assets concurrently before any result was cached.
    """
    lock = RLock()
    cached = lru_cache(maxsize=1)(build)

    @wraps(build)
    def document():
        with lock:
            return cached()

    def clear():
        with lock:
            cached.cache_clear()

    document.cache_clear = clear
    document.cache_info = cached.cache_info
    return document
