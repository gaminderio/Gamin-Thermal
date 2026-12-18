import sys, pathlib, tkinter as tk, subprocess, runpy, traceback
from datetime import datetime
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'Interface/Linux/reference'))
import thermal_skin as s, power_timer_ui as p, frequency_ui as f, tray, session_ui
checks=[]
def check(name,test):
 assert test,name
 checks.append(name); print('PASS',name,flush=True)
c=s.normalize({}); check('cold',s.accent(c,35,88)==s.STOPS[0]);check('hot',s.accent(c,88,88)==s.STOPS[4]);check('amber cap',s.accent(s.normalize({'high':2}),100,88)==s.STOPS[2]);check('missing',s.accent(c,None,88) is None);check('fixed',s.accent(s.normalize({'mode':'fixed'}),99,88)=='#00d9f5');check('classic',s.accent(s.normalize({'mode':'classic'}),88,88) is None)
check('timer countdown',p.deadline('countdown',0,0,30,datetime(2026,1,1))==int(datetime(2026,1,1,0,0,30).timestamp()));check('timer next day',p.deadline('clock',1,0,0,datetime(2026,1,1,2))==int(datetime(2026,1,2,1).timestamp()));check('MHz',f.parse_mhz('2400.125')==2400125);check('tray missing',tray.temperature_badge(None,88)[0]=='--');check('tray hot',tray.temperature_badge(88,88)[1]=='#ff8575')
# block all external commands (including privileged actions), supply only a simulated limit
read=pathlib.Path.read_text
def rt(self,*a,**k):
 if str(self)=='/usr/local/bin/gamin-thermal.py': return 'LIMIT = 88\n'
 return read(self,*a,**k)
pathlib.Path.read_text=rt
subprocess.run=lambda *a,**k:subprocess.CompletedProcess(a,1,'','blocked in test')
def denied(*a,**k): raise OSError('external process blocked in test')
subprocess.Popen=denied;subprocess.check_output=denied
session_ui.AdminSession.unlock=lambda self:None
orig=tk.Tk.mainloop
errors=[]
def mainloop(root,*a,**k):
 import inspect
 env=inspect.currentframe().f_back.f_globals; skin=env['thermal_skin_panel']; nb=env['notebook']
 root.report_callback_exception=lambda *e: errors.append(str(e[1]))
 try:
  root.update(); check('GUI eight tabs',len(nb.tabs())==8)
  for mode in ('classic','dynamic'):
   skin.mode.set(mode);skin.changed();skin.refresh(force=True);root.update()
   for tab in nb.tabs():
    nb.select(tab);root.update();assert nb.select()==tab
   check('navigate '+mode,True)
  check('callbacks',not errors)
 finally: env['finish_close']()
tk.Tk.mainloop=mainloop
runpy.run_path(str(pathlib.Path(__file__).resolve().parents[1]/'Interface/Linux/reference/interface.py'),run_name='__main__')
print('TOTAL',len(checks))
