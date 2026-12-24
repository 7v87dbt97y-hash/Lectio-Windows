"""Udviklingstilstanden i træningskopien: siden følger koden, mens man ændrer den.

Brugeren 6.12.2026: "i lectio træningsfilen der vil jeg kan have træningsektionen til at blive vist så jeg kan arbejde
direkte med backend og frontend og kan se ændringerne i real tid".

Tilstanden er kun slået til med LECTIO_DEV=1 sammen med en testprofil (LECTIO_DATA_DIR). Det sætter "Åbn Lectio
Træning.command" for kopien. I den rigtige app er den altid slået fra, og siden og /health er som før.

- Gemmes en CSS-fil i assets/ui, skiftes stilarket ud på siden uden genindlæsning (man bliver, hvor man er).
- Gemmes en JavaScript-fil i assets/ui, genindlæses siden på den side, man var på.
- Gemmes en Python-fil, genstarter overvågningen (scripts/dev_traening.py, holdt uden for Git) Python. Siden ser en ny
  instance på /health og genindlæses.
Kopien viser kun Træning og Træningens egne sider; hovedmenuen og resten af appen er væk (assets/ui/dev-reload.js).
"""
import hashlib
import json
import os
from pathlib import Path

SCRIPT_NAME = 'dev-reload.js'


def enabled(explicit_data_dir) -> bool:
    return os.environ.get('LECTIO_DEV') == '1' and bool(explicit_data_dir)


class DevReload:
    def __init__(self, ui_dir: Path, instance: str):
        self.ui_dir = Path(ui_dir)
        self.instance = instance
        self.built = None

    def signature(self) -> dict:
        """Ét fingeraftryk for stilarkene og ét for scriptene i assets/ui (navn, ændringstid og størrelse)."""
        parts = {'css': [], 'js': []}
        with os.scandir(self.ui_dir) as entries:
            for entry in entries:
                kind = entry.name.rsplit('.', 1)[-1]
                if kind in parts and entry.is_file():
                    info = entry.stat()
                    parts[kind].append(f'{entry.name}:{info.st_mtime_ns}:{info.st_size}')
        return {kind: hashlib.sha1('\n'.join(sorted(items)).encode()).hexdigest()[:16] for kind, items in parts.items()}

    def health(self) -> dict:
        return dict(self.signature(), instance=self.instance)

    def stale(self) -> bool:
        """Sandt, når filerne er ændret, siden siden sidst blev bygget; så skal ui_document bygges igen."""
        current = self.signature()
        if current == self.built:
            return False
        self.built = current
        return True

    def head_script(self) -> str:
        """Sikkerhedsnet i sidens <head>: virker også, når app.js ikke kom frem eller ikke kan køre.

        Genstarter Python, mens siden henter sine filer, findes de ikke længere (6.12.2026: siden stod som et kæmpe,
        ustylet logo). Har app.js en fejl, kører dev-reload.js aldrig. Begge dele opdages her: manglende filer hentes
        igen, når serveren svarer, og en JavaScript-fejl vises, til den rettede fil er gemt."""
        built = json.dumps(self.health())
        return ('<script>(function(){var built=' + built + ',error="",note=null;'
                'addEventListener("error",function(e){if(!error&&e&&e.message)error=e.message+(e.lineno?" (linje "+e.lineno+" i app.js)":"")},true);'
                'function show(text){if(!document.body)return;if(!note){note=document.createElement("div");note.setAttribute("role","alert");'
                'note.style.cssText="position:fixed;left:16px;right:16px;bottom:16px;z-index:2147483647;padding:12px 16px;border-radius:12px;'
                'background:#3b1219;color:#fff;font:600 13px/1.4 -apple-system,system-ui,sans-serif;white-space:pre-wrap";document.body.appendChild(note)}note.textContent=text}'
                'setTimeout(function again(){if(window.lectioDevReady)return;'
                'fetch("/health",{cache:"no-store"}).then(function(r){return r.json()}).then(function(v){var d=v.dev||{};'
                'if(!error||v.instance!==built.instance||d.js!==built.js)return location.reload();'
                'show("JavaScript-fejl: "+error+"\\nRet fejlen og gem, så genindlæses siden.");setTimeout(again,700)},'
                'function(){setTimeout(again,1000)})},3000)})();</script>')

    def script(self) -> str:
        """Sidens del, lagt sidst i app.js. Den kender fingeraftrykket fra det øjeblik, siden blev bygget."""
        built = json.dumps(self.health())
        return f'const LECTIO_DEV_BUILT={built};\n' + (self.ui_dir / SCRIPT_NAME).read_text(encoding='utf-8')
