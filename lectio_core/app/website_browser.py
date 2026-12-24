"""The app's own web browser (native/WebsiteBrowser.swift): which address it may open, and the script that says no to
the pop-ups on its pages (assets/website/decline-popups.js).

The window has no Lectio login and no way into the app. The address is checked here, and again natively at every step.
The script comes from here with each opening, so its words can be improved without building the native app anew.
"""
import json
from pathlib import Path
from urllib.parse import urlsplit

from lectio_core.app.website_view import CONSENT_FRAMES, DECLINE, _not_lectio

SCRIPT = Path(__file__).resolve().parents[2] / 'assets' / 'website' / 'decline-popups.js'

# Consent managers that draw their box in a frame from their own address, beside the ones website_view knows.
FRAMES = (*CONSENT_FRAMES, 'consentmanager.net', 'cookiebot.com', 'sp-prod.net', 'consensu.org', 'trustcommander.net', 'cookielaw.org')

_NECESSARY = r'(?:strictly |strengt |absolut )?(?:necessary|essential|required|nødvendige|nødvendig|nödvändiga|notwendige|erforderliche|essenzielle|necesarias|nécessaires|necessari)(?: (?:cookies?|kakor|informasjonskapsler))?'
_ONLY = r'(?:only|just|kun|bare|endast|nur|solo|sólo|seulement|uniquement)'
_ALL = r'(?: (?:all|alle|allt|alla|optional|non-essential|unnecessary|additional|valgfrie|unødvendige|ikke-nødvendige|valgfri|todo|todas|todos|tout|tutto|tutti))?(?: (?:las |os |les |i )?(?:cookies?|kakor|partners|partnere))?'

# The whole of a button's words, never a part of them: "Reject and subscribe" is no way to say no.
_NO = '|'.join((
    r'(?:reject|decline|deny|refuse|disagree|disagree to|disallow|afvis|afslå|nægt|neka|avvisa|avvis|rechazar|refuser|rifiuta|rejeitar|weigeren)' + _ALL + r'(?: (?:and close|and continue|og luk|og fortsæt))?',
    r'(?:alle(?: cookies)? ablehnen|alles ablehnen|ablehnen|tout refuser|alles weigeren|alle afvises)',
    r"(?:no|nej|nein|non|nei)[,.]?(?: (?:thanks|thank you|tak|tack|takk|danke|gracias|merci|afvis(?: alle)?|i (?:do not|don['’]t) (?:accept|agree|consent)))",
    r"(?:i )?(?:do not|don['’]t) (?:accept|agree|consent|allow)(?: (?:all|cookies))*",
    r'accepter ikke|acceptér ikke|tillad ikke|jeg (?:accepterer|samtykker) ikke',
    r'(?:continue|proceed) without (?:accepting|agreeing|consent|consenting|cookies)',
    r'fortsæt uden (?:at acceptere|at give samtykke|samtykke|accept|cookies)|fortsätt utan att acceptera|weiter ohne einwilligung|continuer sans accepter|continuar sin aceptar|continua senza accettare',
    r'(?:use |allow |accept |keep |brug |tillad |accepter |acceptér |godkend |vælg |tillåt |godkänn )?(?:the |de )?' + _ONLY + r' (?:use |allow |accept |de |the |las )?' + _NECESSARY + r'(?: (?:akzeptieren|zulassen))?',
    r'(?:use |allow |accept |brug |tillad |accepter |acceptér |godkend |tillåt |godkänn )(?:the |de )?' + _NECESSARY + r'(?: only)?',
    _NECESSARY + r' only',
))

