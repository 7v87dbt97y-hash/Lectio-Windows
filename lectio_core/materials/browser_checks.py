"""A website's own "Checking your browser…" page: the browser finishes the check, and then the page is read.

Some sites answer the first visit with a short check page (status 403, 454 or 503) whose script verifies the
browser and then loads the real page by itself. "Lyden af dit brand", the article Opgave 23.6 sends the student
to, came back as "Websiden svarede ikke normalt (454)" because the answer was judged before the check had ended.
The app's browser only waits, as a person's browser does: nothing is filled in, and a site that refuses the
visit stays unread.
"""
import re

CHECK_TITLE = r'^\s*(?:checking your browser|just a moment|vent et øjeblik|verifying you are human|one moment,? please)'
CHECK_STATUSES = frozenset({403, 429, 454, 503})


def is_check_title(title):
    return bool(re.match(CHECK_TITLE, str(title or ''), re.I))


async def passed_browser_check(page, status, seconds=25):
    """True when the page was a browser check that has now ended with the real page on screen."""
    if status not in CHECK_STATUSES:
        return False
    try:
        if not is_check_title(await page.title()):
            return False
        # The check loads the real page by itself; the wait follows the page across that reload.
        await page.wait_for_function(
            "pattern => !new RegExp(pattern, 'i').test(document.title) && !!document.body && document.body.innerText.trim().length > 200",
            arg=CHECK_TITLE, timeout=seconds * 1000)
        return not is_check_title(await page.title())
    except Exception:
        return False


# "emu.dk Siden er desværre ikke tilgængelig lige nu. Prøv evt. igen senere …" (22.12.2026): a site that is down can say so on
# an ordinary page, with status 200. A few words only: an article about something that is not available is an article.
_DOWN = re.compile(r"(?i)\b(?:siden|hjemmesiden|websiden|websitet|sitet|indholdet|tjenesten|page|site|website|service|content)\b[^.!?]{0,50}?"
                   r"\b(?:ikke\s+(?:længere\s+)?(?:tilgængelig|til\s+rådighed|findes|fundet)|findes\s+ikke|utilgængelig|unavailable|"
                   r"not\s+available|not\s+(?:be\s+)?found|under\s+maintenance)\b")


def says_unavailable(text):
    """Whether all a page says is that it cannot be shown right now."""
    words = str(text or '').split()
    return len(words) < 40 and bool(_DOWN.search(' '.join(words)))
