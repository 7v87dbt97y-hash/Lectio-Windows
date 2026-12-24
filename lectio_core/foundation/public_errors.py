"""Keep browser request logs and authentication headers out of public errors."""
import re
from urllib.parse import urlsplit

_PRIVATE = re.compile(r'call log:|(?:^|[\s;])(?:cookie|set-cookie|authorization|proxy-authorization)\s*:|\b(?:autologinkey\w*|asp\.net_sessionid|lectiogsc)\s*=', re.I)
_TIMEOUT = re.compile(r'\btimeout\b|timed?\s*out|timeouterror', re.I)
_NETWORK = re.compile(r'APIRequestContext\.|net::ERR_|ECONN(?:RESET|REFUSED)|ENOTFOUND|socket hang up|connection (?:reset|refused|closed)|browser has been closed', re.I)
TIMEOUT_MESSAGE = 'Lectio svarede ikke i tide. Dine gemte oplysninger er bevaret. Prøv igen om lidt.'
NETWORK_MESSAGE = 'Forbindelsen til Lectio blev afbrudt. Dine gemte oplysninger er bevaret. Prøv igen om lidt.'
# The same two for a material on another site: "Lectio svarede ikke i tide" stood on the card of a slow film site.
SITE_MESSAGES = {TIMEOUT_MESSAGE: 'Hjemmesiden svarede ikke i tide. Prøv igen om lidt.',
                 NETWORK_MESSAGE: 'Hjemmesiden kunne ikke åbnes. Prøv igen om lidt.'}
TECHNICAL_MESSAGE = 'Der skete en teknisk fejl. Prøv at lave modulet igen.'
_TECHNICAL = re.compile(r"no style with name|object has no attribute|list index out of range|NoneType|^Traceback")
# The video fetcher's own line ("ERROR: [youtube] <id>: Video unavailable. …"), and a status with nothing around it.
_VIDEO_SITE = re.compile(r'ERROR: \[[\w:.+-]+\] \S+: .*', re.S)
_VIDEO_GONE = re.compile(r'(?i)unavailable|no longer|terminated|private video|been removed|does not exist|HTTP Error (?:404|410)')
_BARE_STATUS = re.compile(r'(?:Error: )?HTTP (\d{3})')
# subprocess.TimeoutExpired of a program on this Mac: "Command '['…/node', '…/excel_writer.mjs']' timed out after 120 seconds".
_PROGRAM_TOO_LONG = re.compile(r"\bCommand (?:'.*'|\[.*\]) timed out after ([\d.]+) seconds", re.S)
_TOO_LONG = re.compile(r'^(?:Codex|Claude|Gemini) brugte mere end (\d+) minutter')
DIAGNOSTIC_FIELDS = {'error','errors','message','notice','missing','problems','source_warnings','progress_log','stage'}


def first_error_line(value, fallback='Der skete en ukendt fejl.'):
    """The first non-empty line of an error's text. An exception without text (TimeoutError()) gives fallback:
    taking line 0 of an empty message raised IndexError inside the very handler that was recording the error."""
    for line in str(value or '').splitlines():
        if line.strip():
            return line
    return fallback


def error_text(value, fallback='Der skete en ukendt fejl.'):
    """An exception's text to keep with what failed. One without text (TimeoutError()) left the error empty, and
    the lesson or list then counted as read; a timeout gets the timeout message, so it is retried as one."""
    if str(value or '').strip():
        return str(value)
    return TIMEOUT_MESSAGE if transient_request_error(value) else fallback


def transient_request_error(value):
    text=str(value or '')
    return (isinstance(value,TimeoutError) or 'timeout' in type(value).__name__.casefold()
            or bool(_TIMEOUT.search(text))
            or bool(re.search(r'net::ERR_|ECONN(?:RESET|REFUSED)|ENOTFOUND|socket hang up|connection (?:reset|refused|closed)',text,re.I))
            or TIMEOUT_MESSAGE in text or NETWORK_MESSAGE in text)