# The page's words, each as a JavaScript RegExp with the flag "i": no Python-only syntax here (see website_view.DECLINE).
WORDS = dict(
    decline=r'^(?:' + _NO + r')$|' + DECLINE.pattern,
    settings=r'^(?:(?:cookie |privacy |manage |change |more |show |customi[sz]e |adjust |view |see )*(?:settings|options|preferences|choices|details|purposes)|customi[sz]e(?: cookies| settings)?|manage(?: or reject)?(?: my)?(?: cookies| consent)?|let me choose|learn more and customi[sz]e|'
             r'(?:cookie-?|vis |flere |skift |ret |administrer |vælg |åbn )*(?:indstillinger|valgmuligheder|detaljer|præferencer|formål)|tilpas(?: cookies| valg| samtykke| indstillinger)?|administrer(?: cookies| samtykke)?|lad mig vælge|einstellungen|configurar(?: cookies)?|configuración|paramétrer|personnaliser|anpassa|inställningar|innstillinger)$',
    # Never a bare "accept" or "allow": the page's yes to everything has the same words.
    save=r'^save(?: (?:and|&|\+) (?:exit|close|continue))?$|^(?:save|confirm|submit)(?: (?:my|your|the|selected|current))*(?: (?:choices?|selections?|settings|preferences|selected))(?: (?:and|&|\+) (?:exit|close|continue))?$|'
         r'^(?:allow|accept) (?:my |the |current )?(?:selected|selection|choices)(?: cookies)?$|'
         r'^gem(?: og (?:luk|fortsæt))?$|^(?:gem|bekræft)(?: (?:mine|dine|de|valgte))*(?: (?:valg|valgte|indstillinger|præferencer))(?: og (?:luk|fortsæt))?$|^(?:tillad|accepter|acceptér|godkend) (?:de )?(?:ud)?valgte(?: cookies)?$|'
         r'^(?:auswahl speichern|speichern|guardar(?: (?:selección|preferencias|configuración))?|enregistrer(?: mes choix)?|spara(?: val)?)$',
    accept=r"^(?:yes,? )?(?:i |i['’]m )?(?:accept|agree|consent|allow|ok|okay|got it|happy|understand|tillad|accepter|acceptér|godkend|jeg accepterer|forstået|aceptar|akzeptieren|alle akzeptieren|zustimmen|accepter|tout accepter|godkänn|godta|acceptera)\b",
    # The choice that cannot be switched off, by its label.
    needed=r'^(?:strictly )?(?:necessary|essential|required|functional and necessary|nødvendig|påkrævet|notwendig|erforderlich|necesari|nécessaire)',
    # A choice that says no by its label ("Marketing: On / Off").
    off=r'^(?:no|nej|nein|non|nei|off|fra|aus)$',
    login=r'\b(?:log ?in|sign ?in|log ind|logge ind|log på|logga in|logg inn|anmelden|einloggen|iniciar sesión|inicia sesión|se connecter|accedi)\b',
    # (or a discount for an address, which also has its "Log ind" for those who have one)
    newsletter=r'newsletter|nyhedsbrev|nyhetsbrev|mailing list|boletín|\d ?% (?:off|rabat)|exclusive offer|rabatkode',
    # What a box says when it is itself about cookies; "privacy" alone also stands in menus, sign-ins and forms.
    cookies=r'cookie|consent|samtykke|gdpr|samtycke|informasjonskapsler|(?:our|vores|\d+) partner(?:s|e)',
    pay=r'\b(?:subscribe|subscription|pay|ad-lite|ad-free|abonn\w*|betal\w*|køb|reklamefri\w*|annoncefri\w*|abo|suscr\w*)\b|for \d+[,.]?\d* ?(?:kr|€|£|\$)',
    consent=r'cookie|consent|samtykke|gdpr|databeskyttelse|personoplysninger|privacy|datenschutz|privacidad|samtycke|informasjonskapsler|(?:our|vores|\d+) partner(?:s|e)',
    # A newsletter, a notification or an app that is offered …
    offer=r'newsletter|nyhedsbrev|mailing list|sign up|subscribe|tilmeld|notifications|notifikationer|get the app|download (?:our|the) app|hent (?:vores )?app|exclusive offer|% off|rabat|konkurrence|donate|støt os|boletín|inbox|indbakke|survey|spørgeskema',
    # … and what is a door to the page itself.
    door=r'already (?:a )?(?:subscriber|member)|to (?:continue|keep) reading|continue reading|read(?:ing)? the (?:full|whole|rest)|(?:hele|resten af) artiklen|free articles?|articles? (?:left|remaining)|subscribers? only|log ?in to|sign in to|log ind for at|for at læse videre|læs videre|allerede abonnent|kun for abonnenter|abonnent\w*|verify (?:you|that)|er du et menneske|age verification|years old|over 18',
    close=r"^(?:[×✕✖x]|close(?: (?:dialog|modal|popup|this|window|banner|message))*|dismiss|luk(?: (?:vindue|vinduet|dialog|besked|boks))?|no,? thanks|no,? thank you|nej,? tak|not now|maybe later|not interested|skip|ikke nu|måske senere|senere|spring over|cerrar|no,? gracias|schließen|nein,? danke|fermer|non,? merci|stäng|lukk)$",
)


def allowed(url):
    """The address, when the window may open it: a website over https by its name. The browser's own rules say the rest."""
    from lectio_core.lectio.reading_policy import refused
    parts = urlsplit(str(url or ''))
    if parts.scheme == 'http' and not parts.port:  # an old link: the same page over https
        parts = parts._replace(scheme='https'); url = parts.geturl()
    if parts.scheme != 'https' or not parts.hostname or parts.username or parts.password:
        raise ValueError('Kun hjemmesider kan vises her.')
    _not_lectio(url)
    reason = refused(url)
    if reason:
        raise ValueError(reason)
    return str(url)


def script():
    return SCRIPT.read_text(encoding='utf-8').replace('__SETTINGS__', json.dumps(dict(words=WORDS, frames=list(FRAMES)), ensure_ascii=False))


def opening(url, title=''):
    """What the app's page hands on to the window (assets/ui/website-browser.js)."""
    return dict(url=allowed(url), title=str(title or '')[:160], script=script())
