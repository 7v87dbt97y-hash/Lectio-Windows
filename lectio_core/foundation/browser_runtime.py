"""Lectio's private Playwright Chromium installation, independent of Google Chrome."""
import os
import subprocess
import sys

from lectio_core.foundation.config import DATA_ROOT

BROWSER_BINARIES = DATA_ROOT / 'browsers'


def configure_browser_runtime():
    # Set before starting Playwright's driver, which inherits this environment.
    # Never fall back to the user's installed Chrome.
    os.environ['PLAYWRIGHT_BROWSERS_PATH'] = str(BROWSER_BINARIES)


# All that `playwright install` gets from the app's environment: Node downloads the browser, and other variables could
# steer it (PLAYWRIGHT_DOWNLOAD_HOST, NODE_OPTIONS, NODE_EXTRA_CA_CERTS, proxies, DYLD_/PYTHON settings).
_INSTALL_KEPT = ('SYSTEMROOT','WINDIR','TEMP','TMP','USERPROFILE','LOCALAPPDATA','APPDATA','COMSPEC')


def install_environment():
    kept = {key: os.environ[key] for key in _INSTALL_KEPT if key in os.environ}
    kept.update(PATH=os.path.join(os.environ['SYSTEMROOT'],'System32'), PLAYWRIGHT_BROWSERS_PATH=str(BROWSER_BINARIES))
    return kept


def install_chromium():
    """Download Lectio's own Chromium (about 150 MB) the first time a browser is needed."""
    configure_browser_runtime()
    result = subprocess.run([sys.executable, '-s', '-m', 'playwright', 'install', 'chromium', '--no-shell'],
                            capture_output=True, text=True, timeout=1800, env=install_environment())
    if result.returncode:
        raise RuntimeError('Appens browser kunne ikke hentes. Kontrollér internetforbindelsen, og prøv igen.')


def chromium_missing(error):
    return "Executable doesn't exist" in str(error)


# Pages the app photographs (a website, a book's formula) are taken at this scale, so they are sharp on a Retina
# screen, where one point of the app is two pixels. The picture keeps its size in points when shown.
CAPTURE_SCALE = 2


def launch_options(headless=True):
    return dict(channel='chromium', headless=headless, chromium_sandbox=True,
                timeout=30000, args=['--mute-audio'] if headless else [])


if __name__ == '__main__':
    install_chromium()