def public_error(value):
    text = str(value or '')
    if not text and isinstance(value, str):return text
    too_long = _TOO_LONG.match(text)
    if too_long:
        return 'Svaret tog mere end ' + too_long[1] + ' minutter. Prøv at lave modulet igen.'
    text = _VIDEO_SITE.sub(lambda line: 'Videoen findes ikke længere på siden.' if _VIDEO_GONE.search(line[0]) else 'Videoen kunne ikke hentes fra siden.', text)
    status = _BARE_STATUS.fullmatch(text.strip())
    if status:
        return 'Siden findes ikke længere.' if status[1] in ('404', '410') else 'Siden svarede ikke rigtigt (HTTP ' + status[1] + '). Prøv igen om lidt.'
    program = _PROGRAM_TOO_LONG.search(text)
    if program:
        return 'Arbejdet tog for lang tid (over ' + str(round(float(program[1]))) + ' sekunder). Prøv igen.'
    if isinstance(value, (KeyError, AttributeError, TypeError, IndexError, NameError)) or _TECHNICAL.search(text):
        return TECHNICAL_MESSAGE
    if _TIMEOUT.search(text) or isinstance(value, TimeoutError) or 'timeout' in type(value).__name__.casefold():
        return TIMEOUT_MESSAGE
    if _PRIVATE.search(text) or _NETWORK.search(text):
        return NETWORK_MESSAGE
    return text


_BROWSER = re.compile(r'\b(?:BrowserType|BrowserContext|Browser|Page|Frame|Locator|APIRequestContext)\.\w+:|Target (?:page|closed)|call log:', re.I)
BOOK_MESSAGE = 'siden kunne ikke åbnes lige nu. Prøv igen om lidt.'


def book_error(value):
    """Why a book page was not read, for the student: the app's own words stay, a browser's or network's become one Danish line."""
    text = str(value or '')
    return BOOK_MESSAGE if _BROWSER.search(text) or _NETWORK.search(text) or _TIMEOUT.search(text) or _TECHNICAL.search(text) or text in (TIMEOUT_MESSAGE, NETWORK_MESSAGE) else text


def _other_site(url):
    """A web address outside Lectio."""
    try:
        parts = urlsplit(url) if isinstance(url, str) else None
        host = (parts.hostname or '').lower() if parts and parts.scheme in ('http', 'https') else ''
    except ValueError:
        return False
    return bool(host) and host != 'lectio.dk' and not host.endswith('.lectio.dk')


def public_errors(value, *, error_field=False, cover=None):
    """Copy JSON responses; sanitize diagnostics, not coursework or saved state."""
    if isinstance(value, dict):
        result = {key:public_errors(child, cover=cover, error_field=error_field or isinstance(key,str) and (key in DIAGNOSTIC_FIELDS or key.endswith(('_error','_errors')))) for key,child in value.items()}
        if result.get('error') in (TIMEOUT_MESSAGE, NETWORK_MESSAGE) and _other_site(value.get('url')):
            result['error'] = SITE_MESSAGES[result['error']]
        if cover and isinstance(result.get('book_cover'), str):
            result['book_cover'] = cover(result['book_cover'])
        return result
    if isinstance(value, (list, tuple)):
        return [public_errors(child, cover=cover, error_field=error_field) for child in value]
    if error_field and isinstance(value, str):
        return public_error(value)
    return value


# Playwright puts "Call log:" on a line of its own after the message; the list runs to the next exception or the end.
_CALL_LOG = re.compile(r'(?ms)^Call log:\n.*?(?=\n\n(?:During handling|The above exception)|\Z)')
_HEADER_LINE = re.compile(r'(?im)^(\s*(?:cookie|set-cookie|authorization|proxy-authorization)\s*:).*$')
_SECRET_VALUE = re.compile(r'(?i)\b((?:autologinkey\w*|asp\.net_sessionid|lectiogsc)\s*=)[^&\s;\'"]+')
_SECRET_PARAMETER = re.compile(r'(?i)([?&][\w.-]*(?:token|key|session|auth|ticket|password|secret|sig)[\w.-]*=)[^&\s\'"#]+')


def log_traceback(limit=None):
    """The current exception's traceback for app.log: where it failed is kept; the home folder (the user's name),
    cookie and authorization headers, login keys and tokens in addresses, and Playwright's call log (the browser's
    requests with their addresses) are left out."""
    import traceback
    from pathlib import Path
    text = traceback.format_exc(limit=limit)
    text = _CALL_LOG.sub('Call log: [udeladt]', text)
    text = _HEADER_LINE.sub(r'\1 [udeladt]', text)
    text = _SECRET_VALUE.sub(r'\1[udeladt]', text)
    text = _SECRET_PARAMETER.sub(r'\1[udeladt]', text)
    home = str(Path.home())
    return text.replace(home + '/', '~/') if len(home) > 1 else text
