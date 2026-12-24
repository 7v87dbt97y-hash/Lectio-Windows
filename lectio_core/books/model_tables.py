"""Pictures of the book's labelled model tables, preserving their text and cell structure."""
import hashlib
import re
from pathlib import Path


def table_models(view, folder):
    from bs4 import BeautifulSoup
    from lectio_core.books.book_models import _NUMBERED, figure_keys
    markup = view.get('html') or ''
    # Taking a page apart is slow, and three pages in four have no table at all.
    if not re.search(r'<table\b', markup, re.I):
        return []
    soup = BeautifulSoup(markup, 'html.parser')
    found = []
    for table in soup.find_all('table'):
        label = table.find_previous(['h3', 'h4', 'h5', 'h6', 'p', 'table'])
        caption = label.get_text(' ', strip=True) if label else ''
        match = _NUMBERED.match(caption)
        if not match or not figure_keys(match[1]):
            continue
        # Retain only table text and structure. No links, images, style or executable markup.
        for node in list(table.find_all(True)):
            if node.name in ('script', 'style', 'img', 'iframe'):
                node.decompose()
            else:
                node.attrs = {k: v for k, v in node.attrs.items() if k in ('rowspan', 'colspan') and str(v).isdigit()}
        table.attrs = {}
        markup = str(table)
        digest = hashlib.sha256(markup.encode()).hexdigest()
        found.append(dict(name=match[1].strip(' .:'), caption=caption, path=str(Path(folder) / (digest + '.png')),
                          table_html=markup, page=str(view.get('title') or ''), url=str(view.get('url') or '')))
    return found


def render_table(row):
    path = Path(row['path'])
    if path.is_file():
        return True
    if not row.get('table_html'):
        return False
    from playwright.sync_api import sync_playwright
    from lectio_core.foundation.browser_runtime import configure_browser_runtime, launch_options
    from lectio_core.foundation.storage import atomic_bytes
    configure_browser_runtime()
    with sync_playwright() as runtime:
        browser = runtime.chromium.launch(**launch_options())
        try:
            page = browser.new_page(viewport=dict(width=1100, height=900), device_scale_factor=2)
            page.route('**/*', lambda route: route.abort())
            page.set_content('<meta charset="utf-8"><style>body{margin:0;background:white;font:18px Arial;color:#172131}'
                             'table{border-collapse:collapse;width:1080px;table-layout:fixed}td,th{border:1px solid #8994a2;'
                             'padding:14px;vertical-align:top;overflow-wrap:break-word}th{background:#e8eef5;text-align:left}'
                             'p{margin:0 0 8px}li{margin:4px 0}</style>' + row['table_html'])
            atomic_bytes(path, page.locator('table').screenshot(type='png', timeout=10000))
        finally:
            browser.close()
    return True
