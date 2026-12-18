"""Shared interlock for Gamín administrative helpers. Root-owned installation."""
import json, fcntl, os, tempfile
from pathlib import Path
from contextlib import contextmanager
CFG=Path('/etc/gamin-thermal-adaptive.json')
STATE=Path('/run/gamin-thermal-adaptive/session.json')
PROFILE=Path('/run/gamin-thermal-adaptive/manual-session.json')
LOCK=Path('/run/gamin-thermal-adaptive/mode.lock')

def load(p, default):
    try: return json.loads(p.read_text())
    except FileNotFoundError: return default

def exclusive():
    try: return bool(load(CFG,{}).get('enabled') or load(STATE,None) or load(PROFILE,None))
    except (OSError,ValueError,AttributeError): return True

@contextmanager
def locked():
    LOCK.parent.mkdir(mode=0o755,parents=True,exist_ok=True)
    with LOCK.open('a') as fd:
        fcntl.flock(fd,fcntl.LOCK_EX)
        yield

def require_manual():
    require_active()
    if exclusive(): raise RuntimeError('Adaptive mode active or restoring: manual controls locked.')

# Root-owned persistent intervention interlock. Missing or corrupt = fail closed.
BYPASS=Path('/var/lib/gamin-thermal/bypass.json')
def bypassed():
    try:
        data=json.loads(BYPASS.read_text())
        return not (isinstance(data,dict) and data.get('enabled') is False)
    except FileNotFoundError: return True
    except (OSError,ValueError,TypeError): return True

def require_active():
    if bypassed(): raise RuntimeError('BYPASS: hardware interventions blocked.')

def set_bypass(enabled):
    if type(enabled) is not bool: raise ValueError('Invalid bypass state')
    if enabled:
        Path('/run/gamin-fanlab/lease.json').unlink(missing_ok=True)
    BYPASS.parent.mkdir(mode=0o755,parents=True,exist_ok=True)
    fd,name=tempfile.mkstemp(dir=BYPASS.parent)
    try:
        with os.fdopen(fd,'w') as f:
            json.dump({'enabled':enabled},f); f.flush(); os.fsync(f.fileno())
        os.chmod(name,0o644); os.replace(name,BYPASS)
        d=os.open(BYPASS.parent,os.O_RDONLY|os.O_DIRECTORY)
        try: os.fsync(d)
        finally: os.close(d)
    finally:
        if os.path.exists(name): os.unlink(name)

