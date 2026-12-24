"""Build on macOS with Python 3.14 and Zig 0.14.1 on PATH."""
import hashlib,sys,subprocess,tempfile,zipfile,urllib.request,shutil
from pathlib import Path
with tempfile.TemporaryDirectory() as tmp:
    work=Path(tmp)
    root=work/'Lectio'
    root.mkdir()
    runtime=root/'runtime'
    files=subprocess.check_output(['git','ls-files','-z','assets','lectio_core','Lectio app samlet.py','README.md','smoke.py']).decode().split('\0')
    for f in filter(None,files):
        (root/f).parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(f,root/f)
    subprocess.run(['zig','cc','-target','x86_64-windows-gnu','-Os','-s','-municode','launcher.c','-luser32','-o',str(root/'Lectio.exe')],check=True)
    embed=work/'embed.zip'
    urllib.request.urlretrieve('https://www.python.org/ftp/python/3.14.11/python-3.14.11-embed-amd64.zip',embed)
    assert hashlib.sha256(embed.read_bytes()).hexdigest()=='52b9775fe08eb7344068fb2ea161482cd78fdccbbe921603271cd60aaaec5964'
    with zipfile.ZipFile(embed) as z:z.extractall(runtime)
    (runtime/'python314._pth').write_text('python314.zip\n.\npackages\n..\n')
    subprocess.run([sys.executable,'-m','pip','download','--only-binary=:all:','--platform','win_amd64','--python-version','314','-r','requirements.txt','-d',tmp],check=True)
    for wheel in work.glob('*.whl'):
        with zipfile.ZipFile(wheel) as z:
            assert not any('.data/' in name and '.data/headers/' not in name for name in z.namelist())
            z.extractall(runtime/'packages')
    (root/'Test Lectio.cmd').write_bytes(b'@echo off\r\ncd /d "%~dp0"\r\nruntime\\python.exe -X utf8 smoke.py\r\npause\r\n')
    shutil.make_archive('../Lectio-Windows-x64','zip',work,'Lectio')
