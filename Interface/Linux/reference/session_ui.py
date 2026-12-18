"""Unprivileged GUI client. No password storage or sudoers changes."""
import json, queue, subprocess, threading, os
from concurrent.futures import Future
from pathlib import Path
class Pending:
    def __init__(self,f): self.f=f
    def poll(self): return self.f.result()['code'] if self.f.done() else None
    def communicate(self):
        r=self.f.result(); return r['out'],r['err']
class AdminSession:
    def __init__(self):
        self.p=None; self.closed=False; self.q=queue.Queue(); self.auth=None
        threading.Thread(target=self.worker,daemon=True).start()
    def submit(self,req):
        f=Future(); self.q.put((req,f)); return f
    def unlock(self):
        if self.closed:return
        if self.auth is None or (self.auth.done() and self.auth.result()['code']!=0): self.auth=self.submit(None)
    def action(self,helper,args):
        # A rejected initial authorization may be retried only on user action.
        return Pending(self.submit({'helper':Path(helper).name,'args':list(args)}))
    def connect(self):
        if self.p is not None and self.p.poll() is None:return
        self.p=subprocess.Popen(['/usr/bin/pkexec','--disable-internal-agent','/usr/local/bin/gamin-thermal-session'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,bufsize=1)
        if self.closed:
            self.p.stdin.close(); raise RuntimeError('Session closed')
        line=self.p.stdout.readline()
        if not line or not json.loads(line).get('ready'):
            self.p.stdin.close(); self.p=None
            raise RuntimeError('Administrative authorization cancelled or unavailable. Retry the action.')
    def worker(self):
        while True:
            req,f=self.q.get()
            if self.closed: return
            try:
                self.connect()
                if req is None: result={'code':0,'out':'','err':''}
                else:
                    self.p.stdin.write(json.dumps(req)+'\n'); self.p.stdin.flush()
                    result=json.loads(self.p.stdout.readline())
            except Exception as e:
                result={'code':1,'out':'','err':str(e)}
                if self.p is not None:
                    try:self.p.stdin.close()
                    except OSError:pass
                    self.p=None
            f.set_result(result)
    def close(self):
        self.closed=True
        if self.p is not None:
            try:self.p.stdin.close()
            except OSError:pass
        self.q.put((None,Future()))
