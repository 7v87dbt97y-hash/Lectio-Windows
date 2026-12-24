"""What an exam set's tile shows under Eksamen: the company's own name and its logo.

The catalogue titles are the ministry's ("DLF Seeds", "Bang og Olufsen"); a tile carries the name the company
uses itself. The logos are other people's trademarks, so only this list is in the code: the pictures are data
and lie in the exam folder ("Lectio AI/Eksamen/logoer/<file>.svg"), fetched once. Nothing is fetched when shown.
A set about a whole market has no company; it gets one of the app's own drawings (the "icon").
"""
import re
from pathlib import Path

LOGO_FOLDER = 'logoer'
LOGO_TYPES = {'.svg': 'image/svg+xml', '.png': 'image/png', '.webp': 'image/webp', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg'}
_LOGO_NAME = re.compile(r'^[a-z0-9]+(?:-[a-z0-9]+)*\.(?:svg|png|webp|jpe?g)$')
# A logo is only ever shown as a picture. Opened on its own it can run nothing and load nothing.
LOGO_CSP = "default-src 'none'; style-src 'unsafe-inline'; sandbox"
_PARTS = re.compile(r'\s+[-–]\s+')

# An abbreviation is written out with the short form after it ("Det Forenede Dampskibs-Selskab (DFDS)"), as the student asked;
# a name the company itself never writes out (LEGO, IKEA, Matas, Toms, LINAK) stays as the company writes it.
# (what the catalogue title contains, the name on the tile or None to keep the title's, logo file without its ending, icon).
# The first that fits wins, so the narrow ones stand before the wide ones.
BRANDS = (
    ('podimo', None, 'podimo', ''),
    ('carlsberg', None, 'carlsberg', ''),
    ('clutch', None, 'clutch', ''),
    ('coolshop', None, 'coolshop', ''),
    ('bang og olufsen', 'Bang & Olufsen', 'bang-olufsen', ''),
    ('bilkatogo', None, 'bilkatogo', ''),
    ('roccamore', None, 'roccamore', ''),
    ('state drinks', None, 'state-drinks', ''),
    ('matas', None, 'matas', ''),
    ('wally and whiz', None, 'wally-and-whiz', ''),
    ('boconcept', None, 'boconcept', ''),
    ('tinderbox', None, 'tinderbox', ''),
    ('rynkeby', None, 'rynkeby', ''),
    ('jensens', None, 'jensens-boefhus', ''),
    ('bestseller', None, 'bestseller', ''),
    ('dlf seeds', 'Dansk Landbrugs Frøselskab (DLF)', 'dlf', ''),
    ('harboe', None, 'harboe', ''),
    ('dan cake', None, 'dan-cake', ''),
    ('vestfrost', None, 'vestfrost', ''),
    ('vkr holding', 'Villum Kann Rasmussen (VKR Holding)', 'vkr-holding', ''),
    ('abena', 'Abena', 'abena', ''),
    ('flügger', None, 'fluegger', ''),
    ('ff skagen', 'Fiskernes Fiskeindustri (FF Skagen)', 'ff-skagen', ''),
    ('samson', None, 'samson', ''),
    ('lego', None, 'lego', ''),
    ('nordex', 'Nordex Food', 'nordex-food', ''),
    ('mascot', 'MASCOT', 'mascot', ''),
    ('micro matic', None, 'micro-matic', ''),
    ('kamstrup', None, 'kamstrup', ''),
    ('fertin', None, 'fertin-pharma', ''),
    ('linak', 'LINAK', 'linak', ''),
    ('bauhaus', 'BAUHAUS', 'bauhaus', ''),
    ('odense marcipan', None, 'odense-marcipan', ''),
    ('arp-hansen', None, 'arp-hansen', ''),
    ('bolia', 'Bolia', 'bolia', ''),
    ('ikea', 'IKEA', 'ikea', ''),
    ('lakrids', None, 'lakrids-by-bulow', ''),
    ('dk company', None, 'dk-company', ''),
    ('hummel', 'hummel', 'hummel', ''),
    ('t. hansen', None, 't-hansen', ''),
    ('plantorama', None, 'plantorama', ''),
    ('salling', None, 'salling-group', ''),
    ('elgiganten', None, 'elgiganten', ''),
    ('jbs textile', 'Jens Bjerg Sørensen (JBS Textile Group)', 'jbs', ''),
    ('toms', 'Toms', 'toms', ''),
    ('flying tiger', None, 'flying-tiger', ''),
    ('stryhns', None, 'stryhns', ''),
    ('carl hansen', None, 'carl-hansen', ''),
    ('løvbjerg', None, 'loevbjerg', ''),
    ('søstrene grene', None, 'soestrene-grene', ''),
    ('widex', None, 'widex', ''),
    ('active sportswear', None, 'active-sportswear', ''),
    ('dfds', 'Det Forenede Dampskibs-Selskab (DFDS)', 'dfds', ''),
    ('hans just', None, 'hans-just', ''),
    ('aarstiderne', None, 'aarstiderne', ''),
    # Sets about a market, not one company. A soft hyphen says where a long word may break on a narrow tile.
    ('kaffemarked', None, '', 'kaffe'),
    ('takeaway', None, '', 'takeaway'),
    ('padel', None, '', 'padel'),
    ('dagligvare', 'Dagligvare\u00adbranchen', '', 'dagligvarer'),
    ('byggemarked', 'Branchen for bygge\u00admarkeder', '', 'byggemarked'),
    ('charter', None, '', 'charter'),
    ('bryggeribranchen', 'Bryggeri\u00adbranchen i Danmark', '', 'bryggeri'),
    ('convenience', 'Convenience\u00adprodukter', '', 'convenience'),
    ('tøjbranchen', 'Bæredygtighed og tøj\u00adbranchen', '', 'toej'),
    # The language subjects' sets. A few are about one company and carry its logo.
    ('mcdonald', None, 'mcdonalds', ''),
    ('uber', None, 'uber', ''),
    ('tesco', None, 'tesco', ''),
    ('starbucks', None, 'starbucks', ''),
    ('subway', None, 'subway', ''),
    ('twitter', None, 'twitter', ''),
    ('ryanair', None, 'ryanair', ''),
    # The rest are about a theme, a text or a subject as a whole: each gets the app's drawing of what it is about.
    ('body positivity', None, '', 'hjerte'), ('volunteerism', None, '', 'hjerte'), ('adoption', None, '', 'hjerte'),
    ('some ban', None, '', 'telefon'), ('social media', None, '', 'telefon'), ('kidfluencers', None, '', 'telefon'),
    ('artificial intelligence', None, '', 'chip'),
    ('book banning', None, '', 'bog'), ('menneskebibliotek', None, '', 'bog'),
    ('unions', None, '', 'mennesker'), ('echo boomer', None, '', 'mennesker'),
    ('corporate activism', None, '', 'megafon'), ('advertising', None, '', 'megafon'),
    ('social mobility', None, '', 'trappe'),
    ('london riots', None, '', 'flamme'),
    ('brexit', None, '', 'flag'), ('britishness', None, '', 'flag'), ('democracy', None, '', 'flag'),
    ('gun debate', None, '', 'skjold'), ('gun control', None, '', 'skjold'), ('police shooting', None, '', 'skjold'),
    ('gambling', None, '', 'terning'),
    ('football', None, '', 'fodbold'), ('fodbolddrømme', None, '', 'fodbold'),
    ('wages', None, '', 'moenter'), ('poverty', None, '', 'moenter'), ('unemployment', None, '', 'moenter'),
    ('materialism', None, '', 'moenter'), ('consumerism', None, '', 'moenter'),
    ('prison', None, '', 'tremmer'), ('ex-cons', None, '', 'tremmer'),
    ('america first', None, '', 'stjerne'), ('american dream', None, '', 'stjerne'), ('made in america', None, '', 'stjerne'),
    ('fast fashion', None, '', 'toej'), ('bæredygtig mode', None, '', 'toej'),
    ('gaming', None, '', 'spil'),
    ('retail', None, '', 'dagligvarer'),
    ('climate', None, '', 'blad'),
    ('education', None, '', 'hue'),
    ('obesity', None, '', 'takeaway'),
    ('multitasking', None, '', 'lag'),
    ('flexible work', None, '', 'taske'), ('attractive workplace', None, '', 'taske'), ('arbejdsløshed', None, '', 'taske'),
    ('immigra', None, '', 'verden'), ('migration', None, '', 'verden'), ('globalization', None, '', 'verden'),
    ('india', None, '', 'verden'), ('kolde krig', None, '', 'verden'),
    ('tequila', None, '', 'flaske'),
    ('abortrettigheder', None, '', 'vaegt'), ('oprindelige folk', None, '', 'vaegt'),
    ('ældre og studerende', None, '', 'hus'),
    ('generalprøve', None, '', 'node'), ('beatles', None, '', 'node'),
    ('skriftlig eksamen', None, '', 'pen'),
    ('vejledning', None, '', 'dokument'), ('læreplan', None, '', 'dokument'),
)


def company_part(title):
    """"Stryhns - engelsk oversættelse - ny ordning" is about Stryhns; "Terminsprøve – Carlsberg" about Carlsberg."""
    parts = [part for part in _PARTS.split(str(title or '').strip()) if part]
    if len(parts) > 1 and parts[0].casefold() == 'terminsprøve':
        parts = parts[1:]
    return parts[0] if parts else ''


def logos(root):
    """The logo files in the exam folder, by their name without the ending. SVG wins over a picture of the same name."""
    found = {}
    try:
        files = sorted(Path(root, LOGO_FOLDER).iterdir())
    except OSError:
        return found
    order = list(LOGO_TYPES)
    for path in files:
        suffix = path.suffix.lower()
        if not _LOGO_NAME.match(path.name) or suffix not in LOGO_TYPES or not path.is_file():
            continue
        current = found.get(path.stem)
        if current is None or order.index(suffix) < order.index(Path(current).suffix):
            found[path.stem] = path.name
    return found


def tile(title, available):
    """The tile's fields for a set: name (the company's own), logo (a file that is there) and icon (the app's drawing)."""
    company = company_part(title)
    key = company.casefold()
    for needle, name, logo, icon in BRANDS:
        if needle in key:
            return dict(name=name or company, logo=available.get(logo, '') if logo else '', icon=icon)
    return dict(name=company, logo='', icon='')


def logo_file(root, name):
    """The stored logo for a name asked for by the page: a plain file name of a picture, inside the logo folder."""
    name = str(name)
    folder = Path(root) / LOGO_FOLDER
    if not _LOGO_NAME.match(name):
        raise ValueError('Logoet findes ikke.')
    path = folder / name
    try:
        inside = path.resolve(strict=True).parent == folder.resolve(strict=True)
    except (OSError, RuntimeError):
        inside = False
    if not inside or not path.is_file():
        raise ValueError('Logoet findes ikke.')
    return path, LOGO_TYPES[path.suffix.lower()]
