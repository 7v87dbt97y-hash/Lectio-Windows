"""Pictures python-docx can place in a Word document.

python-docx reads PNG, JPEG, GIF, BMP and TIFF. A WebP figure (saved from a Word document or a web page) is
converted to PNG with macOS' own sips first: the bundled Python has no Pillow, and nothing may be installed.
"""
import io
import shutil
import subprocess
import tempfile
from pathlib import Path


def word_picture(path):
    """path itself when Word can read it, a PNG stream converted with sips, or None when neither works."""
    from docx.image.exceptions import UnrecognizedImageError
    from docx.image.image import Image
    try:
        Image.from_file(str(path))
        return str(path)
    except UnrecognizedImageError:
        pass
    except (OSError, ValueError):
        return None
    sips = shutil.which('sips') or ('/usr/bin/sips' if Path('/usr/bin/sips').exists() else None)
    if not sips:
        return None
    try:
        with tempfile.TemporaryDirectory(prefix='lectio-billede-') as folder:
            out = Path(folder) / 'billede.png'
            done = subprocess.run([sips, '-s', 'format', 'png', str(path), '--out', str(out)], capture_output=True, timeout=30)
            data = out.read_bytes() if out.is_file() else b''
    except (OSError, subprocess.SubprocessError):
        return None
    if done.returncode or not data.startswith(b'\x89PNG\r\n\x1a\n'):
        return None
    return io.BytesIO(data)
