from pathlib import Path
import os,sys,subprocess,fcntl
from windows_log import logfile
app=Path(__file__).resolve().parent
data=app.parent
lock=(data/'runner.lock').open('a')
try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
except BlockingIOError: sys.exit('Another v2 study is active.')
cfg=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else data/'gui_settings.json'
if not cfg.exists(): cfg=app/'default.json'
file=logfile()
print('Live log:',file)
handles=[]
for path in dict.fromkeys([data/'latest.txt',file]):
    try: handles.append(path.open('w',encoding='utf8',buffering=1))
    except OSError as e: print('Log unavailable:',e)
argv=['bash',str(app/'backend.sh'),str(cfg)]
with subprocess.Popen(argv,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,errors='replace',cwd=app) as p:
    for line in p.stdout:
        if line.startswith('Run folder:'):
            try:
                local=(Path(line.split(':',1)[1].strip())/'study.log').open('w',encoding='utf8',buffering=1)
                handles.append(local)
            except OSError as exc: print('Run log:',exc)
        print(line,end='',flush=True)
        for f in handles.copy():
            try: f.write(line)
            except OSError as e:
                handles.remove(f)
                print('Log write failed:',e)
    sys.exit(p.wait())
