import base64,subprocess
from pathlib import Path

def winpath(p):
    return subprocess.check_output(['wslpath','-w',str(p)],text=True).strip()

def logfile():
    # Ask Windows for its actual known folder, including OneDrive redirection.
    try:
        cmd="[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes([Environment]::GetFolderPath('Desktop')))"
        encoded=subprocess.check_output(['powershell.exe','-NoProfile','-NonInteractive','-Command',cmd],timeout=12)
        desktop=base64.b64decode(encoded.strip()).decode('utf8')
        if not desktop: raise ValueError('Desktop unavailable')
        path=Path(subprocess.check_output(['wslpath','-u',desktop],text=True).strip())
        if not path.is_absolute() or not path.is_dir(): raise ValueError('No Windows mount')
        log=path/'MathBridge_v2_latest.txt'
        log.touch(exist_ok=True)
        return log
    except Exception:
        return Path(__file__).resolve().parent.parent/'latest.txt'
