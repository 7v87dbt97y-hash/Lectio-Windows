import os, subprocess, sys, tempfile, time, urllib.request, re
from pathlib import Path
with tempfile.TemporaryDirectory() as folder:
    env=dict(os.environ,LOCALAPPDATA=folder,HOME=folder,LECTIO_PORT='29748')
    for key in ('LECTIO_ACCOUNT_ROOT','LECTIO_DATA_DIR','LECTIO_LEGACY_ROOT'):
        env.pop(key,None)
    cmd=[sys.executable,'-X','utf8','-B','Lectio app samlet.py','--no-open']
    packaged = Path("Lectio.exe").is_file()
    if packaged:
        print(sys.getwindowsversion(),flush=True)
        env["PATH"]=os.path.join(env["SYSTEMROOT"],"System32")
        cmd=[str(Path("Lectio.exe").resolve()),"--no-open"]
    child=subprocess.Popen(cmd,env=env)
    try:
        base='http://127.0.0.1:29748'
        for _ in range(60):
            if child.poll() is not None:raise RuntimeError('Startup failed')
            try:
                with urllib.request.urlopen(base+'/health',timeout=2) as r:
                    assert b'lectio-desktop-ui-v1' in r.read()
                break
            except OSError:time.sleep(.25)
        else:raise TimeoutError()
        with urllib.request.urlopen(base+'/') as r: page=r.read().decode()
        assets=re.findall(r'["\x27](/assets/[^"\x27]+)',page)
        assert len(assets)>=2
        for path in assets:
            with urllib.request.urlopen(base+path) as r:assert r.read()
        assert (Path(folder)/'LectioWindows').is_dir()
        print('OK',len(assets))
    finally:
        if packaged and child.poll() is None:
            subprocess.run(["taskkill","/PID",str(child.pid),"/T","/F"],check=True)
        elif child.poll() is None:
            child.terminate()
        child.wait(timeout=15)
